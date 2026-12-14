# Episodes

One folder per episode, named by its slug. Everything a run produces lives
here, so any run can be inspected or restarted from any stage.

```
episodes/<slug>/
  question.md     The question exactly as Ben asked it (often a multi-part list)
  research/       Sourced notes, one file per sub-question or tangent, plus
                  sources.md (every source with URL or DOI) and digest.md
                  (what was posted to the thread for steering)
  outline.md      Story editor: angles considered, the chosen one, the
                  one-sentence theme, and the arc mapped to chapters
  article.md      The written article (markdown, published to R2)
  script.md       The spoken script: ## Intro, ## Chapter N: <title>, ## Outro
                  (source ids kept in <!-- S1 S2 --> comments, never spoken)
  factcheck.md    Fact-checker's findings, ending VERDICT: PASS or REVISE
  episode.json    Metadata: title, short name, descriptions, tags, categories,
                  theme, research date, chapters, lexicon additions, image prompt
  costs.json      Usage and dollars per stage per run (pipeline/costs.py)
  render.json     Written by the render Action: duration, chapter markers
```

`python -m pipeline.episode new|status|check` scaffolds a folder, shows which
stages are done, and checks that an episode is ready to render.

Not committed (see the root `.gitignore`): `sources/` for PDFs Ben uploads,
and rendered `audio/` and `images/`, which go to R2.

## Rules that apply to every stage

- **Strictly true.** Every scene detail, quote and action in `article.md` and
  `script.md` traces to a note in `research/`, and every note cites a source.
- **Fresh listen.** Research findings can be shared with Ben; the angle,
  script and audio are never shown to him before publish.
- **Unavailable sources are said plainly** in the script, in one sentence.
