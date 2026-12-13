# Ben Brenner Asks Stupid Questions — site worker

Cloudflare Worker (Hono + TypeScript) that serves the articles and podcast
episodes at questions.brenner.social. Article metadata lives in D1; audio,
images, feeds, and article markdown live in R2 and are proxied through
`src/handlers/assets.ts`. A cron trigger posts new articles to Bluesky.

## This is a mobile-first project

Most readers arrive on a phone. Design every page for a narrow screen first,
then adapt upward with CSS — never the other way round.

In practice, with Tailwind (loaded from the CDN in `src/templates/layout.ts`):

- **Unprefixed classes are the mobile design.** `sm:` / `md:` / `lg:` prefixes
  exist only to *enhance* for larger screens. Write `text-2xl md:text-3xl`,
  not `text-3xl` with a smaller override bolted on below.
- **Never hide content on mobile.** Do not use `hidden md:block` to make a
  layout fit. If something does not earn its space on a phone, it does not
  earn its space at all. Reflow, shorten, or collapse it — don't drop it.
- **Guard the top of the screen.** Headers, hero images, and intros push the
  actual content below the fold. Keep the above-the-fold stack short enough
  on a 390×844 viewport that a reader lands on something meaningful.
- **Single column is the default.** Multi-column grids are a `md:` upgrade
  (`grid gap-6 md:grid-cols-2`), never the base.
- **Tap targets and text.** Interactive elements need roughly 44px of height;
  body copy stays at `text-base` or larger. Don't shrink type to win space.
- **No horizontal scroll at 390px.** Wide things — tables, `pre` blocks,
  embeds — go inside their own `overflow-x-auto` container.

### Checking a change on mobile

There is no visual test suite. When a change affects layout, render the
template and look at it at 390px wide before committing. `cdn.tailwindcss.com`
may be unreachable from a sandbox, in which case the render is unstyled and
only useful for confirming DOM order — check styling against a real deploy
(`npm run dev`) instead.

## Commands

- `npm run dev` — local Worker via `wrangler dev`
- `npm run deploy` — deploy to Cloudflare
- `npx tsc --noEmit` — type check (no test suite in this repo)
- `npm run db:init` / `db:init:local` — apply `../schema/d1_init.sql` (schema lives at the repo root, shared with the pipeline)

## Layout of the code

- `src/index.ts` — routes and the scheduled Bluesky handler
- `src/handlers/` — one file per route group; they query D1 and pick a template
- `src/templates/` — HTML string builders; `layout.ts` wraps every page
- `src/lib/` — types, markdown rendering, URL helpers, Bluesky publisher

Templates build HTML by string concatenation, so **every value interpolated
from the database must go through `escapeHtml`** (see `src/lib/types.ts`).
