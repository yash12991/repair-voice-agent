# Initial workflow and data design

This is an implementation plan, not a claim that these features already work. All customers, visits and prices will be mock data.

## Workflow

1. Load a booked visit and simulate a call: 1 confirms, 2 cancels, 3 requests a reschedule. Record invalid keys and no-answer outcomes as well.
2. For confirmations and reschedule requests, collect appliance problem, landmark and preferred time in English or Hindi. Keep the original response and extract validated structured fields.
3. Check for changed intent, unclear details, urgent concerns and do-not-call requests. Route unresolved or urgent cases to a human, preserving the reason.
4. Apply deterministic scheduling rules. Confirm existing slots where appropriate; offer available alternatives for reschedules; fill genuinely freed slots from the waiting list. Do not assume no-answer means cancellation.
5. Save operational records in PostgreSQL and transcript, extraction and decisions in MongoDB. Retrieve answers from a mock FAQ and price list; hand off unsupported answers.

## Shared state

A run should track customer and visit IDs, raw call input, call outcome, transcript, extracted details, human-handoff flag and reason, and the resulting decision. LangGraph conditional edges will select the next node based on this state.

## Storage and scheduling

PostgreSQL will hold customers, technicians, visits, call responses, waiting-list entries and assignments. A database constraint or partial unique index will enforce one active assignment per technician, date and slot. Reschedule requests retain the original assignment until a replacement is committed or a human decides otherwise. MongoDB will hold transcripts, extracted JSON and decision logs linked by visit ID.

## Assumptions to implement and test

- Fixed time slots and first-in-first-out waiting-list ordering are project choices, not assignment requirements.
- An unclear time is not silently mapped to an exact slot.
- Do-not-call stops further automated calls; unresolved booking issues go to a human.
- A final repair price that is not in the mock knowledge base is unknown and goes to a human.
- Database changes must be transactional; a concurrent slot conflict must be handled safely.
