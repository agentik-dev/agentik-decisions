---
format: 2
---
# Decisions

<!-- Generated from decisions/ by `agentik decisions render`; never edit this file. -->

## In force

### Acceptance
- 2.1 `accept` MUST refuse an ADR that removes a statement not in force.
- 2.2 `accept` MUST refuse a statement that holds no RFC 2119 keyword or more than one.

### Acceptance tests
- 4.1 `agentik decisions` MUST NOT run a test, a step definition or a runner.
- 4.2 `trace` MUST read from a `.feature` file only its keywords, names, tags and line numbers.

### Ledger format
- 1.1 `agentik decisions` MUST treat a `DECISIONS.md` whose front matter holds `format: 2` as a generated live view.
- 1.2 `agentik decisions` MUST NOT change any verb's behaviour on a ledger without `format: 2`.

### Lint
- 3.1 `render --check` MUST exit 1 when an ADR named in `decisions/log.jsonl` is missing or its SHA-256 differs from the logged one.
