# Integration Design (One-Page Proposal)

> Conceptual production architecture showing how this Repair Visit Voice Agent plugs into an existing booking platform. Not implemented inside this local prototype.

```mermaid
flowchart LR
    BP["Existing Booking Platform"] -->|"GET /visits · POST /campaigns/trigger"| ORCH["Agent Service<br/>(LangGraph + FastAPI)"]
    ORCH <-->|"Outbound Call / Audio Stream"| TEL["Telephony Provider<br/>(Twilio / Exotel)"]
    TEL -->|"POST /webhooks/call-events<br/>(signed + idempotent)"| ORCH
    ORCH -->|"Read / Write"| PG[("PostgreSQL<br/>visits · assignments · waitlist")]
    ORCH -->|"Append logs"| MG[("MongoDB<br/>transcripts · JSON · decisions")]
    ORCH -->|"Retrieve"| RAG["FAQ / Price List<br/>(RAG)"]
    ORCH -->|"Traces"| LS["LangSmith"]
    ORCH -->|"POST /bookings/{id}/status"| BP
    ORCH -->|"Escalations"| HQ["Human Review Queue<br/>(CRM / Slack / Desk)"]
```

## APIs & Webhooks

| Direction | Endpoint | Purpose | Auth / Safeguard |
|---|---|---|---|
| Platform → Agent | `POST /api/campaigns/tomorrow` | Queue tomorrow's booked visits for confirmation calls | Bearer / mTLS + `do_not_call` pre-filter |
| Telephony → Agent | `POST /webhooks/call-status` | Receive answered, no-answer, busy, failed events | HMAC signature verification + `event_id` idempotency |
| Telephony → Agent | `POST /webhooks/dtmf-transcript` | Receive keypad press (`1/2/3`) and live/turn transcripts | HMAC signature + rate limit + size cap |
| Agent → Platform | `PATCH /api/bookings/{visit_id}` | Push `confirmed`, `cancelled`, `rescheduled`, or `human_handoff` + one-line reason | OAuth2 / API key + idempotency key |
| Agent → Queue | `POST /api/handoffs` | Create review ticket with transcript, JSON, and reason | Internal service auth |

## Database Tables

- **PostgreSQL (transactional source of truth):** `customers` (incl. `do_not_call`), `technicians`, `visits`, `assignments` (partial unique indexes on `(technician_id, visit_date, slot) WHERE active` and `(visit_id) WHERE active`), `waiting_list`, `call_responses`.
- **MongoDB (flexible documents):** `agent_runs` containing `visit_id`, `outcome`, multi-turn `transcript`, `extracted_details` JSON, `faq_answer`, `decision` (`type`, `reason`), `handoff_status`, `available_slots`, `waiting_list_reason`, and `created_at`.

## Failure Handling

- **Telephony / LLM / TTS timeouts:** Bounded retries with exponential backoff; after max retries, mark `human_handoff` and preserve the original booking untouched.
- **Duplicate webhook deliveries:** Deduplicate using a unique `event_id` table/key before running the graph or mutating assignments.
- **Concurrent slot contention:** Wrap reschedule/waitlist writes in a PostgreSQL transaction with `pg_advisory_xact_lock` + partial unique index; on conflict, roll back and offer alternative open slots.
- **Dual-database consistency (PG + Mongo):** Write an outbox event inside the PostgreSQL transaction and publish to MongoDB asynchronously (with reconciliation job) so logs are never lost if MongoDB is temporarily down.
- **Compliance & prompt injection:** Check `do_not_call` before dialing; treat customer text/audio as untrusted data; route suspicious overrides, burning/smoke hazards, and unknown prices directly to the human queue.
