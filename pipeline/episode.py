"""Episode folder helpers: scaffold, status, and the pre-render check.

    python -m pipeline.episode new <slug> --question-file q.txt
    python -m pipeline.episode status <slug>
    python -m pipeline.episode check <slug>

``parse_script`` is shared with the render step: it splits ``script.md`` into
intro, chapters and outro and strips the source-id comments.

Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from pipeline.costs import EPISODES_DIR, REPO_ROOT, CostLog

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
CHAPTER_RE = re.compile(r"^## Chapter (\d+): (.+?)\s*$")
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)

# Stage outputs in order, for `status`.
STAGES = [
    ("question", "question.md"),
    ("research", "research/sources.md"),  # report mode: report intake writes it
    ("digest", "research/digest.md"),
    ("story_editor", "outline.md"),
    ("writer", "script.md"),
    ("fact_check", "factcheck.md"),
    ("packaging", "episode.json"),
]

REQUIRED_STRINGS = [
    "slug", "title", "subtitle", "short_name", "description_short",
    "description_long", "theme", "research_date", "youtube_title",
    "youtube_description", "show_notes",
]
REQUIRED_LISTS = ["categories", "tags", "youtube_tags", "chapters", "lexicon", "unavailable_sources"]

# Sentinels for the parser, so no chapter title can collide with them.
INTRO = "\x00intro"
OUTRO = "\x00outro"

INTRO_OPENING = "Welcome to Ben Brenner Asks Stupid Questions."
OUTRO_CLOSING = "Thanks for listening! Tune in again next time for answers to more stupid questions."


@dataclass
class Script:
    intro: str = ""
    chapters: list[tuple[str, str]] = field(default_factory=list)
    outro: str = ""

    def spoken_words(self) -> int:
        parts = [self.intro, self.outro, *(t + " " + b for t, b in self.chapters)]
        return sum(len(p.split()) for p in parts)


def _clean(text: str) -> str:
    text = COMMENT_RE.sub("", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def parse_script(text: str) -> Script:
    """Split script.md on its ``## Intro`` / ``## Chapter N: title`` /
    ``## Outro`` headings. Raises ValueError on a malformed file."""
    script = Script()
    current: str | None = None
    buf: list[str] = []
    seen_numbers: list[int] = []

    def flush() -> None:
        body = _clean("\n".join(buf))
        if current == INTRO:
            script.intro = body
        elif current == OUTRO:
            script.outro = body
        elif current is not None:
            script.chapters.append((current, body))

    for line in text.splitlines():
        if line.startswith("## "):
            flush()
            buf = []
            heading = line.strip()
            if heading == "## Intro":
                if script.intro or script.chapters:
                    raise ValueError("## Intro must come first and only once")
                current = INTRO
            elif heading == "## Outro":
                current = OUTRO
            else:
                m = CHAPTER_RE.match(heading)
                if not m:
                    raise ValueError(f"unexpected heading: {heading!r}")
                if current == OUTRO:
                    raise ValueError("chapters must come before ## Outro")
                seen_numbers.append(int(m.group(1)))
                current = m.group(2).strip()
        else:
            if current is None and line.strip() and not line.startswith("# "):
                raise ValueError("text before the first ## heading")
            buf.append(line)
    flush()

    if not script.intro:
        raise ValueError("missing ## Intro")
    if not script.chapters:
        raise ValueError("no ## Chapter sections")
    if not script.outro:
        raise ValueError("missing ## Outro")
    if seen_numbers != list(range(1, len(seen_numbers) + 1)):
        raise ValueError(f"chapter numbers must run 1..N in order, got {seen_numbers}")
    for title, body in script.chapters:
        if not body:
            raise ValueError(f"chapter {title!r} is empty")
    return script


def episode_dir(slug_or_path: str) -> Path:
    p = Path(slug_or_path)
    if p.is_dir() or p.parent != Path("."):
        return p
    return EPISODES_DIR / slug_or_path


REPORT = "research/report.md"


def is_report_mode(d: Path) -> bool:
    """True when the episode started from a Gemini Deep Research report."""
    return (d / REPORT).exists()


def new_episode(slug: str, question: str, root: Path = EPISODES_DIR,
                report: str | None = None) -> Path:
    if not SLUG_RE.match(slug):
        raise ValueError("slug must be lowercase words joined by hyphens")
    if not question.strip():
        raise ValueError("question is empty")
    d = root / slug
    if d.exists():
        raise FileExistsError(f"{d} already exists")
    (d / "research").mkdir(parents=True)
    (d / "question.md").write_text(question.strip() + "\n", encoding="utf-8")
    if report is not None:
        if not report.strip():
            raise ValueError("report is empty")
        # The report is published as the article exactly as Ben exported it.
        (d / REPORT).write_text(report, encoding="utf-8")
        (d / "article.md").write_text(report, encoding="utf-8")
    CostLog(d).new_run()
    return d


def status(d: Path) -> list[tuple[str, bool]]:
    return [(name, (d / rel).exists()) for name, rel in STAGES]


def check(d: Path) -> list[str]:
    """Problems that would stop a render. Empty list means ready."""
    problems: list[str] = []
    required = ["question.md", "research/sources.md", "outline.md", "script.md",
                "article.md", "factcheck.md", "episode.json"]
    if is_report_mode(d):
        required.remove("outline.md")  # report-adapter.md has no story editor
    for rel in required:
        if not (d / rel).exists():
            problems.append(f"missing {rel}")
    if problems:
        return problems

    if is_report_mode(d) and (d / "article.md").read_bytes() != (d / REPORT).read_bytes():
        problems.append("article.md must be the Deep Research report verbatim (research/report.md)")

    fc = (d / "factcheck.md").read_text(encoding="utf-8").strip().splitlines()
    if not fc or fc[-1].strip() != "VERDICT: PASS":
        problems.append("factcheck.md does not end with 'VERDICT: PASS'")

    try:
        script = parse_script((d / "script.md").read_text(encoding="utf-8"))
    except ValueError as e:
        return problems + [f"script.md: {e}"]
    if not script.intro.startswith(INTRO_OPENING):
        problems.append(f"script.md intro must start with {INTRO_OPENING!r}")
    if not script.outro.rstrip().endswith(OUTRO_CLOSING):
        problems.append(f"script.md outro must end with {OUTRO_CLOSING!r}")
    leftover = re.findall(r"\*\*|__|\[[^\]]+\]\(|^\s*\|", "\n".join(b for _, b in script.chapters), re.M)
    if leftover:
        problems.append("script.md has markdown (bold, links or tables) inside sections")

    try:
        meta = json.loads((d / "episode.json").read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return problems + [f"episode.json is not valid JSON: {e}"]

    for key in REQUIRED_STRINGS:
        if not isinstance(meta.get(key), str) or not meta[key].strip():
            problems.append(f"episode.json: {key} must be a non-empty string")
    for key in REQUIRED_LISTS:
        if not isinstance(meta.get(key), list):
            problems.append(f"episode.json: {key} must be a list")
    if meta.get("slug") != d.name:
        problems.append(f"episode.json: slug {meta.get('slug')!r} doesn't match folder {d.name!r}")
    if meta.get("shape") not in ("narrative", "explainer"):
        problems.append("episode.json: shape must be 'narrative' or 'explainer'")
    if len(meta.get("youtube_title") or "") > 70:
        problems.append("episode.json: youtube_title is over 70 characters")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(meta.get("research_date", ""))):
        problems.append("episode.json: research_date must be YYYY-MM-DD")

    chapters = meta.get("chapters") if isinstance(meta.get("chapters"), list) else []
    want = [t for t, _ in script.chapters]
    got = [c.get("title") if isinstance(c, dict) else None for c in chapters]
    if got != want:
        problems.append(f"episode.json chapters {got} don't match script.md chapters {want}")

    for i, entry in enumerate(meta.get("lexicon") or []):
        if not isinstance(entry, dict) or not entry.get("term") or not (entry.get("say") or entry.get("skip")):
            problems.append(f"episode.json: lexicon[{i}] needs term and say")
        elif entry.get("say") == entry.get("term"):
            problems.append(f"episode.json: lexicon[{i}] say is the same as term")

    image = meta.get("image") if isinstance(meta.get("image"), dict) else None
    if not image or not image.get("subject"):
        problems.append("episode.json: image.subject is required")
    else:
        style = json.loads((REPO_ROOT / "config" / "image-style.json").read_text(encoding="utf-8"))
        if image.get("accent") not in style["accents"]:
            problems.append(f"episode.json: image.accent must be one of {list(style['accents'])}")
        if not isinstance(image.get("marginal_sketches"), list):
            problems.append("episode.json: image.marginal_sketches must be a list")

    pdfs = [p for p in d.rglob("*.pdf") if "sources" not in p.relative_to(d).parts]
    if pdfs:
        problems.append(f"PDFs outside sources/ would be committed: {[str(p) for p in pdfs]}")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline.episode")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new", help="create an episode folder from Ben's question")
    p.add_argument("slug")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--question-file")
    g.add_argument("--question")
    p.add_argument("--report-file", help="Gemini Deep Research report (.md): becomes research/report.md "
                                        "and, verbatim, article.md")
    for name in ("status", "check"):
        p = sub.add_parser(name)
        p.add_argument("episode", help="slug or folder")
    args = ap.parse_args(argv)

    if args.cmd == "new":
        q = Path(args.question_file).read_text(encoding="utf-8") if args.question_file else args.question
        try:
            report = Path(args.report_file).read_text(encoding="utf-8") if args.report_file else None
            d = new_episode(args.slug, q, report=report)
        except (ValueError, FileExistsError) as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        print(d)
        return 0

    d = episode_dir(args.episode)
    if not d.is_dir():
        print(f"error: no episode folder at {d}", file=sys.stderr)
        return 2
    if args.cmd == "status":
        for name, done in status(d):
            print(f"{'✓' if done else '○'} {name}")
        return 0
    problems = check(d)
    for prob in problems:
        print(f"✗ {prob}")
    if not problems:
        print("ready to render")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
