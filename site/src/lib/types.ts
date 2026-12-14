export interface Env {
  CONTENT: R2Bucket;
  DB: D1Database;
  SITE_TITLE: string;
  SITE_URL: string;
  PODCAST_AUTHOR: string;
  PODCAST_EMAIL: string;
  BLUESKY_HANDLE: string;
  // atproto PDS/entryway base URL, e.g. https://bsky.social (optional override)
  BLUESKY_SERVICE?: string;
  // Bluesky app password (NOT your account password) — set via `wrangler secret put`
  BLUESKY_PASSWORD?: string;
  // Key for /admin/costs — set via `wrangler secret put ADMIN_KEY` or the dashboard
  ADMIN_KEY?: string;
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
  // at:// URI of the Bluesky post once this article has been posted; null = not yet posted
  bluesky_uri: string | null;
  // The question as Ben asked it (markdown-ish text); null for pre-agent episodes
  question?: string | null;
}

// Open Graph / Twitter card metadata for rendering a rich link preview
// (this is what Bluesky reads to build the link card for a shared URL)
export interface PageMeta {
  description?: string;
  image?: string;
  url?: string;
  type?: "website" | "article";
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
