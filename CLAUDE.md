# Stupid Questions monorepo

Agent-first podcast pipeline plus the site Worker. See `README.md` for the
layout and `site/CLAUDE.md` for the Worker's own rules (mobile-first design,
`escapeHtml` on every interpolated value).

## Ground rules

- **Ben works from his phone.** No step may require a terminal on his side.
  Keys go in GitHub Actions secrets or Worker secrets, entered once.
- **Deploys:** Workers Builds, root directory `site/`, watch paths `site/*`
  and `schema/*`. Merging to `main` deploys the site.
- **Versioning:** every PR sets `site/package.json` `version` to
  `0.<minor>.<PR number>` (open the PR, then push the version commit). Ask Ben
  before bumping the minor.
- **Schema changes** go in a new numbered file in `schema/` and are also folded
  into `schema/d1_init.sql`. Migrations are additive; applying one to the live
  database needs Ben's go-ahead.
- **Never commit PDFs** or anything under `episodes/*/sources/`.
- **Never show Ben the angle, outline, script or audio before publish.**
  Research findings and digests are fine to share.
- **Episodes** are produced by following `agents/runbook.md`.
- **Every stage logs cost** with `python -m pipeline.costs` (see
  `agents/README.md`). Exit code 3 means over the ceiling: stop and ask.

## Checks

- `cd site && npx tsc --noEmit`
- `python -m unittest discover -s pipeline/tests -t .`
