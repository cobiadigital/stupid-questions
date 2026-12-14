import { Context } from "hono";
import { Env, Article } from "../lib/types";
import { layout } from "../templates/layout";
import { categoryPage } from "../templates/category";

export async function handleCategory(
  c: Context<{ Bindings: Env }>,
): Promise<Response> {
  const name = decodeURIComponent(c.req.param("name"));

  // categories column stores JSON arrays as text, e.g. '["Neuroscience","Psychology"]'
  // The double quotes in the LIKE pattern prevent partial matches
  const { results } = await c.env.DB.prepare(
    "SELECT * FROM articles WHERE feed = 'main' AND categories LIKE ? ORDER BY publish_date DESC",
  )
    .bind(`%"${name}"%`)
    .all<Article>();

  const content = categoryPage(name, results || []);
  return c.html(layout(`Category: ${name}`, c.env.SITE_TITLE, content));
}
