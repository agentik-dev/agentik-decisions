---
format: 2
---
# Decisions

<!-- Generated from decisions/ by `agentik decisions render`; never edit this file. -->
This ledger was released at `decisions/log.jsonl:10`; its statements are in agentik-spec, and `agentik spec statements` prints them.

## In force

### Acceptance

#### ADR 2: What accept refuses

`accept` refuses an ADR that removes a statement not in force, and a statement that holds no RFC 2119 keyword or more than one. An accepted ADR is frozen, so a bad line refused at acceptance does not have to be repaired by another ADR.

### Acceptance tests

#### ADR 4: The tool reads acceptance tests and never runs them

The tool runs no test, step definition or runner. `trace` reads from a `.feature` file only its keywords, names, tags and line numbers, and the repo's own check runs the tests, so no runner, language or test failure enters a tool that every session starts.

### Ledger format

#### ADR 1: A format-2 ledger is a generated live view

A ledger opts into format 2 by the key `format: 2` in the front matter of its `DECISIONS.md`. In such a ledger each decision is one ADR file in `decisions/` with an append-only log, and `DECISIONS.md` is generated from them as the live view; the tool never reads it as a source. A ledger without the key stays in format 1, under the terms ADR 9 now sets.

#### ADR 9: Format 1 changes for a bug fix or a prose import

A verb's behaviour on a ledger without `format: 2` changes only to fix a bug that a test reproduces on the code before the fix, or so that `migrate` imports each entry as an ADR in prose. Other new behaviour on format 1 stays barred.

### Lint

#### ADR 7: The lint proves each ADR against the digest in force

`render --check` fails when an ADR named in `decisions/log.jsonl` is missing or its file's SHA-256 differs from the digest of the newest log line that wrote the file: its `accept` or `reject` line, its `convert` line after an import, or its one `release` line.

### Preferences

#### ADR 6: A preference guides a design and binds nothing

A preference is one short paragraph of `PREFERENCES.md`, rendered from `preferences/log.jsonl`, and it binds nothing: `prefer` refuses a paragraph that holds an RFC 2119 keyword in capitals, `render --check` fails when `PREFERENCES.md` differs from its render, and `accept` never refuses an ADR for a preference its `drawn-from` or `departs-from` key names. A preference binds only as a decision the owner accepts.

### Questions

#### ADR 5: A pick of the first option accepts its draft

When the owner picks the first option of question N, `answer` accepts draft ADR N as `accept` does, so its text enters the ledger as the owner read it. Any other pick accepts nothing and leaves the draft for the next batch. `ask` puts the drafts ready to accept to the owner as one `Accept` question, after the open questions.
