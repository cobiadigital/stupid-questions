import { Article, Chapter, parseJsonArray, escapeHtml } from "../lib/types";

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

function formatTimestamp(totalSeconds: number): string {
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

function renderChapters(chapters: Chapter[]): string {
  const sorted = [...chapters].sort(
    (a, b) => a.chapter_index - b.chapter_index,
  );

  const items = sorted
    .map((ch) => {
      const startSec = ch.start_ms != null ? Math.floor(ch.start_ms / 1000) : 0;
      const timeStr = formatTimestamp(startSec);
      const title = ch.title || `Part ${ch.chapter_index + 1}`;

      return `<button
      onclick="document.getElementById('audio-player').currentTime=${startSec};document.getElementById('audio-player').play()"
      class="flex items-center gap-3 w-full text-left px-3 py-2 rounded hover:bg-gray-100 transition-colors">
      <span class="text-xs font-mono text-blue-600 w-12 shrink-0">${timeStr}</span>
      <span class="text-sm text-gray-700">${escapeHtml(title)}</span>
    </button>`;
    })
    .join("\n");

  return `<div class="border-t border-gray-200 pt-3 mt-3">
    <h3 class="text-sm font-semibold text-gray-700 mb-2">Chapters</h3>
    <div class="space-y-1">${items}</div>
  </div>`;
}

// Ben's question (lightly copy-edited at packaging). Plain text with "- " list lines;
// everything is escaped, nothing is rendered as HTML.
// Narration moved from ElevenLabs to Google Gemini TTS on 2026-12-24, and
// every episode (re)published since then is Gemini-voiced. Report episodes
// name their voice in a credit line under the article.
const GEMINI_TTS_FROM = "2026-12-24";

export function narratedByElevenLabs(publishDate: string | null | undefined): boolean {
  return !!publishDate && publishDate < GEMINI_TTS_FROM;
}

export function renderQuestion(question: string | null | undefined): string {
  if (!question || !question.trim()) return "";
  const blocks: string[] = [];
  let items: string[] = [];
  const flush = () => {
    if (items.length) {
      blocks.push(`<ul class="list-disc pl-5 space-y-1">${items.join("")}</ul>`);
      items = [];
    }
  };
  for (const raw of question.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) {
      flush();
      continue;
    }
    const bullet = line.match(/^[-*]\s+(.*)$/);
    if (bullet) {
      items.push(`<li>${escapeHtml(bullet[1])}</li>`);
    } else {
      flush();
      blocks.push(`<p>${escapeHtml(line)}</p>`);
    }
  }
  flush();
  // Quiet footnote under the article: the episode answers it, so it no
  // longer needs to sit above the fold.
  return `<section class="mt-10 border-t border-gray-200 pt-6 text-base text-gray-600">
      <h2 class="text-sm font-semibold uppercase tracking-wide text-gray-500 mb-2">The question Ben asked</h2>
      <div class="space-y-3">${blocks.join("")}</div>
    </section>`;
}

export function articlePage(
  article: Article,
  renderedHtml: string,
  chapters: Chapter[],
  discussUrl?: string,
): string {
  const categories = parseJsonArray(article.categories);

  const categoryBadges = categories
    .map(
      (cat) =>
        `<a href="/category/${encodeURIComponent(cat)}"
          class="inline-block bg-blue-100 text-blue-800 text-xs font-medium px-2.5 py-0.5 rounded hover:bg-blue-200">${escapeHtml(cat)}</a>`,
    )
    .join(" ");

  const audioPlayer = article.audio_url
    ? `
    <section class="bg-white rounded-lg shadow-sm border border-gray-200 p-6 mb-8">
      <h2 class="text-lg font-semibold mb-3">Listen to this article</h2>
      <audio id="audio-player" controls preload="metadata" class="w-full mb-4">
        <source src="/audio/${encodeURIComponent(article.id)}.mp3" type="audio/mpeg">
        Your browser does not support the audio element.
      </audio>
      ${chapters.length > 0 ? renderChapters(chapters) : ""}
      ${article.listen_time_minutes ? `<p class="text-sm text-gray-500 mt-2">${article.listen_time_minutes} min listen</p>` : ""}
    </section>`
    : "";

  const overviewSection = article.overview_audio_url
    ? `
    <section class="bg-gray-100 rounded-lg p-4 mb-8">
      <h3 class="text-sm font-semibold text-gray-700 mb-2">Quick Overview</h3>
      <audio controls preload="metadata" class="w-full">
        <source src="/audio/${encodeURIComponent(article.id)}_overview.mp3" type="audio/mpeg">
      </audio>
    </section>`
    : "";

  const thumbnailHtml = article.thumbnail_url
    ? `<img src="${article.thumbnail_url}" alt="${escapeHtml(article.title)}" class="w-full rounded-lg mb-6 shadow-sm">`
    : "";

  return `
    <article>
      <header class="mb-8">
        ${thumbnailHtml}
        <h1 class="text-4xl font-extrabold mb-2">${escapeHtml(article.title)}</h1>
        ${article.subtitle ? `<p class="text-xl text-gray-600 mb-4">${escapeHtml(article.subtitle)}</p>` : ""}
        <div class="flex flex-wrap items-center gap-3 text-sm text-gray-500 mb-4">
          <time datetime="${article.publish_date}">${formatDate(article.publish_date)}</time>
          ${article.read_time_minutes ? `<span>&middot; ${article.read_time_minutes} min read</span>` : ""}
        </div>
        <div class="flex flex-wrap gap-2">${categoryBadges}</div>
      </header>

      ${audioPlayer}
      ${overviewSection}

      <div class="prose max-w-none">
        ${renderedHtml}
      </div>

      ${renderQuestion(article.question)}

      <footer class="border-t border-gray-200 mt-12 pt-8 space-y-4">
        <div class="flex flex-wrap gap-4 text-sm">
          <a href="${discussUrl || "https://bsky.app/profile/questions.brenner.social"}"
            class="inline-flex items-center gap-1 text-blue-600 hover:text-blue-800 font-medium">
            Discuss on Bluesky &rarr;
          </a>
          ${narratedByElevenLabs(article.publish_date) ? `<a href="https://try.elevenlabs.io/al2p2usj5fxp"
            class="inline-flex items-center gap-1 text-gray-500 hover:text-gray-700">
            Voice by ElevenLabs
          </a>` : ""}
        </div>
      </footer>
    </article>`;
}
