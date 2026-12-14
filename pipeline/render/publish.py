"""Upload to R2 and write D1 (ported from research-to-podcast's
publish/r2_uploader.py and d1_writer.py). R2 keys and URL shapes match what
the site Worker and the 41 existing episodes use."""

from __future__ import annotations

import json
import os
from pathlib import Path

D1_API = "https://api.cloudflare.com/client/v4/accounts"
CONTENT_TYPES = {".mp3": "audio/mpeg", ".json": "application/json", ".md": "text/markdown",
                 ".png": "image/png", ".jpg": "image/jpeg"}


def r2_keys(slug: str) -> dict[str, str]:
    return {
        "audio": f"audio/{slug}.mp3",
        "article": f"articles/{slug}/article.md",
        "show_notes": f"articles/{slug}/show_notes.md",
        "episode": f"articles/{slug}/episode.json",
        "thumbnail": f"images/{slug}/thumbnail.png",
    }


def upload(files: dict[str, Path], slug: str) -> dict[str, str]:
    import boto3

    client = boto3.client(
        "s3",
        endpoint_url=f"https://{os.environ['CF_ACCOUNT_ID']}.r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
    )
    bucket = os.environ.get("CF_R2_BUCKET", "research-publisher-content")
    keys = r2_keys(slug)
    done = {}
    for name, path in files.items():
        key = keys[name]
        client.upload_file(str(path), bucket, key,
                           ExtraArgs={"ContentType": CONTENT_TYPES.get(path.suffix, "application/octet-stream")})
        done[name] = key
    return done


def d1(sql: str, params: list | None = None) -> list[dict]:
    import httpx

    url = f"{D1_API}/{os.environ['CF_ACCOUNT_ID']}/d1/database/{os.environ['CF_D1_DATABASE_ID']}/query"
    body: dict = {"sql": sql}
    if params:
        body["params"] = params
    resp = httpx.post(url, json=body, timeout=30.0,
                      headers={"Authorization": f"Bearer {os.environ['CF_API_TOKEN']}"})
    data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
    if resp.status_code != 200 or not data.get("success"):
        raise RuntimeError(f"D1 query failed ({resp.status_code}): {data.get('errors') or resp.text[:300]}")
    return (data.get("result") or [{}])[0].get("results", [])


def article_row(meta: dict, question: str, publish_date: str, feed: str,
                listen_minutes: int, site_url: str) -> dict:
    slug = meta["slug"]
    return {
        "id": slug,
        "title": meta["title"],
        "subtitle": meta.get("subtitle"),
        "description_short": meta.get("description_short"),
        "description_long": meta.get("description_long"),
        "categories": json.dumps(meta.get("categories", [])),
        "tags": json.dumps(meta.get("tags", [])),
        "publish_date": publish_date,
        "read_time_minutes": meta.get("read_time_minutes"),
        "listen_time_minutes": listen_minutes,
        "audio_url": f"{site_url}/audio/{slug}.mp3",
        "article_r2_path": r2_keys(slug)["article"],
        "youtube_title": meta.get("youtube_title"),
        "youtube_description": meta.get("youtube_description"),
        "youtube_tags": json.dumps(meta.get("youtube_tags", [])),
        "thumbnail_prompt": json.dumps(meta.get("image", {})),
        "thumbnail_url": f"/images/{slug}/thumbnail.png",
        "feed": feed,
        "question": question,
    }


def write_article(row: dict) -> None:
    """Upsert the article without disturbing bluesky_uri or created_at."""
    cols = list(row)
    placeholders = ", ".join(f"?{i}" for i in range(1, len(cols) + 1))
    updates = ", ".join(f"{c} = excluded.{c}" for c in cols if c != "id")
    d1(f"INSERT INTO articles ({', '.join(cols)}) VALUES ({placeholders}) "
       f"ON CONFLICT(id) DO UPDATE SET {updates}", list(row.values()))


def write_chapters(slug: str, markers: list[dict]) -> None:
    d1("DELETE FROM chapters WHERE article_id = ?1", [slug])
    for i, m in enumerate(markers):
        d1("INSERT INTO chapters (article_id, chapter_index, title, start_ms, spoken_transition) "
           "VALUES (?1, ?2, ?3, ?4, ?5)", [slug, i, m["title"], int(m["start_s"] * 1000), ""])


def write_costs(sql: str) -> None:
    for stmt in filter(None, (s.strip() for s in sql.split(";\n"))):
        d1(stmt.rstrip(";"))
