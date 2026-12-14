"""Cover image: the fixed sketchbook style from config/image-style.json plus
the subject the packaging agent chose (ported from research-to-podcast's
stages/image_gen.py)."""

from __future__ import annotations

import json
import os
from pathlib import Path

from pipeline.costs import REPO_ROOT

STYLE_PATH = REPO_ROOT / "config" / "image-style.json"
MAX_ATTEMPTS = 2

_SOFTEN = {"weapon": "tool", "battle": "contest", "war": "conflict", "blood": "energy",
           "death": "ending", "skull": "head", "anatomical": "structural"}


def load_style(path: Path = STYLE_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def build_prompt(image: dict, style: dict | None = None) -> str:
    style = style or load_style()
    accent = image.get("accent") or style["default_accent"]
    if accent not in style["accents"]:
        accent = style["default_accent"]
    subject = (image.get("subject") or "").strip()
    if subject and style["subject_suffix"] not in subject:
        subject = f"{subject}, {style['subject_suffix']}"
    parts = [
        "Using the base sketchbook spread image provided, draw onto it.\n",
        f"STYLE: {style['style']}\n",
        f"INK: {style['ink']}\n",
        f"WATERCOLOR: {style['watercolor'].format(accent=accent)}\n",
        f"ANNOTATION: {style['annotation']}\n",
        f"GUTTER: {style['gutter']}\n",
        f"QUALITY: {style['quality']}\n",
        f"RESTRICTIONS: {style['restrictions']}\n",
    ]
    if subject:
        parts.append(f"SUBJECT: {subject}\n")
    sketches = [s for s in image.get("marginal_sketches") or [] if s]
    if sketches:
        parts.append("MARGINAL SKETCHES: Scatter quick small sketches of these around the margins: "
                     + ", ".join(sketches) + "\n")
    return "\n".join(parts)


def soften(prompt: str) -> str:
    for old, new in _SOFTEN.items():
        prompt = prompt.replace(old, new)
    return prompt


def save_png(data: bytes, out: Path) -> None:
    """Write image bytes as a real PNG. Newer models return JPEG, and the
    site serves the cover as thumbnail.png."""
    import io

    from PIL import Image

    with Image.open(io.BytesIO(data)) as im:
        im.save(out, format="PNG")


def generate(image: dict, out: Path) -> int:
    """Generate the cover PNG. Returns the number of images billed."""
    from google import genai
    from google.genai import types

    style = load_style()
    client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])
    prompt = build_prompt(image, style)
    out.parent.mkdir(parents=True, exist_ok=True)
    billed = 0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = client.models.generate_content(
            model=style["model"], contents=[prompt],
            config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
        )
        billed += 1
        for part in response.parts or []:
            if part.inline_data is not None:
                save_png(part.inline_data.data, out)
                return billed
        prompt = soften(prompt)
    raise RuntimeError("image model returned no image")
