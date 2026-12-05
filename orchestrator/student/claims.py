"""Claim check: a number copied from the evidence must also keep its meaning (claim-wording-plan.md step 2).

Code only, no model. Runs per sentence after verify_student's number checks, using the roles, bands and change that
evidence.py records next to each fact. Five misreadings: a score read as a share of students, a band word next to a
score that is not its band, a band count that is not that band's count, a comparative in front of a copied percent,
and a trend direction claim that contradicts the row.

Direction claims (claim-check-gaps-plan.md): a negated claim ("did not drop", "has not improved") allows the other
two changes; "unchanged" / "stayed the same" claims no change; a claim with a named snapshot ("since MP2",
"between MP1 and MP2", "at MP2") is compared with that step, otherwise with the first -> latest change.

Limits (kept narrow on purpose, so true sentences keep the model text): only fixed phrasings are recognised;
interpretation sentences ("the class struggles most") are not checked.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import Decimal
from typing import NamedTuple

from orchestrator.student.models import StudentRow

# a code or code-like token (A.REI.B.3, HS-ETS1-2, 5.NF.B.5, 6.1.12.GEOGI.12.A); verify.py uses the same pattern
CODE = re.compile(r"(?<![\w.\-])(?=[\w.\-]*[A-Za-z])(?=[\w.\-]*\d)[A-Za-z0-9]+(?:[.\-][A-Za-z0-9]+)+(?![\w\-]|\.\w)")
_I = re.IGNORECASE
_PCT = r"(\d+(?:\.\d+)?%)"
_WHO = r"(?:students|class|learners|pupils|them|group|section)\b"
_OF_WHO = r"of\s+(?:the\s+|all\s+(?:the\s+)?|her\s+|his\s+|their\s+|its\s+)?(?:\d+\s+)?" + _WHO
_NOT_A_SHARE = r"(?!\s*(?:cut-?off|line|threshold|band|level|mark)\b)"   # "80.0% mastered cut-off" is the band rule
# "the share of students who mastered": allowed only for the number the row gives that role ("78.3% of students
# mastered (18 of 23)"); the class average is not that share
_MASTERED_SHARE = [re.compile(p, _I) for p in (
    _PCT + r"\s+(?:" + _OF_WHO + r"\s+)?(?:students?\s+)?(?:have\s+|has\s+|had\s+)?(?:mastered|reached\s+mastery)\b"
    + _NOT_A_SHARE,
    r"\bmastery\s+(?:rate|level)s?\s+(?:of\s+|at\s+|is\s+|was\s+)?" + _PCT,
    r"\bmastered\s+by\s+(?:only\s+|just\s+)?" + _PCT,
)]
# a share of students is allowed only where the row says so (questions: "66.7% of students fully right")
_SHARE = [re.compile(p, _I) for p in (
    _PCT + r"\s+" + _OF_WHO,
    _PCT + r"\s+(?:got|answered|were)\s+(?:it\s+)?(?:fully\s+)?(?:right|correct)",
)]
_BAND_AFTER = re.compile(_PCT + r"\s*(?:\(\s*[\"“']?|,?\s+(?:which\s+is|and\s+is\s+marked\s+as|is\s+marked\s+as|"
                         r"marked\s+as|in\s+the)\s+[\"“']?|\s+[—–-]\s+)(mastered|near|not yet)\b", _I)
# the band word before the number, fixed forms only (gap 3a); pairing a number with the nearest band word would refuse
# true lists such as "18 mastered, 0 near, 5 not yet, average 78.3%"
_BAND = r"(mastered|near(?:\s+mastery)?|not\s+yet)(?![\w-])"     # "not yet mastered at 78.3%" is plain-English true
_AVG_OF = r"(?:an?\s+(?:class\s+)?(?:average|score)(?:\s+score)?\s+of\s+)?"
_BAND_BEFORE = [re.compile(p, _I) for p in (
    r"\bin\s+the\s+" + _BAND + r"\s+(?:range|band|zone|level|category)\s*,?\s+(?:at|with)\s+" + _AVG_OF + _PCT,
    r"\b(?:is|was|are|were|counts?\s+as)\s+(?:already\s+|still\s+|now\s+|clearly\s+|considered\s+)?" + _BAND
    + r"\s*,?\s+(?:at|with)\s+" + _AVG_OF + _PCT,
)]
_COUNT_BEFORE = re.compile(r"(?<![\w.\-])\d+\s+(?:students?\s+)?(?:who\s+|that\s+)?$", _I)
_BAND_PUTS = re.compile(_PCT + r"\s+(?:puts|places)\s+(?:it|her|him|them|the\s+class|" + CODE.pattern + r")\s+in\s+the\s+"
                        + _BAND, _I)
_BAND_COUNT = re.compile(r"(?<![\d.%])(?<!of\s)\b(\d+)\s+(?:students?\s+)?(?:are\s+|were\s+|is\s+|have\s+|has\s+)?"
                         r"(?:still\s+)?(?:in\s+the\s+)?(mastered|near|not yet)(?![\w-])", _I)
# falsification F3: a quoted band word ('5 students in the "mastered" band') is read as the bare word (check copy only)
_QUOTED_BAND = re.compile(r"[\"'\u2018\u2019\u201c\u201d]\s*(mastered|near|not\s+yet)\s*[\"'\u2018\u2019\u201c\u201d]", _I)
# ... and the band word before its count, fixed forms only, with nothing but an optional "on <code>" between them
# (python review F3: free text there tied a later count of another band or the class size to the band):
# "in the near band on X there are 7 students", "the mastered band on X has 18 students", "near band on X: 5 students"
# groups: band, code (optional), count
_GROUP = r"\s+(?:band|range|group|zone|level|category)\b(?:\s+(?:on|for|of)\s+(" + CODE.pattern + r"))?"
_BAND_FIRST_COUNT = [re.compile(p, _I) for p in (
    r"\b(mastered|near|not\s+yet)" + _GROUP + r"\s*,?\s+(?:now\s+|still\s+|currently\s+)?(?:there\s+(?:are|is|were|was)|"
    r"are|is|were|was|has|had|holds|contains|includes|shows|counts)\s+(\d+)\s+students?\b",
    r"\b(mastered|near|not\s+yet)" + _GROUP + r"\s*:\s*(\d+)\s+students?\b",
)]
# falsification F4: "most / few students <band>" must fit the named standard's band counts; most = more than half,
# few = less than half. Only with a band word: "most students struggle with X" stays unchecked (owner, F4-a)
# a code inside the quantifier check copy, where its dots are "_" (S_ID_B_6, 6_1_12_GEOGI_12_A)
_CODE_SLOT = r"\w*_\w*\d\w*"
_QUANTIFIER = re.compile(r"\b(most(?:\s+of\s+the)?|the\s+majority\s+of(?:\s+the)?|a\s+majority\s+of(?:\s+the)?|"
                         r"(?:nearly|almost|virtually)\s+all(?:\s+the)?|(?:only\s+)?a\s+few|few|very\s+few|"
                         r"a\s+minority\s+of(?:\s+the)?|hardly\s+any)(?:\s+(?:\d+\s+)?students\b|(?=\s+(?:on|in|for)\s+" + _CODE_SLOT + r"))"
                         r"([^.;,]{0,40}?)"
                         r"\b(near\s+or\s+(?:mastered|mastery)|mastered\s+or\s+near|not\s+yet|near|mastered|mastering|mastery|master)\b", _I)
_COMPARATIVE = re.compile(r"\b(above|below|over|under|more than|less than|higher than|lower than|at least|at most|"
                          r"close to|about|nearly|almost|around|roughly|approximately)\s+" + _PCT, _I)
# direction CLAIMS only: past or perfect verbs, "up/down N points", "a drop"; not advice ("needs to improve") or
# bare nouns ("need improvement"), which say nothing about the trend
_UP = (r"improved|increased|rose|risen|grew|grown|climbed|jumped|gained|went\s+up|gone\s+up|up\s+\d+(?:\.\d+)?\s+points|"
       r"improving|rising|increasing|growing|climbing|trend(?:ing|ed|s)?\s+up(?:ward)?|an?\s+upward\s+trend|"
       r"an?\s+(?:\w+\s+)?(?:increase|improvement|gain|rise)(?!\s+than)|(?:shown|showed|made)\s+(?:recent\s+|some\s+|strong\s+)?"
       r"(?:gains|improvement)")
_DOWN = (r"dropped|declined|decreased|fell|fallen|slipped|dipped|went\s+down|gone\s+down|down\s+\d+(?:\.\d+)?\s+points|"
         r"declining|dropping|falling|decreasing|slipping|(?:got|gotten|getting)\s+worse|worsened|worsening|regressed|"
         r"plummeted|trend(?:ing|ed|s)?\s+down(?:ward)?|an?\s+downward\s+trend|"
         r"an?\s+(?:\w+\s+)?(?:drop|decline|decrease|dip|fall)(?!\s+than)")
# "no change" claims; "is the same" is left out ("is the same standard")
_SAME = (r"unchanged|(?:stayed|stays|stay|remained|remains|remain|held|holds|hold)\s+(?:the\s+same|unchanged|flat)|"
         r"(?:was|were|is|are|has\s+been|have\s+been)\s+(?:unchanged|flat)|"
         r"(?:did|does|do|has|have|had)(?:\s+not|n't)\s+change[ds]?|no\s+change")
# "stable" / "steady" is looser: a change of up to STABLE_POINTS points still counts as stable (A.APR.B.3 54.5% -> 53.6%)
_STABLE = (r"(?:stayed|stays|stay|remained|remains|remain|held|holds|hold|was|were|is|are|has\s+been|have\s+been)\s+"
           r"(?:stable|steady)")
STABLE_POINTS = Decimal("2.0")
# "no improvement", "not a drop": a negated noun claims the opposite or no change (python review H1)
_NO_UP = r"(?:no|not\s+(?:an?|any)|without(?:\s+(?:an?|any))?)\s+(?:\w+\s+)?(?:improvements?|gains?|increases?|rises?)"
_NO_DOWN = r"(?:no|not\s+(?:an?|any)|without(?:\s+(?:an?|any))?)\s+(?:\w+\s+)?(?:drops?|declines?|decreases?|dips?|falls?)"
# base verbs say something about the trend only after a factual negation ("did not drop"); "needs to improve" and
# "should not fall behind" are advice
_BASE_UP = r"improve|increase|rise|grow|climb|go\s+up|gain"
_BASE_DOWN = r"drop|decline|decrease|fall|slip|dip|go\s+down"
_DIRECTION = re.compile(rf"\b(?:(?P<same>{_SAME})|(?P<stable>{_STABLE})|(?P<no_up>{_NO_UP})|(?P<no_down>{_NO_DOWN})|(?P<up>{_UP})|"
                        rf"(?P<down>{_DOWN})|(?P<base_up>{_BASE_UP})|(?P<base_down>{_BASE_DOWN}))\b", _I)
# the negation must sit right before the verb, with a fixed auxiliary: "has not improved", "didn't drop", "never rose";
# not "is not strong and improved" (python review C4) and not "has not only improved"
_NEGATION = re.compile(r"(?:\b(?:did|has|have|had|is|was|were|are)(?:\s+not|n't)|\bfailed\s+to|\bnever|"
                       r"\bno\s+longer)\s+(?:really\s+|yet\s+|actually\s+|been\s+)?$", _I)
_ALL = frozenset({"up", "down", "no change"})
# a claim whose subject is "it" / "her score" refers to the last code named before it in the sentence (round 2)
_PRONOUN = re.compile(r"\b(?:it|its\s+score|her\s+score|his\s+score|the\s+score|this\s+score)\s+"
                      r"(?:has\s+|have\s+|had\s+|is\s+|was\s+)?(?:also\s+|then\s+)?$", _I)
# "has not changed since the second marking period": an unreadable time phrase after a "no change" claim
_TIME_AFTER = re.compile(r"\s+(?:since|after|in|during|from)\s", _I)
# code-written note text such as "nothing new assessed ... since 2027-01-29" is not a time anchor for a claim
_NOTE_SPAN = re.compile(r"\b(?:nothing|no)\s+new\b[^.;,]*?\bsince\s+\d{4}-\d{2}-\d{2}", _I)    # never past a comma
# what may stand between a claim and its anchor: at most three plain words or "to/from/at N%", no comma (review C3)
_GAP = re.compile(r"(?:\s+(?:(?:to|from|at)\s+\d+(?:\.\d+)?%|(?!(?:with|without|no)\b)[A-Za-z]+)){0,3}\s+$", _I)
_CLAUSE = re.compile(r"\s+(?:but|while|whereas)\s+|,\s+and\s+|;", _I)   # "A [3] and B [7] rose" stays one clause
_UNLIKE = re.compile(r"\bunlike\s+" + CODE.pattern, _I)    # "Unlike F.BF.B.3, A.REI.A.2 improved": not about F.BF.B.3
_THRESHOLD = re.compile(r"\d+(?:\.\d+)?%")


def _code_of(row: StudentRow) -> set[str]:
    return set(CODE.findall(row.title.split(" — ")[0]))


def _roles(rows: Sequence[StudentRow], number: str) -> set[str]:
    return {role for r in rows for role in r.roles.get(number, [])}


def _named_scope(sentence: str, rows: Sequence[StudentRow], all_rows: Sequence[StudentRow]) -> list[StudentRow]:
    """The rows of the standards the sentence names; without a named code, the rows it may use (cited + subject)."""
    named = set(CODE.findall(sentence))
    return [r for r in all_rows if named & _code_of(r)] if named else list(rows)


def _share(sentence: str, rows: Sequence[StudentRow], all_rows: Sequence[StudentRow],
           thresholds: set[str]) -> str | None:
    mastered_scope = _named_scope(sentence, rows, all_rows)     # the share belongs to the standard that is named
    for pattern in _MASTERED_SHARE:
        for m in pattern.finditer(sentence):
            if m.group(1) not in thresholds and "share_mastered" not in _roles(mastered_scope, m.group(1)):
                return f"score read as a share of students who mastered: {m.group(0).strip()}"
    for pattern in _SHARE:
        for m in pattern.finditer(sentence):
            allowed = {"share_of_students", "share_mastered"}
            if m.group(1) not in thresholds and not allowed & _roles(rows, m.group(1)):
                return f"score read as a share of students: {m.group(0).strip()}"
    return None


def _band_word(sentence: str, all_rows: Sequence[StudentRow]) -> str | None:
    pairs = [(m.group(1), m.group(2)) for m in _BAND_AFTER.finditer(sentence)]
    pairs += [(m.group(1), m.group(2)) for m in _BAND_PUTS.finditer(sentence)]
    # "5 are not yet, with an average of 78.3%": the band word belongs to a count, not to the score (rag round 2)
    pairs += [(m.group(2), m.group(1)) for pattern in _BAND_BEFORE for m in pattern.finditer(sentence)
              if not _COUNT_BEFORE.search(sentence, 0, m.start())]
    for number, word in pairs:
        bands = {r.bands[number] for r in all_rows if number in r.bands}   # a band depends on the number only
        said = "not yet" if word.lower().startswith("not") else word.lower().split()[0]   # "near mastery" = near
        if bands and said not in bands:
            return f"band word does not match the score: {number} {word} (band {', '.join(sorted(bands))})"
    return None


def _band_count(sentence: str, rows: Sequence[StudentRow], all_rows: Sequence[StudentRow]) -> str | None:
    # the count belongs to the standard the sentence names, not to any row it happens to cite
    scope = _named_scope(sentence, rows, all_rows)
    counted = [r for r in scope if any(role.startswith("band_count:") for roles in r.roles.values() for role in roles)]
    if not counted:
        return None
    text = _QUOTED_BAND.sub(r"\1", sentence)
    pairs = [(m.group(1), m.group(2), counted) for m in _BAND_COUNT.finditer(text)]
    for pattern in _BAND_FIRST_COUNT:
        for m in pattern.finditer(text):
            # "the near band on A.REI.B.3 ...": the count must be that standard's, not any counted row's (review F3)
            named = [r for r in all_rows if m.group(2) in _standard_of(r)] if m.group(2) else counted
            pairs.append((m.group(3), m.group(1), named or counted))
    for number, band, scope_rows in pairs:
        band = " ".join(band.lower().split())
        if f"band_count:{band}" not in _roles(scope_rows, number):
            return f"band count does not match: {number} {band}"
    return None


_RELATIVE = re.compile(r"\s*(?:who|that|which|whose)\b", _I)
_Q_NEGATION = re.compile(r"\b(?:not(?!\s+yet)|\w+n't|lacks?|lacking|without|no\s+longer|never|fail(?:s|ed|ing)?\s+to|"
                         r"unable\s+to)\b", _I)
# what may stand next to one negation for "did not reach mastery" to be read as near + not yet; any other word
# ("did not struggle with ... mastery", "not only") leaves the sentence unread (python + rag review of decision 2)
_NEG_MASTERY_WORDS = frozenset(["have", "has", "had", "did", "do", "does", "are", "were", "is", "was", "can", "could", "be", "been", "still", "yet", "fully", "reach", "reached", "achieve", "achieved", "attain", "attained", "meet", "met", "show", "shown", "demonstrate", "demonstrated", "at", "of", "on", "in", "for", "the", "any", "to"])
_CODE_LIST_ONLY = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]|\b(?:and|or)\b|[\s,.;:()]", _I)
_EXCLUDED = re.compile(r"\b(?:unlike|except(?:\s+for)?|other\s+than|apart\s+from|besides)\s+" + CODE.pattern, _I)
# "..., but most on A.REI.B.3 did not [3].": a quantifier with only a negated auxiliary, read with the band before it
_REFS_TEXT = r"\[\d+(?:\s*,\s*\d+)*\]"
_SLOT_REFS = _CODE_SLOT + r"(?:\s*" + _REFS_TEXT + r")*"
_ELLIPSIS = re.compile(r"\s*(?:most|the\s+majority)\s+(?:students\s+)?(?:on|in|for|with)\s+" + _SLOT_REFS
                       + r"(?:(?:\s*,\s*|\s+and\s+)" + _SLOT_REFS + r")*\s+(?:did|do|does|have|has|had)(?:\s+not|n't)"
                       r"(?:\s+(?:yet\s+)?(?:mastered|master|reached\s+mastery|reach\s+mastery)(?:\s+it)?)?\s*"
                       r"(?:" + _REFS_TEXT + r"\s*)*[.,]?\s*$", _I)
_NEAR_MASTERY = re.compile(r"\b(?:close\s+to|approaching|working\s+towards?|almost\s+at|nearing)\s*$", _I)


def _band_counts(row: StudentRow) -> dict[str, int]:
    return {role.split(":", 1)[1]: int(n) for n, roles in row.roles.items() for role in roles
            if role.startswith("band_count:") and n.isdigit()}


def _parts(text: str) -> list[tuple[int, int]]:
    """Spans of the clauses of a sentence for the quantifier scope (owner decision 3). A part that holds nothing but codes,
    citations and punctuation ("..., and A.SSE.A.1 [8]") belongs to the part before it (planner review: not
    _value_clauses, whose list rule would join "..., while A.REI.B.3 needs work" to the claim before it)."""
    spans: list[tuple[int, int]] = []
    start = 0
    for m in [*_CLAUSE.finditer(text), None]:
        end = m.start() if m else len(text)
        piece = text[start:end]
        if spans and not _CODE_LIST_ONLY.sub("", CODE.sub("", piece)).strip():
            spans[-1] = (spans[-1][0], end)
        else:
            spans.append((start, end))
        start = m.end() if m else len(text)
    return spans


def _scope_codes(sentence: str, start: int, end: int) -> set[str]:
    """The codes a claim in sentence[start:end] is about: not those after "unlike / except / other than" (planner)."""
    part = _EXCLUDED.sub(" ", sentence[start:end])
    return set(CODE.findall(part))


def _quantifier(sentence: str, rows: Sequence[StudentRow], all_rows: Sequence[StudentRow]) -> str | None:
    # a code between quantifier and band ("most students on A.REI.B.3 have mastered it") must not end the gap at its
    # dots (rag review of F4); the codes themselves are read from the original sentence (same positions)
    text = CODE.sub(lambda c: c.group(0).replace(".", "_"), sentence)
    spans = _parts(sentence)      # same positions as text
    last_band: tuple[str, ...] | None = None
    for start, end in spans:
        claims_here: list[Quantified] = []
        for m in _QUANTIFIER.finditer(text, start, end):
            word, between = m.group(1).lower(), m.group(2).lower()
            if _RELATIVE.match(between):             # "most students who ...": a relative clause, not a share claim
                continue
            band = _band_of(m.group(3).lower(), between)
            if band is not None:
                many = not any(w in word for w in ("few", "minority", "hardly"))
                claims_here.append(Quantified(m.group(0).strip(), band, many))
                last_band = band
        # "..., but most on A.REI.B.3 did not": the band of the claim before it, negated (rag review example)
        e = _ELLIPSIS.match(text, start, end)
        if e and last_band == ("mastered",):
            claims_here.append(Quantified(e.group(0).strip(), ("near", "not yet"), True))
        if not claims_here:
            continue
        codes = _scope_codes(sentence, start, end)
        scope = [r for r in all_rows if codes & _code_of(r)] if codes else _named_scope(_EXCLUDED.sub(" ", sentence),
                                                                                        rows, all_rows)
        counted = [c for c in map(_band_counts, scope) if c]
        for said, band, many in claims_here:
            # owner decision 3 (b), 2026-12-05: true for EVERY standard the clause names, not just one
            if not all((sum(c.get(b, 0) for b in band) * 2 > sum(c.values())) == many for c in counted):
                return f"quantifier does not fit the band counts: {said}"
    return None


def _band_of(word: str, between: str) -> tuple[str, ...] | None:
    """The bands a quantifier claim counts, or None when it is not read. Only the matched band word decides (a band
    word inside a "who were near" clause does not); "close to / working toward mastery" is near. A negated mastery
    word ("did not reach mastery", "have not mastered", "lack mastery") counts near + not yet (owner decision 2,
    2026-12-05); a negated near or not yet ("not near mastery") stays unread."""
    negations = _Q_NEGATION.findall(between)
    negated = bool(negations)
    if " or " in word:                           # "near or mastered": both bands
        return None if negated else ("near", "mastered")
    if word.startswith("not"):
        return None if negated else ("not yet",)
    if word == "near" or _NEAR_MASTERY.search(between):
        return None if negated else ("near",)
    if not negated:
        return ("mastered",)
    rest = _Q_NEGATION.sub(" ", between).split()
    plain = all(w in _NEG_MASTERY_WORDS or ("_" in w and any(c.isdigit() for c in w)) for w in rest)  # S_ID_B_6
    return ("near", "not yet") if len(negations) == 1 and plain else None


def _comparative(sentence: str, thresholds: set[str]) -> str | None:
    for m in _COMPARATIVE.finditer(sentence):
        if m.group(2) not in thresholds:    # "below the 80.0% line" restates the band rule
            return f"comparative before a copied number: {m.group(1)} {m.group(2)}"
    return None


class Quantified(NamedTuple):
    said: str                      # as written
    bands: tuple[str, ...]         # the bands counted
    many: bool                     # "most" (True) or "few" (False)


class Anchor(NamedTuple):
    kind: str                      # "since", "at" or "pair"
    names: tuple[str, ...]         # snapshot names from the data


class Claim(NamedTuple):
    pos: int
    allowed: frozenset[str]        # the recorded changes that make the claim true
    text: str                      # as written, negation included
    anchor: Anchor | None          # the step the claim names; None = first -> latest
    pronoun: bool = False          # subject is "it" / "her score": about the last code named before it
    slack: Decimal = Decimal(0)    # "stable": a change this small still counts as no change


class Anchors(NamedTuple):
    patterns: list[tuple[str, re.Pattern[str]]]
    names: dict[str, str]          # alias as written (lower case) -> snapshot name


def _anchor_patterns(all_rows: Sequence[StudentRow]) -> Anchors:
    """Snapshot names as a sentence may write them: the full name ("2026-27 MP2"), its last word when that has a
    digit and belongs to one snapshot only ("MP2"), or its date ("2027-01-29"). Names come from the data."""
    names: dict[str, str] = {}
    short: dict[str, set[str]] = {}
    for r in all_rows:
        for p in r.points:
            names[p.name.lower()] = p.name
            names[p.date] = p.name
            last = p.name.split()[-1]
            if any(c.isdigit() for c in last):
                short.setdefault(last.lower(), set()).add(p.name)
    names.update({k: next(iter(v)) for k, v in short.items() if len(v) == 1 and k not in names})
    if not names:
        return Anchors([], {})
    snap = "(" + "|".join(re.escape(n).replace("\\ ", r"\s+") for n in sorted(names, key=len, reverse=True)) + r")(?![\w-])"
    the, pct = r"(?:the\s+)?", r"\d+(?:\.\d+)?%"
    return Anchors([
        ("pair", re.compile(rf"\bfrom\s+{pct}\s+(?:at|in|by)\s+{the}{snap}\s+to\s+{pct}\s+(?:at|in|by)\s+{the}{snap}", _I)),
        ("pair", re.compile(rf"\b(?:between|from)\s+{the}{snap}\s+(?:and|to)\s+{the}{snap}", _I)),
        ("since", re.compile(rf"\b(?:since|after|from)\s+{the}{snap}", _I)),
        ("at", re.compile(rf"\b(?:at|by|in|during)\s+{the}{snap}", _I)),
    ], names)


def _anchors(clause: str, anchors: Anchors) -> list[tuple[int, Anchor]]:
    found: list[tuple[int, int, Anchor]] = []
    for kind, pattern in anchors.patterns:
        for m in pattern.finditer(clause):
            if any(s < m.end() and m.start() < e for s, e, _ in found):     # "from MP1 to MP2" is one pair
                continue
            found.append((m.start(), m.end(), Anchor(kind, tuple(anchors.names[" ".join(g.lower().split())] for g in m.groups()))))
    return sorted(((s, a) for s, _, a in found), key=lambda x: x[0])


def _diff(row: StudentRow, a: int, b: int) -> Decimal:
    return Decimal(row.points[b].score.rstrip("%")) - Decimal(row.points[a].score.rstrip("%"))


def _change(row: StudentRow, a: int, b: int) -> str:
    diff = _diff(row, a, b)
    return "up" if diff > 0 else "down" if diff < 0 else "no change"


def _step_points(row: StudentRow, anchor: Anchor | None) -> tuple[int, int] | None:
    """The (from, to) snapshot positions of the step a claim names; the whole range when it cannot be read."""
    names = [p.name for p in row.points]
    if len(names) < 2:
        return None
    whole = (0, len(names) - 1)
    if anchor is None or any(n not in names for n in anchor.names):
        return whole
    idx = [names.index(n) for n in anchor.names]
    a, b = {"since": (idx[0], len(names) - 1), "at": (idx[0] - 1, idx[0]), "pair": (min(idx), max(idx))}[anchor.kind]
    if a < 0 or a >= b or (anchor.kind == "at" and b == len(names) - 1):
        return whole
    return a, b


def _step_change(row: StudentRow, anchor: Anchor | None) -> str | None:
    """The recorded change for the step a claim names. A step that cannot be read (a snapshot the row lacks, the first
    snapshot with "at", the latest with "since" or "at", a pair naming one snapshot twice) means the whole change:
    the check is never skipped (python review C2)."""
    ab = _step_points(row, anchor)
    return _change(row, *ab) if ab else row.change


def _mismatch(code: str, claim: Claim, trends: dict[str, list[StudentRow]]) -> str | None:
    rows = trends.get(code, [])
    if claim.slack:                                    # "stable": small moves count as no change
        rows = [r for r in rows if not ((ab := _step_points(r, claim.anchor))
                                        and abs(_diff(r, *ab)) <= claim.slack)]
    changes = {c for r in rows if (c := _step_change(r, claim.anchor)) is not None}
    if changes and not changes & claim.allowed:
        a = claim.anchor
        step = f" ({a.kind} {' -> '.join(a.names)})" if a else ""
        return f"direction does not match the trend: {code} {claim.text}{step} (recorded {', '.join(sorted(changes))})"
    return None


def _claims(clause: str, anchors: Anchors) -> list[Claim]:
    """Direction claims in one clause. An anchor counts only right after its claim ("dropped since 2026-27 MP2",
    "rose from 37.5% at MP1 to 36.4% at MP2"); anything further away describes something else."""
    marks = _anchors(clause, anchors) if anchors.patterns else []
    out: list[Claim] = []
    for m in _DIRECTION.finditer(clause):
        kind = m.lastgroup or ""
        neg = _NEGATION.search(clause, 0, m.start())
        if kind.startswith("base_") and not neg:
            continue                                  # "needs to improve": advice, not a claim
        allowed = {"same": frozenset({"no change"}), "stable": frozenset({"no change"}), "no_up": _ALL - {"up"}, "no_down": _ALL - {"down"}}.get(
            kind, frozenset({"up"} if kind.endswith("up") else {"down"}))
        if neg:                                       # "has not improved", "did not stay the same"
            allowed = _ALL - allowed
        anchor = next((a for s, a in marks if s >= m.end() and _GAP.fullmatch(clause[m.end():s] or " ")), None)
        if anchor is None and kind == "same" and _TIME_AFTER.match(clause, m.end()):
            continue      # "unchanged since the second marking period": a step we cannot read; "no change" hides nothing
        start = neg.start() if neg else m.start()
        slack = STABLE_POINTS if kind == "stable" and not neg else Decimal(0)
        out.append(Claim(m.start(), allowed, clause[start:m.end()], anchor, bool(_PRONOUN.search(clause, 0, start)),
                         slack))
    return out


def _direction(sentence: str, trends: dict[str, list[StudentRow]], removed: Sequence[str],
               anchors: Anchors) -> str | None:
    """Per clause: a direction claim must match every code named since the previous claim ("F.BF.B.3 has dropped");
    a claim with no code before it applies to the next code ("improved on 6.1.12.GEOGI.12.A")."""
    for text in removed:       # copied descriptions and notes ("...increasing or decreasing") are not claims
        sentence = sentence.replace(text, " ")
    sentence = _UNLIKE.sub(" ", _NOTE_SPAN.sub(" ", sentence))
    last_code: str | None = None
    for clause in _CLAUSE.split(sentence):
        events: list[tuple[int, str | Claim]] = [(m.start(), m.group(0)) for m in CODE.finditer(clause)]
        events += [(c.pos, c) for c in _claims(clause, anchors)]
        pending: list[str] = []
        waiting: Claim | None = None
        for _, item in sorted(events, key=lambda e: e[0]):
            if isinstance(item, str):
                last_code = item
                if waiting:
                    if problem := _mismatch(item, waiting, trends):
                        return problem
                    waiting = None
                else:
                    pending.append(item)
                continue
            for code in pending:
                if problem := _mismatch(code, item, trends):
                    return problem
            waiting = None if pending else item
            pending = []
        # "her score improved on A.REI.A.2" is about the code after it; only a claim that is still waiting at the end
        # of its clause and whose subject is "it" / "her score" refers back to the code named before it
        if waiting and waiting.pronoun and last_code and (problem := _mismatch(last_code, waiting, trends)):
            return problem
    return None


_REFS = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
_EARLIER_NOTE = re.compile(r"(" + CODE.pattern + r") is the earlier code of (" + CODE.pattern + r")")
_ASIDE = re.compile(r"\bearlier\s+code\s+of\s+(?:the\s+standard\s+)?$", _I)
_REF_GROUP = re.compile(r"(?:\[\d+(?:\s*,\s*\d+)*\]\s*)+")
_ROW_NUMBER = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?%)|(?<![\w.])(\d+(?:\.\d+)?)\s+points\b", _I)


def _standard_of(row: StudentRow) -> set[str]:
    """The standard a row is about: its own code, or the code a question row is tagged with."""
    tags = {f.split(" ", 1)[1].strip() for f in row.facts if f.startswith("tagged ")}
    return tags or _code_of(row)


# a number written before its code: the last word before the code, and words that end the number's claim
_BAND_PAREN = re.compile(r"\(\s*(?:mastered|near|not\s+yet)\s*\)", _I)
_FILLER = frozenset({"the", "standard", "code"})
_LEADS = frozenset({"on", "for", "in", "across", "mastered", "mastering"})
_JOINS = frozenset({"and", "or", "but", "while", "whereas", "than", "versus", "vs", "against", "compared"})
_ENDS_IN_CODE = re.compile(CODE.pattern + r"(?:\s*\([^)]*\))?[\s,]*$")


def _value_clauses(sentence: str) -> list[str]:
    """Clauses for the attribution check: a list of codes with no number of its own joins the next part, so a list
    ("F.IF.B.4, A.CED.A.1, and F.LE.A.1 show 89.6%, 91.1% and 93.8%") keeps its codes with its numbers."""
    out: list[str] = []
    carry = ""
    for part in _CLAUSE.split(sentence):
        carry = f"{carry} {part}" if carry else part
        # "F.IF.B.4, A.CED.A.1" (a list that ends in a code) waits for its numbers; "F.BF.B.3 is the weakest" does not
        if _ROW_NUMBER.search(carry) or _REFS.search(carry) or not _ENDS_IN_CODE.search(carry):
            out.append(carry)
            carry = ""
    return [*out, carry] if carry else out


def _number_unit(clause: str, end: int, codes: list[tuple[int, str]]) -> int | None:
    """The unit of a number written before its code ("42.9% on F.BF.B.3", "95.8% of students mastered F.LE.A.1"): up
    to four plain words, no "and / but / than", the last a lead-in word. None: the number belongs to the unit it is in."""
    for i, (start, _) in enumerate(codes):
        if start >= end:
            # "33.3% (not yet) on the standard F.IF.C.7.B": a band in brackets and "the standard" do not count
            words = _BAND_PAREN.sub(" ", clause[end:start]).split()
            while words and words[-1].lower() in _FILLER:
                words.pop()
            if (0 < len(words) <= 4 and all(w.isalpha() for w in words) and words[-1].lower() in _LEADS
                    and not any(w.lower() in _JOINS for w in words)):
                return i
            return None
    return None


def _units(clause: str, codes: list[tuple[int, str]], thresholds: set[str],
           by_ref: dict[int, StudentRow]) -> tuple[dict[int, list[str]], dict[int, list[set[str]]]] | None:
    """Numbers and single-standard citations per unit (index into `codes`), or None when the clause cannot be read
    that way (owner F2-a: it keeps the any-code rule): a code with no number and no citation of its own (a list,
    "respectively", an aside such as "A.REI.3, the earlier code of A.REI.B.3, ..."), or two numbers before the
    first code ("from 89.6% to 93.8% across F.IF.B.4 and F.LE.A.1")."""
    def unit_at(pos: int) -> int:
        return max((i for i, (s, _) in enumerate(codes) if s <= pos), default=0)

    numbers: dict[int, list[str]] = {}
    cites: dict[int, list[set[str]]] = {}
    used: set[int] = set()
    groups = list(_REF_GROUP.finditer(clause))      # "[3][8]" and "[3, 8]" are one group
    before_first = 0
    for m in _ROW_NUMBER.finditer(clause):
        number = m.group(1) or m.group(2)
        if number in thresholds:
            continue
        before_first += m.start() < codes[0][0]
        unit = _number_unit(clause, m.end(), codes)
        if unit is None:
            unit = unit_at(m.start())
            # "... F.IF.C.7.B [2] and 42.9% xx F.BF.B.3 [4]": a number after its unit's citation with another code
            # still to come may be that code's; do not guess (rag review), keep the any-code rule
            later = [s for s, _ in codes if s > m.end()]
            if later and any(codes[unit][0] < g.start() < m.start() for g in groups) \
                    and not any(m.end() < g.start() < later[0] for g in groups):
                return None
        numbers.setdefault(unit, []).append(number)
        used.add(unit)
    for m in groups:
        unit = unit_at(m.start())
        used.add(unit)
        standards = [_standard_of(r) for n in re.findall(r"\d+", m.group(0)) if (r := by_ref.get(int(n))) and _standard_of(r)]
        # "A.REI.B.3 (87.7%) trails F.LE.A.1 (93.8%) [3][8]": a group citing rows of several standards is not tied to
        # one unit (planner review); the subject row has no standard and may be cited anywhere
        if standards and len(set().union(*standards)) == 1:
            cites.setdefault(unit, []).append(standards[0])
    # a code named again later ("..., for S.ID.B.6") is not a list item: it is read with its first unit (S2 rerun)
    if before_first > 1 or {codes[i][1] for i in used} != {c for _, c in codes}:
        return None
    # "A.REI.B.3 [3] and S.ID.B.6 [2] are at 87.7% and 78.3%": a code with no number while another has several is a
    # list (python review)
    if len(codes) > 1 and any(len(v) > 1 for v in numbers.values()) and len(numbers) < len({c for _, c in codes}):
        return None
    return numbers, cites


def _earlier_codes(notes: Sequence[str]) -> dict[str, set[str]]:
    """Code -> codes of the same standard, from the code-written note "A.REI.3 is the earlier code of A.REI.B.3"."""
    same: dict[str, set[str]] = {}
    for note in notes:
        for m in _EARLIER_NOTE.finditer(note):
            same.setdefault(m.group(1), set()).add(m.group(2))
            same.setdefault(m.group(2), set()).add(m.group(1))
    return same


def _attribution(sentence: str, all_rows: Sequence[StudentRow], thresholds: set[str],
                 removed: Sequence[str], same: dict[str, set[str]] | None = None) -> str | None:
    """A score, share or change in points must belong to a standard the clause names, and a cited question row must
    be tagged with one (rag review round 2,
    HIGH 1: "F.BF.B.3 has a latest score of 33.3% [2]" took F.IF.C.7.B's number).

    Falsification F2 (owner 2026-12-05): in a clause that reads as units (a code, then its own numbers and citations),
    a number must be that unit's standard's and a citation must point at a row of that standard. Otherwise
    (owner F2-a) any standard the clause names will do, as before."""
    for text in removed:                       # copied descriptions may hold digits
        sentence = sentence.replace(text, " ")
    by_ref = {r.ref: r for r in all_rows}
    before: set[str] = set()
    for clause in _value_clauses(sentence):
        codes = [(m.start(), m.group(0)) for m in CODE.finditer(clause)]
        # ", and Algebra 2 Quiz 2 (Unit 2), question 1 [5]": a list tail with no code of its own is about the codes of
        # the clause before it, for the question check (S2 rerun)
        named = {c for _, c in codes} or before
        before = named
        if not named:
            continue
        for m in _REFS.finditer(clause):
            for n in (int(x) for x in m.group(1).split(",")):
                row = by_ref.get(n)
                # a question of the earlier code belongs to the new code too (C3 rerun, class reteach run 7); only for
                # questions: numbers stay strict per code
                widened = named.union(*((same or {}).get(c, set()) for c in named))
                if row is not None and row.kind == "question" and not _standard_of(row) & widened:
                    return f"question of another standard: [{n}] is tagged {', '.join(sorted(_standard_of(row)))}"
        if not codes:
            continue
        # "A.REI.3, the earlier code of A.REI.B.3, has 70.8%": the aside's code is not a unit of its own (S2 rerun)
        codes = [c for c in codes if not _ASIDE.search(clause, 0, c[0])]
        units = _units(clause, codes, thresholds, by_ref) if codes else None
        if units is not None:
            numbers, cites = units
            for i, (_, code) in enumerate(codes):
                for std in cites.get(i, []):
                    if code not in std:
                        return f"citation of another standard: {code} cites a line of {', '.join(sorted(std))}"
                rows = [r for r in all_rows if code in _standard_of(r)]
                for number in numbers.get(i, []):
                    if rows and not any(number in r.roles or number in r.bands for r in rows):
                        return f"number of another standard: {number} next to {code}"
            continue
        for m in _ROW_NUMBER.finditer(clause):
            number = m.group(1) or m.group(2)
            if number in thresholds:
                continue
            # list-shaped clause (owner F2-a): any standard the clause names; pairing each number with the nearest
            # code wrongly refused true lists ("..., respectively"), ranges and asides
            rows = [r for r in all_rows if named & _standard_of(r)]
            if rows and not any(number in r.roles or number in r.bands for r in rows):
                return f"number of another standard: {number} next to {', '.join(sorted(named))}"
    return None


def check(all_rows: Sequence[StudentRow], sentences: Sequence[tuple[str, Sequence[StudentRow]]],
          notes: Sequence[str] = ()) -> str | None:
    """The first misreading found, or None. `sentences` pairs each (NFKC-normalised) sentence with the rows it may
    use; `notes` are the global notes, whose band thresholds may be restated freely."""
    thresholds = {n for note in notes if note.startswith("Bands:") for n in _THRESHOLD.findall(note)}
    trends: dict[str, list[StudentRow]] = {}
    for r in all_rows:
        if r.change is not None:
            for code in _code_of(r):
                trends.setdefault(code, []).append(r)
    titles = sorted({r.title.split(" — ", 1)[1] for r in all_rows if " — " in r.title}, key=len, reverse=True)
    removed = [*titles, *sorted({n for r in all_rows for n in r.notes}, key=len, reverse=True)]
    anchors = _anchor_patterns(all_rows)
    same = _earlier_codes(notes)
    for sentence, rows in sentences:
        problem = (_attribution(sentence, all_rows, thresholds, removed, same) or _share(sentence, rows, all_rows, thresholds) or _band_word(sentence, all_rows)
                   or _band_count(sentence, rows, all_rows) or _quantifier(sentence, rows, all_rows)
                   or _comparative(sentence, thresholds)
                   or _direction(sentence, trends, removed, anchors))
        if problem:
            return problem
    return None
