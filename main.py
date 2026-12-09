import base64
import io
import json
from datetime import datetime
from pathlib import Path
import markdown as md
from fastapi import FastAPI, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")

import memory as mem
import client as ag


def _extract_pdf_text(data: bytes) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


async def _build_content(message: str, file: UploadFile | None) -> str | list:
    """Return a plain string or a multimodal content list depending on the upload."""
    if not file or not file.filename:
        return message

    data = await file.read()
    mime = file.content_type or ""

    if mime == "application/pdf":
        text = _extract_pdf_text(data)
        combined = f"{message}\n\n[PDF content]\n{text}" if message else f"[PDF content]\n{text}"
        return combined

    if mime.startswith("image/"):
        b64 = base64.b64encode(data).decode()
        content = [{"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]
        if message:
            content.append({"type": "text", "text": message})
        return content

    return message

from config import AGENT_NAME, AGENT_ICON

app = FastAPI()
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
templates.env.filters["markdown"] = lambda text: md.markdown(text or "", extensions=["nl2br", "fenced_code"])
templates.env.filters["pretty_json"] = lambda v: json.dumps(v, indent=2) if v else ""
templates.env.globals.update(agent_name=AGENT_NAME, agent_icon=AGENT_ICON)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    thread_id = await mem.new_session()
    return templates.TemplateResponse(request=request, name="index.html", context={"thread_id": thread_id})


@app.post("/chat/{thread_id}", response_class=HTMLResponse)
async def post_message(
    request: Request,
    thread_id: str,
    message: str = Form(default=""),
    file: UploadFile | None = File(default=None),
):
    if not mem.session_exists(thread_id):
        return HTMLResponse("Session not found", status_code=404)

    content = await _build_content(message, file)
    mem.store_pending(thread_id, content)

    # Build preview for the chat bubble
    preview = None
    file_type = None
    if file and file.filename:
        mime = file.content_type or ""
        if mime.startswith("image/"):
            file_type = "image"
            # Re-read already-consumed bytes from the built content list
            for block in (content if isinstance(content, list) else []):
                if isinstance(block, dict) and block.get("type") == "image_url":
                    preview = block["image_url"]["url"]
        elif mime == "application/pdf":
            file_type = "pdf"
            preview = file.filename

    return templates.TemplateResponse(request=request, name="message.html", context={
        "content": message,
        "file_type": file_type,
        "preview": preview,
        "thread_id": thread_id,
        "start_stream": True,
    })


@app.get("/stream/{thread_id}")
async def stream(thread_id: str):
    content = mem.pop_pending(thread_id)
    if content is None:
        async def err():
            yield "data: {\"type\": \"done\"}\n\n"
        return StreamingResponse(err(), media_type="text/event-stream")
    return StreamingResponse(
        ag.stream_response(thread_id, content),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/interrupt/{thread_id}", response_class=HTMLResponse)
async def get_interrupt(request: Request, thread_id: str):
    """Return the interrupt widget if the thread is paused, empty string if not."""
    payload = await ag.get_pending_interrupt(thread_id)
    if not payload:
        return HTMLResponse("")
    return templates.TemplateResponse(request=request, name="interrupt.html", context={
        "thread_id": thread_id,
        "payload": payload,
    })


@app.post("/interrupt/{thread_id}/resume", response_class=HTMLResponse)
async def resume(request: Request, thread_id: str, action: str = Form(...), message: str = Form(default="")):
    entry = {"type": action}
    if message:
        entry["message"] = message
    mem.store_resume(thread_id, {"decisions": [entry]})
    return templates.TemplateResponse(request=request, name="resume.html", context={
        "thread_id": thread_id,
    })


@app.get("/stream-resume/{thread_id}")
async def stream_resume(thread_id: str):
    decision = mem.pop_resume(thread_id) or {"type": "approve"}
    return StreamingResponse(
        ag.resume_thread(thread_id, decision),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# --- Sidebar & history ---

@app.get("/new", response_class=HTMLResponse)
async def new_conversation(request: Request):
    thread_id = await mem.new_session()
    main_html = templates.TemplateResponse(request=request, name="conversation.html", context={
        "thread_id": thread_id,
        "messages": [],
    }).body.decode()
    raw_threads = await ag.list_threads()
    sidebar_threads = []
    for t in raw_threads:
        try:
            messages = await ag.get_messages(t["thread_id"])
            title = _thread_title(messages)
        except Exception:
            title = None
        if title:
            sidebar_threads.append({**t, "title": title, "created_at": _to_local(t.get("created_at"))})
    sidebar_html = templates.TemplateResponse(request=request, name="sidebar.html", context={
        "threads": sidebar_threads,
    }).body.decode()
    oob = f'<div id="sidebar-content" hx-swap-oob="innerHTML">{sidebar_html}</div>'
    return HTMLResponse(main_html + oob)


def _to_local(iso_str: str | None) -> str | None:
    if not iso_str:
        return None
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.astimezone().strftime("%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return iso_str


def _thread_title(messages: list) -> str | None:
    has_human = False
    parts = []
    for m in messages:
        if m.get("type") == "human":
            has_human = True
            content = m.get("content", "")
            if isinstance(content, list):
                text = " ".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
            else:
                text = content
            text = text.strip()
            if text:
                parts.append(text)
            if len(parts) == 2:
                break
    if not has_human:
        return None
    return " · ".join(parts) if parts else "Conversation"


@app.get("/sidebar", response_class=HTMLResponse)
async def sidebar(request: Request):
    raw_threads = await ag.list_threads()
    threads = []
    for t in raw_threads:
        try:
            messages = await ag.get_messages(t["thread_id"])
            title = _thread_title(messages)
        except Exception:
            title = None
        if title:
            threads.append({**t, "title": title, "created_at": _to_local(t.get("created_at"))})
    return templates.TemplateResponse(request=request, name="sidebar.html", context={"threads": threads})


@app.get("/conversation/{thread_id}", response_class=HTMLResponse)
async def load_conversation(request: Request, thread_id: str):
    mem.register_session(thread_id)
    messages = await ag.get_messages(thread_id)
    return templates.TemplateResponse(request=request, name="conversation.html", context={
        "thread_id": thread_id,
        "messages": messages,
    })
