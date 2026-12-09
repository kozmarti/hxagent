# hxagent

A pluggable, lightweight chat frontend for any LangGraph agent.

Built with FastAPI, Jinja2, HTMX, and Server-Sent Events. No React, no JavaScript framework — just server-rendered HTML with minimal JS.

---

## Screenshots

| Empty state | HITL approval card |
|---|---|
| ![Empty chat](docs/screenshots/01-empty-chat.jpg) | ![Human-in-the-loop](docs/screenshots/03-hitl-approval.jpg) |

| Conversation | Themes |
|---|---|
| ![Conversation](docs/screenshots/04-conversation.jpg) | ![Purple theme](docs/screenshots/05-theme-purple.jpg) |

---

## Features

- **Token-by-token streaming** via SSE (`streamMode: events`)
- **Markdown rendering** in assistant messages (streamed and history)
- **Human-in-the-loop interrupts** — compatible with the LangGraph HITL schema (`action_requests` / `review_configs`), same contract as the official React agent-chat-ui
- **Tool call visibility** — toggle to show/hide tool calls inline in the conversation
- **File uploads** — images (sent as base64) and PDFs (extracted to text)
- **Conversation history** — sidebar with all threads, loaded from LangGraph state
- **Color palettes** — 6 built-in pastel themes, persisted in localStorage
- **Configurable identity** — agent name and icon via environment variables

---

## Quickstart

```bash
cd hxagent
uv venv
uv pip install -r requirements.txt
cp .env.example .env   # edit with your values
```

Start your LangGraph agent (can be anywhere — local folder, separate repo, or LangGraph Cloud):

```bash
cd /path/to/your/agent
langgraph dev
```

Start the frontend:

```bash
cd hxagent
uvicorn main:app --reload
```

Open http://127.0.0.1:8000.

---

## Configuration

All settings live in `config.py`, populated from `.env`:

| Variable | Default | Description |
|---|---|---|
| `LANGGRAPH_URL` | `http://127.0.0.1:2024` | URL of the LangGraph server |
| `GRAPH_NAME` | `agent` | Graph ID registered in `langgraph.json` |
| `AGENT_NAME` | `AI Agent` | Display name shown in the header |
| `AGENT_ICON` | `🤖` | Emoji icon shown next to the name |

Example `.env`:

```env
LANGGRAPH_URL=http://127.0.0.1:2024
GRAPH_NAME=chef
AGENT_NAME=Personal Chef
AGENT_ICON=👨‍🍳
```

---

## Plugging in your agent

hxagent connects to any LangGraph server via the SDK. Swapping agents requires only changing `GRAPH_NAME` (and `LANGGRAPH_URL` if remote) — no frontend code changes.

### Human-in-the-loop

hxagent is compatible with the **LangGraph HITL schema** used by `HumanInTheLoopMiddleware` and the official React agent-chat-ui. When your agent calls `interrupt()` with the standard schema:

```python
interrupt({
    "action_requests": [{"name": "tool_name", "args": {...}, "description": "..."}],
    "review_configs": [{"action_name": "tool_name", "allowed_decisions": ["approve", "reject"]}]
})
```

The frontend automatically renders an approval card and resumes with:

```python
{"decisions": [{"type": "approve"}]}
# or
{"decisions": [{"type": "reject", "message": "reason"}]}
```

Custom interrupt shapes are also supported — if `action_requests` is absent, the frontend falls back to rendering `payload.tool` / `payload.args`, or a raw `payload.message`.

---

## Project structure

```
hxagent/
├── main.py            # FastAPI app, all routes, SSE streaming
├── client.py          # LangGraph SDK wrapper — only file that touches the SDK
├── config.py          # All environment variables in one place
├── memory.py          # In-process session and pending message store
├── templates/
│   ├── index.html         # App shell (sidebar + main layout)
│   ├── chat.html          # Empty chat window + input form
│   ├── conversation.html  # Loaded conversation with message history
│   ├── message.html       # User message bubble (streamed)
│   ├── interrupt.html     # HITL approval card
│   ├── resume.html        # Post-resume stream trigger
│   └── sidebar.html       # Conversation list fragment
├── static/
│   ├── app.css        # All styles, CSS variable-based theming
│   └── app.js         # Minimal JS: streaming, tools toggle, palette switcher
├── requirements.txt
└── .env.example
```
