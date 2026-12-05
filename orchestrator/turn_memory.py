"""What the pipeline remembers between two turns, as ids only. Pure functions over a `TurnMemory`.

Why a hash: the API is stateless and a client can send any "assistant" text, so ids are never read from messages.
The memory key is a hash of the earlier user turns plus the reply the server itself produced; only the server can
have stored something under it, and another user's conversation hashes differently. A miss is always safe: the run
then takes the normal path.
"""
from __future__ import annotations

import hashlib
import json
import logging
import unicodedata

from common.protocols import TurnMemory
from common.settings import MemorySettings
from orchestrator import layout, synthesize
from orchestrator.state import FollowupAction, FurtherItem, Recalled, State, Status, TurnIds

logger = logging.getLogger("lcrag.memory")


def _norm(text: str) -> str:
    """Chat UIs may change line endings or trim spaces; none of that may change the key."""
    return unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n").strip()


def _visible(reply: str) -> str:
    """The reply up to the folded "Details and sources" block (orchestrator/layout.py): the key must not depend on how
    the chat client stores or re-sends that block (rag review 2026-12-05: entities, re-serialised <details>)."""
    cut = reply.find("<details><summary>" + layout.SUMMARY + " (")
    folded = reply.find(layout.FOLD_OPEN)
    ends = [i for i in (cut, folded) if i >= 0]
    return reply[:min(ends)] if ends else reply


def _key(user_turns: list[str], assistant: str) -> str:
    payload = json.dumps([[_norm(u) for u in user_turns], _norm(_visible(assistant))], ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write_key(msgs: list[dict[str, str]], reply: str) -> str:
    """Key under which this turn's ids are saved: every user turn so far, plus the reply being sent."""
    return _key([m["content"] for m in msgs if m.get("role") == "user"], reply)


def read_key(msgs: list[dict[str, str]]) -> str | None:
    """Key to look up for a new request: the user turns before the last assistant turn, plus that turn."""
    last = max((i for i, m in enumerate(msgs) if m.get("role") == "assistant"), default=-1)
    if last < 0:
        return None
    return _key([m["content"] for m in msgs[:last] if m.get("role") == "user"], msgs[last]["content"])


def record_turn(state: State, cfg: MemorySettings) -> TurnIds | None:
    """Ids from a finished turn. Only verified answers are remembered."""
    # clarify, chat, refused and empty turns leave nothing behind: there is nothing safe to build on
    if state.status is not Status.ANSWERED or state.target is None:
        return None
    # refs: only the numbers the verified reply actually cited, so "[n]" in a follow-up means what the teacher saw
    cited = set(state.citations)
    # indirect prerequisites (written by code under "Further back"), kept with their distance for "N steps back"
    far = [FurtherItem(id=e.node.id, distance=e.distance, ref=e.ref) for e in state.evidence
           if synthesize.is_indirect(e) and e.distance is not None]
    return TurnIds(
        target_id=state.target.id,
        refs={e.ref: e.node.id for e in state.evidence if e.node.id in cited},
        further_back=far[: cfg.max_further_back],
    )


def compact(turns: list[TurnIds], cfg: MemorySettings) -> list[TurnIds]:
    """Keeps memory small without any model: merge repeated targets (newest wins), keep the newest turns in full,
    shrink older ones to their target id, and cap how many older ones are kept."""
    # merge: walking from the newest turn, a target seen before means an older duplicate, which is dropped
    seen: set[str] = set()
    newest_first: list[TurnIds] = []
    for t in reversed(turns):
        if t.target_id not in seen:
            seen.add(t.target_id)
            newest_first.append(t)
    # the newest turns keep their refs and a capped "further back" list
    full = [t.model_copy(update={"further_back": t.further_back[: cfg.max_further_back]})
            for t in newest_first[: cfg.keep_turns]]
    # older turns shrink to a target id, and only the nearest few are kept at all
    old = [TurnIds(target_id=t.target_id) for t in newest_first[cfg.keep_turns:]][: cfg.max_old_targets]
    # oldest first again, the order the rest of the code expects
    return list(reversed([*full, *old]))


def recall(memory: TurnMemory, msgs: list[dict[str, str]]) -> Recalled | None:
    """What memory knows about this conversation, or None (never raises)."""
    try:
        key = read_key(msgs)  # inside the guard: a message without "content" is a miss, not a crash
        if key is None:
            return None
        stored = memory.get(key)
        return Recalled.model_validate(stored) if stored else None
    except Exception as exc:  # noqa: BLE001 - a backend error or a corrupt value is just a miss
        logger.error("memory read failed: %s", type(exc).__name__)
        return None


def remember(memory: TurnMemory, msgs: list[dict[str, str]], state: State, cfg: MemorySettings,
             recalled: Recalled | None = None) -> None:
    """Saves this turn under the key the next request will compute (never raises)."""
    try:
        if not state.reply:
            return
        earlier = recalled.turns if recalled else []
        followup = state.followup
        turn = record_turn(state, cfg)
        if turn is not None and followup is not None and followup.action is not FollowupAction.NONE:
            # a follow-up (explain / further back) is not a new answer: the original answer and its numbering
            # stay current, so "and what is [3]?" still works afterwards and nothing is merged away
            turns = earlier
        elif turn is not None:
            turns = compact([*earlier, turn], cfg)
        elif earlier:
            # clarify, small talk, not found or refused: nothing new to learn, but the chain must survive the
            # extra turn, otherwise the next request hashes this reply, misses, and loses the conversation
            turns = earlier
        else:
            return
        memory.put(write_key(msgs, state.reply), Recalled(turns=turns).model_dump(mode="json"))
    except Exception as exc:  # noqa: BLE001 - memory must never break an answer
        logger.error("memory write failed: %s", type(exc).__name__)
