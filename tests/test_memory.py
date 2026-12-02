"""Turn memory store: bounded, expiring, copy-safe, thread-safe (fake clock, no real waiting)."""
import threading

import pytest
from pydantic import ValidationError

from common.memory import InMemoryTurnMemory, NullTurnMemory, build_turn_memory
from common.settings import MemorySettings


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def make(max_entries=3, ttl_s=10.0):
    clock = Clock()
    return InMemoryTurnMemory(max_entries=max_entries, ttl_s=ttl_s, clock=clock), clock


def test_put_then_get_and_unknown_key_misses():
    mem, _ = make()
    mem.put("a", {"x": 1})
    assert mem.get("a") == {"x": 1}
    assert mem.get("zzz") is None


def test_entry_expires_after_ttl_from_last_use():
    mem, clock = make(ttl_s=10)
    mem.put("a", {"x": 1})
    clock.now = 9
    assert mem.get("a") == {"x": 1}  # use at t=9 renews the limit to t=19
    clock.now = 18
    assert mem.get("a") == {"x": 1}
    clock.now = 40
    assert mem.get("a") is None


def test_least_recently_used_entry_is_evicted_first():
    mem, _ = make(max_entries=2)
    mem.put("a", {"n": 1})
    mem.put("b", {"n": 2})
    mem.get("a")  # a is now the most recently used
    mem.put("c", {"n": 3})
    assert mem.get("b") is None
    assert mem.get("a") == {"n": 1} and mem.get("c") == {"n": 3}


def test_single_entry_capacity():
    mem, _ = make(max_entries=1)
    mem.put("a", {"n": 1})
    mem.put("b", {"n": 2})
    assert mem.get("a") is None and mem.get("b") == {"n": 2}


def test_stored_value_is_a_copy_in_and_out():
    mem, _ = make()
    value = {"ids": ["a"]}
    mem.put("k", value)
    value["ids"].append("injected")
    got = mem.get("k")
    got["ids"].append("also injected")
    assert mem.get("k") == {"ids": ["a"]}


def test_threads_can_write_and_read_without_errors():
    mem, _ = make(max_entries=50)
    errors = []

    def work(i):
        try:
            for j in range(200):
                mem.put(f"{i}-{j}", {"n": j})
                mem.get(f"{i}-{j - 1}")
        except Exception as exc:  # noqa: BLE001 - the test only needs to know that nothing raised
            errors.append(exc)

    threads = [threading.Thread(target=work, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert len(mem._items) <= 50  # the size limit held under concurrent writes


def test_null_memory_always_misses():
    mem = NullTurnMemory()
    mem.put("a", {"x": 1})
    assert mem.get("a") is None


def test_backend_is_chosen_by_setting_and_defaults_to_off():
    # _env_file=None: the developer's local .env turns memory on and must not change this test
    assert isinstance(build_turn_memory(MemorySettings(_env_file=None)), NullTurnMemory)
    on = MemorySettings(_env_file=None, MEMORY_BACKEND="inmemory", MEMORY_MAX_ENTRIES=5, MEMORY_TTL_S=60)
    assert isinstance(build_turn_memory(on), InMemoryTurnMemory)


def test_settings_read_env_and_reject_bad_values(monkeypatch):
    monkeypatch.setenv("MEMORY_KEEP_TURNS", "5")
    assert MemorySettings(_env_file=None).keep_turns == 5
    monkeypatch.setenv("MEMORY_TTL_S", "0")
    with pytest.raises(ValidationError):
        MemorySettings(_env_file=None)
