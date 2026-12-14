"""ffmpeg helpers and episode assembly (ported from research-to-podcast's
audio/assembly.py, with the shelved stinger mixing removed)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

SILENCE_TAIL = 2.5   # seconds after each section
HEADER_PAUSE = 1.0   # seconds between a spoken chapter title and its body


def run_ffmpeg(cmd: list[str], what: str) -> None:
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed ({what}): {result.stderr[-800:]}")


def duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True,
    )
    if result.returncode != 0 or not result.stdout.strip():
        raise RuntimeError(f"ffprobe could not read {path}")
    return float(result.stdout.strip())


def append_silence(src: Path, seconds: float, dst: Path) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(["ffmpeg", "-y", "-i", str(src), "-af", f"apad=pad_dur={seconds}",
                "-c:a", "libmp3lame", "-q:a", "2", str(dst)], f"pad {src.name}")
    return dst


def concatenate(paths: list[Path], dst: Path) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if len(paths) == 1:
        shutil.copy2(paths[0], dst)
        return dst
    list_file = dst.parent / f".{dst.stem}_concat.txt"
    list_file.write_text("".join(f"file '{p.resolve()}'\n" for p in paths))
    try:
        run_ffmpeg(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
                    "-c", "copy", str(dst)], f"concat {len(paths)} files")
    finally:
        list_file.unlink(missing_ok=True)
    return dst


def assemble(
    intro: Path,
    chapters: list[tuple[str, Path, Path]],
    outro: Path,
    final: Path,
    work: Path,
) -> list[dict]:
    """Join intro, (title, header, body) chapters and outro into one MP3.

    Returns chapter markers: [{"title", "start_s"}], starting with
    "Introduction" at 0 and ending with "Outro", matching the old pipeline.
    """
    work.mkdir(parents=True, exist_ok=True)
    parts: list[Path] = []
    markers: list[dict] = []
    t = 0.0

    intro_padded = append_silence(intro, SILENCE_TAIL, work / "intro_padded.mp3")
    parts.append(intro_padded)
    markers.append({"title": "Introduction", "start_s": 0.0})
    t += duration(intro_padded)

    for i, (title, header, body) in enumerate(chapters):
        markers.append({"title": title, "start_s": round(t, 3)})
        header_padded = append_silence(header, HEADER_PAUSE, work / f"ch{i:03d}_header_padded.mp3")
        joined = concatenate([header_padded, body], work / f"ch{i:03d}_joined.mp3")
        padded = append_silence(joined, SILENCE_TAIL, work / f"ch{i:03d}_padded.mp3")
        parts.append(padded)
        t += duration(padded)

    markers.append({"title": "Outro", "start_s": round(t, 3)})
    parts.append(outro)
    concatenate(parts, final)
    return markers
