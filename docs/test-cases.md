# Assignment scenarios and verification status

The automated tests use mock inputs; these are not live model or database results. Full end-to-end evidence remains pending until the services and credentials are available.

| Case | Expected route | Coverage |
|---|---|---|
| Invalid key 7 | Save invalid outcome and hand off | Policy test |
| No answer | Save no-answer outcome and hand off | Policy test |
| Confirm, then cannot attend | Human clarification | Policy test with extracted flag |
| Vague time after lunch | Human clarification | Policy test with extracted fields |
| Requested slot already full | Preserve original assignment; hand off | Slot availability logic implemented; database integration unverified |
| Burning smell | Urgent human handoff | Policy test with extracted flag |
| Unknown final repair cost | Say unknown and hand off | Retrieval test; live FAQ answer not verified |
| Do not call again | Save preference and hand off | Policy test; persistence unverified |

A live model must still be evaluated on each original customer sentence, not just on pre-extracted flags.
