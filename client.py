import json
from typing import AsyncIterator

from langgraph_sdk import get_client
from config import LANGGRAPH_URL, GRAPH_NAME


def _client():
    return get_client(url=LANGGRAPH_URL)


async def create_thread() -> str:
    thread = await _client().threads.create()
    return thread["thread_id"]


async def list_threads(limit: int = 100) -> list[dict]:
    result = await _client().threads.search(limit=limit)
    return result


async def get_messages(thread_id: str) -> list[dict]:
    state = await _client().threads.get_state(thread_id)
    return state.get("values", {}).get("messages", [])


async def stream_response(thread_id: str, user_message: str | list) -> AsyncIterator[str]:
    async for chunk in _client().runs.stream(
        thread_id,
        GRAPH_NAME,
        input={"messages": [{"role": "human", "content": user_message}]},
        stream_mode="events",
    ):
        for item in _parse_chunk(chunk):
            yield item
    yield f"data: {json.dumps({'type': 'done'})}\n\n"


async def get_pending_interrupt(thread_id: str) -> dict | None:
    state = await _client().threads.get_state(thread_id)
    for task in state.get("tasks", []):
        for item in task.get("interrupts", []):
            return item["value"]
    return None


async def resume_thread(thread_id: str, decision: dict) -> AsyncIterator[str]:
    async for chunk in _client().runs.stream(
        thread_id,
        GRAPH_NAME,
        command={"resume": decision},
        stream_mode="events",
    ):
        for item in _parse_chunk(chunk):
            yield item
    yield f"data: {json.dumps({'type': 'done'})}\n\n"


def _parse_chunk(chunk) -> list[str]:
    data = chunk.data
    if not isinstance(data, dict):
        return []
    event = data.get("event", "")
    payload = data.get("data", {})
    out = []
    if event == "on_chat_model_stream":
        content = payload.get("chunk", {}).get("content", "")
        if content:
            out.append(f"data: {json.dumps({'type': 'token', 'content': content})}\n\n")
    elif event == "on_tool_start":
        name = data.get("name", "")
        args = payload.get("input", {})
        out.append(f"data: {json.dumps({'type': 'tool', 'name': name, 'args': args})}\n\n")
    return out
