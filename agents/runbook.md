# Episode runbook

How one episode goes from Ben's question to a finished episode folder. The
Claude session running the episode thread (the **producer**) follows this
file. It runs each stage as a subagent with the model named below, so the
heavy reading stays out of the producer's own context. This file is the
standing instruction to use subagents for these stages.

## The two rules that override everything

1. **Fresh listen.** Ben must hear the finished episode without having seen
   its angle, outline, script or article. Never post them, quote them, or
   describe the chosen angle in the thread. Research findings are fine to
   share; the story built from them is not.
2. **Strictly true.** Every scene detail, quote, number and action in the
   finished episode traces to a note in `research/`, and every note cites a
   source in `research/sources.md`. Nothing is invented to make a scene work.

## Two ways in

- **From a question** (the default): Ben asks; stage 1 researches from
  scratch and the writer writes both the script and the article.
- **From a Gemini Deep Research report**: Ben ran Deep Research himself and
  exported the result from Google Docs as `.md`. The report **is** the
  article: it is published word for word as `article.md`. It replaces stage 1
  (use `report-intake.md` instead of `research.md`). There is no story
  editor or writer: `report-adapter.md` turns the report itself into
  `script.md`, in the report's own words, and the fact-checker checks that
  adaptation. Ben may send the file in the
  thread, attach it, or share it through Google Drive (read it with the
  Drive connector's download tool, as markdown). Save his message's question,
  or the report's own question if he gives none, as `question.md`. When
  he gives none, packaging sets `question_by_ben: false` so nothing credits
  the wording to him.

## Stages

| # | Stage | Brief | Model | Writes |
|---|---|---|---|---|
| 0 | Set up | this file | producer | `question.md`, `costs.json` |
| 1 | Research | `research.md` | Sonnet | `research/` |
| 2 | Digest and steer window | `research.md` | Sonnet, then producer | `research/digest.md` |
| 3–4 | Report adapter (report mode, replaces 3 and 4) | `report-adapter.md` | Sonnet | `script.md` |
| 3 | Story editor | `story-editor.md` | **Opus** | `outline.md` |
| 4 | Writer | `writer.md` | **Opus** | `script.md`, `article.md` |
| 5 | Fact-check and coverage | `fact-checker.md` | Sonnet (Opus rules on disputes) | `factcheck.md` |
| 6 | Packaging | `packaging.md` | Sonnet | `episode.json` |
| 7 | Hand off to render | this file | producer | commit, then the publish Action |

### 0. Set up

```
python -m pipeline.episode new <slug> --question-file <file with Ben's words>
```

From a report, add `--report-file <path to the .md>`: it is saved as
`research/report.md` and, byte for byte, as `article.md`. Never edit either
afterwards; `pipeline.episode check` fails if `article.md` drifts from the
report.

The slug is short, lowercase and hyphenated, from the question's subject
(`why-do-cats-knead`). `question.md` keeps Ben's words exactly, typos included;
the writer tidies them only where they are read aloud. The command also starts
a new cost run.

### 1. Research

Spawn the research subagent with `agents/research.md`, the slug, and the
question. For a question with several parts it may fan out one Sonnet
subagent per sub-question, then a final pass merges `sources.md` and chases
the 2–3 strongest tangents.

From a report, spawn a Sonnet subagent with `agents/report-intake.md`
instead. It builds `sources.md` from the report's works-cited list, writes
notes, spot-checks the load-bearing claims and fills scene gaps.

### 2. Digest and steer window

From a report, Ben has already read the research, so post the digest (only
what's new beyond the report) and carry straight on unless he asked for a
steer window. If `research/verification.md` lists **errors in the report**,
say so in the digest: they will be published in the article as-is, so Ben
can fix the report and resend, or accept them.

The research subagent writes `research/digest.md`. The producer posts it in
the episode thread as one message, then waits **one hour** (schedule a
wake-up; don't hold the session in a loop). During the window Ben may:

- **steer** ("dig into the clearance agent") → run a focused research pass on
  that, append to the notes, and post a two-line note of what was added;
- **upload PDFs or links** → save PDFs to `episodes/<slug>/sources/` (never
  committed), have a Sonnet subagent read them into notes with page numbers,
  and mark those sources `full text` in `sources.md`;
- **say nothing** → carry on when the hour is up.

After the window, the producer says one line in the thread ("Writing now. Next
you'll hear it.") and from here on posts nothing about content.

### 3–6. Story editor, writer, fact-check, packaging

From a report, skip the story editor and writer: run `report-adapter.md`
(Sonnet) instead, then the fact-checker and packaging as below.

Run each stage's subagent in order with its brief. Each brief ends with the
command that logs its cost. After the fact-check:

- If `factcheck.md` ends with `VERDICT: PASS`, go on to packaging.
- If it ends with `VERDICT: REVISE`, run the writer **once** more with
  `factcheck.md` as its instructions, then the fact-checker once more.
- If the second check still fails, **stop**. Tell Ben in the thread that the
  episode is held because claims couldn't be verified, without saying which
  claims or what the story is, and ask whether to publish with the failing
  passages cut or to drop the episode.

### 7. Hand off

```
python -m pipeline.episode check <slug>
python -m pipeline.costs check <slug>
```

Both must pass. Commit the episode folder on a branch named
`episode/<slug>` and open a PR titled with the slug only (the title must not
give the angle away). After it merges, start the **Render and publish
episode** Action for the slug with publish on (see `docs/render-setup.md`):

```
gh api -X POST repos/cobiadigital/stupid-questions/actions/workflows/render.yml/dispatches \
  -f ref=main -f 'inputs[slug]=<slug>' -f 'inputs[publish]=true' -f 'inputs[feed]=main'
```

When the run finishes, post the final note in the thread:

> Published: <play link>. <output of `python -m pipeline.costs summary <slug>`>

## Cost ceiling

Every stage logs its cost. If any `pipeline.costs` command exits with code 3,
the run is over `ceiling_usd` in `config/prices.json`. Stop, tell Ben the total
so far and which stage pushed it over, and wait for a go-ahead.

## Models in practice

The producer runs on whatever model the thread uses. When spawning a stage,
pass `model: "sonnet"` or `model: "opus"` as the table says. Briefs are
written so a subagent needs nothing but the brief, the slug and the files in
the episode folder.
