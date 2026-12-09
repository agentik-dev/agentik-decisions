---
status: current
updated: 2026-11-11
audience: agent
---
# agentik-decisions: agent contract

A Claude Code plugin, `decisions@agentik`, and a stdlib Python tool, `agentik-decisions` (run as `agentik decisions`), that serve one sectioned DECISIONS.md per repo with six verbs: `show`, `find`, `new`, `ask`, `answer` and `render`, plus `init`, `doctor`, `backlog`, `reply`, `expire`, `analyze` and `audit`; `reply` is the owner's at a terminal, never a session's. The current design is `design/d18-one-flow.md`; later packets are in `design/packets/`, older ones in `history/`.

- **Read order:** `README.md`, then `design/d18-one-flow.md`, then the newest `history/sittings/*.md`.
- **The ledger:** `## In force` (`### Every session` first, then `### <area>`), `## Proposed`, `## Superseded`. An entry in force is one line, `N. **Title.** paragraph (date; source)`. Numbers are unique and never reused. An hq's ledger may also hold `### Every session of the tree`, which `render --scope tree` writes into the folder's CLAUDE.md. `agentik decisions render --lint` checks the shape, the cap on entries in force and the OPEN-QUESTIONS.md beside the ledger; the line `<!-- decisions: legacy below -->` ends the parsed part of an older ledger.
- **The tool:** stdlib Python under the pyenv virtualenv `agentik-decisions` (3.12.7, named in `.python-version`), one package in `plugin/lib/decisions/`, no dependencies, tested with `unittest`. Run it from the checkout as `PYTHONPATH=plugin/lib python -m decisions`; `make install` runs the launcher's `install-cli`, and the vendored `agentik` entrypoint beside it. The plugin comes from agentik-commons' `agentik` marketplace; this repo keeps none.
- **The plugin** carries four skills, `decisions`, `ask`, `instruct` and `audit-claude-md`, the last started only by a person typing it, twelve commands, which only the owner types, and respeak's include file, and no data: a repo owns its ledger.
- **How to write:** `plugin/respeak-include.md`, imported below, is rendered by respeak's `/respeak:include write --out plugin/respeak-include.md` and checked with `check --out`; never edit it by hand, since a hand edit is lost at the next render. respeak stays optional: users get the file without it.
- **Checks:** `make check` runs gates, test, lint, doclint, hygiene, validate and the `decisions` step, then the README's freshness. Edit `design/readme/source.md`, never `README.md`; `make readme` renders it. `scripts/{agentik,hygiene,bounded}` are agentik-commons' copies, checked against `scripts/vendored.sha256`: refresh them with its `scripts/sync`, since a hand edit fails that check.
- **Authority:** the suite's management ledger, entries 6 to 9, and this repo's format-2 `DECISIONS.md`.

@plugin/respeak-include.md

<!-- BEGIN GENERATED: decisions -->
Generated from `DECISIONS.md` by `agentik decisions render`; edit the ledger and rerun it, never this block.

The other ADRs in force, one line each; `agentik decisions show N` reads one.

- 1 A format-2 ledger is a generated live view (Ledger format)
- 2 What accept refuses (Acceptance)
- 3 The lint proves each ADR against its logged digest (Lint)
- 4 The tool reads acceptance tests and never runs them (Acceptance tests)
- 5 A pick of the first option accepts its draft (Questions)
- 6 A preference guides a design and binds nothing (Preferences)
<!-- END GENERATED: decisions -->
