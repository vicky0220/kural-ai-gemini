# Kural AI — Hands-Free Vernacular Counter Soundbox & Agentic Ledger

**Build with Google Gemini Hackathon · PS 02: Voice-Driven Agentic Workflow Automation**

- **Live Prototype (Google Cloud Run · `asia-south1`):** https://kural-ai-gemini-610496103443.asia-south1.run.app
- **Field Validation:** Primary interviews & live counter audio from 4 kirana stores across Chennai (Tamil Nadu) and Uttarkashi (Uttarakhand).

---

## What Kural AI Does
Kural AI is an always-on, hands-free retail counter Soundbox built for India's 12M kirana stores. It listens passively across 7 Indian languages (Tamil, Hindi, Telugu, Malayalam, Kannada, Marathi, English + Tanglish/Hinglish code-switching), executes deterministic SQL accounting tools with **zero LLM math**, and delivers zero-app multi-channel outputs via WhatsApp (9 PM text + voice digest, polite customer reminders, and auditor-ready GSTR-1 Table 12 CSV).

## Google Cloud & Gemini Architecture
- **Real-Time Voice Plane:** Vertex AI **Gemini Live API (`gemini-3.8-live`)** — full-duplex 16kHz PCM input / 24kHz PCM output WebSocket (`/ws/gemini-live`) with `ProactivityConfig(proactive_audio=True)` and a hard server-side Silent-by-Default audio gate.
- **Intent Extraction & Chatter Gate:** Vertex AI **`gemini-3.5-flash`** (`global`) with 120s rolling context, Order-Then-Total buffering, in-place payment mode updates, and casual-number filtering.
- **Multi-Tenant Ledger & Telemetry:** **Google Cloud SQL for PostgreSQL** (`asia-south1`) isolating 4 seeded pilot stores (`store_1_chennai` through `store_4_uttarkashi`) with automatic SQLite WAL fallback for zero-downtime resilience.
- **Deterministic Guardrails:**
  - **Silent-by-Default:** Stays 100% silent on routine cash/UPI sales, price inquiries, chatter, and automated UPI Soundbox echoes (`Paytm` / `GPay` / `PhonePe`).
  - **Human-in-the-Loop Pauses:** Speaks aloud in the shop's locked language only on credit/offset confirmations, duplicate customer names (*"2nd Street Karthik or Auto Karthik?"*), >₹5,000 entries, direct owner queries, or undo/amend commands.

## Verified Benchmarks & Test Suite
| Test Suite | Script | Result |
| :--- | :--- | :--- |
| Core Kirana Edge-Case Regression | `python smoke_test.py --offline` | **19/19 passed** (₹500 change trap, split payments, offsets, partial stockouts, GSTR-1) |
| Multi-Store Cloud SQL Concurrency | `python test_multistore_scale.py` | **16/16 concurrent writes** across 4 isolated stores (**₹0.00 drift**) |
| Multilingual UPI Echo Accuracy | `python echo_benchmark.py` | **100% UPI echo rejection (6/6)** · **100% intent (16/16)** · **100% rupee accuracy (6/6)** |
| End-to-End Gemini Live WebSocket Flow | `python test_live_flow.py` | **6/6 passed** (price inquiry silence → order buffer → ₹65 total → GPay update → Tamil UPI echo → Tamil duplicate-name readback) |

## Quick Local Run
```bash
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8080