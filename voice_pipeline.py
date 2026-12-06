"""
Kural AI — Multi-Provider Voice & Domain Reasoning Pipeline
- Live Counter Audio: Vertex AI `gemini-3.8-live` (via gemini_live.py)
- Reasoning / Chatter Gate: Vertex AI `gemini-3.5-flash` (global) with 120s context buffer
- WhatsApp Voice Notes TTS: Vertex AI Gemini TTS (`gemini-3.8-flash-tts` / `gemini-2.5-flash-tts`)
- Fallback: 100% zero-key local Python parser + pre-rendered native WAV clips
"""
import base64
import io
import json
import os
import re
import time
import wave
from typing import Dict, List, Optional, Tuple

from dotenv import load_dotenv

import kirana_kb as kb

load_dotenv(override=True)

_sarvam_client = None
_vertex_client = None
_vertex_init_attempted = False
_sarvam_init_attempted = False

GEMINI_MODEL = os.getenv("KURAL_GEMINI_MODEL", "gemini-3.5-flash")
SUPPORTED_LANGS = {
    "ta-IN", "hi-IN", "te-IN", "ml-IN", "kn-IN",
    "mr-IN", "gu-IN", "bn-IN", "pa-IN", "en-IN",
}


def _clean_env(name: str) -> str:
    return (os.getenv(name) or "").strip().strip('"').strip("'")


def _get_sarvam_client():
    global _sarvam_client, _sarvam_init_attempted
    if _sarvam_init_attempted:
        return _sarvam_client
    _sarvam_init_attempted = True
    api_key = _clean_env("SARVAM_API_KEY")
    if not api_key:
        return None
    try:
        from sarvamai import SarvamAI
        _sarvam_client = SarvamAI(api_subscription_key=api_key)
    except Exception as e:
        print(f"[Kural] Sarvam init skipped (offline fallback): {e}")
        _sarvam_client = None
    return _sarvam_client


def _get_vertex_client():
    global _vertex_client, _vertex_init_attempted
    if _vertex_init_attempted:
        return _vertex_client
    _vertex_init_attempted = True
    project = _clean_env("GOOGLE_CLOUD_PROJECT")
    location = _clean_env("GOOGLE_CLOUD_LOCATION") or "global"
    if not project:
        return None
    try:
        from google import genai
        _vertex_client = genai.Client(vertexai=True, project=project, location=location)
    except Exception as e:
        print(f"[Kural] Vertex AI init skipped (offline fallback): {e}")
        _vertex_client = None
    return _vertex_client


def get_provider_status() -> Dict:
    """Report live vs. offline status for the UI banner and /health endpoint."""
    sarvam_ok = _get_sarvam_client() is not None
    vertex_ok = _get_vertex_client() is not None
    mode = "live" if (sarvam_ok or vertex_ok) else "offline"
    return {
        "mode": mode,
        "sarvam_ready": sarvam_ok,
        "vertex_ready": vertex_ok,
        "gemini_model": GEMINI_MODEL if vertex_ok else "local-kirana-parser",
    }


def transcribe_audio(audio_bytes: bytes, filename: str = "clip.wav", language_code: Optional[str] = None) -> Tuple[str, str, str]:
    """
    Legacy VAD-clip STT fallback (Sarvam saaras:v4).
    Primary live counter audio runs natively on Vertex AI `gemini-3.8-live` via /ws/gemini-live.
    """
    client = _get_sarvam_client()
    if not client:
        return "", "ta-IN", "offline_no_key"

    os.makedirs("data", exist_ok=True)
    debug_wav = os.path.join("data", "last_mic_clip.wav")
    with open(debug_wav, "wb") as f:
        f.write(audio_bytes)

    locked_lang = language_code if (language_code in SUPPORTED_LANGS) else None
    try:
        with open(debug_wav, "rb") as audio_file:
            resp = client.speech_to_text.transcribe(
                file=audio_file,
                model="saaras:v4",
                language_code=locked_lang or "unknown",
                mode="codemix",
                keyterms=kb.get_sarvam_keyterms(),
            )
        transcript = (getattr(resp, "transcript", "") or "").strip()
        lang = locked_lang or getattr(resp, "language_code", None) or "en-IN"
        if lang not in SUPPORTED_LANGS:
            lang = "en-IN"
        print(f"[Kural STT] lang={lang} | transcript='{transcript}'")
        return transcript, lang, "sarvam:saaras:v4"
    except Exception as e:
        print(f"[Kural] Sarvam STT error: {e}")
        return "", "ta-IN", f"sarvam_error: {type(e).__name__}"


_OFFLINE_AUDIO_RULES = [
    ("Anamika", "anamika_udhaar.wav"),
    ("Lakshmi", "lakshmi_offset.wav"),
    ("Karthik", "karthik_ambig.wav"),
]

_OFFLINE_DIGEST_BY_LANG = {
    "ta-IN": "digest_ta.wav",
    "hi-IN": "digest_hi.wav",
    "te-IN": "digest_te.wav",
    "mr-IN": "digest_mr.wav",
    "ml-IN": "digest_ml.wav",
    "kn-IN": "digest_kn.wav",
    "en-IN": "digest_en.wav",
}


def _load_offline_clip_b64(text: str, language_code: str = "ta-IN") -> Optional[str]:
    """Serve pre-rendered native audio in zero-key Offline Mode or as TTS fallback."""
    filename = None
    for keyword, fname in _OFFLINE_AUDIO_RULES:
        if keyword in text:
            filename = fname
            break
    if not filename and len(text) > 75:
        filename = _OFFLINE_DIGEST_BY_LANG.get(language_code, "digest_ta.wav")
    if not filename:
        return None
    path = os.path.join("static", "offline_audio", filename)
    if not os.path.exists(path):
        return None
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


def _pcm24k_to_wav_b64(pcm_bytes: bytes, sample_rate: int = 24000) -> str:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def synthesize_speech_b64(text: str, language_code: str = "ta-IN") -> Optional[str]:
    """Generate native Indian-language audio via Vertex AI Gemini TTS (zero Sarvam cost) with offline WAV fallback."""
    cleaned = (text or "").strip()
    if not cleaned:
        return None

    # 1. Primary: Vertex AI Gemini TTS (tries 3.8 Flash TTS, then 2.5 Flash TTS)
    v_client = _get_vertex_client()
    if v_client:
        from google.genai import types

        candidates = [
            os.getenv("KURAL_GEMINI_TTS_MODEL", "gemini-3.8-flash-tts"),
            "gemini-2.5-flash-tts",
        ]
        for tts_model in dict.fromkeys(candidates):
            try:
                resp = v_client.models.generate_content(
                    model=tts_model,
                    contents=cleaned[:480],
                    config=types.GenerateContentConfig(
                        response_modalities=["AUDIO"],
                        speech_config=types.SpeechConfig(
                            voice_config=types.VoiceConfig(
                                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Aoede")
                            )
                        ),
                    ),
                )
                parts = resp.candidates[0].content.parts if getattr(resp, "candidates", None) else []
                for p in parts:
                    inline = getattr(p, "inline_data", None)
                    if inline and inline.data:
                        mime = (getattr(inline, "mime_type", "") or "").lower()
                        if "wav" in mime:
                            return base64.b64encode(inline.data).decode("ascii")
                        return _pcm24k_to_wav_b64(inline.data, sample_rate=24000)
            except Exception as e:
                print(f"[Kural] Gemini TTS ({tts_model}) skipped: {e}")

    # 2. Fallback: Pre-rendered native WAV clip (never fails, ₹0 cost)
    return _load_offline_clip_b64(cleaned, language_code)


def detect_language_hint(text: str, default_lang: str = "ta-IN") -> str:
    """Lightweight script + lexical detector across major Indian languages."""
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "ta-IN"
    if re.search(r"[\u0C00-\u0C7F]", text):
        return "te-IN"
    if re.search(r"[\u0D00-\u0D7F]", text):
        return "ml-IN"
    if re.search(r"[\u0C80-\u0CFF]", text):
        return "kn-IN"
    if re.search(r"[\u0900-\u097F]", text):
        return "hi-IN"

    lowered = text.lower()
    hi_markers = ["udhaar", "udhar", "rupay", "rupaye", "chawal", "dahi", "doodh", "aata", "nahi hai", "kitna", "bhai", "ji", "anamika", "suresh", "paav", "aadha", "phat gaya", "wapas", "bikri"]
    ta_markers = ["paal", "thayir", "muttai", "nallennai", "illai", "kaali", "kanakku", "vengayam", "ara kilo", "kaal kilo", "kudukkava", "eduthuko", "lakshmi", "ramesh", "karthik", "mazhai", "roobai", "perappattadhu", "motham", "innaikku"]
    hi_score = sum(1 for m in hi_markers if m in lowered)
    ta_score = sum(1 for m in ta_markers if m in lowered)
    if hi_score > ta_score:
        return "hi-IN"
    if ta_score > hi_score:
        return "ta-IN"
    return default_lang if default_lang in SUPPORTED_LANGS else "en-IN"


def _build_system_prompt() -> str:
    return f"""You are Kural AI, an always-on Kirana Store AI Assistant for Indian neighborhood shops (supporting Tamil, Hindi, Telugu, Malayalam, Kannada, Marathi, English, and code-mixed speech).
Your job is to act as a strict CHATTER GATE and INTENT EXTRACTOR for counter audio transcripts.

{kb.get_kb_prompt_summary()}

KNOWN CUSTOMERS: Lakshmi (balance -40 old paper), Ramesh, Anamika, Karthik (2nd Street), Auto Karthik, Suresh.

ALLOWED INTENTS:
- "ORDER_LISTING": Customer is only listing items/quantities (e.g. "1 kg tomato, 1 kg onion, 2 milk packets") with NO rupee price or payment stated yet. Do NOT invent default prices or log a SALE yet—buffer it for the next turn when the total bill is announced.
- "SALE": Completed cash/UPI/split retail sale with an explicit rupee amount spoken.
- "PAYMENT_MODE_UPDATE": Customer or owner states ONLY the payment method for a SALE that was ALREADY committed in RECENT COUNTER CONTEXT (e.g., "Okay நான் GPay பண்ணிடுறேன்", "PhonePe kar diya", "UPI panna", "Cash dhaan") with NO new items and NO new rupee amount. Set payment_mode to "UPI" or "CASH". NEVER log a duplicate SALE.
- "CREDIT_UDHAAR": Customer takes items on credit (udhaar / kanakku / appu / kadam) with an amount.
- "UDHAAR_REPAID": Customer pays back previous credit.
- "OFFSET_ADJUSTMENT": Item adjusted against an old balance / old paper credit (e.g. Lakshmi curd vs ₹40 old paper).
- "BRAND_SUBSTITUTION": Requested brand is out of stock, customer buys an alternative brand instead (set sku_id to bought brand, missing_sku_id to out-of-stock brand).
- "LOST_SALE": Customer asks for an item that is out of stock ("illai", "stock kaali", "nahi hai", "ledu", "illa") and leaves without buying.
- "AMEND_LAST": Owner corrects the immediately preceding entry ("no not 45, 75 rupees", "only 80 is udhaar, 100 cash").
- "UNDO_LAST": Owner cancels/reverses the last entry ("undo last entry", "cancel last").
- "RETURN_REFUND": Customer returns a damaged/torn/leaked item ("phat gaya", "damaged", "return", "thiruppi") for refund.
- "EXPORT_GST": Owner asks to send/export GST / GSTR-1 sheet to auditor.
- "QUERY_SUMMARY": Owner asks for today's sales, cash/UPI total, udhaar total, or lost sales (e.g., "innaikku motham evlo sales aachu?", "aaj kitna bikri hua?", "what is today's sales?").
- "QUERY_CUSTOMER_BALANCE": Owner asks how much a specific customer owes (e.g., "Ramesh evlo baaki?", "Anamika ka kitna udhaar hai?"). Set customer_name.
- "UPI_CONFIRMATION_ECHO": Paytm/GPay/PhonePe speaker announcing payment received (NEVER log as a new sale).
- "PRICE_INQUIRY": Customer only asks item price ("Vengayam evlo? 40 rupees kilo") without buying.
- "CHATTER": Casual gossip, weather talk, phone calls, or non-transactional noise.

CRITICAL RULES:
1. Return ONLY valid JSON: {{"language": "ta-IN"|"hi-IN"|"te-IN"|"ml-IN"|"kn-IN"|"mr-IN"|"en-IN", "english_transcript": "Concise natural English translation of CURRENT UTTERANCE", "events": [ ... ]}}.
2. NEVER confuse tendered cash or change with sale price ("40 rupees paal, 500 note, 460 balance" -> amount=40, payment_mode="CASH").
3. Resolve same-clip self-corrections and mid-order swaps before outputting ("50 kg... sorry ara kilo toor dal, 75 rupees" -> qty=0.5, amount=75; "elaichi bola tha, laung chahiye 30 rupees" -> item_name="Cloves (Laung)", amount=30).
4. For split payments ("total 200, 120 GPay, 80 udhaar"), set intent="CREDIT_UDHAAR", amount=200, paid_amount=120, credit_amount=80, payment_mode="SPLIT".
5. ORDER-THEN-TOTAL RULE: If CURRENT UTTERANCE announces a final bill total (e.g., "Total ₹240, GPay") and RECENT COUNTER CONTEXT contains a recent ORDER_LISTING, output ONE single SALE event for the exact stated total (amount=240) with item_name summarizing those listed items (e.g., "Tomato 1kg, Onion 1kg, Milk 2pkts"). NEVER double-count items + total.
6. STRICT NO-SKU-MATH RULE: NEVER invent, estimate, or calculate a rupee amount from SKU catalog unit prices! The shopkeeper's spoken rupee amount is the ONLY valid amount for a SALE. If no rupee amount is spoken for listed items, emit ORDER_LISTING (amount=0).
7. PAYMENT FOLLOW-UP RULE: If RECENT COUNTER CONTEXT shows a SALE was ALREADY committed (has a `txn_id`) and CURRENT UTTERANCE only states a payment method ("Okay நான் GPay பண்ணிடுறேன்", "UPI", "PhonePe", "Cash") with NO new items and NO new amount, emit ONLY ONE event with intent="PAYMENT_MODE_UPDATE" and payment_mode="UPI" (or "CASH"). NEVER emit a second SALE.
8. For a single customer buying multiple items with one total in one clip, emit ONE consolidated event (not 3 duplicate events).
9. PARTIAL STOCKOUT RULE: If a customer asks for N units/items, the shop only has M available, and sells M (e.g., "4 packet illa, 2 dhaan irukku, total ₹60"), emit TWO events in "events":
   (a) One "SALE" event for the M units actually sold (qty=2, amount=60).
   (b) One "LOST_SALE" event for the remaining (N - M) unfulfilled units (qty=2, amount=60 — proportional to the unit price).
   Same if a customer asks for 2 items and 1 is sold while 1 is out of stock: emit both SALE and LOST_SALE.
10. Each event object schema:
   {{
     "intent": "...",
     "item_name": "...",
     "sku_id": "SKU_ID_FROM_KB_OR_MISC_ITEM",
     "missing_sku_id": null,
     "qty": 1.0,
     "amount": 0.0,
     "paid_amount": null,
     "credit_amount": null,
     "customer_name": "",
     "payment_mode": "CASH",
     "new_amount": null,
     "confidence": 0.95
   }}
11. STRICT CASUAL-NUMBER & NON-KIRANA FILTER (CRITICAL):
- NEVER log a SALE just because a number, price, or "rupees" is spoken in normal conversation.
  - Casual talk about rent, salary, petrol, bus/train tickets, EMI, bank balance, phone bills, personal shopping, dates, times, or phone numbers MUST be classified as "CHATTER" (even if huge rupee numbers are spoken).
  - Emit "SALE" ONLY when the utterance is clearly a kirana counter transaction: either (a) a grocery/shop item is named, OR (b) RECENT COUNTER CONTEXT has an active ORDER_LISTING waiting for its bill total, OR (c) the shopkeeper explicitly closes a counter bill (e.g., "மொத்தம் ₹130 ஆச்சு", "total bill ₹85").
  - If you are unsure whether a number belongs to a shop sale, ALWAYS choose "CHATTER". Never dump ambiguous numbers into MISC_ITEM.
12. NEVER AUTOCOMPLETE AMBIGUOUS CUSTOMER NAMES:
- If the speaker only says a partial/shared name like "Karthik" without specifying "Auto" or "2nd Street", output customer_name="Karthik" verbatim.
  - NEVER guess between "Karthik (2nd Street)" and "Auto Karthik" — the backend will pause and ask the shopkeeper to clarify.
"""


def _parse_with_vertex(transcript: str, recent_context: List[Dict], default_lang: str) -> Optional[Dict]:
    client = _get_vertex_client()
    if not client:
        return None
    from google.genai import types

    ctx_lines = []
    for c in recent_context[-6:]:
        item_str = f", item={c.get('item_name')}" if c.get("item_name") else ""
        mode_str = f", mode={c.get('payment_mode')}" if c.get("payment_mode") else ""
        ctx_lines.append(
            f"- [{c.get('ts', '')}] \"{c.get('transcript', '')}\" -> {c.get('intent', '')} "
            f"(txn_id={c.get('txn_id')}, amount={c.get('amount')}{item_str}{mode_str})"
        )
    ctx_block = "\n".join(ctx_lines) if ctx_lines else "None"

    user_prompt = f"""RECENT COUNTER CONTEXT (last 120 seconds):
{ctx_block}

CURRENT UTTERANCE:
"{transcript}"

Default language hint: {default_lang}
Extract JSON now."""

    for attempt in range(2):
        raw = ""
        try:
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=_build_system_prompt(),
                    response_mime_type="application/json",
                    temperature=0.1,
                    max_output_tokens=1024,
                    thinking_config=types.ThinkingConfig(thinking_budget=0),
                ),
            )
            raw = (response.text or "").strip()
            if raw.startswith("```"):
                parts = raw.split("```", 2)
                raw = parts[1] if len(parts) > 1 else raw
                if raw.lstrip().startswith("json"):
                    raw = raw.lstrip()[4:]
                raw = raw.rsplit("```", 1)[0].strip()

            start = raw.find("{")
            end = raw.rfind("}")
            if start != -1 and end != -1 and end >= start:
                raw = raw[start : end + 1]

            parsed = json.loads(raw)
            if isinstance(parsed, dict) and isinstance(parsed.get("events"), list):
                parsed["provider"] = f"vertex:{GEMINI_MODEL}"
                return parsed
        except Exception as e:
            err_str = str(e)
            if attempt == 0 and "429" in err_str:
                time.sleep(0.8)
                continue
            print(f"[Kural] Vertex AI parse fallback triggered: {e} | raw={raw[:240]!r}")
            break
    return None


def _extract_qty(text: str) -> float:
    lowered = text.lower()
    for marker in ["sorry", "illa illa", "no no", "nahi nahi"]:
        if marker in lowered:
            lowered = lowered.split(marker, 1)[1]
            break

    for phrase, val in kb.FRACTIONAL_UNITS.items():
        if phrase in lowered:
            return val

    word_nums = {
        "oru": 1.0, "ek": 1.0, "one": 1.0,
        "rendu": 2.0, "do": 2.0, "two": 2.0,
        "moonu": 3.0, "teen": 3.0, "three": 3.0,
        "naalu": 4.0, "chaar": 4.0, "four": 4.0,
        "anju": 5.0, "paanch": 5.0, "five": 5.0,
    }
    m = re.search(r"\b(\d+(?:\.\d+)?)\s*(kg|kilo|g|gram|ltr|liter|litre|packet|packets|tray|pcs)\b", lowered)
    if m:
        num = float(m.group(1))
        unit = m.group(2)
        if unit in ("g", "gram"):
            return round(num / 1000.0, 3)
        return num
    for w, v in word_nums.items():
        if re.search(rf"\b{w}\s+(kilo|kg|packet|paal|pachai|chawal|tray|muttai|egg|curd|thayir)", lowered):
            return v
    return 1.0


def _extract_customer(text: str) -> str:
    lowered = text.lower()
    known = ["auto karthik", "karthik (2nd street)", "karthik", "lakshmi", "ramesh", "anamika", "suresh"]
    for name in known:
        if name in lowered:
            return "Auto Karthik" if name == "auto karthik" else name.title()

    stopwords = {
        "kural", "oru", "one", "two", "do", "ok", "okay", "hey", "hello", "anna", "akka", "amma",
        "today", "how", "much", "total", "motham", "send", "undo", "not", "make", "only", "please",
        "gpay", "paytm", "phonepe", "upi", "cash", "credit", "udhaar", "udhar", "milk", "curd",
        "rice", "egg", "eggs", "sugar", "tea", "coffee", "ghee", "aata", "oil", "nallennai",
        "aavin", "hatsun", "maggi", "soap", "colgate", "surf", "rent", "petrol", "bus", "ticket",
    }
    m = re.search(r"\b([A-Z][a-z]{2,15})\s+(?:ko\b|ke\b|repaid\b|paid\b|gave\b|balance\b|\d+)", text)
    if m and m.group(1).lower() not in stopwords:
        return m.group(1)
    return ""


def _extract_amounts(text: str) -> List[float]:
    cleaned = re.sub(r"\b\d+(?:\.\d+)?\s*(?:kg|kilo|g|gram|ml|l|ltr|liter|litre|packet|packets|பால்)\b", " ", text.lower())
    return [float(x) for x in re.findall(r"\b\d+(?:\.\d+)?\b", cleaned)]


def _offline_parse(transcript: str, recent_context: List[Dict], default_lang: str = "ta-IN") -> Dict:
    """
    Zero-key deterministic Indian-language / English parser.
    Always returns `english_transcript` so judges see EN subtitles even offline.
    """
    text = transcript.strip()
    lowered = text.lower()
    lang = detect_language_hint(text, default_lang)

    if any(k in lowered for k in ["undo", "cancel last", "delete last", "radd", "neekku"]):
        return {
            "language": lang, "provider": "offline-parser",
            "english_transcript": "Undo the last recorded entry.",
            "events": [{"intent": "UNDO_LAST", "confidence": 0.98}],
        }

    if any(k in lowered for k in ["gst", "gstr", "auditor", "tax sheet"]):
        return {
            "language": lang, "provider": "offline-parser",
            "english_transcript": "Send GSTR-1 Table 12 sheet to auditor.",
            "events": [{"intent": "EXPORT_GST", "confidence": 0.98}],
        }

    if any(k in lowered for k in ["sales", "bikri", "விற்பனை", "evlo aachu", "kitna hua", "today total", "summary"]):
        return {
            "language": lang, "provider": "offline-parser",
            "english_transcript": "Owner asked for today's sales summary.",
            "events": [{"intent": "QUERY_SUMMARY", "confidence": 0.96}],
        }

    if any(k in lowered for k in ["baaki", "பாக்கி", "balance", "owes", "kitna udhaar"]) and _extract_customer(text):
        cust = _extract_customer(text)
        return {
            "language": lang, "provider": "offline-parser",
            "english_transcript": f"Owner asked for {cust}'s pending balance.",
            "events": [{"intent": "QUERY_CUSTOMER_BALANCE", "customer_name": cust, "confidence": 0.95}],
        }

    if re.search(r"\b(not|illa|nahi)\s+\d+.*\b\d+", lowered) or any(k in lowered for k in ["update to", "change to", "correct to"]):
        nums = _extract_amounts(lowered)
        if nums:
            return {
                "language": lang, "provider": "offline-parser",
                "english_transcript": f"Correct last entry amount to ₹{int(nums[-1])}.",
                "events": [{"intent": "AMEND_LAST", "new_amount": nums[-1], "amount": nums[-1], "confidence": 0.95}],
            }

    if any(k in lowered for k in ["phat gaya", "damaged", "leaked", "return", "refund", "wapas", "thiruppi"]):
        nums = _extract_amounts(lowered)
        sku = kb.find_sku(lowered) or kb.get_sku_by_id("MISC_ITEM")
        amt = nums[-1] if nums else sku["default_price"]
        return {
            "language": lang, "provider": "offline-parser",
            "english_transcript": f"Customer returned damaged {sku['name']} (₹{int(amt)} refund).",
            "events": [{
                "intent": "RETURN_REFUND",
                "sku_id": sku["sku_id"],
                "item_name": sku["name"],
                "qty": _extract_qty(lowered),
                "amount": amt,
                "customer_name": _extract_customer(text),
                "payment_mode": "CASH",
                "confidence": 0.94,
            }],
        }

    if any(k in lowered for k in ["evlo", "kitna", "kaise diya", "what price", "how much"]) and not any(
        k in lowered for k in ["gpay", "upi", "cash", "udhaar", "udhar", "credit", "paid", "kudunga", "dedo", "gave"]
    ):
        return {
            "language": lang, "provider": "offline-parser",
            "english_transcript": "Customer asked item price (no purchase).",
            "events": [{"intent": "PRICE_INQUIRY", "confidence": 0.94}],
        }

    stockout_cue = any(k in lowered for k in ["illai", "illa", "இல்ல", "stock kaali", "kaali", "nahi hai", "out of stock", "no stock", "ledu"])
    if stockout_cue:
        nums = _extract_amounts(lowered)
        raw_nums = [float(x) for x in re.findall(r"\b\d+(?:\.\d+)?\b", lowered)]
        sku_hit = kb.find_sku(lowered)

        if sku_hit and len(raw_nums) >= 3 and any(k in lowered for k in ["only", "dhaan", "mattum", "sirf", "available"]):
            asked_qty, sold_qty, sold_amt = raw_nums[0], raw_nums[1], raw_nums[-1]
            missed_qty = max(1.0, asked_qty - sold_qty)
            unit_est = (sold_amt / sold_qty) if sold_qty > 0 else sku_hit["default_price"]
            return {
                "language": lang, "provider": "offline-parser",
                "english_transcript": f"Partial stockout: sold {int(sold_qty)} {sku_hit['name']} (₹{int(sold_amt)}), missed {int(missed_qty)}.",
                "events": [
                    {
                        "intent": "SALE",
                        "sku_id": sku_hit["sku_id"], "item_name": sku_hit["name"],
                        "qty": sold_qty, "amount": sold_amt, "payment_mode": "CASH", "confidence": 0.94,
                    },
                    {
                        "intent": "LOST_SALE",
                        "sku_id": sku_hit["sku_id"], "item_name": sku_hit["name"],
                        "qty": missed_qty, "amount": round(missed_qty * unit_est, 2), "confidence": 0.94,
                    },
                ],
            }

        if "hatsun" in lowered and nums:
            bought = kb.get_sku_by_id("MILK_HATSUN")
            missing = kb.get_sku_by_id("MILK_AAVIN_GRN")
            return {
                "language": lang, "provider": "offline-parser",
                "english_transcript": f"Aavin out of stock; customer bought Hatsun milk for ₹{int(nums[-1])}.",
                "events": [{
                    "intent": "BRAND_SUBSTITUTION",
                    "sku_id": bought["sku_id"], "item_name": bought["name"],
                    "missing_sku_id": missing["sku_id"],
                    "qty": 1.0, "amount": nums[-1], "payment_mode": "CASH", "confidence": 0.93,
                }],
            }
        sku = sku_hit or kb.get_sku_by_id("MISC_ITEM")
        return {
            "language": lang, "provider": "offline-parser",
            "english_transcript": f"Item out of stock: {sku['name']} (missed sale).",
            "events": [{
                "intent": "LOST_SALE",
                "sku_id": sku["sku_id"], "item_name": sku["name"],
                "qty": _extract_qty(lowered), "amount": sku["default_price"], "confidence": 0.95,
            }],
        }

    if any(k in lowered for k in ["old paper", "adjust", "offset", "kazhichu", "pichla"]):
        sku = kb.find_sku(lowered) or kb.get_sku_by_id("CURD_500")
        nums = _extract_amounts(lowered)
        amt = nums[0] if nums else sku["default_price"]
        cust = _extract_customer(text) or "Lakshmi"
        return {
            "language": lang, "provider": "offline-parser",
            "english_transcript": f"Adjust ₹{int(amt)} {sku['name']} against {cust}'s old paper balance.",
            "events": [{
                "intent": "OFFSET_ADJUSTMENT",
                "sku_id": sku["sku_id"], "item_name": sku["name"],
                "qty": _extract_qty(lowered), "amount": amt,
                "customer_name": cust, "payment_mode": "OFFSET", "confidence": 0.95,
            }],
        }

    if any(k in lowered for k in ["repaid", "paid back", "udhaar diya", "kadan thiruppi", "settled"]):
        nums = _extract_amounts(lowered)
        if nums:
            cust = _extract_customer(text)
            return {
                "language": lang, "provider": "offline-parser",
                "english_transcript": f"{cust or 'Customer'} repaid ₹{int(nums[-1])} credit.",
                "events": [{
                    "intent": "UDHAAR_REPAID",
                    "sku_id": "MISC_ITEM", "item_name": "Udhaar Repayment",
                    "qty": 1.0, "amount": nums[-1], "customer_name": cust,
                    "payment_mode": "UPI" if any(u in lowered for u in ["gpay", "upi", "paytm", "phonepe"]) else "CASH",
                    "confidence": 0.94,
                }],
            }

    if any(k in lowered for k in ["500 note", "balance eduthuko", "change", "baaki"]):
        nums = _extract_amounts(lowered)
        sku = kb.find_sku(lowered) or kb.get_sku_by_id("MISC_ITEM")
        if nums:
            sale_amt = min(nums)
            return {
                "language": lang, "provider": "offline-parser",
                "english_transcript": f"Cash sale of {sku['name']} for ₹{int(sale_amt)} (change returned from ₹500).",
                "events": [{
                    "intent": "SALE",
                    "sku_id": sku["sku_id"], "item_name": sku["name"],
                    "qty": _extract_qty(lowered), "amount": sale_amt,
                    "payment_mode": "CASH", "confidence": 0.94,
                }],
            }

    if any(k in lowered for k in ["udhaar", "udhar", "credit", "kanakku"]) and any(
        u in lowered for u in ["gpay", "upi", "paytm", "phonepe", "cash"]
    ):
        nums = _extract_amounts(lowered)
        if len(nums) >= 2:
            total_amt = max(nums) if len(nums) >= 3 else sum(nums[:2])
            rest = [n for n in nums if n != total_amt] if len(nums) >= 3 else nums[:2]
            paid_amt, cred_amt = rest[0], rest[1]
            sku = kb.find_sku(lowered) or kb.get_sku_by_id("MISC_ITEM")
            cust = _extract_customer(text)
            return {
                "language": lang, "provider": "offline-parser",
                "english_transcript": f"Split payment ₹{int(total_amt)} (₹{int(paid_amt)} paid + ₹{int(cred_amt)} credit for {cust or 'Customer'}).",
                "events": [{
                    "intent": "CREDIT_UDHAAR",
                    "sku_id": sku["sku_id"], "item_name": sku["name"],
                    "qty": _extract_qty(lowered), "amount": total_amt,
                    "paid_amount": paid_amt, "credit_amount": cred_amt,
                    "customer_name": cust, "payment_mode": "SPLIT", "confidence": 0.93,
                }],
            }

    sku = kb.find_sku(lowered)
    customer = _extract_customer(text)
    nums = _extract_amounts(lowered)
    is_credit = any(k in lowered for k in ["udhaar", "udhar", "credit", "kanakku", "kadan", "khata"])
    is_upi = any(k in lowered for k in ["gpay", "google pay", "upi", "paytm", "phonepe", "online", "qr"])
    is_cash = any(k in lowered for k in ["cash", "ரொக்கம்"])

    if not nums and not sku and not is_credit and (is_upi or is_cash):
        has_recent_sale = any(c.get("intent") == "SALE" and c.get("txn_id") for c in reversed(recent_context))
        if has_recent_sale:
            mode = "UPI" if is_upi else "CASH"
            return {
                "language": lang, "provider": "offline-parser",
                "english_transcript": f"Updated payment method to {mode} for the previous bill.",
                "events": [{"intent": "PAYMENT_MODE_UPDATE", "payment_mode": mode, "confidence": 0.95}],
            }

    is_total_cue = any(k in lowered for k in ["total", "motham", "மொத்தம்", "कुल", "aachu", "ஆச்சு"])
    has_currency_cue = bool(
        re.search(r"(?:₹|\brs\.?\b|rupee|rupay|roobai|ரூபாய்|रुप)", lowered)
    )
    has_pending_order = any(c.get("intent") == "ORDER_LISTING" for c in recent_context)

    if sku and (not nums or (not has_currency_cue and not is_credit and not is_upi)):
        return {
            "language": lang, "provider": "offline-parser",
            "english_transcript": f"Customer listed items ({sku['name']}...) — waiting for final bill total.",
            "events": [{"intent": "ORDER_LISTING", "item_name": sku["name"], "confidence": 0.92}],
        }

    if nums and (
        sku
        or (is_total_cue and has_pending_order)
        or (is_credit and customer)
    ):
        chosen_sku = sku or kb.get_sku_by_id("MISC_ITEM")
        item_label = chosen_sku["name"]
        if is_total_cue and not sku:
            for c in reversed(recent_context):
                if c.get("intent") == "ORDER_LISTING":
                    item_label = f"Order ({c.get('transcript', '')[:42]})"
                    break

        qty = _extract_qty(lowered)
        amt = nums[-1]
        intent = "CREDIT_UDHAAR" if is_credit else "SALE"
        mode = "CREDIT" if is_credit else ("UPI" if is_upi else "CASH")
        en_summary = (
            f"{customer or 'Customer'} credit: {item_label} for ₹{int(amt)}."
            if is_credit
            else f"{mode} sale: {item_label} for ₹{int(amt)}."
        )
        return {
            "language": lang, "provider": "offline-parser",
            "english_transcript": en_summary,
            "events": [{
                "intent": intent,
                "sku_id": chosen_sku["sku_id"], "item_name": item_label,
                "qty": qty, "amount": amt,
                "customer_name": customer, "payment_mode": mode, "confidence": 0.92,
            }],
        }

    return {
        "language": lang, "provider": "offline-parser",
        "english_transcript": "Casual counter conversation (ignored).",
        "events": [{"intent": "CHATTER", "confidence": 0.95}],
    }


def parse_utterance(
    transcript: str,
    recent_context: Optional[List[Dict]] = None,
    default_lang: str = "ta-IN",
    wake_word_only: bool = False,
    bypass_wake_word: bool = False,
) -> Dict:
    """Master Chatter Gate + Intent Extractor."""
    cleaned = (transcript or "").strip()
    lang = detect_language_hint(cleaned, default_lang)

    if len(cleaned) < 2:
        return {
            "language": lang, "provider": "pre-filter",
            "english_transcript": "Ignored brief noise.",
            "events": [{"intent": "CHATTER", "confidence": 1.0}],
        }

    if kb.is_upi_soundbox_echo(cleaned):
        nums = _extract_amounts(cleaned)
        amt = nums[0] if nums else None
        return {
            "language": lang, "provider": "pre-filter:upi-echo",
            "english_transcript": f"UPI Soundbox speaker announcement (₹{int(amt) if amt else '?'} received) — ignored to prevent double-counting.",
            "events": [{"intent": "UPI_CONFIRMATION_ECHO", "amount": amt, "confidence": 0.99}],
        }

    if kb.is_wholesale_phone_call(cleaned):
        return {
            "language": lang, "provider": "pre-filter:phone-call",
            "english_transcript": "Wholesale supplier phone call — ignored.",
            "events": [{"intent": "SUPPLIER_PHONE_CALL", "confidence": 0.99}],
        }

    if wake_word_only and not bypass_wake_word:
        lowered = cleaned.lower()
        if not any(w in lowered for w in ["kural", "குரல்", "कुरल"]):
            return {
                "language": lang, "provider": "pre-filter:wake-word",
                "english_transcript": "No 'Kural' wake-word detected — ignored.",
                "events": [{"intent": "CHATTER", "confidence": 0.99}],
            }

    vertex_result = _parse_with_vertex(cleaned, recent_context or [], lang)
    if vertex_result:
        return vertex_result

    return _offline_parse(cleaned, recent_context or [], lang)


def build_soundbox_english(intent: str, details: Dict, quiet_mode: bool = False) -> str:
    """Concise English subtitle of the Soundbox spoken readback for non-native judges."""
    silent_intents = {
        "SALE", "PAYMENT_MODE_UPDATE", "BRAND_SUBSTITUTION", "LOST_SALE", "CHATTER",
        "ORDER_LISTING", "PRICE_INQUIRY", "UPI_CONFIRMATION_ECHO", "SUPPLIER_PHONE_CALL",
    }
    if intent in silent_intents:
        return ""
    if quiet_mode and intent not in ("AMBIGUOUS_CUSTOMER", "HIGH_VALUE_CONFIRM", "QUERY_SUMMARY", "QUERY_CUSTOMER_BALANCE"):
        return ""

    _total_amt = float(details.get("amount", details.get("new_amount", 0)) or 0)
    _credit_amt = float(details.get("credit_amount") or 0)
    _paid_amt = float(details.get("paid_amount") or 0)
    if intent == "CREDIT_UDHAAR" and _credit_amt > 0:
        raw_amt = _credit_amt
    elif intent == "CREDIT_UDHAAR" and 0 < _paid_amt < _total_amt:
        raw_amt = round(_total_amt - _paid_amt, 2)
    else:
        raw_amt = _total_amt
    amt = int(raw_amt) if raw_amt.is_integer() else raw_amt
    cust = details.get("customer_name") or "Customer"

    if intent == "CREDIT_UDHAAR":
        return f"Added ₹{amt} credit to {cust}'s account."
    if intent == "OFFSET_ADJUSTMENT":
        bal = int(abs(details.get("customer_balance_after") or 0))
        return f"Adjusted ₹{amt} for {cust}. Updated balance: ₹{bal}."
    if intent == "UDHAAR_REPAID":
        return f"Recorded ₹{amt} repayment from {cust}."
    if intent == "RETURN_REFUND":
        return f"Logged ₹{amt} damaged-item refund."
    if intent == "AMEND_LAST":
        new_a = int(details.get("new_amount", amt))
        return f"Updated last entry to ₹{new_a}."
    if intent == "UNDO_LAST":
        return "Last entry undone."
    if intent == "CANCELLED_PENDING":
        return "Cancelled pending entry."
    if intent == "AMBIGUOUS_CUSTOMER":
        names = " or ".join(details.get("matches", []))
        return f"Which {cust}? {names}?"
    if intent == "HIGH_VALUE_CONFIRM":
        return f"High value ₹{amt} — please say 'Confirm' to record."
    if intent == "EXPORT_GST":
        return "GSTR-1 Table 12 CSV sent to auditor."
    if intent == "QUERY_SUMMARY":
        tot = int(round(float(details.get("total_sales", 0))))
        cash = int(round(float(details.get("cash_sales", 0))))
        upi = int(round(float(details.get("upi_sales", 0))))
        udh = int(round(float(details.get("new_udhaar", 0))))
        return f"Today's sales: ₹{tot} (Cash ₹{cash}, UPI ₹{upi}). New credit: ₹{udh}."
    if intent == "QUERY_CUSTOMER_BALANCE":
        bal = float(details.get("balance", 0))
        if bal > 0:
            return f"{cust} owes ₹{int(round(bal))}."
        if bal < 0:
            return f"Shop owes {cust} ₹{int(round(abs(bal)))}."
        return f"{cust} has zero pending balance."
    return ""


def build_soundbox_reply(
    intent: str,
    details: Dict,
    lang: str = "ta-IN",
    quiet_mode: bool = False,
) -> str:
    """Silent-by-Default Soundbox Policy: speaks ONLY when financial trust or an owner query is at stake."""
    silent_intents = {
        "SALE", "PAYMENT_MODE_UPDATE", "BRAND_SUBSTITUTION", "LOST_SALE", "CHATTER",
        "ORDER_LISTING", "PRICE_INQUIRY", "UPI_CONFIRMATION_ECHO", "SUPPLIER_PHONE_CALL",
    }
    if intent in silent_intents:
        return ""
    if quiet_mode and intent not in ("AMBIGUOUS_CUSTOMER", "HIGH_VALUE_CONFIRM", "QUERY_SUMMARY", "QUERY_CUSTOMER_BALANCE"):
        return ""

    if lang not in ("ta-IN", "hi-IN"):
        return build_soundbox_english(intent, details, quiet_mode)

    _total_amt = float(details.get("amount", details.get("new_amount", 0)) or 0)
    _credit_amt = float(details.get("credit_amount") or 0)
    _paid_amt = float(details.get("paid_amount") or 0)
    if intent == "CREDIT_UDHAAR" and _credit_amt > 0:
        raw_amt = _credit_amt
    elif intent == "CREDIT_UDHAAR" and 0 < _paid_amt < _total_amt:
        raw_amt = round(_total_amt - _paid_amt, 2)
    else:
        raw_amt = _total_amt
    amt = int(raw_amt) if raw_amt.is_integer() else raw_amt
    cust = details.get("customer_name") or ""

    if lang == "hi-IN":
        if intent == "CREDIT_UDHAAR":
            return f"{cust} के खाते में {amt} रुपये उधार दर्ज हुए।"
        if intent == "OFFSET_ADJUSTMENT":
            bal = int(abs(details.get("customer_balance_after") or 0))
            return f"{cust} का {amt} रुपये एडजस्ट हुआ, नया बैलेंस {bal} रुपये।"
        if intent == "UDHAAR_REPAID":
            return f"{cust} से {amt} रुपये प्राप्त हुए।"
        if intent == "RETURN_REFUND":
            return f"{amt} रुपये वापसी दर्ज हुई।"
        if intent == "AMEND_LAST":
            new_a = int(details.get("new_amount", amt))
            return f"अपडेट हो गया, {new_a} रुपये।"
        if intent == "UNDO_LAST":
            return "आखिरी एंट्री रद्द कर दी गई।"
        if intent == "CANCELLED_PENDING":
            return "एंट्री रद्द कर दी गई।"
        if intent == "AMBIGUOUS_CUSTOMER":
            names = " या ".join(details.get("matches", []))
            return f"कौन से {cust}? {names}?"
        if intent == "HIGH_VALUE_CONFIRM":
            return f"{amt} रुपये बड़ी राशि है, कृपया कन्फर्म करें।"
        if intent == "EXPORT_GST":
            return "जीएसटी फाइल ऑडिटर को भेज दी गई।"
        if intent == "QUERY_SUMMARY":
            tot = int(round(float(details.get("total_sales", 0))))
            cash = int(round(float(details.get("cash_sales", 0))))
            upi = int(round(float(details.get("upi_sales", 0))))
            udh = int(round(float(details.get("new_udhaar", 0))))
            return f"आज की कुल बिक्री {tot} रुपये है। कैश {cash}, यूपीआई {upi}, और नया उधार {udh} रुपये।"
        if intent == "QUERY_CUSTOMER_BALANCE":
            bal = float(details.get("balance", 0))
            if bal > 0:
                return f"{cust} पर {int(round(bal))} रुपये बकाया हैं।"
            if bal < 0:
                return f"दुकान को {cust} को {int(round(abs(bal)))} रुपये देने हैं।"
            return f"{cust} का कोई बकाया नहीं है।"
    else:
        if intent == "CREDIT_UDHAAR":
            return f"{cust} கணக்கில் {amt} ரூபாய் கடன் சேர்க்கப்பட்டது."
        if intent == "OFFSET_ADJUSTMENT":
            bal = int(abs(details.get("customer_balance_after") or 0))
            return f"{cust} கணக்கில் {amt} ரூபாய் கழிக்கப்பட்டது, மீதி {bal} ரூபாய்."
        if intent == "UDHAAR_REPAID":
            return f"{cust} கணக்கில் {amt} ரூபாய் வரவு வைக்கப்பட்டது."
        if intent == "RETURN_REFUND":
            return f"{amt} ரூபாய் திரும்பப் பெறப்பட்டது."
        if intent == "AMEND_LAST":
            new_a = int(details.get("new_amount", amt))
            return f"மாற்றப்பட்டது, {new_a} ரூபாய்."
        if intent == "UNDO_LAST":
            return "கடைசி பதிவு நீக்கப்பட்டது."
        if intent == "CANCELLED_PENDING":
            return "பதிவு ரத்து செய்யப்பட்டது."
        if intent == "AMBIGUOUS_CUSTOMER":
            names = " அல்லது ".join(details.get("matches", []))
            return f"எந்த {cust}? {names}?"
        if intent == "HIGH_VALUE_CONFIRM":
            return f"{amt} ரூபாய் பெரிய தொகை, உறுதிப்படுத்தவும்."
        if intent == "EXPORT_GST":
            return "ஜிஎஸ்டி அறிக்கை ஆடிட்டருக்கு அனுப்பப்பட்டது."
        if intent == "QUERY_SUMMARY":
            tot = int(round(float(details.get("total_sales", 0))))
            cash = int(round(float(details.get("cash_sales", 0))))
            upi = int(round(float(details.get("upi_sales", 0))))
            udh = int(round(float(details.get("new_udhaar", 0))))
            return f"இன்றைய விற்பனை {tot} ரூபாய். ரொக்கம் {cash}, யுபிஐ {upi}, புதிய கடன் {udh} ரூபாய்."
        if intent == "QUERY_CUSTOMER_BALANCE":
            bal = float(details.get("balance", 0))
            if bal > 0:
                return f"{cust} பாக்கி {int(round(bal))} ரூபாய்."
            if bal < 0:
                return f"{cust}க்கு கடை தர வேண்டியது {int(round(abs(bal)))} ரூபாய்."
            return f"{cust} கணக்கில் பாக்கி எதுவும் இல்லை."
    return ""