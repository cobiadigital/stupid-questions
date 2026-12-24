"""Render an episode, and optionally publish it.

    python -m pipeline.render <slug>                  # audio + cover image, local only
    python -m pipeline.render <slug> --publish        # ...then R2 + D1 (feed "main")
    python -m pipeline.render <slug> --publish --feed test   # unlisted test episode

Reads episodes/<slug>/script.md and episode.json (which must pass
`python -m pipeline.episode check`). Writes audio/ and images/ (not
committed) and render.json (committed). TTS is cached per segment on a hash
of its exact text, so reruns only pay for what changed.

Environment: GOOGLE_API_KEY (cover, and Gemini narration), ELEVENLABS_API_KEY
and ELEVENLABS_VOICE_ID (only when config/voice.json picks ElevenLabs); and for
--publish: CF_ACCOUNT_ID, CF_API_TOKEN, CF_D1_DATABASE_ID, R2_ACCESS_KEY_ID,
R2_SECRET_ACCESS_KEY, optional CF_R2_BUCKET and SITE_URL.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from pipeline import costs, episode
from pipeline.render import audio, lexicon, tts

FEEDS = ("main", "test")
DEFAULT_SITE_URL = "https://questions.brenner.social"


def hms(seconds: float) -> str:
    s = int(round(seconds))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def plan_segments(script: episode.Script, lex: lexicon.Lexicon, audio_dir: Path) -> tuple[list[tuple[str, Path]], list[str]]:
    """Every spoken segment, in order: (tts_text, path). Plus the change log."""
    log: list[str] = []

    def norm(text: str) -> str:
        out, changes = lexicon.normalize(text, lex)
        log.extend(changes)
        return out

    plan = [(norm(script.intro), audio_dir / "intro.mp3")]
    for i, (title, body) in enumerate(script.chapters):
        plan.append((norm(title), audio_dir / f"ch{i:03d}_header.mp3"))
        plan.append((norm(body), audio_dir / f"ch{i:03d}_body.mp3"))
    plan.append((norm(script.outro), audio_dir / "outro.mp3"))
    return plan, log


def pending_chars(plan: list[tuple[str, Path]]) -> int:
    total = 0
    for text, path in plan:
        stamp = path.with_name(path.name + ".sha256")
        if not (path.exists() and stamp.exists() and stamp.read_text().strip() == tts.digest(text)):
            total += len(text)
    return total


def model_name(model_id: str) -> str:
    """claude-opus-5-5 -> Claude Opus 5.5"""
    m = re.match(r"^claude-([a-z]+)-(\d+)(?:-(\d+))?$", model_id or "")
    if not m:
        return model_id
    return f"Claude {m.group(1).title()} {m.group(2)}" + (f".{m.group(3)}" if m.group(3) else "")


def script_model(d: Path, meta: dict) -> str:
    """The Claude model that wrote script.md: episode.json's script_model, else
    the latest writer row in costs.json."""
    if meta.get("script_model"):
        return meta["script_model"]
    writers = [r for r in costs.CostLog(d).data["rows"] if r.get("stage") == "writer"]
    return writers[-1]["model"] if writers else ""


def voice_credit() -> str:
    if tts.provider() == "gemini":
        g = tts.gemini_settings()
        return f"Google Gemini TTS ({g['model']}, voice {g['voice']})"
    return "ElevenLabs"


def credit(d: Path, meta: dict) -> str:
    """How a report episode was made, for the show notes and the article page.
    Empty for episodes researched from scratch."""
    if not episode.is_report_mode(d):
        return ""
    verb = "rewrote it as an audio narrative" if (d / "outline.md").exists() \
        else "adapted it for listening"
    model = model_name(script_model(d, meta)) or "Claude"
    return (f"This episode began as a Google Gemini Deep Research report. {model} {verb}, "
            f"and it is narrated by {voice_credit()}.")


def show_notes(meta: dict, markers: list[dict], credit_line: str = "") -> str:
    lines = [meta.get("show_notes", "").strip(), "", "**Chapters**", ""]
    descs = {c["title"]: c.get("description", "") for c in meta.get("chapters", [])}
    for m in markers:
        d = descs.get(m["title"])
        lines.append(f"- {hms(m['start_s'])} {m['title']}" + (f": {d}" if d else ""))
    if credit_line:
        lines += ["", credit_line]
    return "\n".join(lines).strip() + "\n"


def render(d: Path, *, redo_image: bool = False, skip_image: bool = False) -> dict:
    problems = episode.check(d)
    if problems:
        raise SystemExit("episode is not ready:\n" + "\n".join(f"  ✗ {p}" for p in problems))

    meta = json.loads((d / "episode.json").read_text(encoding="utf-8"))
    script = episode.parse_script((d / "script.md").read_text(encoding="utf-8"))
    lex = lexicon.episode_lexicon(meta)
    audio_dir = d / "audio"
    plan, changes = plan_segments(script, lex, audio_dir)
    audio_dir.mkdir(parents=True, exist_ok=True)
    (audio_dir / "pronunciation.txt").write_text("\n".join(changes) + "\n", encoding="utf-8")

    log = costs.CostLog(d)

    # The cover goes first: it is cheap, and a key or quota problem should
    # stop the run before any narration is paid for.
    cover = d / "images" / "thumbnail.png"
    if not skip_image and (redo_image or not cover.exists()):
        from pipeline.render import image
        print("image: generating cover", flush=True)
        n = image.generate(meta["image"], cover)
        log.record("image", image.load_style()["model"], {"images": n})

    # Refuse to start narration that would cross the ceiling.
    chars = pending_chars(plan)
    service = tts.cost_service()
    projected = log.total() + costs.price_usage({"tts_characters": chars}, service, log.prices)
    if chars and projected > float(log.prices.get("ceiling_usd") or 0):
        raise costs.CostCeilingExceeded(projected, float(log.prices["ceiling_usd"]))

    billed = 0
    for text, path in plan:
        print(f"tts: {path.name}", flush=True)
        billed += tts.synthesize_cached(text, path)
    if billed:
        log.record("tts", service, {"tts_characters": billed})

    final = audio_dir / f"{d.name}.mp3"
    chapters = [(script.chapters[i][0], plan[1 + 2 * i][1], plan[2 + 2 * i][1])
                for i in range(len(script.chapters))]
    markers = audio.assemble(plan[0][1], chapters, plan[-1][1], final, audio_dir / "work")
    seconds = audio.duration(final)

    notes = show_notes(meta, markers, credit(d, meta))
    (d / "audio" / "show_notes.md").write_text(notes, encoding="utf-8")

    info = {
        "rendered_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "duration_s": round(seconds, 2),
        "listen_minutes": max(1, round(seconds / 60)),
        "chapters": markers,
        "tts_characters_billed": billed,
        "pronunciation_changes": len(changes),
    }
    (d / "render.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    return info


def publish(d: Path, info: dict, feed: str, publish_date: str | None) -> str:
    from pipeline.render import publish as pub

    meta = json.loads((d / "episode.json").read_text(encoding="utf-8"))
    slug = meta["slug"]
    site_url = os.environ.get("SITE_URL", DEFAULT_SITE_URL).rstrip("/")
    # The repo's article.md stays the report verbatim; the published copy
    # carries the credit below a rule, visibly apart from the report.
    credit_line = credit(d, meta)
    article = d / "article.md"
    if credit_line:
        article = d / "audio" / "article_published.md"
        article.write_text((d / "article.md").read_text(encoding="utf-8").rstrip()
                           + f"\n\n---\n\n*{credit_line}*\n", encoding="utf-8")
    files = {
        "audio": d / "audio" / f"{slug}.mp3",
        "article": article,
        "show_notes": d / "audio" / "show_notes.md",
        "episode": d / "episode.json",
    }
    cover = d / "images" / "thumbnail.png"
    if cover.exists():
        files["thumbnail"] = cover
    print("publish: uploading to R2", flush=True)
    pub.upload(files, slug)

    # The copy-edited question from packaging; Ben's raw words as a fallback.
    # A report Ben sent without a question has question_by_ben false: the site
    # then shows no "question Ben asked".
    question = (meta.get("question_display") or "").strip() or \
        (d / "question.md").read_text(encoding="utf-8").strip()
    if meta.get("question_by_ben") is False:
        question = ""
    date = publish_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    row = pub.article_row(meta, question, date, feed, info["listen_minutes"], site_url)
    if credit_line:
        row["description_long"] = "\n\n".join(
            p for p in ((meta.get("description_long") or "").strip(), credit_line) if p)
    if not cover.exists():
        row["thumbnail_url"] = None
    print("publish: writing D1", flush=True)
    pub.write_article(row)
    pub.write_chapters(slug, info["chapters"])

    log = costs.CostLog(d)
    pub.d1("DELETE FROM episode_costs WHERE article_id = ?1 AND run_id = ?2", [slug, log.run_id])
    pub.write_costs(log.to_sql(slug))
    return f"{site_url}/article/{slug}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline.render", description=__doc__.split("\n\n")[0])
    ap.add_argument("episode", help="slug or folder")
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--feed", choices=FEEDS, default="main",
                    help="main = public; test = unlisted (hidden from home, RSS and Bluesky)")
    ap.add_argument("--date", help="publish date YYYY-MM-DD (default today, UTC)")
    ap.add_argument("--redo-image", action="store_true")
    ap.add_argument("--skip-image", action="store_true")
    args = ap.parse_args(argv)

    d = episode.episode_dir(args.episode)
    try:
        info = render(d, redo_image=args.redo_image, skip_image=args.skip_image)
        print(f"rendered {hms(info['duration_s'])}, {len(info['chapters'])} markers", flush=True)
        if args.publish:
            url = publish(d, info, args.feed, args.date)
            print(f"published: {url}")
        print(costs.CostLog(d).summary())
    except costs.CostCeilingExceeded as e:
        print(f"CEILING: {e}. Not spending more; ask Ben.", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
