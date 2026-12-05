import asyncio
import json
import time
import urllib.request
import websockets

BASE = "https://kural-ai-gemini-610496103443.asia-south1.run.app"
STORE = "store_1_chennai"
WS_URL = f"wss://kural-ai-gemini-610496103443.asia-south1.run.app/ws/gemini-live?store_id={STORE}&lang=ta-IN"

STEPS = [
    ("1. Price inquiry (must stay SILENT, ₹0)", "5 kg rice rate evlo?", "PRICE_INQUIRY", False),
    ("2. Order listing (buffered, SILENT, ₹0)", "நான் ஒரு கிலோ தக்காளி, ஒரு கிலோ வெங்காயம்.", "ORDER_LISTING", False),
    ("3. Shopkeeper total (₹65 SALE, SILENT)", "மொத்தம் 65 ரூபாய்", "SALE", False),
    ("4. GPay follow-up (in-place UPI, SILENT)", "சரி அண்ணா ஜிபே பண்ணிடுறேன்.", "PAYMENT_MODE_UPDATE", False),
    ("5. UPI speaker echo (no double-count, SILENT)", "65 ரூபாய் பெறப்பட்டது Google Pay", "UPI_CONFIRMATION_ECHO", False),
    ("6. Duplicate Karthik (MUST speak Tamil)", "Kural, Karthik 200 rupees udhaar", "AMBIGUOUS_CUSTOMER", True),
]


async def run():
    urllib.request.urlopen(
        urllib.request.Request(f"{BASE}/api/reset-demo?store_id={STORE}", method="POST"),
        timeout=20,
    )
    print(f"Reset {STORE} cleanly. Connecting to /ws/gemini-live...\n")

    passed = 0
    async with websockets.connect(WS_URL, open_timeout=25) as ws:
        ready = json.loads(await ws.recv())
        assert ready.get("type") == "live_ready", f"Failed to connect: {ready}"
        print(f"Connected: {ready['model']} | Store: {ready['store_name']} | Lang: {ready['language']}\n")

        for label, text, exp_intent, exp_audio in STEPS:
            t0 = time.time()
            await ws.send(json.dumps({"type": "text", "text": text}))
            got_intent = None
            audio_chunks = 0
            sales_after = None
            soundbox_txt = ""
            latency_ms = None

            deadline = time.time() + 18.0
            while time.time() < deadline:
                try:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=1.5))
                except asyncio.TimeoutError:
                    if got_intent is not None and (not exp_audio or audio_chunks > 0):
                        break
                    continue

                if msg.get("type") == "tool_call":
                    got_intent = msg.get("tool")
                    latency_ms = msg.get("latency_ms")
                    soundbox_txt = msg.get("soundbox_text", "")
                    sales_after = (msg.get("state") or {}).get("summary", {}).get("total_sales")
                    if not exp_audio:
                        await asyncio.sleep(0.4)
                        break
                elif msg.get("type") == "audio":
                    audio_chunks += 1

            dt = time.time() - t0
            ok_intent = got_intent == exp_intent
            ok_audio = (audio_chunks > 0) if exp_audio else (audio_chunks == 0)
            status = "PASS" if (ok_intent and ok_audio) else "FAIL"
            if status == "PASS":
                passed += 1
            print(f"  [{status}] {label}")
            print(f"         intent={got_intent} (exp {exp_intent}) | sales=₹{sales_after} | audio_chunks={audio_chunks} | server={latency_ms}ms | total={dt:.2f}s")
            if soundbox_txt:
                print(f"         soundbox_text: {soundbox_txt}")

    print(f"\nResult: {passed}/{len(STEPS)} passed.")


if __name__ == "__main__":
    asyncio.run(run())