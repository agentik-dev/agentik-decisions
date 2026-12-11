# The release: `agentik decisions release FILE`

`release FILE` puts each ADR of a format-2 ledger whose `## Decision` holds operations in prose, once. Each such ADR takes its text from FILE or, when FILE gives none and the ADR was imported, from its entry in `decisions/archive/DECISIONS.md`. Its `## Coverage` section is removed; its front matter and its other sections keep every byte. One `release` line per ADR is appended to `decisions/log.jsonl`, in number order, and `DECISIONS.md` and the block are rendered. The verb runs after `agentik spec adopt` has taken the ledger's statements, and checks that order itself (see Refusals). Its code is `plugin/lib/decisions/release.py`; its tests are `tests/test_b2_release.py`.

## The file

FILE is one JSON object, UTF-8. The verb reads it and writes nothing to it.

| key | type | holds |
|---|---|---|
| `schema` | string | `agentik.decisions.release/1` |
| `source` | string | who accepted the texts, as `accept --source` names it; written to the release line of each ADR whose text FILE gives |
| `prose` | object | each ADR's number, as a string, and its decision in prose, as a string |

A text is written as the ADR's `## Decision`: each line without its trailing blanks, and no blank line before the first line or after the last.

An imported ADR's text, where FILE gives none, is the body of its entry in force in the archived ledger: the entry without its number, its bold title and its closing parenthesis of date and source, which the ADR's title and front matter hold.

## Versions

`schema` names the version. A new key keeps version 1. A renamed or removed key, or a key whose meaning changes, takes version 2.

## The release line

```json
{"event":"release","adr":7,"date":"2027-04-01","digest":"sha256:<hex>","status":"superseded","source":"the owner's batch"}
```

| key | holds |
|---|---|
| `event` | `release` |
| `adr` | the ADR's number |
| `date` | the day of the release, `YYYY-MM-DD` |
| `digest` | `sha256:<hex>` of the rewritten file as written, its line ends included, without its `status:` line; the ADR's digest in force from this line on. A file whose first line ends in CRLF is written with CRLF line ends |
| `status` | the status the fold read just before: `accepted`, `superseded`, `rejected` or `imported` |
| `source` | FILE's `source` for an ADR whose text came from FILE; for an imported ADR whose text came from its archive entry, the archive file, relative to the ledger's folder: `decisions/archive/DECISIONS.md` |

From an ADR's release line on, the fold reads no statement of the ADR, and the status the line carries stands until an accepted ADR's `supersedes` names the ADR. The lint refuses a second release line for an ADR, a release line before the ADR's first line, a line of the ADR after it, a released file that holds operations, and a release line whose `status` differs from the status the fold reads just before it.

## Refusals

Each refusal writes nothing. The verb refuses a format-1 ledger; a ledger whose lint reports a problem; a FILE that cannot be read, is no JSON object, names another schema, names no source, names a source that holds a C0 control character or DEL other than a tab, a line feed or a carriage return, or holds a prose value that is not an object of numbers and texts; a number that is no ADR file of the folder or whose decision is in prose already; an ADR with operations left with no text; a text that `accept` refuses in a decision in prose (an empty text, propose's placeholder line, a line that starts `#`, a line in the form of an operation, a control character); a ledger that holds a release line already; a linked worktree or another branch than the ledger's; and a block or the tree's file that the release would take past its ceiling, named with its bytes and its ceiling. `--preview` resolves the records folder as the write does, without taking the write lock, and refuses alike where it cannot: where the repo keeps its records out of its tree and the key `agentik.records` is not set, or does not resolve.

Before any write, and under `--preview` alike, the verb runs `agentik spec statements --json --repo TOP`, where TOP is the ledger's checkout top, or the ledger's folder outside git. It waits at most the tool's git timeout, 10 s. It reads the answer's `statements` and refuses, nothing written, where a statement in force that the release removes from the live view is absent there or is there with other text; the refusal names the first such id, the count, and `agentik spec adopt`, which puts the ledger's statements in the store. It refuses likewise where `agentik` is not on PATH, the command exits non-zero or times out, or its answer is not an `agentik.spec.statements/1` object with `ok` true and a list of statements, each with an `id` and a `text`. A store that holds more statements than the ledger passes. A release that removes no statement runs no command. The verb reads no file of agentik-spec.

Where no ADR holds operations, `release` and `release --preview` print one line, `release: no ADR holds operations, so there is nothing to release; nothing written`, write nothing, run no command and exit 0.

## After the release

In a released ledger, `accept`, `answer` and `reject` refuse a draft with operations, `new` refuses `--statement` and `--retires`, and `convert` refuses; each names `agentik spec propose`. `trace` and `milestone` refuse and name `agentik spec trace` and `agentik spec milestone`. `propose` writes a placeholder line that asks for the decision in prose, and `accept` refuses that line left in place. `DECISIONS.md` holds one line under its generated comment that names the first release line and `agentik spec statements`, which prints the statements. `statements --export` refuses and names `agentik spec statements`. The tree's file is rendered by `agentik decisions render --scope tree`.
