# SupportFlow AI

A React/Vite + FastAPI prototype for fictional subscription support. A custom state machine routes requests to identity verification, account lookup, vector retrieval, policy validation, idempotent simulated refunds and human escalation tickets. This is a single-instance assessment prototype, not a production payment or support system.

## Windows quick start (no API key needed)

Extract the ZIP contents into your empty `supportflow-ai` folder. Open that folder in VS Code. In the first PowerShell terminal (project root):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

In a second terminal, also from the project root:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 (or the actual Vite URL). The backend health endpoint is http://localhost:8000/api/health and Swagger is http://localhost:8000/docs. The Vite proxy connects `/api` HTTP and WebSocket requests to FastAPI. If Python 3.14 dependencies cannot install, use Python 3.12 and recreate the venv with `py -3.12 -m venv .venv`. No PowerShell activation is needed.

## Run in offline mode

Leave `OPENAI_API_KEY` and `GEMINI_API_KEY` empty. Offline mode uses deterministic keyword classification, hashed lexical vectors and extractive policy responses; it is explicitly **not** semantic RAG or live voice. Test:

1. Send `CUST-002 PIN 1234` (fictional demo credentials).
2. Send `Refund my duplicate $75 payment`.
3. Send `confirm`. Observe verification, account/contract lookup, policy retrieval, and a real SQLite mock refund record.
4. Repeat the last two requests to see duplicate prevention.
5. Send `Refund $500` (human escalation).
6. Send `What is the capital of Mars?` (out-of-scope ticket).
7. Send `How do I reset my password?` (grounded extractive response).
8. Turn on **Simulate upstream failure**; send a message, then switch it off and retry.
9. New session: Basic customer `CUST-001 PIN 1111` and active-contract customer `CUST-003 PIN 3333` should not automatically receive the $75 refund.

## Enable the live APIs later

Edit `.env` locally, not `.env.example`. Set `GEMINI_API_KEY` (Gemini is preferred when configured). Defaults: `gemini-3.5-flash-lite` for classification, `gemini-embedding-001` for retrieval, `gemini-3.5-transcribe-live` for streaming STT and `gemini-3.8-flash-lite-tts` for streaming TTS. Model access and quotas vary; verify each API. Alternatively set the OpenAI credentials/model variables. Restart FastAPI. Use a dedicated project and restrict access. Never commit the key. Set `INPUT_PRICE_PER_MILLION`, `OUTPUT_PRICE_PER_MILLION` and `EMBED_PRICE_PER_MILLION` to current USD token prices for the configured models; without all three rates the estimated live text cost is displayed as unavailable. Voice costs are not included.

In live mode, the LLM selects a high-level intent using structured JSON and recent session history. Provider embeddings are stored in a local in-memory Qdrant collection. Retrieval uses cosine similarity and tier filtering. The agent streams tool events and extractive grounded text over SSE (not model-generated token streaming). The extracted policy response avoids free-form fabrication. The threshold 0.60 is a starting value, not a calibrated probability; evaluate it against labeled queries before submission. Refund-specific retrieval also requires the matching refund policy ID. Backend checks the synthetic transaction, tier/contract restrictions, confirmation and uniqueness. The synthetic invoice is fixed at $75 and is independent per demo session; this is not a real payment system.

### Voice

Use Chrome on localhost or HTTPS and headphones. Click Start voice; permit the microphone. Browser audio is resampled to 16 kHz PCM for Gemini or 24 kHz for OpenAI and sent to a FastAPI WebSocket bridge. Gemini Live Transcribe returns interim and finalized transcripts. Local amplitude VAD detects speech start/end and signals audio stream end; the provisional transcript is displayed until the final transcript arrives. Completed transcripts go through the same `/api/chat` route and session ID. Gemini TTS uses the streaming Interactions API, returning headerless 24 kHz PCM to Web Audio playback. A labeled browser speech-synthesis fallback is used if the speech endpoint returns an HTTP error; this is not provider-streamed audio. Speaking over the agent cancels the current HTTP response and queued audio; committed refunds are not rolled back. The voice session is capped at 180 seconds. Voice requires an actual key; it is deliberately disabled offline. This is an initial voice implementation; tune VAD and test echo cancellation and barge-in on the actual browser. It uses the legacy ScriptProcessor API for compactness; an AudioWorklet is preferable in production.

## Architecture

```mermaid
flowchart TD
    A[React chat and voice] -->|SSE over HTTP| B[FastAPI]
    A -->|PCM WebSocket| V[Realtime transcription bridge]
    V -->|Transcript| A
    B --> C[State machine and intent classifier]
    C --> D[Identity and account tools]
    C --> E[Chunked policy retrieval / Qdrant]
    C --> F[Confidence and authorization checks]
    F --> G[SQLite mock refund or escalation]
    C -->|Events and response| A
    A -->|Approved response| T[Streaming speech endpoint]
    T -->|PCM audio| A
```

Modules: `backend/main.py` routes, `agent.py` orchestrates, `database.py` holds sessions/actions, `rag.py` chunks and retrieves, `guardrails.py` checks evidence, `provider.py` HTTP client, `voice.py` realtime bridge. `frontend/src/voice.js` handles capture and playback. Policies use section-preserving chunks capped at 80 words with 12-word overlap; current short policies each fit in one chunk. Overlap avoids loss of context on larger documents. Each chunk carries a policy ID and tier metadata. Traces contain redacted prompts, tool status and timing where measured; token metrics reflect provider usage; audio token usage and cost are not instrumented.

## Tests

From the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Offline automated tests cover successful refund, early repeat detection, database idempotency, negative amounts, unverified refund, over-limit refund, greetings, out-of-scope escalation, contract restriction, simulated failure, SSE access control and rate limiting. Also manually test mode continuity, mic permission rejection, interruption, actual live API rate limit and timeout, deploy/restart behavior and live retrieval thresholds. Mocked tests also cover Gemini provider mapping, routing fallback, transcript parsing and speech stream parsing. They do not validate real API access or browser microphone/playback.

## Build and deploy

Build UI from the project root: `cd frontend`, `npm run build`, `cd ..`. Restart the backend to mount `frontend/dist`; the app is then served at http://localhost:8000. Push the source to a GitHub repo after verifying `.env` and local databases are ignored. Commit the npm lockfile produced by `npm install`. In Render, create a Web Service from the repo using Docker runtime. The supplied multi-stage Dockerfile builds React and runs FastAPI on `$PORT`. Set `GEMINI_API_KEY` (or `OPENAI_API_KEY`) and a strong `DEMO_ACCESS_CODE` in Render environment settings, along with model names and rates as needed. Share the demo access code privately with evaluators. Health check path `/api/health`. Use one instance; SQLite and local Qdrant are not designed for multi-instance use. The disk can be ephemeral; configure persistent storage if needed. Do not expose an unrestricted paid API proxy publicly.

## Trade-offs and limitations

- No actual money, customer data, or external support desk is involved.
- Custom state machine and structured intent selection instead of a general unconstrained LLM tool loop. The state machine enforces tool order and permissions; supported actions are mock refunds and escalation.
- SSE streams extractive answer chunks without artificial delays, not raw LLM tokens; no generative answer verification service.
- Session memory is limited to the most recent 12 messages; session ID is shared within a browser page and not persisted on refresh.
- Rate limiting is in-memory, per IP, for HTTP and WebSocket connection attempts. Voice connections are capped at two per IP and 180 seconds per connection. Distributed quotas, trusted proxy configuration, real user authentication and origin checks are still needed for production. Demo PINs and access code are not production authentication.
- Local Qdrant indexing is lazy and rebuilt at startup/on first retrieval. Live retrieval, actual audio and deployment must be tested with valid credentials; frontend package installation/build requires npm registry access. Model names can change; consult provider documentation.
- The actual 3–5 minute Loom recording must show only features verified to work, with clear disclosure of limitations and assistance used as required by the assessment rules.

## References

- https://developers.openai.com/api/docs/guides/realtime-transcription
- https://developers.openai.com/api/docs/guides/text-to-speech
- https://developers.openai.com/api/docs/guides/function-calling
- https://render.com/docs/docker

- https://ai.google.dev/gemini-api/docs/speech-generation
- https://github.com/google-gemini/gemini-skills/tree/main/skills/gemini-live-api-dev
