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

const BLOG_POST_URL =
  "https://www.benbrenner.com/blog/how-i-turned-gemini-deep-research-into-a-podcast/";

// Site intro shown above the article list. Details drawn from the write-up at
// BLOG_POST_URL, which explains how the pipeline works end to end.
const intro = `<section class="bg-white rounded-lg shadow-sm border border-gray-200 p-6 mb-10">
  <h1 class="text-3xl font-bold mb-4">Ben Brenner Asks Stupid Questions</h1>
  <div class="text-gray-700 space-y-4 leading-relaxed">
    <p>
      I get curious about something and ask a question about it &mdash; not the obvious question, but the
      lateral ones around the subject. What are its origins? How does it fit inside the larger context?
      A question about the filmmaker Mike White turned into the story of the &ldquo;Wesleyan Mafia.&rdquo;
      A question about kolaches connected Czech immigrants, Lewis and Clark, and Cambodian-American
      donut shop owners.
    </p>
    <p>
      Each question goes to Google Gemini Deep Research, which comes back with a long, heavily cited
      report. Those reports are great on a screen and terrible in your ears, so every episode exists
      twice: as the original research article you can read, and as a narrated podcast episode you can
      listen to. The written version stays clean; the audio version is rewritten the way a person would
      actually say it &mdash; data tables become spoken summaries, and sections get real pauses between
      them &mdash; then narrated paragraph by paragraph by Gemini&rsquo;s text-to-speech model, stitched
      together with Python, and published here on Cloudflare Workers and R2.
    </p>
    <p>
      The full build &mdash; and why a chain of small, single-purpose tools beat one clever prompt &mdash;
      is written up in
      <a href="${BLOG_POST_URL}" class="text-blue-600 hover:underline">How I Turned Gemini Deep Research
      Into a Podcast</a>.
    </p>
  </div>
</section>`;

export function homePage(articles: Article[]): string {
  if (articles.length === 0) {
    return `${intro}
    <div class="text-center py-16 text-gray-500">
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

  return `${intro}
    <h2 class="text-2xl font-bold mb-8">Recent Articles</h2>
    <div class="grid gap-6 md:grid-cols-2">
      ${cards}
    </div>`;
}
