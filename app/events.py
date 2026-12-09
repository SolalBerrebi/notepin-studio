"""In-process pub/sub feeding the browser through Server-Sent Events."""

from __future__ import annotations

import asyncio
import json
import threading
from typing import Any

_subscribers: set[asyncio.Queue] = set()
_loop: asyncio.AbstractEventLoop | None = None
_lock = threading.Lock()


def bind_loop(loop: asyncio.AbstractEventLoop) -> None:
    global _loop
    _loop = loop


def subscribe() -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=500)
    with _lock:
        _subscribers.add(q)
    return q


def unsubscribe(q: asyncio.Queue) -> None:
    with _lock:
        _subscribers.discard(q)


def _put_all(payload: str) -> None:
    with _lock:
        subs = list(_subscribers)
    for q in subs:
        try:
            q.put_nowait(payload)
        except asyncio.QueueFull:
            pass


def publish(kind: str, data: Any) -> None:
    """Thread-safe: may be called from worker threads."""
    payload = json.dumps({"type": kind, "data": data}, default=str)
    if _loop is None:
        return
    try:
        running = asyncio.get_running_loop()
    except RuntimeError:
        running = None
    if running is _loop:
        _put_all(payload)
    else:
        _loop.call_soon_threadsafe(_put_all, payload)
