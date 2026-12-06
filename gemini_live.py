"""
Kural AI — Gemini Live API Audio Bridge -> Deterministic main.process_transcript()
- Streams 16kHz PCM audio to Gemini Live (gemini-3.8-live) for real-time multilingual transcription.
- Routes every counter utterance through main.process_transcript() so ALL 19/19 battle-tested
  rules (Order->Total buffer, UPI echo validation, price-inquiry silence, duplicate-name pause,
  WhatsApp alerts, and strict Tamil/Hindi language lock) work identically.
- Hard server-side audio gate: drops all unprompted Gemini chatter; unlocks 24kHz playback ONLY
  when main.process_transcript() returns a non-empty soundbox_text.
- Server-side 5-minute idle timeout cost guard + per-turn latency_ms emission.
"""

import asyncio
import base64
import inspect
import json
import os
import time
from typing import Any, Dict, List, Optional

from fastapi import WebSocket, WebSocketDisconnect
from google import genai
from google.genai import types

import ledger

GEMINI_LIVE_MODEL = os.getenv("KURAL_GEMINI_LIVE_MODEL", "gemini-3.8-live")
GEMINI_LIVE_LOCATION = os.getenv(
    "KURAL_GEMINI_LIVE_LOCATION",
    os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
)

LANG_NAMES = {
    "ta-IN": "Tamil (தமிழ்)",
    "hi-IN": "Hindi (हिन्दी)",
    "te-IN": "Telugu (తెలుగు)",
    "ml-IN": "Malayalam (മലയാളം)",
    "kn-IN": "Kannada (ಕನ್ನಡ)",
    "mr-IN": "Marathi (मराठी)",
    "en-IN": "Indian English",
}


def _clean_env(name: str) -> str:
    return (os.getenv(name) or "").strip().strip('"').strip("'")


def _get_live_client() -> genai.Client:
    project = _clean_env("GOOGLE_CLOUD_PROJECT")
    api_key = _clean_env("GEMINI_API_KEY")
    if project and _clean_env("GOOGLE_GENAI_USE_VERTEXAI").lower() in ("true", "1", "yes"):
        return genai.Client(
            vertexai=True,
            project=project,
            location=GEMINI_LIVE_LOCATION,
            http_options={"api_version": "v1beta1"},
        )
    if api_key:
        return genai.Client(api_key=api_key, http_options={"api_version": "v1alpha"})
    return genai.Client(
        vertexai=True,
        project=project,
        location=GEMINI_LIVE_LOCATION,
        http_options={"api_version": "v1beta1"},
    )


def _build_live_system_instruction(store_name: str, default_lang: str) -> str:
    lang_name = LANG_NAMES.get(default_lang, "Tamil (தமிழ்)")
    return f"""You are the passive audio interface for Kural AI at {store_name} (locked language: {lang_name}).

RULES (STRICT):
1. When you hear people talking through the microphone, DO NOT answer questions, DO NOT converse, and DO NOT speak. Stay completely silent.
2. ONLY when you receive a text message starting with "SPEAK_VERBATIM:", read the exact text following "SPEAK_VERBATIM:" aloud naturally in {lang_name}. Do not add, translate, or explain anything else.
"""


def _build_live_config(store_name: str, lang: str) -> types.LiveConnectConfig:
    cfg_kwargs: Dict[str, Any] = {
        "response_modalities": ["AUDIO"],
        "system_instruction": types.Content(
            parts=[types.Part(text=_build_live_system_instruction(store_name, lang))]
        ),
    }
    if hasattr(types, "ProactivityConfig"):
        cfg_kwargs["proactivity"] = types.ProactivityConfig(proactive_audio=True)
    if hasattr(types, "AudioTranscriptionConfig"):
        cfg_kwargs["input_audio_transcription"] = types.AudioTranscriptionConfig()
        cfg_kwargs["output_audio_transcription"] = types.AudioTranscriptionConfig()
    return types.LiveConnectConfig(**cfg_kwargs)


def _run_main_pipeline(transcript: str, lang: str, store_id: str) -> Dict[str, Any]:
    """Invoke main.process_transcript() with multi-store support and strict audio language lock."""
    import main as app_main

    kwargs: Dict[str, Any] = {
        "transcript": transcript,
        "lang": lang,
        "wake_word_only": False,
        "quiet_mode": False,
        "source": "gemini_live_audio",  # contains 'audio' -> locks detected_lang to selected lang
        "weather": "Normal",
        "bypass_wake_word": True,
        "tts_enabled": False,  # Gemini Live speaks the 24kHz audio directly
    }
    sig = inspect.signature(app_main.process_transcript)
    if "store_id" in sig.parameters:
        kwargs["store_id"] = store_id
    return app_main.process_transcript(**kwargs)


async def handle_gemini_live_ws(
    ws: WebSocket,
    store_id: str = ledger.DEFAULT_STORE_ID,
    lang: str = "ta-IN",
) -> None:
    """Full-duplex WebSocket proxy: Browser <-> Cloud Run <-> Gemini Live <-> main.process_transcript()."""
    await ws.accept()
    stores = {s["store_id"]: s["name"] for s in ledger.list_stores()}
    store_name = stores.get(store_id, store_id)

    try:
        client = _get_live_client()
        config = _build_live_config(store_name, lang)

        async with client.aio.live.connect(model=GEMINI_LIVE_MODEL, config=config) as session:
            await ws.send_json({
                "type": "live_ready",
                "model": GEMINI_LIVE_MODEL,
                "store_id": store_id,
                "store_name": store_name,
                "language": lang,
                "proactive_audio": True,
                "state": ledger.get_full_state(store_id=store_id),
            })

            # Hard server-side audio gate state
            allow_audio_this_turn = False
            awaiting_readback = False
            transcript_chunks: List[str] = []
            debounce_task: Optional[asyncio.Task] = None
            process_lock = asyncio.Lock()

            async def flush_utterance(override_text: Optional[str] = None) -> None:
                nonlocal allow_audio_this_turn, awaiting_readback, debounce_task
                async with process_lock:
                    if override_text is not None:
                        final_text = override_text.strip()
                    else:
                        final_text = "".join(transcript_chunks).strip()
                        transcript_chunks.clear()

                    # Never cancel the currently executing debounce task itself
                    cur_task = asyncio.current_task()
                    if debounce_task and debounce_task is not cur_task and not debounce_task.done():
                        debounce_task.cancel()
                    debounce_task = None

                    if len(final_text) < 2:
                        return

                    t0 = time.perf_counter()
                    payload = await asyncio.to_thread(_run_main_pipeline, final_text, lang, store_id)
                    latency_ms = int((time.perf_counter() - t0) * 1000)

                    results = payload.get("results") or []
                    top_intent = results[0].get("intent", "CHATTER") if results else "CHATTER"
                    top_status = results[0].get("status", "ok") if results else "ok"
                    print(f"[Kural Live] store={store_id} | {latency_ms}ms | text={final_text!r} -> {top_intent} ({top_status})")

                    await ws.send_json({
                        "type": "tool_call",
                        "store_id": store_id,
                        "tool": top_intent,
                        "latency_ms": latency_ms,
                        "transcript": final_text,
                        "soundbox_text": payload.get("soundbox_text", ""),
                        "soundbox_english": payload.get("soundbox_english", ""),
                        "result": {"status": top_status, "results": results},
                        "new_whatsapp_messages": payload.get("new_whatsapp_messages") or [],
                        "state": payload.get("state"),
                    })

                    # Unlock speaker ONLY if main.process_transcript() decided Kural must speak
                    reply_text = (payload.get("soundbox_text") or "").strip()
                    if reply_text:
                        allow_audio_this_turn = True
                        awaiting_readback = True
                        await session.send_client_content(
                            turns=types.Content(
                                role="user",
                                parts=[types.Part(text=f"SPEAK_VERBATIM: {reply_text}")],
                            ),
                            turn_complete=True,
                        )

            async def schedule_flush() -> None:
                nonlocal debounce_task
                cur_task = asyncio.current_task()
                if debounce_task and debounce_task is not cur_task and not debounce_task.done():
                    debounce_task.cancel()

                async def _delayed():
                    try:
                        await asyncio.sleep(1.0)
                        await flush_utterance()
                    except asyncio.CancelledError:
                        return

                debounce_task = asyncio.create_task(_delayed())

            async def browser_to_gemini():
                try:
                    while True:
                        try:
                            msg = await asyncio.wait_for(ws.receive(), timeout=300.0)
                        except asyncio.TimeoutError:
                            await ws.send_json({
                                "type": "live_error",
                                "error": "Session auto-closed after 5m idle (cost guard).",
                                "model": GEMINI_LIVE_MODEL,
                            })
                            return

                        if msg.get("bytes"):
                            if awaiting_readback:
                                continue  # Mic echo lock while Soundbox speaks
                            await session.send_realtime_input(
                                audio=types.Blob(data=msg["bytes"], mime_type="audio/pcm;rate=16000")
                            )
                        elif msg.get("text"):
                            data = json.loads(msg["text"])
                            mtype = data.get("type")
                            if mtype == "audio" and data.get("data") and not awaiting_readback:
                                pcm = base64.b64decode(data["data"])
                                await session.send_realtime_input(
                                    audio=types.Blob(data=pcm, mime_type="audio/pcm;rate=16000")
                                )
                            elif mtype == "text" and data.get("text"):
                                await flush_utterance(override_text=str(data["text"]))
                except WebSocketDisconnect:
                    return

            async def gemini_to_browser():
                nonlocal allow_audio_this_turn, awaiting_readback
                while True:
                    async for response in session.receive():
                        sc = getattr(response, "server_content", None)
                        if not sc:
                            continue

                        if getattr(sc, "interrupted", False):
                            allow_audio_this_turn = False
                            awaiting_readback = False
                            await ws.send_json({"type": "interrupted"})

                        # 1. Capture live counter speech transcription
                        in_tx = getattr(sc, "input_transcription", None)
                        if in_tx and getattr(in_tx, "text", None) and not awaiting_readback:
                            chunk = in_tx.text
                            transcript_chunks.append(chunk)
                            await ws.send_json({
                                "type": "input_transcript",
                                "text": "".join(transcript_chunks).strip(),
                            })
                            await schedule_flush()

                        # 2. Forward 24kHz audio ONLY when unlocked for an approved Kural readback
                        if allow_audio_this_turn:
                            out_tx = getattr(sc, "output_transcription", None)
                            if out_tx and getattr(out_tx, "text", None):
                                await ws.send_json({"type": "output_transcript", "text": out_tx.text})
                            if getattr(sc, "model_turn", None):
                                for part in sc.model_turn.parts:
                                    if getattr(part, "inline_data", None) and part.inline_data.data:
                                        b64_audio = base64.b64encode(part.inline_data.data).decode("ascii")
                                        await ws.send_json({
                                            "type": "audio",
                                            "data": b64_audio,
                                            "sample_rate": 24000,
                                        })

                        # 3. Handle end-of-turn cleanly
                        if getattr(sc, "turn_complete", False):
                            if awaiting_readback:
                                allow_audio_this_turn = False
                                awaiting_readback = False
                            elif transcript_chunks:
                                await flush_utterance()

            task_in = asyncio.create_task(browser_to_gemini())
            task_out = asyncio.create_task(gemini_to_browser())
            done, pending = await asyncio.wait([task_in, task_out], return_when=asyncio.FIRST_COMPLETED)
            for t in pending:
                t.cancel()
            if debounce_task and not debounce_task.done():
                debounce_task.cancel()
            for t in done:
                exc = t.exception()
                if exc and not isinstance(exc, WebSocketDisconnect):
                    raise exc

    except WebSocketDisconnect:
        return
    except Exception as e:
        try:
            await ws.send_json({"type": "live_error", "error": str(e), "model": GEMINI_LIVE_MODEL})
        except Exception:
            pass