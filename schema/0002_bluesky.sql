-- Migration: track which articles have been posted to Bluesky.
-- Run once against an existing database:
--   wrangler d1 execute research-publisher-db --remote --file=schema/0002_bluesky.sql
ALTER TABLE articles ADD COLUMN bluesky_uri TEXT;
