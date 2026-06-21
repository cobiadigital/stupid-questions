import { escapeHtml, PageMeta } from "../lib/types";

export function layout(
  title: string,
  siteTitle: string,
  content: string,
  meta: PageMeta = {},
): string {
  const fullTitle = `${title} | ${siteTitle}`;
  const description = meta.description || siteTitle;
  const ogType = meta.type || "website";

  // Open Graph / Twitter card tags. Bluesky (and other platforms) fetch these
  // to build the rich link card shown when this URL is shared in a post.
  const cardTags = `
  <meta property="og:site_name" content="${escapeHtml(siteTitle)}">
  <meta property="og:type" content="${ogType}">
  <meta property="og:title" content="${escapeHtml(title)}">
  <meta property="og:description" content="${escapeHtml(description)}">
  ${meta.url ? `<meta property="og:url" content="${escapeHtml(meta.url)}">` : ""}
  ${meta.image ? `<meta property="og:image" content="${escapeHtml(meta.image)}">` : ""}
  <meta name="twitter:card" content="${meta.image ? "summary_large_image" : "summary"}">
  <meta name="twitter:title" content="${escapeHtml(title)}">
  <meta name="twitter:description" content="${escapeHtml(description)}">
  ${meta.image ? `<meta name="twitter:image" content="${escapeHtml(meta.image)}">` : ""}`;

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>${escapeHtml(fullTitle)}</title>
  <meta name="description" content="${escapeHtml(description)}">
  ${cardTags}
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="alternate" type="application/rss+xml" title="Podcast Feed" href="/feed.xml">
  <link rel="alternate" type="application/rss+xml" title="Overview Feed" href="/overview-feed.xml">
  <style>
    .prose h1 { font-size: 2.25rem; font-weight: 800; margin-top: 2rem; margin-bottom: 1rem; }
    .prose h2 { font-size: 1.75rem; font-weight: 700; margin-top: 1.75rem; margin-bottom: 0.75rem; }
    .prose h3 { font-size: 1.375rem; font-weight: 600; margin-top: 1.5rem; margin-bottom: 0.5rem; }
    .prose p { margin-bottom: 1.25rem; line-height: 1.8; }
    .prose ul, .prose ol { margin-bottom: 1.25rem; padding-left: 1.5rem; }
    .prose li { margin-bottom: 0.5rem; }
    .prose blockquote { border-left: 4px solid #d1d5db; padding-left: 1rem; margin: 1.5rem 0; color: #6b7280; }
    .prose table { width: 100%; border-collapse: collapse; margin: 1.5rem 0; }
    .prose th, .prose td { border: 1px solid #e5e7eb; padding: 0.75rem; text-align: left; }
    .prose th { background-color: #f9fafb; font-weight: 600; }
    .prose strong { font-weight: 700; }
    .prose em { font-style: italic; }
    .prose code { background-color: #f3f4f6; padding: 0.125rem 0.375rem; border-radius: 0.25rem; font-size: 0.875rem; }
    .prose pre { background-color: #1f2937; color: #e5e7eb; padding: 1rem; border-radius: 0.5rem; overflow-x: auto; margin: 1.5rem 0; }
    .prose pre code { background: none; padding: 0; font-size: 0.875rem; }
  </style>
</head>
<body class="bg-gray-50 text-gray-900 min-h-screen">
  <header class="bg-white border-b border-gray-200">
    <a href="/">
      <img src="/images/ben-brenner-asks-stupid-questions-header.jpg" alt="${escapeHtml(siteTitle)}" class="w-full h-48 object-cover">
    </a>
    <nav class="max-w-5xl mx-auto px-4 py-4 flex items-center justify-between">
      <a href="/" class="text-xl font-bold text-gray-900 hover:text-blue-600">${escapeHtml(siteTitle)}</a>
      <div class="flex gap-4 text-sm text-gray-600">
        <a href="/" class="hover:text-blue-600">Home</a>
        <a href="/feed.xml" class="hover:text-blue-600">RSS</a>
      </div>
    </nav>
  </header>
  <main class="max-w-5xl mx-auto px-4 py-8">
    ${content}
  </main>
  <footer class="border-t border-gray-200 mt-12">
    <div class="max-w-5xl mx-auto px-4 py-6 text-center text-sm text-gray-500">
      <p class="italic mb-2">Kelly is so tired of me talking about this.</p>
      <a href="/feed.xml" class="hover:text-blue-600">RSS Feed</a>
      &middot;
      <a href="https://bsky.app/profile/questions.brenner.social" class="hover:text-blue-600">Bluesky</a>
      &middot;
      <a href="https://try.elevenlabs.io/al2p2usj5fxp" class="hover:text-blue-600">Powered by ElevenLabs</a>
    </div>
  </footer>
</body>
</html>`;
}
