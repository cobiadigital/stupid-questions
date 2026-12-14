import { Env, Article } from "./types";

function siteBase(env: Env): string {
  return (env.SITE_URL || "").replace(/\/+$/, "");
}

// Turn a possibly-relative path into an absolute URL on the site origin.
// Pass-through for values that are already absolute (http/https).
export function absoluteUrl(env: Env, path: string | null | undefined): string | undefined {
  if (!path) return undefined;
  if (/^https?:\/\//i.test(path)) return path;
  return `${siteBase(env)}/${path.replace(/^\/+/, "")}`;
}

export function articleUrl(env: Env, slug: string): string {
  return `${siteBase(env)}/article/${encodeURIComponent(slug)}`;
}

// Absolute URL of the article's preview image, if it has one.
export function articleImageUrl(env: Env, article: Article): string | undefined {
  return absoluteUrl(env, article.thumbnail_url);
}

// Convert an at:// post URI into a bsky.app web link so visitors can open the
// thread. Returns undefined if the article hasn't been posted yet.
export function blueskyPostWebUrl(
  env: Env,
  atUri: string | null,
): string | undefined {
  if (!atUri) return undefined;
  const rkey = atUri.split("/").pop();
  if (!rkey) return undefined;
  const handle = (env.BLUESKY_HANDLE || "").replace(/^@/, "");
  return `https://bsky.app/profile/${handle}/post/${rkey}`;
}
