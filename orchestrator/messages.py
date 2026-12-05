"""User-facing fixed texts (English only)."""
from __future__ import annotations

import re
from collections.abc import Sequence


def clarify_jurisdiction(options: list[str]) -> str:
    shown = ", ".join(options[:12]) + (" ..." if len(options) > 12 else "")
    return f"This standard exists in several jurisdictions. Which one do you mean? Options: {shown}"


def not_found() -> str:
    return "I could not find that in the knowledge graph. Please give a standard code or a more specific topic."


def unsupported() -> str:
    return "I currently support prerequisite questions only (what must be learned first)."


def guidance() -> str:
    """Fixed note after a small-talk reply: what the assistant can actually do (student data and standards)."""
    return ("I'm here to help teachers make sense of their student data and the standards behind it. You can ask me:\n"
            "- How a class is doing, standard by standard (for example: How is Algebra 1 (3) with Smith0010 doing?)\n"
            "- How one student is progressing over the marking periods (for example: How is Jane0003 Doe0003 doing?)\n"
            "- What to reteach or review (for example: What should I reteach in Algebra 1 (3) with Smith0010?)\n"
            "- What students should learn before a standard, topic or lesson (for example: What should students "
            "know before 8.EE.C.8?). Add the state, such as Texas or Multi-State, if you know it.\n"
            "Answers use only the student data and standards on record, and every answer lists its sources.")


_SAFE_TOPIC = re.compile(r"[A-Za-z0-9 '\-/]{1,60}")


def not_in_jurisdiction(concept: str | None, jurisdiction: str, others: list[str],
                        suggestions: Sequence[str] = ()) -> str:
    """The topic exists only in other jurisdictions. This reply skips Verify, so the model's concept is quoted only
    when it is plain words; anything else becomes "that topic"."""
    topic = f'"{concept}"' if concept and _SAFE_TOPIC.fullmatch(concept) else "that topic"
    names = [o for o in others if _SAFE_TOPIC.fullmatch(o)]  # graph text: plain words only, whatever the caller passed
    where = f" It appears in {', '.join(names)}." if names else ""
    reply = (f"I could not find {topic} in the {jurisdiction} standards.{where} "
             f"Name {'one of those' if names else 'another jurisdiction'}, or ask about a specific {jurisdiction} standard code or a related topic.")
    if not suggestions:
        return reply
    # numbers are plain "1." lines, never [n]: [n] is how answers cite sources and how follow-ups point at them
    listed = "\n".join(f"{i}. {line}" for i, line in enumerate(suggestions, start=1))
    return (f"{reply}\n\nClosest items I found (for {jurisdiction} or not specific to a state):\n{listed}\n\n"
            "To use one, ask again with its code or full title and the state.")


def no_prerequisites(ref: int, title: str | None = None) -> str:
    what = f"{title} [{ref}]" if title else f"[{ref}]"
    return f"No prerequisites are recorded in the graph for {what}, and no aligned standard has any either."


def aligned_note(target_ref: int, aligned_ref: int) -> str:
    return (f"No prerequisites are recorded for [{target_ref}] itself, so these come from its aligned standard "
            f"[{aligned_ref}].")


def further_back_header() -> str:
    return "Further back (indirect; check these only if the above is shaky):"


def steps_back(distance: int | None) -> str:
    return f"{distance} steps back"


def go_further(name: str, *, lesson: bool) -> str:
    """Suggests only a question the pipeline can actually answer."""
    ask = f'What should students know before the lesson "{name}"?' if lesson else f"What should students learn before {name}?"
    return f"To look one step further back, you can ask: {ask}"


def followup_unknown_ref(available: list[int]) -> str:
    """The follow-up named an item the last answer did not have."""
    if not available:
        return "I can't tell which item you mean. Ask about a specific standard or lesson."
    shown = ", ".join(f"[{n}]" for n in sorted(available))
    return f'I can\'t tell which item you mean. The last answer has the items {shown}; for example, ask "What is [2]?"'


def followup_nothing_further() -> str:
    return "There is nothing further back to show from the earlier answers. Ask about a specific standard or lesson instead."


def further_back_intro(title: str, ref: int = 1) -> str:
    return f"Here is what comes further back before {title} [{ref}]."


def no_detail(title: str, ref: int = 1) -> str:
    return f"{title} [{ref}] is in the graph, but the graph has no description or lesson detail for it."


def refused() -> str:
    return "I could not produce an answer that is verifiable against the graph, so I will not answer."


def unavailable() -> str:
    return "The model or database is temporarily unavailable. Please try again shortly."


def timed_out() -> str:
    return "This took too long and was stopped. Please try again with a more specific question."
