# Agent Workflow & Data Design

All customers, visits, technicians, schedules, and prices in this repository are **mock data**.

## LangGraph Flow Diagram

```mermaid
flowchart TD
    START([Start Call]) --> calling["calling node<br/>Classify key: 1 confirm · 2 cancel · 3 reschedule · 7 invalid · NO_ANSWER"]
    calling -->|"1 confirmed / 3 reschedule"| detail["detail node<br/>Guardrail check + Gemini structured extraction (EN/HI → JSON)"]
    calling -->|"2 cancelled / invalid / NO_ANSWER"| decision["decision node<br/>Deterministic policy + one-line reason"]
    detail -->|"urgent / do_not_call / cannot_attend"| decision
    detail -->|"has customer_question"| faq["faq node (RAG)<br/>Retrieve from data/faq.md + grounded answer"]
    detail -->|"no question"| decision
    faq --> decision
    decision -->|"confirm / cancel / reschedule"| save["PostgreSQL + MongoDB<br/>Transactional schedule + FIFO waitlist + log"]
    decision -->|"human_handoff"| handoff["human_handoff node<br/>status = pending_review"]
    handoff --> save
    save --> END([End / Follow-up open slots])
```

## Shared State

Each graph run passes a typed `State` dictionary (`visit_id`, `raw_input`, `text`, `outcome`, `details`, `decision`, `reason`, `faq_answer`, `handoff_status`, `available_slots`, `follow_up`, `transcript`). Conditional edges route strictly on deterministic fields rather than free-form model prose.

## Core Design Rules

- **No silent time snapping:** Ambiguous times (e.g., `"after lunch"`) leave `preferred_slot` as `null` and route to human review. Explicit times outside standard slots (e.g., `"1 pm"` → `13:00`) are preserved verbatim so PostgreSQL rejects them cleanly and suggests real open slots (`09:00`, `11:00`, `14:00`, `16:00`).
- **Safety flags take priority:** `urgent` (burning, smoke, sparks), `do_not_call`, and `cannot_attend` bypass FAQ generation and route immediately to `decision` → `human_handoff`.
- **Reschedule efficiency:** Rescheduling (`3`) only requires an exact `preferred_slot` (no redundant re-asking for problem/landmark) while still checking safety flags, FAQ questions, and slot availability.
- **No double-booking:** PostgreSQL enforces partial unique indexes `one_active_technician_slot(technician_id, visit_date, slot) WHERE active` and `one_active_visit(visit_id) WHERE active`, serialized with `pg_advisory_xact_lock` during reschedules.
- **FIFO waiting list:** Cancelling an active visit frees its technician slot and atomically assigns it to the oldest waiting-list customer (`ORDER BY created_at, id FOR UPDATE SKIP LOCKED`), marked `pending_confirmation`.
- **No dead-end cancellations:** If a customer reopens a cancelled visit, open slots are offered for immediate rebooking.
