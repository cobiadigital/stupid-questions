import { Context } from "hono";
import { Env, escapeHtml } from "../lib/types";
import { layout } from "../templates/layout";

// Private cost report. Open /admin/costs?key=<ADMIN_KEY>. Returns 404 when
// ADMIN_KEY isn't set or the key is wrong, so the page isn't discoverable.

interface EpisodeRow {
  article_id: string;
  title: string | null;
  usd: number;
  estimated: number;
  last_run: string;
}
interface MonthRow {
  month: string;
  usd: number;
  episodes: number;
}
interface StageRow {
  stage: string;
  usd: number;
}

function safeEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

const money = (n: number) => `$${(n || 0).toFixed(2)}`;

function table(head: string[], rows: string[][]): string {
  const th = head.map((h) => `<th class="text-left font-semibold py-2 pr-4">${h}</th>`).join("");
  const body = rows
    .map(
      (r) =>
        `<tr class="border-t border-gray-200">${r
          .map((cell) => `<td class="py-2 pr-4 align-top">${cell}</td>`)
          .join("")}</tr>`,
    )
    .join("");
  return `<div class="overflow-x-auto">
    <table class="w-full text-base"><thead><tr>${th}</tr></thead><tbody>${body}</tbody></table>
  </div>`;
}

export async function handleAdminCosts(c: Context<{ Bindings: Env }>): Promise<Response> {
  const key = c.env.ADMIN_KEY;
  if (!key || !safeEqual(c.req.query("key") || "", key)) return c.notFound();

  let episodes: EpisodeRow[] = [];
  let months: MonthRow[] = [];
  let stages: StageRow[] = [];
  try {
    episodes =
      (
        await c.env.DB.prepare(
          `SELECT e.article_id, a.title, SUM(e.usd) AS usd, MAX(e.estimated) AS estimated,
                  MAX(e.run_date) AS last_run
             FROM episode_costs e LEFT JOIN articles a ON a.id = e.article_id
            GROUP BY e.article_id ORDER BY last_run DESC LIMIT 100`,
        ).all<EpisodeRow>()
      ).results || [];
    months =
      (
        await c.env.DB.prepare(
          `SELECT substr(run_date, 1, 7) AS month, SUM(usd) AS usd,
                  COUNT(DISTINCT article_id) AS episodes
             FROM episode_costs GROUP BY month ORDER BY month DESC LIMIT 24`,
        ).all<MonthRow>()
      ).results || [];
    stages =
      (
        await c.env.DB.prepare(
          "SELECT stage, SUM(usd) AS usd FROM episode_costs GROUP BY stage ORDER BY usd DESC",
        ).all<StageRow>()
      ).results || [];
  } catch {
    return c.html(
      layout(
        "Costs",
        c.env.SITE_TITLE,
        `<p class="text-base">No cost table yet. Apply schema/0003_question_and_costs.sql.</p>`,
      ),
    );
  }

  const content = `
    <h1 class="text-2xl md:text-3xl font-bold mb-2">Episode costs</h1>
    <p class="text-base text-gray-600 mb-6">Claude stages that ran on the subscription show API-equivalent dollars. "est." means token counts were estimated.</p>
    <h2 class="text-xl font-semibold mb-2">By month</h2>
    ${table(
      ["Month", "Episodes", "Total"],
      months.map((m) => [escapeHtml(m.month || ""), String(m.episodes), money(m.usd)]),
    )}
    <h2 class="text-xl font-semibold mt-8 mb-2">By episode</h2>
    ${table(
      ["Episode", "Total", "Last run"],
      episodes.map((e) => [
        `<a class="text-blue-600 underline" href="/article/${encodeURIComponent(e.article_id)}">${escapeHtml(e.title || e.article_id)}</a>`,
        money(e.usd) + (e.estimated ? ` <span class="text-gray-500">est.</span>` : ""),
        escapeHtml((e.last_run || "").slice(0, 10)),
      ]),
    )}
    <h2 class="text-xl font-semibold mt-8 mb-2">By stage, all time</h2>
    ${table(["Stage", "Total"], stages.map((s) => [escapeHtml(s.stage), money(s.usd)]))}`;

  return c.html(layout("Costs", c.env.SITE_TITLE, content), 200, {
    "Cache-Control": "no-store",
    "X-Robots-Tag": "noindex",
  });
}
