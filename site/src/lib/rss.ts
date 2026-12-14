import { Env, Article, parseJsonArray } from "./types";

// Builds the podcast RSS feed from D1. Mirrors the feed research-to-podcast
// used to write to R2 (same channel fields, guids "<id>-main" and
// "<id>-overview", enclosure URLs and itunes tags), so podcast apps see the
// same episodes and don't re-download anything. Only feed = 'main' articles
// are listed; test episodes stay unlisted.

const CHANNEL_DESCRIPTION =
  "Ben Brenner asks stupid questions so you don't have to. Kelly is so tired of me talking about this.";

export function xmlEscape(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// "2026-11-28" -> "Sat, 28 Nov 2026 00:00:00 +0000", as the Python generator did.
export function rfc822(date: string): string {
  const d = new Date(/^\d{4}-\d{2}-\d{2}$/.test(date) ? `${date}T00:00:00Z` : date);
  if (isNaN(d.getTime())) return date;
  const pad = (n: number) => n.toString().padStart(2, "0");
  return `${DAYS[d.getUTCDay()]}, ${pad(d.getUTCDate())} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()} ${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())} +0000`;
}

export interface FeedItem {
  article: Article;
  audioUrl: string;
  guidSuffix: "main" | "overview";
  title: string;
  length: number;
}

function absolute(base: string, url: string): string {
  return url.startsWith("/") ? base + url : url;
}

export function renderItem(base: string, it: FeedItem): string {
  const a = it.article;
  const categories = parseJsonArray(a.categories);
  return `    <item>
      <title>${xmlEscape(it.title)}</title>
      <link>${xmlEscape(`${base}/article/${a.id}`)}</link>
      <description>${xmlEscape(a.description_short || "")}</description>
      <guid isPermaLink="false">${xmlEscape(`${a.id}-${it.guidSuffix}`)}</guid>
      <pubDate>${rfc822(a.publish_date)}</pubDate>
      <enclosure url="${xmlEscape(absolute(base, it.audioUrl))}" type="audio/mpeg" length="${it.length}" />
      <itunes:duration>${(a.listen_time_minutes || 0) * 60}</itunes:duration>
      <itunes:summary>${xmlEscape(a.description_long || a.description_short || "")}</itunes:summary>${
        categories.length ? `\n      <itunes:keywords>${xmlEscape(categories.join(", "))}</itunes:keywords>` : ""
      }
    </item>`;
}

export function renderFeed(env: Env, items: FeedItem[]): string {
  const base = (env.SITE_URL || "").replace(/\/+$/, "");
  const author = xmlEscape(env.PODCAST_AUTHOR || "");
  return `<?xml version='1.0' encoding='UTF-8'?>
<rss xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:content="http://purl.org/rss/1.0/modules/content/" version="2.0">
  <channel>
    <title>${xmlEscape(env.SITE_TITLE || "Ben Brenner Asks Stupid Questions")}</title>
    <link>${xmlEscape(base)}</link>
    <description>${xmlEscape(CHANNEL_DESCRIPTION)}</description>
    <language>en-us</language>
    <itunes:author>${author}</itunes:author>
    <itunes:explicit>no</itunes:explicit>
    <itunes:owner>
      <itunes:name>${author}</itunes:name>
      <itunes:email>${xmlEscape(env.PODCAST_EMAIL || "")}</itunes:email>
    </itunes:owner>
    <itunes:image href="${xmlEscape(`${base}/images/ben-brenner-asks-stupid-questions.jpg`)}" />
${items.map((it) => renderItem(base, it)).join("\n")}
  </channel>
</rss>
`;
}

// R2 key for an /audio/<file> URL, used to read the enclosure length.
export function audioKey(url: string): string | null {
  const m = url.match(/\/audio\/([^/?#]+)$/);
  return m ? `audio/${m[1]}` : null;
}

export async function buildFeed(env: Env): Promise<string> {
  const { results } = await env.DB.prepare(
    "SELECT * FROM articles WHERE feed = 'main' ORDER BY publish_date DESC",
  ).all<Article>();

  const wanted: Omit<FeedItem, "length">[] = [];
  for (const a of results || []) {
    if (a.audio_url) wanted.push({ article: a, audioUrl: a.audio_url, guidSuffix: "main", title: a.title });
    if (a.overview_audio_url)
      wanted.push({ article: a, audioUrl: a.overview_audio_url, guidSuffix: "overview", title: `Overview: ${a.title}` });
  }
  const items = await Promise.all(
    wanted.map(async (w) => {
      const key = audioKey(w.audioUrl);
      const head = key ? await env.CONTENT.head(key) : null;
      return { ...w, length: head?.size ?? 0 };
    }),
  );
  return renderFeed(env, items);
}
