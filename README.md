# Repair Visit Confirmation Voice AI Agent

A Voice AI agent system for a home appliance repair service (10 mock visits tomorrow, 3 technicians, 4 waiting-list customers). Supports both a **turn-based call simulator** and a **real-time Gemini Live native-audio WebSocket call**, backed by **LangGraph**, **LangChain**, **RAG**, **PostgreSQL**, **MongoDB**, and **LangSmith**.

> Mock data only. No real phone calls are placed.

## Submission Deliverables

- **Workflow & flow diagram:** [docs/design.md](docs/design.md)
- **One-page integration design:** [docs/integration.md](docs/integration.md)
- **8 test case results:** [docs/test-results.md](docs/test-results.md)
- **Live deployment:** https://repair-voice-agent.vercel.app
- **LangSmith traces (`repair-agent`):**
  - Successful trace (`confirm`, Booking 6 — *"AC is not cooling, Near city temple"*): https://aws.smith.langchain.com/public/6dc929a7-2d56-4b13-a014-cfb218cc7461/r/01a2be50-bf22-70ed-9a5d-186a46bb8d01?start_time=2026-12-28T20%3A21%3A32.57879Z
  - Handoff trace (`human_handoff`, Booking 6 — *"Appliance is burning"*): https://aws.smith.langchain.com/public/b8fbf9b0-400b-4b4a-a6e3-bbc704e9e6fa/r/01a2be4f-c840-7145-acc9-c3847b94a9b6?start_time=2026-12-28T20%3A20%3A29.376663Z
- **10 Hindi/English fine-tuning JSONL samples:** [data/training_examples.jsonl](data/training_examples.jsonl)
- **SQL schema & demo queries:** [sql/schema.sql](sql/schema.sql), [sql/seed.sql](sql/seed.sql), [sql/demo_queries.sql](sql/demo_queries.sql)
- **Mock FAQ / price list (RAG source):** [data/faq.md](data/faq.md)

## Why Each Database Is Used

| Database | Stored data | Why it belongs here |
|---|---|---|
| **PostgreSQL** | `customers`, `technicians`, `visits`, `assignments`, `waiting_list`, `call_responses` | Needs ACID transactions, foreign keys, FIFO locking (`FOR UPDATE SKIP LOCKED`), and partial unique indexes to guarantee **no technician slot can be booked twice**. |
| **MongoDB** | `agent_runs` (multi-turn `transcript`, `extracted_details` JSON, `faq_answer`, `decision` logs, `handoff_status`) | Schema-flexible documents fit variable-length conversations, extracted JSON payloads, and audit logs linked by `visit_id`. |

## Setup & Run

Requires Python 3.11+, Docker, and a Gemini API key (optional: LangSmith API key).

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add GOOGLE_API_KEY (and optionally LANGSMITH_API_KEY).
docker compose up -d
python -m app.web
```

Open **http://127.0.0.1:8765**:
- **● Live voice:** Real-time bidirectional streaming over `ws://127.0.0.1:8766` using `gemini-2.5-flash-native-audio-preview-12-2025` + `AudioWorklet` ([mic-worklet.js](app/mic-worklet.js)), calling the existing **LangGraph + FAQ RAG + PostgreSQL + MongoDB + LangSmith** backend as tools.
- **Start call (turn-based):** Clickable/typed/mic turn-based simulation with phone connect beep, processing waiting chime, Gemini TTS (`gemini-3.8-flash-tts` → `gemini-2.5-flash-preview-tts` → local `say` fallback), live PostgreSQL booking selector, and clickable open-slot follow-ups.
- **Assignment test cases (1–8):** Run individually or all together without mutating bookings.

### CLI & Tests

```sh
python -m app.main                 # text simulation
python -m app.main --voice         # macOS spoken output
python -m unittest discover -s tests -v
```

### Reset Mock Database (optional)

```sh
docker compose down -v && docker compose up -d
```

## Demo Queries

See [sql/demo_queries.sql](sql/demo_queries.sql):
- **PostgreSQL:** Tomorrow's active schedule grouped by technician and slot.
- **MongoDB:** `db.agent_runs.find({"decision.type":"human_handoff"})`

## Architecture Notes & Limitations

- Local RAG uses lightweight TF-IDF token-overlap retrieval over [data/faq.md](data/faq.md) (no external vector DB needed for a short FAQ).
- PostgreSQL and MongoDB updates are not distributed-atomic; MongoDB logging failures are caught and logged after PostgreSQL commits (outbox pattern documented in [docs/integration.md](docs/integration.md)).
- Process-local rate limits in [app/guardrails.py](app/guardrails.py) are demo safeguards, not a production auth/billing boundary.
- Reschedule requests (`3`) jump straight to open slots; confirm requests (`1`) collect appliance problem, landmark, and time confirmation.
