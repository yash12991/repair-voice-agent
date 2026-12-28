# Repair visit confirmation agent

A text simulation of a repair-service calling agent. The assignment calls for LangGraph, LangChain, RAG, PostgreSQL, MongoDB and LangSmith; this repository implements the text simulation and optional local spoken output. No phone calls are made.

## Project plan

1. Implement the calling, detail and decision nodes and their conditional routing.
2. Store bookings and scheduling in PostgreSQL; enforce unique active technician slots.
3. Store transcripts, extraction and decision logs in MongoDB.
4. Add FAQ retrieval, human handoff, LangSmith tracing and the eight scenarios.
5. Document setup and record the required demo.

See [the workflow and data design](docs/design.md) for the initial decisions. Setup and run instructions will be added alongside the implementation.

## Current prototype and setup

Implemented: graph skeleton, structured extraction prompt, deterministic call/decision policies, PostgreSQL schema and seed data, cancellation and FIFO waiting-list assignment, MongoDB run logging, and basic unit tests. The eight mock scenarios were run using Gemini, PostgreSQL, MongoDB and LangSmith; see docs/test-results.md. Shareable trace links and the demo video remain to be completed. The current CLI can pass questions to the FAQ node but does not provide a real human-review interface. Do not treat the prototype as a finished submission.

With Python 3.11 or later, Docker running, network access and a Gemini API key:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add GOOGLE_API_KEY and optionally LANGSMITH_API_KEY.
docker compose up -d
python -m app.main
python -m unittest discover -s tests -v
```

The SQL seed creates ten visits for tomorrow, three technicians and four waiting-list entries. Docker's initialization scripts run only on a fresh PostgreSQL volume. The model sends entered text to its provider; use mock data only. LangSmith tracing requires valid credentials. PostgreSQL stores relational operational data and unique slot constraints; MongoDB stores flexible transcripts and decision documents. See `sql/demo_queries.sql` for the required query and `docs/integration.md` for the proposed external integration.

Current limitations: reschedules use fixed slots and retain the original booking if no technician is available; the waiting-list slot is pending customer confirmation. PostgreSQL and MongoDB writes are not atomic across databases. Human handoff is currently a saved status, not an interactive queue. Further testing is needed for concurrency and failure recovery. No real telephony is implemented.

## Optional spoken output

On macOS, `python -m app.main --voice` speaks prompts, the FAQ answer, and the decision using the system `say` utility. Customer input is still typed, and this is not a telephone call or speech recognition. Omit `--voice` for text-only mode. The workflow still needs functioning database connections and, for extraction, a Gemini key.


## Optional microphone input (experimental)

Run `python -m app.main --voice --mic` for local spoken prompts and a push-to-talk customer recording. Gemini Live transcribes the recording and the transcript enters the same graph. The keypad choice remains typed; this is not a phone call. Grant microphone access to your terminal when prompted. Audio is sent to Google; use only mock details and check your account's current Live API availability, quota and pricing. Set `GEMINI_LIVE_MODEL` in `.env` if your account needs a different supported Live model. If recording or transcription fails, the app asks for typed input. Microphone and Live API integration have not yet been tested end-to-end.

## Browser conversation and checks

Start the local interface with `python -m app.web`, then open `http://127.0.0.1:8765/`. Choose a booking and use the conversation on the left; type a reply or use the microphone button to record a turn (up to eight seconds, or tap the microphone again to stop). The speech input is sent to Gemini Live, and the assistant's browser-demo prompts use Gemini text-to-speech. Select **Start call** to hear the opening prompt. Browser autoplay and microphone permissions depend on browser settings. The microphone flow is turn-based; it is not a continuous phone conversation. A synthetic speech recording was transcribed successfully, but actual microphone behavior still requires a user test.

The eight numbered checks on the right can be inspected and run individually or together. They use the graph and model with mock scenarios and do not modify bookings. The full-slot test depends on the current mock schedule actually having all technicians booked at 09:00; if it does not, the result asks for review. The full live scenario results previously recorded with persistence are in `docs/test-results.md`. Do not use real customer data in this local prototype.

## Local demo call limits

Calls have a five-minute server-side lifetime. Within a call the local server permits at most 12 transcription requests, 16 speech requests, and one booking decision, and limits submitted text and audio sizes. Reusing a session in the same browser tab retains its original deadline. New calls and overall request volume are limited per local client. Some obvious instruction-override attempts are routed to human review and customer text is identified as untrusted in prompts.

These are process-local demo safeguards, not a production security or billing boundary: restarting the server clears counters, a request already sent to a provider is not forcibly cancelled at the deadline, and pattern matching cannot detect all prompt injection. Production requires authenticated users, durable shared rate limits, budget controls and provider-side quotas, careful monitoring, and additional evaluation.
