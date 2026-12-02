"""Turn memory backends. RAM only: nothing is written to disk, Neo4j or tracing."""
from __future__ import annotations

import copy
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

from common.protocols import TurnMemory
from common.settings import MemorySettings


class NullTurnMemory:
    """Memory switched off: every lookup misses, so follow-ups fall back to the normal path."""

    def get(self, key: str) -> dict[str, Any] | None:
        return None

    def put(self, key: str, value: dict[str, Any]) -> None:
        return None


class InMemoryTurnMemory:
    """Bounded and expiring. An entry lives `ttl_s` seconds after its last use; past `max_entries` the least
    recently used entry is dropped. Values are copied in and out, so callers cannot change what is stored."""

    def __init__(self, *, max_entries: int, ttl_s: float, clock: Callable[[], float] = time.monotonic) -> None:
        self._max, self._ttl, self._clock = max_entries, ttl_s, clock
        self._items: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
        self._lock = threading.Lock()  # the pipeline runs on several worker threads

    def get(self, key: str) -> dict[str, Any] | None:
        now = self._clock()
        with self._lock:
            # unknown key: nothing was stored (or it was already evicted)
            entry = self._items.get(key)
            if entry is None:
                return None
            # expired: remove it now so a stale entry can never be returned
            expires, value = entry
            if expires <= now:
                del self._items[key]
                return None
            # hit: renew the time limit and mark it most recently used, so active conversations survive eviction
            self._items[key] = (now + self._ttl, value)
            self._items.move_to_end(key)
            # hand out a copy so the caller cannot change what is stored
            return copy.deepcopy(value)

    def put(self, key: str, value: dict[str, Any]) -> None:
        now = self._clock()
        with self._lock:
            self._items[key] = (now + self._ttl, copy.deepcopy(value))
            self._items.move_to_end(key)
            while len(self._items) > self._max:
                self._items.popitem(last=False)


def build_turn_memory(settings: MemorySettings) -> TurnMemory:
    if settings.backend == "inmemory":
        return InMemoryTurnMemory(max_entries=settings.max_entries, ttl_s=settings.ttl_s)
    return NullTurnMemory()
