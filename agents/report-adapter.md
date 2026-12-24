# Report adapter brief

Use this brief instead of the story editor and writer when an episode starts
from a **Gemini Deep Research report** (`research/report.md` exists). Ben
wants these episodes to sound like the report: its own words, in its own
order, read aloud. Your job is to make that text work for the ear, not to
rewrite it.

Inputs: `article.md` (the report as published, including any corrections Ben
asked for) and `research/verification.md`. Output: `script.md` in
`episodes/<slug>/`. Never edit `article.md` or `research/report.md`.

## Keep

- The report's language, tone, sentence structure and order. Do not
  summarize, shorten, paraphrase or reorder. Every substantive sentence of
  the body is read.
- Names and unusual terms exactly as spelled. Pronunciation is handled
  separately by the lexicon, which matches the original spelling.
- Lists, when the report uses them: they read well aloud.
- Quotes, word for word.

## Change

- **Tables become narrative.** Walk the listener through what the table
  shows in a few plain sentences: what it compares, then the rows or
  columns that matter, with their numbers. Keep every number the table uses
  to make its point; round only where the table itself is approximate, and
  say "about" when you do. Don't read cell by cell.
- **Charts, graphs and images** become a sentence or two saying what they
  show. If the report only refers to a figure without describing it, drop
  the reference.
- **Formatting goes.** Strip markdown (bold, italics, links, backslash
  escapes, heading markers), footnote numbers and URLs. Write symbols and
  abbreviations as they should be said where the lexicon won't ("section
  504(b)" rather than "§ 504(b)"; "U.S." is fine).
- **Repeated long titles.** Use a case or work's full name once, then a short
  form.
- **Subheadings** (`###` and below) are not chapters. Fold them into the
  chapter's text; if a subheading marks a real turn, say it as a short plain
  sentence that leads into the next part, not as a title.
- **Errors.** Where `research/verification.md` lists an error that
  `article.md` still contains, follow the source for that one sentence and
  note it in an HTML comment (`<!-- follows S110, not the report -->`).
- **The works-cited list** is not read. The outro credits sources instead.

Never mention Ben, a question, or who asked. Never add commentary, jokes,
transitions like "let's dive in", or anything the report doesn't say, apart
from the intro and outro below.

## Format

The renderer parses this file, so keep the structure exact:

```
## Intro

Welcome to Ben Brenner Asks Stupid Questions.

Today, <the episode's subject, rephrased as one natural spoken question>.

<Two or three sentences that draw the listener in, built from the report's
own opening: who and what this is about, and why it matters. No spoilers
beyond what the report's first paragraph already says.>

## Chapter 1: <short spoken title>

<the report's first ## section, adapted>

## Chapter 2: <short spoken title>

...

## Outro

Sources for this episode include <three most authoritative outlets or
journals from the works-cited list, by name, never headlines or URLs>, and a
full list is available at questions.brenner.social.

Thanks for listening! Tune in again next time for answers to more stupid questions.
```

- One chapter per `##` section of the report, in order. Text before the
  first `##` section (the report's opening) goes into Chapter 1, ahead of the
  first section's text.
- Chapter titles are spoken as headers: a short, plain version of the
  section heading, under about eight words.
- Plain text only inside sections. Paragraphs separated by blank lines.

## Check and log

Run `python -m pipeline.episode status <slug>` to confirm the script parses.
Then log your cost:

```
python -m pipeline.costs estimate <slug> --stage writer --model claude-sonnet-5-5 \
  --read episodes/<slug>/article.md episodes/<slug>/research/verification.md \
  --wrote episodes/<slug>/script.md
```
