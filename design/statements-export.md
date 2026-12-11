# The statements export: `agentik decisions statements --export FILE`

`statements --export FILE` writes one JSON object to FILE, a new file outside `decisions/`, from a format-2 ledger whose lint (`render --check`) is clean. Another tool reads it to take the ledger's statements over: the ADRs, every log line, the milestones, the statements in force and those removed. The verb writes nothing else and runs in any checkout. Its code is `plugin/lib/decisions/export.py`; its tests are `tests/test_b1_statements_export.py`.

## The file

The text is UTF-8, non-ASCII kept, two spaces an indent, keys in the order below, and one trailing newline. The same ledger gives the same bytes on every run. A value is null where the ledger holds none.

## Versions

`schema` names the version. A new key keeps version 1. A renamed or removed key, or a key whose meaning changes, takes version 2.

## Top-level keys

| key | type | holds |
|---|---|---|
| `schema` | string | `agentik.decisions.statements-export/1` |
| `tags` | object | each tag's front-matter key and its name, the default where the key is absent: `tag-adr` (default `adr`), `tag-reverses` (`reverses-adr`), `tag-milestone` (`milestone`), `tag-pending` (`pending`), `tag-manual` (`manual`); string values |
| `next` | integer | the number the ledger's next ADR or question takes, above every ADR, question and answered line (invariant I3), as `propose` allocates it |
| `adrs` | array of objects | each ADR file in `decisions/`, by number; drafts in `proposed/` and files in `archive/` are not among them |
| `log` | array of objects | each line of `decisions/log.jsonl`, in file order |
| `milestones` | array of objects | each milestone the log names, by number |
| `in_force` | array of objects | each statement in force, by id |
| `removed` | array of objects | each statement removed, by id |

## An ADR: `adrs[]`

| key | type | holds |
|---|---|---|
| `adr` | integer | its number |
| `title` | string | the front matter's `title` |
| `area` | string | the front matter's `area` |
| `date` | string | the front matter's `date`, `YYYY-MM-DD` |
| `source` | string or null | the front matter's `source`; the log line's own source is in `log` |
| `status` | string | the status as the fold reads it: `accepted`, `superseded`, `rejected` or `imported` |
| `digest` | string | `sha256:<hex>` of its last ADR log line, which the lint holds equal to the file's |
| `proof` | string or null | the front matter's `proof` key (`none`) |
| `supersedes` | array of integers | the ADRs in prose its `supersedes` key names |
| `superseded_by` | integer or null | the accepted ADR whose `supersedes` names this one |
| `prose` | boolean | true when its `## Decision` is prose, which adds no statement |
| `statements` | array of objects | each statement its `## Decision` adds, in line order |
| `retires` | array of objects | each `- retires N.K` line, in line order |
| `coverage` | string or null | the `## Coverage` section's text, its outer blank lines dropped; null where there is none |

A statement, `statements[]`: `id` (string, `N.K`), `text` (string, the sentence after the id, without a `(rewords ...)` or `(replaces ...)` tail), `rewords` (array of strings, the ids it rewords), `replaces` (array of strings, the ids it replaces).

A retirement, `retires[]`: `id` (string, the id retired) and `unbuilt` (boolean, true for `(unbuilt)`).

## A log line: `log[]`

`line` (integer) is its 1-based position in the file. `event` (object) is the line whole, its keys in the order the line holds them: an ADR event (`accept`, `reject`, `import`, `convert`, `release`), a milestone line (`milestone-open`, `milestone-accept`) or the import's `migrate` line. A milestone accept line's `log` is a count of log lines, so the line at that position is the last its fold reads.

A ledger released by `agentik decisions release` holds one `release` line per ADR it put in prose: `adr`, `date`, `digest` (the ADR's digest in force from this line on), `status` (string, the status the fold read just before the release: `accepted`, `superseded`, `rejected` or `imported`; the ADR keeps it until an accepted ADR's `supersedes` names it) and `source`. From that line on the ADR adds no statement, so its statements are in neither `in_force` nor `removed`. `design/release.md` documents the line.

## A milestone: `milestones[]`

| key | type | holds |
|---|---|---|
| `milestone` | integer | its number, from 0 |
| `title` | string or null | its open line's title |
| `open` | integer or null | the position in `log` of its first open line |
| `accept` | integer or null | the position in `log` of its first accept line |
| `log` | integer or null | that accept line's `log` |

## A statement in force: `in_force[]`

`id` (string), `text` (string, byte for byte as `DECISIONS.md` holds it after the id), `adr` (integer, the ADR that added it), `area` (string, that ADR's area). `DECISIONS.md` orders them by area; the export by id.

## A removed statement: `removed[]`

`id` (string); `how` (string): `rewords`, `replaces`, `retires` or `unbuilt`; `by` (integer): the ADR whose file removed it, the converted ADR for an imported `N.0`; `into` (array of strings): the statement that rewords or replaces it, every statement a converted ADR adds for its `N.0`, or none for a retired one. An imported `N.0` whose converted ADR adds no statement is `retires`, with `by` that ADR (0.49.5).

## An example

Cut from the fixture of `tests/test_b1_statements_export.py` (class `Full`): two ADRs, four log lines and three removals of each list, each digest shortened.

```json
{
  "schema": "agentik.decisions.statements-export/1",
  "tags": {
    "tag-adr": "adr",
    "tag-reverses": "reverses-adr",
    "tag-milestone": "milestone",
    "tag-pending": "pending",
    "tag-manual": "by-hand"
  },
  "next": 14,
  "adrs": [
    {
      "adr": 2,
      "title": "Three limits",
      "area": "Build",
      "date": "2026-01-03",
      "source": "the owner; amended 2026-02-01, the review; amended 2026-03-01, the owner",
      "status": "accepted",
      "digest": "sha256:7ae88357...",
      "proof": null,
      "supersedes": [],
      "superseded_by": null,
      "prose": false,
      "statements": [
        {
          "id": "2.1",
          "text": "`spoold` MUST queue at most ten jobs, as `queue_max` sets.",
          "rewords": [],
          "replaces": []
        }
      ],
      "retires": [],
      "coverage": "- 2.1 to 2.3: The daemon keeps three limits: (1) at most ten jobs queued; (2) at most one printer per job; (3) no job older than a day.\n- dropped (restates the settings file): Each limit is a setting."
    },
    {
      "adr": 10,
      "title": "Job logs grow",
      "area": "Queue",
      "date": "2027-02-02",
      "source": null,
      "status": "accepted",
      "digest": "sha256:ab6d7f01...",
      "proof": "none",
      "supersedes": [],
      "superseded_by": null,
      "prose": false,
      "statements": [
        {
          "id": "10.1",
          "text": "`spoold` MUST log each job’s owner and size.",
          "rewords": [
            "9.1"
          ],
          "replaces": []
        },
        {
          "id": "10.2",
          "text": "`spoold` MUST keep `jobs.log` for 30 days.",
          "rewords": [],
          "replaces": [
            "9.2"
          ]
        }
      ],
      "retires": [],
      "coverage": null
    }
  ],
  "log": [
    {
      "line": 3,
      "event": {
        "event": "import",
        "adr": 2,
        "date": "2026-12-10",
        "digest": "sha256:b2c2e7a2...",
        "adds": [
          "2.0"
        ],
        "retires": []
      }
    },
    {
      "line": 8,
      "event": {
        "event": "milestone-accept",
        "milestone": 0,
        "date": "2026-12-10",
        "digest": "sha256:5eb61bd4...",
        "source": "the owner",
        "commits": {
          "features": "c0f47c7"
        },
        "log": 7,
        "proven": []
      }
    },
    {
      "line": 9,
      "event": {
        "event": "convert",
        "adr": 2,
        "date": "2026-12-09",
        "digest": "sha256:7ae88357...",
        "adds": [
          "2.1",
          "2.2",
          "2.3"
        ],
        "retires": [
          "2.0"
        ],
        "source": "the owner's conversion"
      }
    },
    {
      "line": 11,
      "event": {
        "event": "accept",
        "adr": 10,
        "date": "2027-03-02",
        "digest": "sha256:ab6d7f01...",
        "adds": [
          "10.1",
          "10.2"
        ],
        "retires": [
          "9.1",
          "9.2"
        ],
        "source": "the owner"
      }
    }
  ],
  "milestones": [
    {
      "milestone": 0,
      "title": "First",
      "open": 7,
      "accept": 8,
      "log": 7
    }
  ],
  "in_force": [
    {
      "id": "2.1",
      "text": "`spoold` MUST queue at most ten jobs, as `queue_max` sets.",
      "adr": 2,
      "area": "Build"
    },
    {
      "id": "10.1",
      "text": "`spoold` MUST log each job’s owner and size.",
      "adr": 10,
      "area": "Queue"
    }
  ],
  "removed": [
    {
      "id": "2.0",
      "how": "rewords",
      "by": 2,
      "into": [
        "2.1",
        "2.2",
        "2.3"
      ]
    },
    {
      "id": "9.1",
      "how": "rewords",
      "by": 10,
      "into": [
        "10.1"
      ]
    },
    {
      "id": "10.2",
      "how": "retires",
      "by": 11,
      "into": []
    }
  ]
}
```
