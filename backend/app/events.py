import asyncio
import json
import time
from typing import Any


class EventBus:
    """In-memory pub/sub event bus powering real-time Server-Sent Events (SSE)."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)

    async def subscribe(self) -> asyncio.Queue:
        self._loop = asyncio.get_running_loop()
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._subscribers.discard(q)

    def publish(self, event_type: str, payload: dict[str, Any] | None = None) -> None:
        message = json.dumps(
            {
                "type": event_type,
                "payload": payload or {},
                "ts": time.time(),
            }
        )
        dead: list[asyncio.Queue] = []

        def _fanout() -> None:
            for q in list(self._subscribers):
                try:
                    q.put_nowait(message)
                except asyncio.QueueFull:
                    dead.append(q)
            for q in dead:
                self._subscribers.discard(q)

        if self._loop and self._loop.is_running():
            try:
                running = asyncio.get_running_loop()
                if running is self._loop:
                    _fanout()
                    return
            except RuntimeError:
                pass
            self._loop.call_soon_threadsafe(_fanout)


event_bus = EventBus()
