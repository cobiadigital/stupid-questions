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

// Fetch an image and upload it as a blob so it can be used as the card thumbnail.
// Returns null on any failure — a missing thumbnail should not block the post.
async function uploadThumb(
  env: Env,
  session: Session,
  imageUrl: string | undefined,
): Promise<BlobRef | null> {
  if (!imageUrl) return null;
  try {
    const img = await fetch(imageUrl);
    if (!img.ok) return null;
    const mime = img.headers.get("content-type") || "image/jpeg";
    if (!mime.startsWith("image/")) return null;
    const bytes = await img.arrayBuffer();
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
  const cardTitle = article.title;
  const cardDescription =
    article.description_short || article.subtitle || "";

  const thumb = await uploadThumb(env, session, articleImageUrl(env, article));

  const external: Record<string, unknown> = {
    uri: url,
    title: truncate(cardTitle, 300),
    description: truncate(cardDescription, 1000),
  };
  if (thumb) external.thumb = thumb;

  // Post text: the question/title. The link itself rides in the embed card.
  const text = truncate(article.title, MAX_POST_TEXT);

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
