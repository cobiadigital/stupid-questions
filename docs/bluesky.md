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

2. **Add the column to the production database:**
   ```sh
   npm run db:migrate:bluesky
   ```
   (Runs `schema/0002_bluesky.sql`. New databases get it from `d1_init.sql`.)

3. **Store the app password as a Worker secret:**
   ```sh
   wrangler secret put BLUESKY_PASSWORD
   ```

4. **Deploy** (this also registers the Cron Trigger):
   ```sh
   npm run deploy
   ```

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
