import { Article, parseJsonArray, escapeHtml } from "../lib/types";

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

export function homePage(articles: Article[]): string {
  if (articles.length === 0) {
    return `<div class="text-center py-16 text-gray-500">
      <h2 class="text-2xl font-semibold mb-2">No articles yet</h2>
      <p>Articles will appear here once published through the pipeline.</p>
    </div>`;
  }

  const cards = articles
    .map((article) => {
      const categories = parseJsonArray(article.categories);
      const categoryBadges = categories
        .map(
          (cat) =>
            `<a href="/category/${encodeURIComponent(cat)}"
              class="inline-block bg-blue-100 text-blue-800 text-xs font-medium px-2.5 py-0.5 rounded hover:bg-blue-200">${escapeHtml(cat)}</a>`,
        )
        .join(" ");

      const readTime = article.read_time_minutes
        ? `<span>${article.read_time_minutes} min read</span>`
        : "";
      const listenTime = article.listen_time_minutes
        ? `<span>${article.listen_time_minutes} min listen</span>`
        : "";
      const timeSep =
        readTime && listenTime ? '<span class="text-gray-300">|</span>' : "";

      const thumbnail = article.thumbnail_url
        ? `<a href="/article/${encodeURIComponent(article.id)}" class="block mb-4">
            <img src="${article.thumbnail_url}" alt="${escapeHtml(article.title)}" class="w-full rounded-lg">
          </a>`
        : "";

      return `<article class="bg-white rounded-lg shadow-sm border border-gray-200 p-6 hover:shadow-md transition-shadow">
      ${thumbnail}
      <a href="/article/${encodeURIComponent(article.id)}" class="block">
        <h2 class="text-xl font-bold text-gray-900 mb-1 hover:text-blue-600">${escapeHtml(article.title)}</h2>
        ${article.subtitle ? `<p class="text-gray-600 mb-3">${escapeHtml(article.subtitle)}</p>` : ""}
      </a>
      ${article.description_short ? `<p class="text-gray-500 text-sm mb-3">${escapeHtml(article.description_short)}</p>` : ""}
      <div class="flex flex-wrap items-center gap-2 mb-3">
        ${categoryBadges}
      </div>
      <div class="flex items-center gap-2 text-xs text-gray-400">
        <time datetime="${article.publish_date}">${formatDate(article.publish_date)}</time>
        ${readTime || listenTime ? '<span class="text-gray-300">|</span>' : ""}
        ${readTime}${timeSep}${listenTime}
        ${article.audio_url ? '<span class="text-gray-300">|</span><span>Audio available</span>' : ""}
      </div>
    </article>`;
    })
    .join("\n");

  return `<h1 class="text-3xl font-bold mb-8">Recent Articles</h1>
    <div class="grid gap-6 md:grid-cols-2">
      ${cards}
    </div>`;
}
