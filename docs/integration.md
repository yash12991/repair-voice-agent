# Integration design (proposal; not implemented)

Booking platform → booking API / scheduled sync → agent graph → PostgreSQL (visits, call responses, assignments) and MongoDB (transcripts, extracted details, decision logs). The graph retrieves from the FAQ and routes uncertain cases to a human review queue. LangSmith records traces. A telephony provider can call customers and send call status, keypad and transcript events through authenticated webhooks. Decisions go back to the booking platform through an authenticated API.

Use event IDs for idempotency, validate webhook signatures, retry transient failures with a limit, and send exhausted retries to the human queue. Use transactions and a unique active-slot index for conflicts. Honor do-not-call before dialing. PostgreSQL and MongoDB updates need an outbox or reconciliation mechanism for production consistency. The present implementation does not implement these integrations.
