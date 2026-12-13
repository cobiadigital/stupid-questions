-- Migration 0003: store the listener's question and per-episode costs.
-- Additive only: one nullable column and one new table. Safe to run once on
-- the live database:
--   cd site && npm run db:migrate:0003
-- or paste this file into the D1 console in the Cloudflare dashboard.

-- The question Ben asked, as markdown (usually a short multi-part list).
-- Read in the intro and shown at the top of the article. NULL for the
-- episodes published before the agent pipeline.
ALTER TABLE articles ADD COLUMN question TEXT;

-- One row per stage (or per render line item) per run. usd is computed with
-- the prices in config/prices.json at run time, and prices_version records
-- which price table was used, so past rows keep the price they were
-- computed with.
CREATE TABLE episode_costs (
  id                  INTEGER PRIMARY KEY AUTOINCREMENT,
  article_id          TEXT NOT NULL,          -- episode slug (articles.id once published)
  run_id              TEXT NOT NULL,          -- one pipeline run; reruns get a new id
  stage               TEXT NOT NULL,          -- research, story_editor, writer, fact_check, packaging, image, tts
  model               TEXT,                   -- model or service id, e.g. claude-opus-5-5, elevenlabs
  input_tokens        INTEGER DEFAULT 0,
  cache_write_tokens  INTEGER DEFAULT 0,
  cache_read_tokens   INTEGER DEFAULT 0,
  output_tokens       INTEGER DEFAULT 0,
  web_searches        INTEGER DEFAULT 0,
  tts_characters      INTEGER DEFAULT 0,
  images              INTEGER DEFAULT 0,
  usd                 REAL NOT NULL DEFAULT 0,
  billing             TEXT NOT NULL DEFAULT 'api',  -- api = billed; subscription = API-equivalent only
  estimated           INTEGER NOT NULL DEFAULT 0,   -- 1 when token counts are estimates
  prices_version      TEXT,
  run_date            TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX idx_episode_costs_article ON episode_costs(article_id);
CREATE INDEX idx_episode_costs_run_date ON episode_costs(run_date);
