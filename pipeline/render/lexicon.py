"""Pronunciation lexicon and TTS text normalization.

Ported from research-to-podcast (pipeline/stages/lexicon.py and
tts_normalize.py), minus the Gemini proposal step: proposals now come from the
packaging agent in episode.json.

Precedence, highest first:
  1. config/lexicon.json  (global, hand-curated; a correction there is permanent)
  2. episode.json `lexicon` (the packaging agent's proposals for this episode)

Curated entries outrank proposals so a name fixed once never regresses.

Design notes carried over:
  * Every occurrence of a term is treated the same way; `exclude_near` is the
    deliberate per-entry opt-out for true homographs.
  * Substitution is a single pass, so one entry's output is never re-matched.
  * Longer terms win: entries are ordered longest-first and regex alternation
    is leftmost-first.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from pipeline.costs import REPO_ROOT

GLOBAL_LEXICON = REPO_ROOT / "config" / "lexicon.json"
_SOURCE_RANK = {"episode": 0, "global": 1}


@dataclass(frozen=True)
class LexEntry:
    term: str
    say: str = ""
    skip: bool = False
    note: str = ""
    exclude_near: tuple[str, ...] = ()
    source: str = "episode"


def entry_from_dict(raw: dict, source: str) -> LexEntry | None:
    if not isinstance(raw, dict):
        return None
    term = str(raw.get("term", "") or "").strip()
    say = str(raw.get("say", "") or "").strip()
    skip = bool(raw.get("skip", False))
    exclude = raw.get("exclude_near", ()) or ()
    if isinstance(exclude, str):
        exclude = [exclude]
    entry = LexEntry(
        term=term, say=say, skip=skip,
        note=str(raw.get("note", "") or "").strip(),
        exclude_near=tuple(str(w).strip().lower() for w in exclude if str(w).strip()),
        source=source,
    )
    if not term or not (skip or say):
        return None
    if not skip and term.lower() == say.lower():
        return None
    return entry


def entries_from_list(raw_list, source: str) -> list[LexEntry]:
    if not isinstance(raw_list, list):
        return []
    return [e for e in (entry_from_dict(r, source) for r in raw_list) if e]


@dataclass
class Lexicon:
    entries: list[LexEntry] = field(default_factory=list)

    @property
    def substitutions(self) -> list[LexEntry]:
        return [e for e in self.entries if not e.skip]


def resolve(*groups: list[LexEntry]) -> Lexicon:
    best: dict[str, LexEntry] = {}
    for group in groups:
        for entry in group:
            key = entry.term.lower()
            inc = best.get(key)
            if inc is None or _SOURCE_RANK.get(entry.source, 0) >= _SOURCE_RANK.get(inc.source, 0):
                best[key] = entry
    return Lexicon(sorted(best.values(), key=lambda e: (-len(e.term), e.term.lower())))


def load_global(path: Path = GLOBAL_LEXICON) -> list[LexEntry]:
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"{path} is not valid JSON: {e}") from e
    return entries_from_list(raw.get("terms", []), "global")


def episode_lexicon(meta: dict, global_path: Path = GLOBAL_LEXICON) -> Lexicon:
    return resolve(entries_from_list(meta.get("lexicon", []), "episode"), load_global(global_path))


# ── General rules ─────────────────────────────────────────────────────────────

_HYPHEN_UNITS = (
    "piece|track|minute|hour|second|day|week|month|year|page|foot|feet|inch|"
    "mile|pound|ounce|note|bar|string|part|step|point|fold|member|"
    "man|woman|person|city|state|country|album|song|episode|chapter|volume"
)
_HYPHEN_NUMBER = re.compile(rf"(?<!\w)(\d{{1,3}})-({_HYPHEN_UNITS})(?!\w)", re.IGNORECASE)
_ONES = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
         "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
         "seventeen", "eighteen", "nineteen")
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")


def _spell_number(n: int) -> str | None:
    if not 0 <= n <= 999:
        return None
    if n < 20:
        return _ONES[n]
    if n < 100:
        tens, ones = divmod(n, 10)
        return _TENS[tens] if not ones else f"{_TENS[tens]}-{_ONES[ones]}"
    hundreds, rest = divmod(n, 100)
    head = f"{_ONES[hundreds]} hundred"
    return head if not rest else f"{head} {_spell_number(rest)}"


def _apply_general_rules(text: str, log: list[str]) -> str:
    def sub(m: re.Match) -> str:
        spelled = _spell_number(int(m.group(1)))
        if spelled is None:
            return m.group(0)
        log.append(f"[rule] {m.group(0)!r} -> '{spelled}-{m.group(2)}'")
        return f"{spelled}-{m.group(2)}"
    return _HYPHEN_NUMBER.sub(sub, text)


# ── Lexicon application ───────────────────────────────────────────────────────

def _is_word_char(ch: str) -> bool:
    return bool(ch) and (ch.isalnum() or ch == "_")


def _boundaried(term: str) -> str:
    escaped = re.escape(term)
    prefix = r"(?<!\w)" if _is_word_char(term[:1]) else ""
    suffix = r"(?!\w)" if _is_word_char(term[-1:]) else ""
    return f"{prefix}{escaped}{suffix}"


def _match_case(say: str, matched: str) -> str:
    if any(c.isupper() for c in say):
        return say
    if matched[:1].isupper():
        return say[:1].upper() + say[1:]
    return say


def _near_excluded(text: str, start: int, end: int, words: tuple[str, ...]) -> bool:
    if not words:
        return False
    before = text[max(0, start - 200):start].split()[-6:]
    after = text[end:end + 200].split()[:6]
    context = " ".join(before + after).lower()
    return any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", context) for w in words)


def _apply_lexicon(text: str, lexicon: Lexicon | None, log: list[str]) -> str:
    subs = lexicon.substitutions if lexicon else []
    if not subs:
        return text
    lookup = {e.term.lower(): e for e in subs}
    pattern = re.compile("|".join(_boundaried(e.term) for e in subs), re.IGNORECASE)
    pieces: list[str] = []
    cursor = 0
    counts: dict[str, int] = {}
    for m in pattern.finditer(text):
        entry = lookup.get(m.group(0).lower())
        if entry is None or _near_excluded(text, m.start(), m.end(), entry.exclude_near):
            continue
        pieces.append(text[cursor:m.start()])
        pieces.append(_match_case(entry.say, m.group(0)))
        cursor = m.end()
        counts[entry.term] = counts.get(entry.term, 0) + 1
    for term, n in counts.items():
        e = lookup[term.lower()]
        log.append(f"[lexicon/{e.source}] {term!r} -> {e.say!r}: {n}x")
    return text if not pieces else "".join(pieces) + text[cursor:]


def normalize(text: str, lexicon: Lexicon | None = None) -> tuple[str, list[str]]:
    """Text to send to TTS, plus a log of every change. Display text is untouched."""
    if not text:
        return text, []
    log: list[str] = []
    out = _apply_general_rules(text, log)
    out = _apply_lexicon(out, lexicon, log)
    return out, log
