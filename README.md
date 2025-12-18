## Realtime AI Backend

Minimal, interview-ready FastAPI backend for realtime LLM streaming with WebSockets, Supabase persistence, tool calling, and async session summaries. Includes a simple HTML frontend that talks directly to the WebSocket API.

### Features

- **FastAPI app**: `app/main.py` exposes `/health`, a WebSocket endpoint at `/ws`, and a demo tool-calling endpoint at `/chat/tools`.
- **Streaming LLM**: `app/llm.py` streams tokens from an OpenAI-compatible API (or echoes text if no API key).
- **Tool calling**: `app/llm.py` + `app/tools.py` implement non-streaming OpenAI-style tool calling with an example `get_server_time` tool.
- **Session logic**: `app/websocket.py` manages a chat session over WebSocket, including session id negotiation and token streaming.
- **Supabase integration**: `app/db.py`, `app/tasks.py`, and `schema.sql` persist `sessions`, per-message `events`, and `session_jobs` for summaries.
- **Async summaries**: `app/tasks.py` can enqueue an async LLM-powered summary of a session into the `session_jobs` table.
- **Frontend**: `frontend/index.html` is a modern single-page UI that connects to the `/ws` endpoint and renders streaming tokens.

### Setup

1. **Create a virtual environment (recommended)**

```bash
cd realtime-ai-backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

2. **Install dependencies**

```bash
pip install -r requirements.txt
```

3. **Configure environment variables**

Set the following environment variables in your shell or in a local `.env` file (not committed to git):

- **LLM_API_URL**: OpenAI-compatible chat completions endpoint (default: `https://api.openai.com/v1/chat/completions`)
- **LLM_API_KEY**: Your API key
- **LLM_MODEL**: Model name (default: `gpt-4o-mini`)
- **SUPABASE_URL**: Your Supabase project URL
- **SUPABASE_ANON_KEY** or **SUPABASE_SERVICE_ROLE_KEY**: API keys for Supabase

> Note: This environment cannot create `.env.example`, but you can copy the variables above into a local `.env` file or `.env.example` yourself.

4. **Apply Supabase schema**

Copy the SQL from `schema.sql` into the Supabase SQL editor, or run it via `psql` against your project's database to create:

- `sessions` — one row per chat session
- `events` — individual user/assistant messages
- `session_jobs` — background jobs such as summaries

### Running the dev server

To run the FastAPI app with Uvicorn:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Then open the frontend:

- **Option A**: Open `frontend/index.html` directly in your browser.
- **Option B**: Serve `frontend/` via a static server (for example `python -m http.server 4173` from inside `frontend/`).

The frontend connects to `ws://localhost:8000/ws` (or `wss://` in production).

### How the WebSocket flow works

- The client opens `ws://.../ws` and sends JSON messages shaped like `ClientMessage` from `app/models.py`.
- If the client omits `session_id`, the backend creates a new Supabase `sessions` row and emits a `session_started` event with the generated id.
- Each user message is stored as an `events` row, then the LLM is called and tokens are streamed back as `token` events; once complete, the full assistant reply is also stored as an `events` row.
- If the client sets `metadata.end_session = true`, the backend enqueues an async summary job.

### Tool-calling HTTP endpoint

- `POST /chat/tools` accepts the same `ClientMessage` payload and returns a single assistant message.
- Internally, `run_tool_calling_chat` in `app/llm.py` uses OpenAI-style tools defined in `app/tools.py` (for now, `get_server_time`) and executes any requested tools before returning the final answer.
- This is a good starting point for adding your own domain-specific tools (e.g., querying Supabase or external APIs).

### Async background session summaries

- When `enqueue_session_summary` in `app/tasks.py` is called, it:
  - Fetches the full transcript for a `session_id` from the `events` table.
  - Calls the LLM once (non-streaming) to generate a concise, bullet-point summary.
  - Stores the result and metadata into the `session_jobs` table as a `"summary"` job.
- The work is scheduled as an async task on the current event loop; for production you would likely move this to a durable queue or separate worker process.

### Project layout

- **app/**
  - **main.py**: FastAPI app + WebSocket route + `/chat/tools` endpoint
  - **websocket.py**: Session logic & streaming loop with Supabase logging
  - **llm.py**: LLM streaming + non-streaming tool-calling helper
  - **tools.py**: Example OpenAI-style tools and dispatch logic
  - **db.py**: Supabase client, session creation, and event logging helpers
  - **models.py**: Pydantic schemas
  - **tasks.py**: Async session-summary worker and enqueue helper
- **frontend/index.html**: Minimal WS UI
- **schema.sql**: Supabase tables
- **requirements.txt**: Python dependencies
- **run.sh**: Convenience script to start backend

