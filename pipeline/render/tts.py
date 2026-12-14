"""ElevenLabs narration with per-segment caching and a truncation check
(ported from research-to-podcast's audio/elevenlabs.py, chunker.py and the
cache logic in orchestrator.py)."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import tempfile
import time
from pathlib import Path

from pipeline.costs import REPO_ROOT
from pipeline.render import audio

# The narrator voice is not a secret, so it lives in the repo where it can be
# changed with a commit. The ELEVENLABS_VOICE_ID env var is only a fallback.
VOICE_PATH = REPO_ROOT / "config" / "voice.json"

API_BASE = "https://api.elevenlabs.io/v1/text-to-speech"
MODEL_ID = "eleven_multilingual_v2"
OUTPUT_FORMAT = "mp3_44100_128"
MAX_CHARS = 9500           # ElevenLabs takes 10,000 per request; leave margin
MAX_RETRIES = 5
PROVIDER = "elevenlabs"

# Nobody speaks faster than this. A truncation tripwire: a short-but-valid MP3
# concatenates cleanly and silently drops speech, so fail loudly instead.
MAX_CHARS_PER_SECOND = 40.0

_SENTENCE_BOUNDARY = re.compile(r'(?<=[.!?])(?:["\'\)]*)\s+(?=[A-Z"\'\(])')


def chunk_text(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    """Split on paragraphs, then sentences, never mid-sentence."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    segments: list[str] = []
    for p in paragraphs:
        if len(p) <= max_chars:
            segments.append(p)
        else:
            segments.extend(s.strip() for s in _SENTENCE_BOUNDARY.split(p) if s.strip())
    chunks: list[str] = []
    cur: list[str] = []
    size = 0
    for seg in segments:
        add = len(seg) + (2 if cur else 0)
        if cur and size + add > max_chars:
            chunks.append("\n\n".join(cur))
            cur, size, add = [], 0, len(seg)
        cur.append(seg)
        size += add
    if cur:
        chunks.append("\n\n".join(cur))
    return chunks


def voice_id(path: Path = VOICE_PATH) -> str:
    """config/voice.json's elevenlabs_voice_id, else the ELEVENLABS_VOICE_ID env var."""
    try:
        configured = json.loads(path.read_text()).get("elevenlabs_voice_id", "").strip()
    except FileNotFoundError:
        configured = ""
    return configured or os.environ.get("ELEVENLABS_VOICE_ID", "").strip()


def _config() -> tuple[str, str]:
    key = os.environ.get("ELEVENLABS_API_KEY", "")
    voice = voice_id()
    if not key or not voice:
        raise RuntimeError("ELEVENLABS_API_KEY must be set, and a voice id in "
                           "config/voice.json (or ELEVENLABS_VOICE_ID)")
    return key, voice


def _request(text: str, previous_ids: list[str]) -> tuple[bytes, str]:
    import httpx

    key, voice = _config()
    url = f"{API_BASE}/{voice}/with-timestamps?output_format={OUTPUT_FORMAT}"
    body: dict = {"text": text, "model_id": MODEL_ID}
    if previous_ids:
        body["previous_request_ids"] = previous_ids[-3:]
    backoff = 2.0
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with httpx.Client(timeout=300.0) as client:
                resp = client.post(url, headers={"xi-api-key": key}, json=body)
        except httpx.TimeoutException:
            time.sleep(backoff)
            backoff *= 2
            continue
        if resp.status_code == 200:
            data = resp.json()
            return base64.b64decode(data["audio_base64"]), resp.headers.get("request-id", "")
        if resp.status_code == 429 or resp.status_code >= 500:
            time.sleep(float(resp.headers.get("retry-after", backoff)))
            backoff *= 2
            continue
        raise RuntimeError(f"ElevenLabs HTTP {resp.status_code}: {resp.text[:300]}")
    raise RuntimeError(f"ElevenLabs failed after {MAX_RETRIES} attempts")


def verify(text: str, path: Path) -> None:
    if not text.strip():
        return
    if not path.exists() or path.stat().st_size == 0:
        raise RuntimeError(f"TTS produced no audio: {path}")
    floor = len(text) / MAX_CHARS_PER_SECOND
    got = audio.duration(path)
    if got < floor:
        raise RuntimeError(f"TTS output looks truncated: {path.name} is {got:.1f}s for "
                           f"{len(text)} chars (expected at least {floor:.1f}s)")


def synthesize(text: str, out: Path) -> int:
    """Synthesize text (chunked if long) to one MP3. Returns characters billed."""
    chunks = chunk_text(text)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        paths: list[Path] = []
        ids: list[str] = []
        for i, chunk in enumerate(chunks):
            data, req_id = _request(chunk, ids)
            p = Path(tmp) / f"part{i:03d}.mp3"
            p.write_bytes(data)
            paths.append(p)
            if req_id:
                ids.append(req_id)
        staged = Path(tmp) / "joined.mp3"
        audio.concatenate(paths, staged)
        verify(text, staged)
        os.replace(staged, out)
    return sum(len(c) for c in chunks)


def digest(text: str) -> str:
    return hashlib.sha256(f"{PROVIDER}\x00{text}".encode("utf-8")).hexdigest()


def synthesize_cached(text: str, out: Path, synth=None) -> int:
    """Synthesize unless `out` already holds audio of exactly this text.

    Keyed on a hash of provider + text, not on file existence, so a
    pronunciation fix is always audible on the next run. Returns characters
    billed (0 on a cache hit)."""
    stamp = out.with_name(out.name + ".sha256")
    want = digest(text)
    if out.exists() and stamp.exists() and stamp.read_text().strip() == want:
        return 0
    # Drop the old stamp first so a crash mid-synthesis can't vouch for a bad file.
    stamp.unlink(missing_ok=True)
    billed = (synth or synthesize)(text, out)
    stamp.write_text(want)
    return billed
