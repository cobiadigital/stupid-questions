# Ben Brenner Asks Stupid Questions

Ben asks a question; agents research it, find the story, write it, voice it and
publish it to [questions.brenner.social](https://questions.brenner.social).
Ben hears each episode fresh, with no review step.

The plan this repo follows is the "agent-first workflow plan" doc in the
Stupid Questions Claude project.

## Layout

```
site/        Cloudflare Worker (Hono). Workers Builds root directory.
pipeline/    Python scripts run by GitHub Actions: cost tracking, render, publish
agents/      Stage briefs: research, story editor, writer, fact-checker, packaging
episodes/    One folder per episode (see episodes/README.md)
config/      prices.json, lexicon.json, image style
schema/      D1 schema and migrations, shared by the site and the publish step
```

## How an episode runs

1. Ben asks the question in the Claude project chat; a thread opens for the episode.
2. Agents (Claude Code sessions on Ben's subscription) research, post a digest
   Ben can steer for an hour, then write, fact-check and package.
3. A GitHub Action renders audio, uploads to R2, writes D1 and reports cost.
4. The Worker serves it, and its cron posts to Bluesky.

## Rendering

See `docs/render-setup.md` for the render-and-publish Action and its secrets.

## Deploys

The Worker deploys through **Workers Builds** connected to this repo:

- Root directory: `site/`
- Build watch paths: `site/*` and `schema/*`

so commits that only touch episodes or the pipeline don't redeploy the site.

## Costs

Every stage logs usage to `episodes/<slug>/costs.json`, priced from
`config/prices.json`. See `pipeline/costs.py`:

```
python -m pipeline.costs estimate <slug> --stage research --model claude-sonnet-5-5 --read episodes/<slug>/research --searches 40
python -m pipeline.costs summary <slug>
```

The per-episode ceiling (`ceiling_usd`, $15 to start) pauses a run that goes over.

## Versioning

One version for the repo, in `site/package.json`: `0.<minor>.<PR number>`.
