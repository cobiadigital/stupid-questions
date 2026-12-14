import { Article, escapeHtml } from "../lib/types";

function formatDate(dateStr: string): string {
  try {
    return new Date(dateStr).toLocaleDateString("en-US", {
      year: "numeric",
      month: "long",
      day: "numeric",
    });
  } catch {
    return dateStr;
  }
}

export function categoryPage(
  categoryName: string,
  articles: Article[],
): string {
  if (articles.length === 0) {
    return `<div class="mb-8">
      <h1 class="text-3xl font-bold mb-2">Category: ${escapeHtml(categoryName)}</h1>
      <p class="text-gray-500">No articles found in this category.</p>
      <a href="/" class="text-blue-600 hover:underline mt-4 inline-block">&larr; Back to home</a>
    </div>`;
  }

  const items = articles
    .map(
      (article) => `<li class="border-b border-gray-100 pb-4">
      <a href="/article/${encodeURIComponent(article.id)}" class="block hover:bg-gray-50 -mx-2 px-2 py-2 rounded">
        <h2 class="text-lg font-semibold text-gray-900">${escapeHtml(article.title)}</h2>
        ${article.subtitle ? `<p class="text-gray-600 text-sm">${escapeHtml(article.subtitle)}</p>` : ""}
        <div class="text-xs text-gray-400 mt-1">
          <time datetime="${article.publish_date}">${formatDate(article.publish_date)}</time>
          ${article.read_time_minutes ? ` &middot; ${article.read_time_minutes} min read` : ""}
          ${article.listen_time_minutes ? ` &middot; ${article.listen_time_minutes} min listen` : ""}
        </div>
      </a>
    </li>`,
    )
    .join("\n");

  return `<div class="mb-8">
    <a href="/" class="text-blue-600 hover:underline text-sm">&larr; Back to home</a>
    <h1 class="text-3xl font-bold mt-4 mb-6">Category: ${escapeHtml(categoryName)}</h1>
    <ul class="space-y-4">${items}</ul>
  </div>`;
}
