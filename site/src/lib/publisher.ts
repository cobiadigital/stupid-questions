import { Env, Article } from "./types";
import { postArticleToBluesky } from "./bluesky";

// How recent an article must be (by publish_date) to be auto-posted. This is the
// guard that prevents the very first cron run from back-posting the entire
// historical archive: anything older than this is assumed already-handled.
const POST_WINDOW_DAYS = 2;
// Cap per run so a backlog can't trigger a burst of posts / rate limits.
const MAX_PER_RUN = 5;

// Ensure the bluesky_uri column exists. ADD COLUMN throws "duplicate column"
// once it's already there, so this is effectively idempotent — letting a fresh
// deploy self-migrate without a manual `wrangler d1 execute` step (handy when
// deploys happen via Git integration rather than a local CLI).
async function ensureSchema(env: Env): Promise<void> {
  try {
    await env.DB.prepare(
      "ALTER TABLE articles ADD COLUMN bluesky_uri TEXT",
    ).run();
    console.log("[bluesky] added bluesky_uri column");
  } catch (err) {
    if (!/duplicate column/i.test(String(err))) {
      console.error("[bluesky] ensureSchema error:", err);
    }
  }
}

// Find recent articles that have not been posted to Bluesky yet and post them,
// recording the resulting at:// URI so each article is only ever posted once.
export async function publishNewArticles(env: Env): Promise<void> {
  if (!env.BLUESKY_PASSWORD) {
    console.log("[bluesky] BLUESKY_PASSWORD not set; skipping auto-post");
    return;
  }

  await ensureSchema(env);

  const { results } = await env.DB.prepare(
    `SELECT * FROM articles
       WHERE bluesky_uri IS NULL
         AND feed = 'main'
         AND date(publish_date) >= date('now', ?)
       ORDER BY publish_date ASC
       LIMIT ?`,
  )
    .bind(`-${POST_WINDOW_DAYS} days`, MAX_PER_RUN)
    .all<Article>();

  for (const article of results || []) {
    try {
      const uri = await postArticleToBluesky(env, article);
      await env.DB.prepare("UPDATE articles SET bluesky_uri = ? WHERE id = ?")
        .bind(uri, article.id)
        .run();
      console.log(`[bluesky] posted ${article.id} -> ${uri}`);
    } catch (err) {
      console.error(`[bluesky] failed to post ${article.id}:`, err);
    }
  }
}
