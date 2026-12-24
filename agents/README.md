# Agent briefs

One markdown brief per stage, plus `runbook.md`, which the episode thread
follows from question to hand-off. They are written in plain language so Ben
can tune them from his phone after listening to an episode.

| Stage | Brief | Model |
|---|---|---|
| Research, tangents, digest and gap check | `research.md` | Sonnet 5.5 |
| Report intake (instead of research, when Ben sends a Gemini Deep Research `.md`) | `report-intake.md` | Sonnet 5.5 |
| Report adapter (report mode: the report read aloud, tables narrated; replaces story editor and writer) | `report-adapter.md` | Sonnet 5.5 |
| Story editor | `story-editor.md` | Opus 5.5 |
| Writer | `writer.md` | Opus 5.5 |
| Fact-check and coverage | `fact-checker.md` | Sonnet 5.5 (Opus rules on disputes) |
| Packaging | `packaging.md` | Sonnet 5.5 |

Every stage ends by logging its cost:

```
python -m pipeline.costs estimate <slug> --stage <stage> --model <model> \
  --read <what it read> --wrote <what it wrote> [--searches N]
```

If that command exits with code 3 the run is over its ceiling: stop and ask Ben.
