"""User-facing fixed texts (English only)."""
from __future__ import annotations

import re
from collections.abc import Sequence


def clarify_jurisdiction(options: list[str]) -> str:
    # Multi-State first when it is a choice: it answers most Common Core codes in one step (branding review B3)
    ordered = [o for o in options if o == "Multi-State"] + [o for o in options if o != "Multi-State"]
    shown = ", ".join(ordered[:12]) + (" ..." if len(ordered) > 12 else "")
    # also asked for a topic with no code (resolve.py), so the wording never says "code"
    return f"This appears in several states' standards. Which set do you mean? Options: {shown}"


def not_found() -> str:
    # also used when a code is missing from the named state, so no example code here
    return "I couldn't find that in the standards on record. Check the code and the state, or try a more specific topic."


def unsupported() -> str:
    return ("I can't help with that one. I answer questions about your classes and students (how a class or student "
            "is doing, what to reteach) and about standards and what comes before them.")


def guidance() -> str:
    """Fixed note after a small-talk reply: what the assistant can actually do (student data and standards)."""
    return ("I'm here to help teachers make sense of their student data and the standards behind it. You can ask me:\n"
            "- How a class is doing, standard by standard (for example: How is Algebra 1 (3) with Smith0010 doing?)\n"
            "- How one student is progressing over the marking periods (for example: How is Jane0241 Doe0241 doing?)\n"
            "- What to reteach or review (for example: What should I reteach in Algebra 1 (3) with Smith0010?)\n"
            "- What students should learn before a standard, topic or lesson (for example: What should students "
            "know before 8.EE.C.8 in Multi-State?). Add the state, such as Texas or Multi-State, if you know it.\n"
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
    return f"No prerequisites are on record for {what}, or for any standard aligned with it."


def aligned_note(target_ref: int, aligned_ref: int) -> str:
    return (f"No prerequisites are recorded for [{target_ref}] itself, so these come from its aligned standard "
            f"[{aligned_ref}].")


def further_back_header() -> str:
    return "Further back (indirect; worth a look if students struggle with the ones above):"


def steps_back(distance: int | None) -> str:
    return f"{distance} steps back"


GO_FURTHER = "To look one step further back, you can ask:"  # orchestrator/next_step.py finds the line by this


def go_further(name: str, *, lesson: bool) -> str:
    """Suggests only a question the pipeline can actually answer."""
    ask = f'What should students know before the lesson "{name}"?' if lesson else f"What should students learn before {name}?"
    return f"{GO_FURTHER} {ask}"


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
    return f"{title} [{ref}] is on record, but there is no description or lesson detail for it."


def refused() -> str:
    # also used on the student path (orchestrator/student/fetch.py), so it names no question type
    return "I couldn't write an answer I can check against the records, so I won't guess. Asking again usually works."


def unavailable() -> str:
    # also used when only the student data is down, so it does not say the whole assistant is down
    return "Something I need is temporarily unavailable. Try again in a minute."


def timed_out() -> str:
    return "This took too long and was stopped. Please try again with a more specific question."


# --- charts (charts/chart-build-plan.md, section 5): fixed texts; no "<", ">" or backticks (markdown would swallow them)
CHART_CAPTION = "Students by mastery band:"
CHART_ONLY_CLASS = ("Pie charts are drawn for class questions only. Name the class and its teacher in the same "
                    "question as the pie chart request.")
CHART_ONLY_PIES = "Only pie charts of mastery bands are available for now, so this answer has no chart."
CHART_CAPPED = "The first {n} standards are drawn. The rest are in the table below."
CHART_NO_CITED_STANDARD = ("No pie chart: this answer does not cite a standard. Ask about a standard in this class, "
                          "or name one in the question.")
CHART_FAILED = "The chart could not be drawn. The numbers are in the table below."
_CHART_CODE = re.compile(r"[^A-Za-z0-9 .()\-]")


def chart_no_standard(code: str) -> str:
    """The question named a standard the class has no reportable row for; the code is user text, so it is cut to plain characters."""
    shown = " ".join(_CHART_CODE.sub("", code).split())[:40] or "that standard"
    return f"No pie chart for {shown}: this class has no reportable data on that standard."
