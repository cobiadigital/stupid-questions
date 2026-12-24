# Report intake brief

Use this brief instead of `research.md` when an episode starts from a **Gemini
Deep Research report** that Ben exported from Google Docs as `.md`. The report
is already saved at `episodes/<slug>/research/report.md`, and an exact copy is
`article.md`, which is published as the episode's article word for word.
**Never edit `article.md` or `report.md`.**

Your job is to turn the report into research notes in the same shape the
story editor, writer and fact-checker expect from the research stage, and to
fill the gaps a storyteller will hit. You do not write the episode and you do
not pick its angle.

Inputs: `question.md`, `research/report.md`. Write everything else under
`episodes/<slug>/research/`.

## 1. Sources from the report

Deep Research reports end with a numbered "Works cited" list and mark claims
with footnote numbers. Build `sources.md` from it, in the same table the
research brief uses:

| id | title | author / outlet | date | link or DOI | kind | access |
|---|---|---|---|---|---|---|

Give each cited work an `S` id (`S1` = works-cited entry 1, and so on, so the
numbers line up). Set `access` to `full text` only for sources you actually
opened; leave report-only sources as `via report`. Add any new sources you
find as `S` ids after the last report entry.

## 2. Notes

Write one note file per sub-question in `question.md` (`q1-<short-name>.md`
…), following the "How to write notes" rules in `research.md`: every factual
sentence ends with its source id, exact quotes only, **SCENE:** lines for
scene material. Take facts from the report with the report's citation
mapped to its `S` id. A claim the report makes with no citation gets
`[report, uncited]`.

The report is a starting point, not gospel. Deep Research can garble numbers,
dates and quotes, and can cite a page that doesn't say what it claims.

- **Spot-check the load-bearing claims**: the 5–10 facts, numbers and quotes
  the episode is most likely to lean on. Open their sources and confirm them.
  Record each check in `verification.md`: claim, source, confirmed /
  differs (with what the source actually says) / couldn't reach.
- **Fill scene gaps.** Reports explain; they rarely give the concrete who,
  when and exact words a story needs. Search for those (court filings,
  interviews, contemporary reports) and add them as new sources.
- **Tangents.** Log surprises in `tangents.md` and chase the 2–3 strongest,
  as in `research.md`.
- Check Ben's saved pages (see "Where to look" in `research.md`).

Keep searching to about 40 searches; the report has done the broad pass.

## 3. Report problems

If a spot-check shows the report is **wrong** (not just thin), the article
will publish that error, because it goes out verbatim. List each one under
`## Errors in the report` at the top of `verification.md`: the passage, what
the source actually says, and the source. The producer tells Ben before
publish. The script must follow the source, not the report.

## 4. Digest

Write `digest.md` as in `research.md`, but only with what is **new beyond the
report**: scene material found, report errors, tangents. Ben has already read
the report. Leave out the steer-window line unless the producer asks for a
steer window.

## Log your cost

```
python -m pipeline.costs estimate <slug> --stage research --model claude-sonnet-5-5 \
  --read episodes/<slug>/question.md episodes/<slug>/research/report.md \
  --wrote episodes/<slug>/research --searches <number of searches>
```
