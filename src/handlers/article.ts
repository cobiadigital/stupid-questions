import { Context } from "hono";
import { Env, Article, Chapter } from "../lib/types";
import { layout } from "../templates/layout";
import { articlePage } from "../templates/article";
import { renderMarkdown } from "../lib/markdown";
import { articleUrl, articleImageUrl, blueskyPostWebUrl } from "../lib/url";

export async function handleArticle(
  c: Context<{ Bindings: Env }>,
): Promise<Response> {
  const slug = c.req.param("slug");

  const article = await c.env.DB.prepare(
    "SELECT * FROM articles WHERE id = ?",
  )
    .bind(slug)
    .first<Article>();

  if (!article) {
    return c.html(
      layout(
        "Not Found",
        c.env.SITE_TITLE,
        `<div class="text-center py-16">
          <h1 class="text-2xl font-bold">Article not found</h1>
          <a href="/" class="text-blue-600 hover:underline mt-4 inline-block">Back to home</a>
        </div>`,
      ),
      404,
    );
  }

  // Fetch article markdown from R2
  const r2Path = article.article_r2_path || `articles/${slug}/article.md`;
  const r2Object = await c.env.CONTENT.get(r2Path);

  let renderedHtml =
    '<p class="text-gray-500">Article content not available.</p>';
  if (r2Object) {
    const markdown = await r2Object.text();
    renderedHtml = renderMarkdown(markdown);
  }

  // Fetch chapters from D1
  const { results: chapters } = await c.env.DB.prepare(
    "SELECT * FROM chapters WHERE article_id = ? ORDER BY chapter_index ASC",
  )
    .bind(slug)
    .all<Chapter>();

  const content = articlePage(
    article,
    renderedHtml,
    chapters || [],
    blueskyPostWebUrl(c.env, article.bluesky_uri),
  );
  return c.html(
    layout(article.title, c.env.SITE_TITLE, content, {
      type: "article",
      description:
        article.description_short || article.subtitle || undefined,
      url: articleUrl(c.env, article.id),
      image: articleImageUrl(c.env, article),
    }),
  );
}
