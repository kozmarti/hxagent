from client import create_thread

_sessions: set[str] = set()
_pending: dict[str, str | list] = {}
_resume: dict[str, dict] = {}


async def new_session() -> str:
    thread_id = await create_thread()
    _sessions.add(thread_id)
    return thread_id


def session_exists(thread_id: str) -> bool:
    return thread_id in _sessions


def register_session(thread_id: str) -> None:
    _sessions.add(thread_id)


def store_pending(thread_id: str, content: str | list) -> None:
    _pending[thread_id] = content


def pop_pending(thread_id: str) -> str | list | None:
    return _pending.pop(thread_id, None)


def store_resume(thread_id: str, decision: dict) -> None:
    _resume[thread_id] = decision


def pop_resume(thread_id: str) -> dict | None:
    return _resume.pop(thread_id, None)
