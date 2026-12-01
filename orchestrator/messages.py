"""User-facing fixed texts (English only)."""
from __future__ import annotations


def clarify_jurisdiction(options: list[str]) -> str:
    shown = ", ".join(options[:12]) + (" ..." if len(options) > 12 else "")
    return f"This standard exists in several jurisdictions. Which one do you mean? Options: {shown}"


def not_found() -> str:
    return "I could not find that in the knowledge graph. Please give a standard code or a more specific topic."


def unsupported() -> str:
    return "I currently support prerequisite questions only (what must be learned first)."


def guidance() -> str:
    """Fixed note after a small-talk reply: what the assistant can actually do."""
    return ("I can help with prerequisite questions: ask what students should learn before a standard code "
            "(for example 5.NF.B.5), a math topic or a lesson, and add the state (for example Texas or Multi-State) if you know it.")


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


def refused() -> str:
    return "I could not produce an answer that is verifiable against the graph, so I will not answer."


def unavailable() -> str:
    return "The model or database is temporarily unavailable. Please try again shortly."


def timed_out() -> str:
    return "This took too long and was stopped. Please try again with a more specific question."
