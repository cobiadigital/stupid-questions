# Bluesky integration

Each published article is automatically posted to Bluesky as an
`app.bsky.feed.post` with a link-card back to the article. The card image,
title, and description come from the Open Graph tags rendered on each article
page.

## How it works

- **Link cards** — `src/templates/layout.ts` emits `og:`/`twitter:` meta tags.
  The article handler fills them from the article's title, `description_short`,
  and `thumbnail_url`. This is what Bluesky reads to build the preview card.
- **Posting** — A Cron Trigger (`*/30 * * * *`, see `wrangler.toml`) runs
  `scheduled()` in `src/index.ts`, which calls `publishNewArticles()`. That
  finds articles with `bluesky_uri IS NULL` published in the last 2 days, posts
  each via `src/lib/bluesky.ts`, and stores the returned `at://` URI so each
  article is only posted once.
- **Back-link** — Once posted, the "Discuss on Bluesky" link on the article
  page points at the actual post thread.

The 2-day window is the guard that stops the first run from back-posting the
entire archive. Only recent, not-yet-posted articles go out.

## One-time setup

1. **Create a Bluesky app password** (not your real password):
   Bluesky → Settings → App Passwords → Add. Copy the generated value.

2. **Store the app password as a Worker secret.** Either run
   `wrangler secret put BLUESKY_PASSWORD`, or in the Cloudflare dashboard:
   Worker → Settings → Variables and Secrets → add `BLUESKY_PASSWORD` as a
   **Secret** (not a plain text variable).

3. **Deploy** (`npm run deploy`, or merge if deploys run via Git integration).
   This registers the Cron Trigger.

The `bluesky_uri` column is created automatically on the first cron run (see
`ensureSchema` in `src/lib/publisher.ts`), so no manual migration is required.
If you prefer to run it by hand anyway: `npm run db:migrate:bluesky` (or paste
`schema/0002_bluesky.sql` into the D1 console in the dashboard).

`BLUESKY_HANDLE` is already set in `wrangler.toml`. `BLUESKY_SERVICE` is
optional and defaults to `https://bsky.social`.

## Testing

Trigger the scheduled handler locally without waiting for the cron:

```sh
wrangler dev
# in another shell:
curl "http://localhost:8787/__scheduled?cron=*/30+*+*+*+*"
```

To verify a card without posting, paste an article URL into
https://cardyb.bsky.app/ or the Bluesky composer.
