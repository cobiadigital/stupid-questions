"""Per-episode token and cost tracking.

Every stage of an episode run records what it used in
``episodes/<slug>/costs.json``. Dollars are computed from
``config/prices.json`` at the moment a row is recorded, and each row keeps the
price-table version it used, so changing a price never rewrites history.

Two ways to record:

* **API mode** (a script calls the Anthropic API): wrap the call with
  :func:`tracked_call`, which reads ``response.usage`` and logs exact counts.
* **Subscription mode** (the stage runs as a Claude Code session on Ben's
  plan): there is no per-call usage to read, so the session logs its stage with
  ``python -m pipeline.costs estimate``, which converts the characters it read
  and wrote into estimated tokens. These rows are marked ``estimated`` and
  ``billing: subscription`` and show as API-equivalent dollars.

Render steps log TTS characters and images the same way (``log --chars`` /
``--images``). The publish step turns the rows into D1 inserts with
``python -m pipeline.costs sql``.

Standard library only, so any runner or session can use it without installs.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PRICES = REPO_ROOT / "config" / "prices.json"
EPISODES_DIR = REPO_ROOT / "episodes"

# Rough characters-per-token ratio for English prose, used only for
# subscription-mode estimates.
CHARS_PER_TOKEN = 4

# Order and labels for the spoken-free cost note.
STAGE_LABELS = {
    "research": "research",
    "story_editor": "story editor",
    "writer": "writing",
    "fact_check": "fact-check",
    "packaging": "packaging",
    "image": "image",
    "tts": "TTS",
}

COUNT_FIELDS = (
    "input_tokens",
    "cache_write_tokens",
    "cache_read_tokens",
    "output_tokens",
    "web_searches",
    "tts_characters",
    "images",
)


class CostError(Exception):
    """A row could not be priced (unknown model or service)."""


class CostCeilingExceeded(Exception):
    """The run has spent more than the per-episode ceiling."""

    def __init__(self, total: float, ceiling: float):
        super().__init__(f"run total ${total:.2f} exceeds ceiling ${ceiling:.2f}")
        self.total = total
        self.ceiling = ceiling


# ---------------------------------------------------------------------------
# Prices
# ---------------------------------------------------------------------------


def load_prices(path: Path | str = DEFAULT_PRICES) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def price_usage(usage: dict, model: str | None, prices: dict) -> float:
    """Dollar cost of one usage row under ``prices``."""
    usd = 0.0
    tokens = sum(usage.get(k, 0) for k in COUNT_FIELDS[:4])
    if tokens:
        rates = prices.get("models", {}).get(model or "")
        if rates is None:
            raise CostError(f"no token prices for model {model!r} in prices.json")
        usd += (
            usage.get("input_tokens", 0) * rates["input"]
            + usage.get("cache_write_tokens", 0) * rates["cache_write"]
            + usage.get("cache_read_tokens", 0) * rates["cache_read"]
            + usage.get("output_tokens", 0) * rates["output"]
        ) / 1_000_000
    if usage.get("web_searches"):
        usd += usage["web_searches"] * prices["web_search_per_1000"] / 1000
    if usage.get("tts_characters"):
        svc = prices.get("services", {}).get(model or "")
        if not svc or "per_1000_characters" not in svc:
            raise CostError(f"no per-character price for service {model!r}")
        usd += usage["tts_characters"] * svc["per_1000_characters"] / 1000
    if usage.get("images"):
        svc = prices.get("services", {}).get(model or "")
        if not svc or "per_image" not in svc:
            raise CostError(f"no per-image price for service {model!r}")
        usd += usage["images"] * svc["per_image"]
    return round(usd, 6)


def usage_from_anthropic(usage: Any) -> dict:
    """Map an Anthropic ``response.usage`` (object or dict) to our counters."""

    def get(obj: Any, name: str) -> Any:
        if obj is None:
            return None
        if isinstance(obj, dict):
            return obj.get(name)
        return getattr(obj, name, None)

    server = get(usage, "server_tool_use")
    return {
        "input_tokens": get(usage, "input_tokens") or 0,
        "cache_write_tokens": get(usage, "cache_creation_input_tokens") or 0,
        "cache_read_tokens": get(usage, "cache_read_input_tokens") or 0,
        "output_tokens": get(usage, "output_tokens") or 0,
        "web_searches": get(server, "web_search_requests") or 0,
    }


def estimate_tokens(chars: int) -> int:
    return math.ceil(chars / CHARS_PER_TOKEN) if chars > 0 else 0


# ---------------------------------------------------------------------------
# The per-episode log
# ---------------------------------------------------------------------------


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _atomic_write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".costs-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


class CostLog:
    """Reads and appends to ``episodes/<slug>/costs.json``."""

    def __init__(self, episode_dir: Path | str, prices: dict | None = None):
        self.episode_dir = Path(episode_dir)
        self.path = self.episode_dir / "costs.json"
        self.prices = prices if prices is not None else load_prices()
        if self.path.exists():
            with open(self.path, encoding="utf-8") as f:
                self.data = json.load(f)
        else:
            self.data = {"episode": self.episode_dir.name, "current_run": None, "rows": []}

    # -- runs ---------------------------------------------------------------

    def new_run(self) -> str:
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
        self.data["current_run"] = run_id
        self.save()
        return run_id

    @property
    def run_id(self) -> str:
        return self.data.get("current_run") or self.new_run()

    # -- recording ----------------------------------------------------------

    def record(
        self,
        stage: str,
        model: str | None,
        usage: dict,
        *,
        billing: str = "api",
        estimated: bool = False,
        note: str | None = None,
        check_ceiling: bool = True,
    ) -> dict:
        """Append one priced row and save. Raises CostCeilingExceeded after
        saving if the run is now over the ceiling, so the spend is never lost."""
        if billing not in ("api", "subscription"):
            raise ValueError("billing must be 'api' or 'subscription'")
        counts = {k: int(usage.get(k, 0) or 0) for k in COUNT_FIELDS}
        row = {
            "run_id": self.run_id,
            "stage": stage,
            "model": model,
            **counts,
            "usd": price_usage(counts, model, self.prices),
            "billing": billing,
            "estimated": bool(estimated),
            "prices_version": self.prices.get("version"),
            "recorded_at": _now(),
        }
        if note:
            row["note"] = note
        self.data["rows"].append(row)
        self.save()
        if check_ceiling:
            self.check_ceiling()
        return row

    def save(self) -> None:
        _atomic_write_json(self.path, self.data)

    # -- reading ------------------------------------------------------------

    def rows(self, run_id: str | None = None) -> list[dict]:
        rid = run_id or self.data.get("current_run")
        return [r for r in self.data["rows"] if rid is None or r["run_id"] == rid]

    def total(self, run_id: str | None = None) -> float:
        return round(sum(r["usd"] for r in self.rows(run_id)), 4)

    def by_stage(self, run_id: str | None = None) -> dict[str, float]:
        out: dict[str, float] = {}
        for r in self.rows(run_id):
            out[r["stage"]] = out.get(r["stage"], 0.0) + r["usd"]
        return out

    def check_ceiling(self, run_id: str | None = None) -> None:
        ceiling = float(self.prices.get("ceiling_usd") or 0)
        total = self.total(run_id)
        if ceiling and total > ceiling:
            raise CostCeilingExceeded(total, ceiling)

    def summary(self, run_id: str | None = None) -> str:
        """One spoiler-free line, e.g. "$7.80: research $2.90, writing $1.60, ..."."""
        stages = self.by_stage(run_id)
        if not stages:
            return "$0.00 (nothing recorded)"
        order = list(STAGE_LABELS) + sorted(s for s in stages if s not in STAGE_LABELS)
        parts = [f"{STAGE_LABELS.get(s, s)} ${stages[s]:.2f}" for s in order if s in stages]
        rows = self.rows(run_id)
        flags = []
        if any(r["billing"] == "subscription" for r in rows):
            flags.append("Claude stages are API-equivalent (run on the subscription)")
        if any(r["estimated"] for r in rows):
            flags.append("some token counts are estimates")
        line = f"${self.total(run_id):.2f}: " + ", ".join(parts)
        return line + (f". {'; '.join(flags)}." if flags else "")

    def to_sql(self, article_id: str | None = None, run_id: str | None = None) -> str:
        """INSERT statements for the D1 ``episode_costs`` table."""
        aid = article_id or self.data.get("episode") or self.episode_dir.name
        cols = ["article_id", "run_id", "stage", "model", *COUNT_FIELDS,
                "usd", "billing", "estimated", "prices_version", "run_date"]
        stmts = []
        for r in self.rows(run_id):
            vals = [aid, r["run_id"], r["stage"], r["model"],
                    *(r.get(k, 0) for k in COUNT_FIELDS),
                    r["usd"], r["billing"], 1 if r["estimated"] else 0,
                    r.get("prices_version"), r["recorded_at"]]
            stmts.append(
                f"INSERT INTO episode_costs ({', '.join(cols)}) VALUES ({', '.join(_sql_literal(v) for v in vals)});"
            )
        return "\n".join(stmts)


def _sql_literal(v: Any) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, (int, float)):
        return repr(v)
    return "'" + str(v).replace("'", "''") + "'"


# ---------------------------------------------------------------------------
# API-mode wrapper
# ---------------------------------------------------------------------------


def tracked_call(log: CostLog, stage: str, call: Callable[[], Any]) -> Any:
    """Run ``call`` (an Anthropic ``messages.create`` / stream final message)
    and log its usage under ``stage``. Returns the response unchanged."""
    response = call()
    usage = getattr(response, "usage", None)
    if usage is None and isinstance(response, dict):
        usage = response.get("usage")
    model = getattr(response, "model", None) or (response.get("model") if isinstance(response, dict) else None)
    log.record(stage, model, usage_from_anthropic(usage), billing="api")
    return response


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _episode_dir(value: str) -> Path:
    p = Path(value)
    if p.is_dir() or p.parent != Path("."):
        return p
    return EPISODES_DIR / value


def _chars_in(paths: Iterable[str]) -> int:
    total = 0
    for p in paths:
        path = Path(p)
        files = [f for f in path.rglob("*") if f.is_file()] if path.is_dir() else [path]
        for f in files:
            if f.suffix.lower() == ".pdf":
                continue  # PDFs are read through tools; count them with --input-chars
            try:
                total += len(f.read_text(encoding="utf-8"))
            except (UnicodeDecodeError, FileNotFoundError):
                continue
    return total


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline.costs", description=__doc__.split("\n\n")[0])
    ap.add_argument("--prices", default=str(DEFAULT_PRICES))
    sub = ap.add_subparsers(dest="cmd", required=True)

    def episode_arg(p: argparse.ArgumentParser) -> None:
        p.add_argument("episode", help="episode slug or path to its folder")

    p = sub.add_parser("new-run", help="start a new run id for an episode")
    episode_arg(p)

    p = sub.add_parser("log", help="record exact counts for one stage")
    episode_arg(p)
    p.add_argument("--stage", required=True)
    p.add_argument("--model", required=True, help="model id or service (elevenlabs, gemini-nano-banana-3)")
    p.add_argument("--input", type=int, default=0, dest="input_tokens")
    p.add_argument("--output", type=int, default=0, dest="output_tokens")
    p.add_argument("--cache-write", type=int, default=0, dest="cache_write_tokens")
    p.add_argument("--cache-read", type=int, default=0, dest="cache_read_tokens")
    p.add_argument("--searches", type=int, default=0, dest="web_searches")
    p.add_argument("--chars", type=int, default=0, dest="tts_characters")
    p.add_argument("--images", type=int, default=0)
    p.add_argument("--billing", choices=["api", "subscription"], default="api")
    p.add_argument("--estimated", action="store_true")
    p.add_argument("--note")

    p = sub.add_parser("estimate", help="subscription mode: estimate a stage from what it read and wrote")
    episode_arg(p)
    p.add_argument("--stage", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--read", nargs="*", default=[], help="files or folders the stage read")
    p.add_argument("--wrote", nargs="*", default=[], help="files or folders the stage wrote")
    p.add_argument("--input-chars", type=int, default=0, help="extra input characters (web pages, PDFs)")
    p.add_argument("--searches", type=int, default=0)
    p.add_argument("--note")

    for name, help_ in (("summary", "print the one-line cost note"),
                        ("total", "print the run total in dollars"),
                        ("check", "exit 3 if the run is over the ceiling")):
        p = sub.add_parser(name, help=help_)
        episode_arg(p)
        p.add_argument("--run")

    p = sub.add_parser("sql", help="print D1 INSERTs for the run")
    episode_arg(p)
    p.add_argument("--run")
    p.add_argument("--article-id")

    args = ap.parse_args(argv)
    log = CostLog(_episode_dir(args.episode), load_prices(args.prices))

    try:
        if args.cmd == "new-run":
            print(log.new_run())
        elif args.cmd == "log":
            usage = {k: getattr(args, k) for k in COUNT_FIELDS}
            row = log.record(args.stage, args.model, usage, billing=args.billing,
                             estimated=args.estimated, note=args.note)
            print(f"{row['stage']}: ${row['usd']:.4f} (run total ${log.total():.2f})")
        elif args.cmd == "estimate":
            in_chars = _chars_in(args.read) + args.input_chars
            out_chars = _chars_in(args.wrote)
            usage = {"input_tokens": estimate_tokens(in_chars),
                     "output_tokens": estimate_tokens(out_chars),
                     "web_searches": args.searches}
            row = log.record(args.stage, args.model, usage, billing="subscription",
                             estimated=True, note=args.note)
            print(f"{row['stage']}: ~${row['usd']:.4f} API-equivalent "
                  f"({row['input_tokens']} in / {row['output_tokens']} out, est.; run total ${log.total():.2f})")
        elif args.cmd == "summary":
            print(log.summary(args.run))
        elif args.cmd == "total":
            print(f"{log.total(args.run):.2f}")
        elif args.cmd == "check":
            log.check_ceiling(args.run)
            print(f"ok: ${log.total(args.run):.2f} of ${float(log.prices.get('ceiling_usd') or 0):.2f}")
        elif args.cmd == "sql":
            print(log.to_sql(args.article_id, args.run))
    except CostCeilingExceeded as e:
        print(f"CEILING: {e}. Pause the run and ask Ben before spending more.", file=sys.stderr)
        return 3
    except CostError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
