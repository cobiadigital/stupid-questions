import { Context } from "hono";
import { Env } from "../lib/types";
import { buildFeed } from "../lib/rss";

export async function handleAudio(
  c: Context<{ Bindings: Env }>,
): Promise<Response> {
  const filename = c.req.param("filename");

  if (!filename || filename.includes("..") || filename.includes("/")) {
    return c.text("Bad request", 400);
  }

  const r2Key = `audio/${filename}`;
  const rangeHeader = c.req.header("Range");

  // Use R2's native range support for efficient audio seeking
  if (rangeHeader) {
    const match = rangeHeader.match(/bytes=(\d+)-(\d*)/);
    if (match) {
      // First get the object metadata to know total size
      const head = await c.env.CONTENT.head(r2Key);
      if (!head) return c.text("Not found", 404);

      const total = head.size;
      const start = parseInt(match[1], 10);
      const end = match[2] ? parseInt(match[2], 10) : total - 1;

      const object = await c.env.CONTENT.get(r2Key, {
        range: { offset: start, length: end - start + 1 },
      });
      if (!object) return c.text("Not found", 404);

      return new Response(object.body, {
        status: 206,
        headers: {
          "Content-Type": "audio/mpeg",
          "Content-Range": `bytes ${start}-${end}/${total}`,
          "Content-Length": (end - start + 1).toString(),
          "Accept-Ranges": "bytes",
          "Cache-Control": "public, max-age=86400, immutable",
        },
      });
    }
  }

  const object = await c.env.CONTENT.get(r2Key);
  if (!object) return c.text("Not found", 404);

  const headers: Record<string, string> = {
    "Content-Type": "audio/mpeg",
    "Accept-Ranges": "bytes",
    "Cache-Control": "public, max-age=86400, immutable",
  };
  if (object.size) {
    headers["Content-Length"] = object.size.toString();
  }

  return new Response(object.body, { headers });
}

const IMAGE_TYPES: Record<string, string> = {
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".png": "image/png",
  ".webp": "image/webp",
};

export async function handleImage(
  c: Context<{ Bindings: Env }>,
): Promise<Response> {
  const slug = c.req.param("slug");
  const filename = c.req.param("filename");

  if (!filename || filename.includes("..")) {
    return c.text("Bad request", 400);
  }
  if (slug && slug.includes("..")) {
    return c.text("Bad request", 400);
  }

  const r2Key = slug ? `images/${slug}/${filename}` : `images/${filename}`;
  const object = await c.env.CONTENT.get(r2Key);
  if (!object) return c.text("Not found", 404);

  const ext = "." + filename.split(".").pop()?.toLowerCase();
  const contentType = IMAGE_TYPES[ext] || "application/octet-stream";

  return new Response(object.body, {
    headers: {
      "Content-Type": contentType,
      "Cache-Control": "public, max-age=86400, immutable",
    },
  });
}

export async function handleFeed(
  c: Context<{ Bindings: Env }>,
  feedType: "main" | "overview",
): Promise<Response> {
  if (feedType === "main") {
    // Built from D1 so test episodes (feed = 'test') stay unlisted. Falls back
    // to the last feed the old pipeline wrote to R2 if D1 is unavailable.
    try {
      return new Response(await buildFeed(c.env), {
        headers: {
          "Content-Type": "application/xml; charset=utf-8",
          "Cache-Control": "public, max-age=900",
        },
      });
    } catch (err) {
      console.error("[feed] D1 feed failed, serving R2 copy:", err);
    }
  }
  const r2Key = feedType === "main" ? "feeds/main.xml" : "feeds/overview.xml";
  const object = await c.env.CONTENT.get(r2Key);

  if (!object) return c.text("Feed not found", 404);

  return new Response(object.body, {
    headers: {
      "Content-Type": "application/xml; charset=utf-8",
      "Cache-Control": "public, max-age=3600",
    },
  });
}
