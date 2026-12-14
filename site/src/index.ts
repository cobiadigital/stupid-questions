import { Hono } from "hono";
import { Env } from "./lib/types";
import { handleHome } from "./handlers/home";
import { handleArticle } from "./handlers/article";
import { handleCategory } from "./handlers/category";
import { handleAudio, handleFeed, handleImage } from "./handlers/assets";
import { publishNewArticles } from "./lib/publisher";
import { handleAdminCosts } from "./handlers/admin";

const app = new Hono<{ Bindings: Env }>();

// Pages
app.get("/", handleHome);
app.get("/article/:slug", handleArticle);
app.get("/category/:name", handleCategory);

// RSS feeds: main is built from D1, overview is proxied from R2
app.get("/feed.xml", (c) => handleFeed(c, "main"));
app.get("/overview-feed.xml", (c) => handleFeed(c, "overview"));

// Private cost report (needs ?key=ADMIN_KEY)
app.get("/admin/costs", handleAdminCosts);

// Asset proxies (from R2)
app.get("/audio/:filename", handleAudio);
app.get("/images/:filename", handleImage);
app.get("/images/:slug/:filename", handleImage);

// 404 fallback
app.notFound((c) => {
  const siteTitle = c.env.SITE_TITLE || "Ben Brenner Asks Stupid Questions";
  return c.html(
    `<!DOCTYPE html>
<html><head><title>Not Found</title><script src="https://cdn.tailwindcss.com"></script></head>
<body class="bg-gray-50 flex items-center justify-center min-h-screen">
  <div class="text-center">
    <h1 class="text-4xl font-bold text-gray-900 mb-4">404</h1>
    <p class="text-gray-600 mb-4">Page not found</p>
    <a href="/" class="text-blue-600 hover:underline">Back to ${siteTitle}</a>
  </div>
</body></html>`,
    404,
  );
});

export default {
  fetch: app.fetch,
  // Cron Trigger: post any new articles to Bluesky. Schedule is set in wrangler.toml.
  async scheduled(
    _event: ScheduledController,
    env: Env,
    ctx: ExecutionContext,
  ): Promise<void> {
    ctx.waitUntil(publishNewArticles(env));
  },
};
