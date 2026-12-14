-- D1 schema for research-publisher

CREATE TABLE articles (
  id            TEXT PRIMARY KEY,        -- slug
  title         TEXT NOT NULL,
  subtitle      TEXT,
  description_short TEXT,
  description_long  TEXT,
  categories    TEXT,                    -- JSON array stored as text
  tags          TEXT,                    -- JSON array stored as text
  publish_date  TEXT NOT NULL,
  read_time_minutes INTEGER,
  listen_time_minutes INTEGER,
  audio_url     TEXT,
  overview_audio_url TEXT,
  transcript_url TEXT,
  article_r2_path TEXT,
  youtube_title TEXT,
  youtube_description TEXT,
  youtube_tags  TEXT,
  thumbnail_prompt TEXT,
  thumbnail_url TEXT,
  feed          TEXT DEFAULT 'main',
  created_at    TEXT DEFAULT (datetime('now')),
  bluesky_uri   TEXT,                    -- at:// URI of the Bluesky post; NULL = not yet posted
  question      TEXT                     -- the question as asked (markdown); NULL for pre-agent episodes
);

CREATE TABLE chapters (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  article_id    TEXT NOT NULL REFERENCES articles(id),
  chapter_index INTEGER NOT NULL,
  title         TEXT,
  start_ms      INTEGER,
  spoken_transition TEXT
);

CREATE INDEX idx_articles_publish_date ON articles(publish_date DESC);
CREATE INDEX idx_articles_categories ON articles(categories);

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
