import { Context } from "hono";
import { Env, Article } from "../lib/types";
import { layout } from "../templates/layout";
import { homePage } from "../templates/home";

export async function handleHome(
  c: Context<{ Bindings: Env }>,
): Promise<Response> {
  const { results } = await c.env.DB.prepare(
    "SELECT * FROM articles WHERE feed = 'main' ORDER BY publish_date DESC LIMIT 50",
  ).all<Article>();

  const content = homePage(results || []);
  return c.html(layout("Home", c.env.SITE_TITLE, content));
}
