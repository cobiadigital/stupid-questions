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
  bluesky_uri   TEXT                     -- at:// URI of the Bluesky post; NULL = not yet posted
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
