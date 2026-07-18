import { Env, Article } from "./types";
import { articleUrl, articleImageUrl } from "./url";

// Minimal AT Protocol (Bluesky) client built on plain fetch — no SDK needed.
// Flow: createSession (login with handle + app password) -> uploadBlob (thumb)
// -> createRecord (app.bsky.feed.post with an external link-card embed).

const DEFAULT_SERVICE = "https://bsky.social";
const MAX_POST_TEXT = 300; // Bluesky post graphemes limit

interface Session {
  accessJwt: string;
  did: string;
}

interface BlobRef {
  $type: "blob";
  ref: { $link: string };
  mimeType: string;
  size: number;
}

function service(env: Env): string {
  return (env.BLUESKY_SERVICE || DEFAULT_SERVICE).replace(/\/+$/, "");
}

// Handle used to log in: strip a leading "@" if present.
function identifier(env: Env): string {
  return (env.BLUESKY_HANDLE || "").replace(/^@/, "").trim();
}

async function createSession(env: Env): Promise<Session> {
  const res = await fetch(`${service(env)}/xrpc/com.atproto.server.createSession`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      identifier: identifier(env),
      password: env.BLUESKY_PASSWORD,
    }),
  });
  if (!res.ok) {
    throw new Error(`createSession failed: ${res.status} ${await res.text()}`);
  }
  const data = (await res.json()) as { accessJwt: string; did: string };
  return { accessJwt: data.accessJwt, did: data.did };
}

const IMAGE_MIME: Record<string, string> = {
  png: "image/png",
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  webp: "image/webp",
};

// Load the thumbnail's bytes. Our images live in the CONTENT R2 bucket and the
// /images/* route is served by this very Worker, so fetching the site URL over
// HTTP is a same-zone subrequest — Cloudflare blocks those, which is why cards
// never got a thumbnail. Read straight from R2 for our own URLs; plain fetch
// only for genuinely external ones.
async function fetchImageBytes(
  env: Env,
  imageUrl: string,
): Promise<{ bytes: ArrayBuffer; mime: string } | null> {
  let path: string | null = null;
  try {
    path = new URL(imageUrl, env.SITE_URL).pathname;
  } catch {
    path = null;
  }
  if (path && path.startsWith("/images/")) {
    const key = decodeURIComponent(path.replace(/^\/+/, ""));
    const object = await env.CONTENT.get(key);
    if (!object) return null;
    const ext = key.split(".").pop()?.toLowerCase() || "";
    const mime =
      object.httpMetadata?.contentType || IMAGE_MIME[ext] || "image/jpeg";
    return { bytes: await object.arrayBuffer(), mime };
  }

  const res = await fetch(imageUrl);
  if (!res.ok) return null;
  const mime = res.headers.get("content-type") || "image/jpeg";
  if (!mime.startsWith("image/")) return null;
  return { bytes: await res.arrayBuffer(), mime };
}

// Fetch an image and upload it as a blob so it can be used as the card thumbnail.
// Returns null on any failure — a missing thumbnail should not block the post.
async function uploadThumb(
  env: Env,
  session: Session,
  imageUrl: string | undefined,
): Promise<BlobRef | null> {
  if (!imageUrl) return null;
  try {
    const img = await fetchImageBytes(env, imageUrl);
    if (!img) return null;
    const { bytes, mime } = img;
    // Bluesky rejects blobs larger than ~1MB for embeds.
    if (bytes.byteLength > 1_000_000) return null;

    const res = await fetch(`${service(env)}/xrpc/com.atproto.repo.uploadBlob`, {
      method: "POST",
      headers: {
        "Content-Type": mime,
        Authorization: `Bearer ${session.accessJwt}`,
      },
      body: bytes,
    });
    if (!res.ok) return null;
    const data = (await res.json()) as { blob: BlobRef };
    return data.blob;
  } catch {
    return null;
  }
}

function truncate(text: string, max: number): string {
  if (text.length <= max) return text;
  return text.slice(0, max - 1).trimEnd() + "…";
}

// Post a single article to Bluesky. Returns the at:// URI of the created post.
export async function postArticleToBluesky(
  env: Env,
  article: Article,
): Promise<string> {
  if (!env.BLUESKY_PASSWORD) {
    throw new Error("BLUESKY_PASSWORD secret is not set");
  }
  if (!identifier(env)) {
    throw new Error("BLUESKY_HANDLE is not set");
  }

  const session = await createSession(env);

  const url = articleUrl(env, article.id);

  const thumb = await uploadThumb(env, session, articleImageUrl(env, article));

  const external: Record<string, unknown> = {
    uri: url,
    title: truncate(article.title, 300),
    // Deliberately empty: the excerpt is the post text, so the card shows
    // just image + title + domain and nothing repeats.
    description: "",
  };
  if (thumb) external.thumb = thumb;

  // Post text: the hook/excerpt. Title, image, and link ride in the embed card.
  const text = truncate(
    article.description_short || article.subtitle || article.title,
    MAX_POST_TEXT,
  );

  const record = {
    $type: "app.bsky.feed.post",
    text,
    createdAt: new Date().toISOString(),
    langs: ["en"],
    embed: {
      $type: "app.bsky.embed.external",
      external,
    },
  };

  const res = await fetch(`${service(env)}/xrpc/com.atproto.repo.createRecord`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${session.accessJwt}`,
    },
    body: JSON.stringify({
      repo: session.did,
      collection: "app.bsky.feed.post",
      record,
    }),
  });
  if (!res.ok) {
    throw new Error(`createRecord failed: ${res.status} ${await res.text()}`);
  }
  const data = (await res.json()) as { uri: string };
  return data.uri;
}
