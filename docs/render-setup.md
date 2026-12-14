# Render and publish setup

The **Render and publish episode** Action (`.github/workflows/render.yml`)
voices an episode with ElevenLabs, stitches it with ffmpeg, draws the cover
with Gemini, and (with *publish* ticked) uploads to R2 and writes D1.

## One-time: repository secrets

GitHub → this repo → Settings → Secrets and variables → Actions → New
repository secret. These are the same values the old pipeline kept in
`~/research-to-pod.env` on the Lightsail box.

| Secret | What it is |
|---|---|
| `ELEVENLABS_API_KEY` | ElevenLabs API key |
| `ELEVENLABS_VOICE_ID` | Optional fallback. The narrator voice id now lives in `config/voice.json` (not a secret) |
| `GOOGLE_API_KEY` | Gemini key, used only for the cover image |
| `CF_ACCOUNT_ID` | Cloudflare account id |
| `CF_API_TOKEN` | Cloudflare API token with D1 edit permission |
| `R2_ACCESS_KEY_ID` | R2 S3 access key id |
| `R2_SECRET_ACCESS_KEY` | R2 S3 secret |

The D1 database id, R2 bucket name and site URL are not secret and are set in
the workflow file.

## Running it

Actions → Render and publish episode → Run workflow:

- **slug**: the folder under `episodes/`
- **publish**: off renders only (the MP3 is attached to the run for 14 days)
- **feed**: `test` publishes unlisted (hidden from the home page, RSS and
  Bluesky once the site filters by feed); `main` is public
- **redo image**: draw a new cover

Narration is cached per segment, so a rerun after a lexicon fix pays only for
the segments whose text changed. The run commits `render.json` and
`costs.json` back to the episode folder.

## Locally (optional)

```
pip install -r pipeline/requirements.txt   # plus ffmpeg
python -m pipeline.render <slug> [--publish --feed test]
```

## Site settings

- **Test episodes** (`feed = test`) are hidden from the home page, category
  pages, the RSS feed and Bluesky, but their article page works by direct
  link: `https://questions.brenner.social/article/<slug>`.
- **Costs page:** add a Worker secret named `ADMIN_KEY` (Cloudflare dashboard →
  the Worker → Settings → Variables and Secrets) with any long random value,
  then open `https://questions.brenner.social/admin/costs?key=<that value>`.
- The podcast RSS feed (`/feed.xml`) is now built from D1 on each request
  (cached 15 minutes), with the same guids and fields as the old R2 file. If D1
  fails it falls back to the last R2 copy.
