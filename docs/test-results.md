# Eight mock scenario results

These results were produced using Gemini, the configured PostgreSQL and MongoDB databases, and the current graph. The booked slot for the reschedule case was already full. The full voice and telephony flow has not been implemented.

| Scenario | Outcome | Decision | Reason |
|---|---|---|---|
| invalid key | invalid_input | human_handoff | Call outcome requires follow-up: invalid_input. |
| no answer | no_answer | human_handoff | Call outcome requires follow-up: no_answer. |
| cannot attend after confirmation | confirmed | human_handoff | Customer cannot attend; cancellation or rescheduling needs clarification. |
| vague preferred time | confirmed | human_handoff | Problem, landmark or exact preferred time is missing or unclear. |
| requested slot already full | reschedule | human_handoff | Requested slot is full; original booking remains active. |
| burning smell | confirmed | human_handoff | Customer reported a potentially urgent appliance issue. |
| unknown repair cost | confirmed | human_handoff | Customer question requires human follow-up. |
| do not call | confirmed | human_handoff | Customer requested no further calls. |
