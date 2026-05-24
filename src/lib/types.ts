export interface Env {
  CONTENT: R2Bucket;
  DB: D1Database;
  SITE_TITLE: string;
  SITE_URL: string;
  PODCAST_AUTHOR: string;
  PODCAST_EMAIL: string;
  BLUESKY_HANDLE: string;
}

export interface Article {
  id: string;
  title: string;
  subtitle: string | null;
  description_short: string | null;
  description_long: string | null;
  categories: string | null;
  tags: string | null;
  publish_date: string;
  read_time_minutes: number | null;
  listen_time_minutes: number | null;
  audio_url: string | null;
  overview_audio_url: string | null;
  transcript_url: string | null;
  article_r2_path: string | null;
  youtube_title: string | null;
  youtube_description: string | null;
  youtube_tags: string | null;
  thumbnail_prompt: string | null;
  thumbnail_url: string | null;
  feed: string;
  created_at: string;
}

export interface Chapter {
  id: number;
  article_id: string;
  chapter_index: number;
  title: string | null;
  start_ms: number | null;
  spoken_transition: string | null;
}

export function parseJsonArray(raw: string | null): string[] {
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
