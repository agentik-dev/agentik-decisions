---
status: draft
updated: 2026-12-07
owner: the owner
audience: the owner, agent
---
# d44: decision records, format 2

This design comes before any code and is written for the owner. Section 14 holds his eight questions and the seven answers of 2026-12-07; question 4 is open, and section 5 is being redesigned on his answer to it. One refuter round is done: it found eleven blocking findings, and section 15 says how this text resolves each. Every example is made up: `spoold` is an invented print-queue daemon and `spool` its CLI.

## 0. The result

Format 2 splits today's one hand-edited `DECISIONS.md` into three things with one writer each.

- **The decision log** is a directory of architecture decision records (ADRs), one file per decision, frozen when the owner accepts it. No verb compacts it.
- **The live view** is `DECISIONS.md`, generated from the log: the decision statements in force and nothing else. No session and no person edits it.
- **The preferences** are `PREFERENCES.md`: quotations of the owner, each with its date and the side of a trade-off it leans to. A session reads the file when it designs. No check enforces it and no review cites it.

A decision statement is one sentence with one RFC 2119 keyword. A statement leaves the live view only when an accepted ADR names it. Acceptance tests are Gherkin `.feature` files that each repo owns; their tags cite statements, and no statement names a test. A ledger opts in with `format: 2` in its front matter, and every other ledger behaves as today.

The claims of sections 3 to 6 run as asserts in a probe, `PROBE-2026-12-07-d44/fold.py` in this repo's working records: claims K1 to K7. Three reports beside it back sections 6 and 8: a conformance run of the Gherkin reader, a survey of what each runner writes, and a map of where today's code assumes format 1.

## 1. Requirements and terms

The design answers five groups of requirements, cited below by letter.

| group | requirement |
|---|---|
| A | Two layers. Preferences are soft and guide a design; decisions are precise and bind. A remark becomes a decision only when a design turns it into a statement and the owner accepts it. |
| B | Every decision is an ADR. Its decision is stated in RFC 2119 sentences that name the mechanism, and it names no test. |
| C | All history is kept in a log that only grows. Sessions load a small view of what is in force. No edit can lose a decision, and what loads on every turn keeps working. |
| D | Milestones have acceptance tests, written in Gherkin, that cite decisions. For any decision the tool can list the tests that prove it; a reversal reappears as a test of the milestone that follows it; no runner is assumed. |
| E | Wording costs the owner one word per batch. A question may be put in broad terms, and the flow closes by listing the precise statements it recorded. Text for him expands each session code. |

| term | meaning |
|---|---|
| ADR | one decision's record: context, decision, consequences, status. Number `N`. |
| statement | one normative sentence of an ADR's decision, identifier `N.K`. The unit that is in force, cited and removed. |
| decision log | the ADR files and `decisions/log.jsonl`. Append-only. |
| live view | `DECISIONS.md`: a projection of the log, the statements in force by area. |
| preference | a quotation of the owner with its date and the side of a trade-off it leans to, identifier `P<n>`. |
| milestone | a numbered project state. Its acceptance tests are the tests tagged with its number. |
| test | a Gherkin scenario, or one examples table of a scenario outline, in a repo's `.feature` files. |

## 2. Files

All but the last sit beside the ledger; for a repo that keeps its working records outside its clone, that is the records folder.

```
DECISIONS.md                    the live view, generated
decisions/0009-admin-socket.md  an ADR that left draft: accepted, superseded, rejected or imported
decisions/proposed/0012-*.md    a draft, edited freely
decisions/log.jsonl             one line per event, with the ADR file's SHA-256
decisions/answered.md           the owner's answers that made no decision, appended
decisions/archive/              a migrated format-1 ledger and its answered lines, verbatim
PREFERENCES.md                  optional
OPEN-QUESTIONS.md               the question file, as today
features/*.feature              Gherkin, in a repo with acceptance tests; owned by that repo, never written by the tool
```

## 3. The ADR and its statements (group B)

An ADR has flat `key: value` front matter and four sections. The statuses are `proposed`, `accepted`, `superseded`, `rejected`, and `imported` (section 9).

```markdown
---
adr: 9
title: Diagnostics go through the admin socket
status: accepted
area: Transport
date: 2027-02-14
source: the owner's answer to question 9
drawn-from: P1
---
# ADR 9: Diagnostics go through the admin socket

## Context
ADR 3 allowed an unauthenticated TCP listener for job dumps while the daemon had no
operator identity. The admin socket of ADR 7 now gives one. Options considered: keep the
listener behind a token; move dumps to the admin socket (chosen); drop dumps.

## Decision
- 9.1 `spoold` MUST serve `Diag.Dump` only on the Unix socket `admin.sock`, to a peer whose UID is in `admin_uids`, and refuse any other peer with `not_admin`.
- retires 3.1
- retires 3.2 (unbuilt)

## Consequences
An operator on another host needs a shell on the server to read a dump.
```

Each line of `## Decision` is one operation.

| line | effect |
|---|---|
| `- N.K sentence` | adds statement `N.K` |
| `- N.K sentence (rewords A.B)` | adds `N.K` and removes `A.B`; the meaning is unchanged, and a citation of `A.B` resolves to `N.K` |
| `- N.K sentence (replaces A.B)` | adds `N.K` and removes `A.B`; the meaning changed, and a reversal is owed (section 6) |
| `- retires A.B` | removes `A.B`; a reversal is owed, unless the line ends `(unbuilt)` |

`accept` runs a precision check on each statement. Code spans and quoted text are set aside first, so a statement may name `test_mode` or quote a keyword.

- **Refused:** not exactly one of `MUST`, `MUST NOT`, `SHOULD`, `SHOULD NOT`, `MAY` in capitals; a `verified by` or `verified:` clause; a term the repo's vocabulary file retires.
- **Warned, beside the statement in the batch:** no code-spanned identifier; a date (history belongs in `## Context`, unless the date is the rule's own condition); an identifier shaped like a test name; more than one sentence.

The check removes mechanical failures. It cannot decide that a sentence is precise: "`spoold` SHOULD keep things simple" passes it. The batch of section 7 puts each statement, with its warnings, in front of the owner, and that reading is the gate.

How large an ADR is. An ADR records one decision in one area, and its `## Decision` holds as many statements as that decision needs. The example above holds one. A converted entry of today's ledgers holds more: across the 36 ledgers surveyed, a ledger's median entry runs 2 to 8 sentences and 424 to 1,382 bytes, and the largest entries reach 41 sentences and 6,918 bytes. With its context and consequences a typical ADR is then 1 to 3 KB, a file a reader opens whole. No count is refused. `accept` warns when an ADR passes 12 statements or 4,096 bytes and suggests a split, which is right when its statements answer more than one question; each statement is still cited, reworded and retired by itself, whichever ADR holds it.

An ADR may carry `proof: none` when its statements have no executable form, such as who may push. Its status is derived: `superseded` once none of its statements is in force, and the tool alone rewrites that one front-matter line. The digest covers the whole file but that line, so a change of `area` or `proof` after acceptance fails the lint; an ADR moves to another area by a new ADR that rewords its statements.

## 4. The log and the live view (group C)

`accept N` does three writes under one lock, all or none: it moves the draft out of `proposed/`, appends one line to `decisions/log.jsonl`, and renders.

```
{"event":"accept","adr":9,"date":"2027-02-14","digest":"sha256:5d1c…","adds":["9.1"],"retires":["3.1","3.2"],"source":"the owner's answer to question 9"}
```

The live view is the set of statements added by logged ADRs minus the set they removed. A statement can be removed once, so the result does not depend on read order (claim K1). The file keeps today's headings, `## In force` and one `###` per area, because other tools of the suite look for them. After ADR 9 its `Transport` area reads:

```markdown
### Transport
- 9.1 `spoold` MUST serve `Diag.Dump` only on the Unix socket `admin.sock`, to a peer whose UID is in `admin_uids`, and refuse any other peer with `not_admin`.
```

Nothing about the TCP listener remains. `agentik decisions log 3.1` prints its history on demand: added by ADR 3 with its context, retired by ADR 9 with its context.

The lint holds five invariants, in `render --check` and before every write:

- **I1.** An ADR outside `proposed/` has one digest in force: that of its `accept` or `reject` line, or of its `import` line until its one `convert` line. Its file has that digest. Any other second digest line for an ADR fails.
- **I2.** Every ADR file outside `proposed/` has such a line, and every such line has its file.
- **I3.** A statement identifier belongs to its ADR and is used once. A number is taken once across the ADRs of every folder, the question file, the answered lines and the archive.
- **I4.** A statement is removed at most once, by another ADR, and was in force when that ADR was accepted. The one exception is `convert`, which removes an imported ADR's own `N.0` (section 9).
- **I5.** `DECISIONS.md` and each generated block equal their render.

What this closes, and what it does not. A hand edit of `DECISIONS.md` fails I5, and the next render overwrites it. An edited, moved or deleted ADR fails I1 or I2, and so does a second log line written to cover an edit (claim K3). The lint cannot see a hand edit that changes an ADR and its own log line together, or deletes both. Those take two coordinated edits of gated files, and git keeps what they remove. Where the edit-gate plugin is installed, it refuses each of these edits at the tool call.

Two checkouts. `accept`, `reject`, `convert`, `milestone accept` and every number allocation run only in the main working tree, on the branch the ledger's front matter names (`branch:`, default `main`); elsewhere they exit 2. A draft may be written anywhere, and `propose --renumber` gives it a free number after a merge. `init` and `migrate` set `decisions/log.jsonl merge=union`, so appends from two clones merge. If two clones still accept the same number, I3 fails after the merge; `renumber N --to M` repairs one of them as a logged event with both digests.

What stays loaded on every turn:

| mechanism | format 2 |
|---|---|
| the generated block in `CLAUDE.md` and `AGENTS.md` | same markers and ceilings. It holds the statements of the area `Every session` verbatim, then one line per other ADR in force, `- N Title (area)`. |
| `render --scope tree` | the same, from the area `Every session of the tree`. |
| `render --check`, `--ceiling` | the same, plus I1 to I5. `render` takes the write lock, since it now writes `DECISIONS.md`. |
| edit gates | `render`, `accept` and `prefer` list `DECISIONS.md`, `decisions/log.jsonl`, `decisions/answered.md`, `PREFERENCES.md`, and the patterns `decisions/[0-9]*.md` and `decisions/archive/*`. The list writer gains pattern lines; it writes literal paths today. Drafts stay open, and `.feature` files are the repo's. |
| the `instruct` skill | keeps its steps, its preview and its commit subject. One step is added first: classify the owner's word (section 5). An entry change becomes a draft ADR and `accept --preview`. |
| `show`, `find` | `show N` prints ADR N's statements in force and follows each rewording to the statement that took its place; `show --area A` prints an area; `show N --full` adds the other sections; `find --log` reads every ADR and the archive. |

A session never loads history: the block on every turn, `show --area` before it touches an area, and `log` or `show --full` only to learn why.

## 5. Preferences (group A)

`PREFERENCES.md` is optional. Each preference is a heading, one or more quotes with dates, and one `Prefers:` line.

```markdown
## P1. Plain files first
> "I'd rather have files I can read with `less` than a service I have to keep running." (2027-01-10)

Prefers: a file on disk over a database or a daemon when both would do.
```

The tool writes the file, on wording the owner confirmed; a quote is never reworded. Which statements were drawn from a preference is a view, `prefs --drawn P1`, computed from each ADR's `drawn-from` key, so the two files cannot drift.

How the `instruct` skill handles the owner's word, as its first step:

1. **Classify.** A precise, standing rule goes to a draft ADR. A one-off instruction goes to the answered lines. Anything else is a soft remark.
2. **Try to make it precise.** "Startup should feel instant" has been said three times, each time about the daemon. The session drafts `spoold MUST accept a connection on admin.sock within 2 s of start` for the batch. Where his messages do not agree, it puts two or three concrete readings to him in the batch. What cannot be made precise goes on as a preference.
3. **Match.** "Don't make me run a server to read history" matches P1. The session cites P1 and works on; nothing is written.
4. **New.** "Operators should not have to learn a configuration language" matches nothing. The session proposes P3 with that quote and `Prefers: flags and one flat file over a language`, for his confirmation in the batch.
5. **Conflict.** "Put the job history in SQLite" goes against P1. Before it changes anything, the session names P1, its date and the statements that cite it, then asks which he means: a departure for this one case, or a new wording of P1. A departure is written into the context of the ADR that departs, and P1 stands. A new wording keeps the identifier and keeps the old wording beneath it, dated.

No preference binds by itself. It reaches the ledger when a design turns it into a statement and the owner accepts that statement: ADR 4 carries `drawn-from: P1` and the statement `4.1 spoold MUST store each queued job as one file under queue/`. Reviews cite 4.1, never P1.

When a preference is reworded in a way that changes which side it leans to, the tool lists the statements in force drawn from it. Each stays in force. One question offers to keep all or to revisit named ones, and each revisit becomes a draft ADR (question 5).

The hierarchy: a `PREFERENCES.md` may sit beside each ledger of the chain the tool already resolves, the user's, the tree's and the repo's. `prefs` prints the effective set. A file nearer the repo adds preferences, or overrides one by naming it and giving a reason: `P5 overrides user:P4` (question 4).

Setup for another person: `init` writes no preferences file. The skill `/decisions:preferences` offers two starts. An interview asks six to eight trade-off questions with examples and records each answer as a quote. A survey reads files the person names, drafts quoted preferences from their past messages, and words them with the person in one batch.

## 6. Milestones and acceptance tests in Gherkin (group D)

The owner chose Gherkin for the acceptance tests of a milestone. A `.feature` file is executed by a runner in the repo's own language; the tool needs only the file's tags.

| piece | owner |
|---|---|
| the log and the live view | the tool |
| `.feature` files, in a folder the repo names (default `features/`) | the repo |
| step definitions and the test runner | the repo; the tool never runs either |
| a result file from one run | the run; an optional input to the tool |

Six tag forms carry the links. Each name is a setting in the ledger's front matter, with these defaults:

| tag | meaning |
|---|---|
| `@adr-9.1` | the test proves statement 9.1, or the statement that reworded it |
| `@adr-9` | the same, for every statement ADR 9 ever added |
| `@milestone-2` | milestone 2 added the test; the tag is kept afterwards, and the test keeps running as a regression test |
| `@reverses-adr-3.1` | the test shows that what the removed statement 3.1 required no longer happens; `@reverses-adr-3` names every removed statement of ADR 3 |
| `@pending` | decided and not yet built |
| `@manual` | checked by a person |

A test is a plain scenario, keyed by the line of its keyword, or one `Examples` table of an outline, keyed by the line of that keyword. A table carries the tags of its feature, its rule, its outline and itself, and no other table's; it passes when each of its rows passed.

```gherkin
@milestone-2
Feature: Diagnostics for operators

  @adr-9.1
  Rule: Only an administrator's UID reads a job dump

    Scenario: A UID outside the list is refused
      Given spoold runs with admin_uids holding 501
      When UID 502 requests Diag.Dump on admin.sock
      Then the reply is the error "not_admin"

  @adr-9 @reverses-adr-3.1
  Rule: No TCP listener serves diagnostics

    Scenario: A configuration that names the old listener
      When spoold loads a configuration holding debug_listen
      Then it exits 2 and names the key
```

Exit statuses, error codes and messages are stated in the steps, which keeps each statement to one sentence. Unit tests carry no tag.

**Two views**, computed on demand by `agentik decisions trace` and stored nowhere:

- By milestone: milestone M's acceptance tests are the tests tagged `@milestone-M`, and the statements they cite are what M delivers.
- By statement: set beside the live view, the whole suite shows which statements in force have a passing test today.

| a statement is | when |
|---|---|
| `proven` | at least one test citing it passed in the result file, and none failed |
| `contradicted` | a test citing it failed |
| `pending` | every test citing it is `@pending` |
| `uncited` | no test cites it; listed apart when its ADR says `proof: none` |

Without a result file, `proven` and `contradicted` both read `cited`. A test is `anchored` when a citation of it resolves to a statement in force or it reverses a removed one; `stale` when a citation resolves to nothing in force and the test does not reverse it; `free` when it cites nothing.

```
9.1   proven     features/diag.feature:7, :16
4.1   uncited
3.1   retired by ADR 9; reversed by features/diag.feature:16
stale: features/dumps.feature:4 cites 3.1
```

**At a milestone:**

1. `milestone open 2 --title T` logs the milestone, then prints each statement added and each removed since the last acceptance. With `--skeleton` it prints one tagged `Rule` per added statement and per reversal owed. It lists the stale tests; each is removed, or rewritten to show the old behaviour gone and tagged `@reverses-adr-`. A reversed decision reaches the following milestone's tests through this step.
2. `trace --lint PATH` parses and runs nothing; a repo adds it to its own `make check`. It fails on a tag that names no ADR, no statement or no milestone, and on `@reverses-adr-` naming a statement still in force. A stale test is a warning here.
3. `milestone accept 2 --source S [--results FILE...] [--manual WHO]` reads every folder the ledger's `features:` key lists. A ledger that binds several repos is accepted once, over all of them; no member accepts alone. It refuses while:
   - a test of the milestone did not pass, unless it is `@pending`, or `@manual` and `--manual` is given;
   - any test is stale;
   - a statement removed since the previous acceptance has no reversing test that passed, or that is `@manual` under `--manual` (question 3);
   - a `.feature` file it read is modified or untracked in git.

   Then it appends one event: the milestone, the date, each folder's commit, one digest over the files read, and the log's length. From that event, `log` reconstructs what was in force and what was proven when milestone 2 was accepted.

In the example, ADR 9 retired 3.1 after milestone 1. `milestone open 2` listed `features/dumps.feature:4` as stale and printed the second rule's skeleton. Acceptance was refused until that test was deleted and the reversing one passed (claim K5). Statement 3.2 was marked `(unbuilt)` and owed nothing.

A product that already exists starts at milestone 0: features for the behaviour worth agreeing on, citing the imported ADRs on best effort. Removals before the first acceptance owe nothing. In a ledger that binds several repos, each member runs `trace --lint --ledger PATH` on its own folder.

**No runner is assumed:**

- The tool reads a subset of Gherkin with the standard library: English keywords; `Feature` and its synonyms, `Rule`, `Background`, `Scenario` or `Example`, `Scenario Outline` or `Scenario Template`, `Examples` or `Scenarios`; tag lines; comments; the line of each row under `Examples`. It reads no step and no cell, skips a doc string only after a step, and refuses a `# language:` header other than `en` in one line. A reader of about 150 lines was run on the Gherkin project's own test data: each of the 188 test cases the official parser derives from its 46 English files maps to one test with the same tags, and its 5 non-English files are refused (claim K7). An outline with no table is one test, and a table with no row is none, as the official parser has it.
- The first result reader takes the Cucumber JSON report. It is the one format that the three target runners all write: `godog` for Go (`--godog.format=cucumber`), Cucumber.js for TypeScript (`--format json`) and `pytest-bdd` for Python (`--cucumberjson`). None of the Go and Python runners writes Cucumber Messages (NDJSON); a second reader for Messages can serve the JVM, Ruby and .NET runners later. JUnit XML is no fallback: it carries names and no file or line.
- A result names a file and a line. A plain scenario is reported at its keyword's line. An outline row is reported at its own line by `godog` and Cucumber.js, and at the outline's line by `pytest-bdd` (read in its source, not run), in which case all tables of that outline share one result. This is why the reader records row lines.
- With no reader for a runner, `milestone accept --no-results --source S` records an acceptance on a person's word. A reversing test must then exist and not be `@pending`.
- Nothing else in format 2 depends on feature files.

Where this differs from the tag scheme suggested with the ruling, and why:

- A tag may cite a statement (`@adr-9.1`), not only an ADR. An ADR can hold several statements, and one may be removed while the others stand.
- A stale test fails the milestone's acceptance, not the member repo's own check. Accepting an ADR in a ledger that binds several repos would otherwise fail every member's check at once, before any code could follow.
- A reversing test that passed is required for each removal since the previous acceptance, unless the ADR marked it `(unbuilt)`; the suggestion leaves it optional. Question 3 puts both.
- The result format is the Cucumber JSON report, not Cucumber Messages, which `godog` does not write.

## 7. The owner's flow (group E)

The owner is asked once per session, in one batch. The batch has two parts: the open questions, in today's four-part block, and the drafts ready to accept.

- A question's recommended option carries its drafted statements. Picking it records them: `answer N --pick L` accepts draft ADR N. Any other pick leaves draft N, its context filled from the question, for the session to write; it enters the next batch (question 6).
- A draft that needs no question, such as a conversion of section 9, goes straight to the acceptance part.

```
Accept: 2 ADRs, 3 statements.
ADR 9  Diagnostics go through the admin socket (Transport)
  9.1  `spoold` MUST serve `Diag.Dump` only on the Unix socket `admin.sock`, …
  retires 3.1 (a reversal is owed at the next milestone); retires 3.2 (unbuilt)
ADR 10 A full queue has its own exit status (CLI)
  10.1 `spool submit` MUST exit 3 when `spoold` answers `queue_full`.
  10.2 `spool submit` SHOULD print the queue's length on that exit.  [no identifier]
Record these as worded?   Accept all (Recommended) / Accept all but … / Discuss first
```

One word answers it, and the session then states what it recorded. `accept 9 10 --source S` enters them. "All but 10.2" accepts the rest and leaves 10.2 in a draft. `ask` emits the acceptance part as one selector question in the four-part form, so the check on questions to the owner passes it. `accept --preview` runs the check `new` runs today for a session code left unexpanded; simplifying stays with respeak, on request.

## 8. Format version and verbs

The format is read once, from the front matter's `format:` key, where `cli.main` locates the ledger, and it selects one of two verb tables. Reading it inside `ledger.load` alone would miss about twenty call sites that parse the file directly, all of them in verbs that write. Absent or `1`: every verb behaves as today, and the present test suite passes unchanged. `2`: the verbs below. A verb of one format run on the other exits 2 with one line naming the verb to use.

An older installed version is the one hazard. Version 0.25.0 refuses to render, answer or initialise over a format-2 file, but its `new` appends a line to the generated file and reissues a number. So step 0 of the build is a guard released for format 1 before any ledger opts in: every verb exits 2 on a `format:` it does not know.

| verb | in format 2 |
|---|---|
| `show`, `find`, `render` | as in section 4 |
| `ask`, `reply` | unchanged |
| `new` | writes the question and no line in `DECISIONS.md`; takes the next number across I3's four places |
| `answer N` | records the pick; accepts draft N when the pick carried its statements, else leaves the draft; or `--no-entry` |
| `propose --title T --area A` | a draft ADR without a question |
| `accept N... --source S [--preview]` | the owner's acceptance; `--preview` prints the batch, each file's diff and the block's bytes, and writes nothing |
| `reject N --reason R` | freezes a draft as rejected, with its digest; its number stays taken |
| `log [N \| N.K \| --area A]` | the events that touched it, oldest first |
| `prefs`, `prefer` | the effective preferences; a confirmed addition, change or override |
| `milestone open\|accept`, `trace` | section 6 |
| `migrate`, `convert`, `renumber` | sections 9 and 4 |

## 9. Migrating a large ledger

The hard case is a large format-1 ledger whose entries other repos cite by number. A survey of the format-1 ledgers on one machine (36 ledgers, 340 entries in force, in this repo's working records) set the shapes this plan must take. Its main result: the import is cheap, and the conversion is a rewrite, since almost no sentence of a format-1 entry holds an RFC 2119 keyword today.

1. **Plan.** `migrate --plan` reads and writes nothing. Per entry in force it prints the bytes, the sentences, the clause markers found, the amendments named in its tail, and a first classification of each sentence as normative, history or evidence. It lists what will not become an ADR: unnumbered superseded lines, proposed lines, text below a legacy marker with its headings, and preamble prose.
2. **Import.** `migrate --import` is mechanical, in one commit.
   - Each entry N in force becomes ADR N with status `imported` and one statement `N.0`, its paragraph verbatim; the precision check does not apply to `N.0`. Its title, first date and source go to the front matter, and its tail goes verbatim into the context. The areas keep their names, `Every session` and `Every session of the tree` among them.
   - A numbered superseded line becomes a superseded ADR with no statement. Proposed lines are dropped, since each repeats a question that stays in the question file.
   - The format-1 file and its answered lines move whole to `decisions/archive/`, with their digests in the import event. `find --log` reads them, and `show N` for a number only the archive holds prints its line there. Text below a legacy marker stays readable by `show --area` and `find`, as today; where its headings use identifiers shaped like `N.K`, they print with the word `legacy` before them.
   - `DECISIONS.md` becomes the format-2 live view, at first no smaller than before: it carries history and evidence until the last conversion.
   - The check: every entry's title, paragraph and tail is found, byte for byte, in its ADR, and the next free number is above every number in the old ledger, the question file, the answered lines and the archive.

   From this commit on, new decisions arrive as ADRs.
3. **Convert**, in batches of about thirty statements: one entry, or a small area. A session drafts ADR N's statements `N.1` to `N.k`, numbered in order. It moves history and evidence to the context. Its draft carries a coverage table: each sentence of `N.0`, and each numbered clause where the entry has them, maps to a statement or a range of statements, to the context, to a proposed preference, or to `dropped` with a reason. `convert N` refuses a sentence left unmapped, and `convert N --preview` prints the dropped sentences first, so dropping one is something the owner accepts by name. This coverage table, not the import, is where a clause could be lost, and it is the check. An entry that is all history converts to an ADR with no statement and leaves the live view. A clause that an earlier hand edit lost, recovered from git, joins the same batch as an added statement.
4. **Burn down.** `render --lint` prints how many imported ADRs remain. The member repos' blocks and `show N` work at every step.

A citation by number keeps resolving: `show N`, and a tag `@adr-N`, follow each rewording of ADR N's statements. A statement that was replaced or retired resolves to nothing, by design. A format-1 clause number is not a statement number: one clause often holds several sentences, and the survey found almost no citation of a clause from outside its ledger. Where the same entries were copied into several ledgers, each is converted once, in the ledger that owns it. Conversion rewrites an imported ADR in place, once; the alternative is in question 2.

## 10. First use: this repo

This repo keeps no ledger. Its first ADRs record this design, accepted as one batch once the first build lands. A draft of the first seven statements:

- 1.1 `agentik decisions` MUST treat a `DECISIONS.md` whose front matter holds `format: 2` as a generated live view.
- 1.2 `agentik decisions` MUST NOT change any verb's behaviour on a ledger without `format: 2`.
- 2.1 `accept` MUST refuse an ADR that removes a statement not in force.
- 2.2 `accept` MUST refuse a statement that holds no RFC 2119 keyword or more than one.
- 3.1 `render --check` MUST exit 1 when an ADR named in `decisions/log.jsonl` is missing or its SHA-256 differs from the logged one.
- 4.1 `agentik decisions` MUST NOT run a test, a step definition or a runner.
- 4.2 `trace` MUST read from a `.feature` file only its keywords, names, tags and line numbers.

## 11. What must change in the suite's ledger first

Four entries of the suite's management ledger describe format 1 as the only shape, and the build contradicts them until they are amended (question 8):

- Entry 9 fixes one file per ledger and at most 25 entries in force. It also fixes that `answer` writes the owner's choice as an entry, the block's form per entry with its cut tail, the tail's form with `--amends` and `--fold-tails`, the legacy marker, and six verbs.
- Entry 28 fixes each tree's edit-gate list at two files.
- Entry 31 names the tools that write the gate lists; `accept` and `prefer` join them.
- Entry 8 calls a decision one concise paragraph.

## 12. Build order

Each step after the first is one task spec with its own acceptance table, built behind `format: 2`.

0. The guard for older versions (section 8): a small change to format 1, released first.
1. The log and the live view: the ADR parser, the precision check, I1 to I5, `propose`, `accept`, `reject`, `render`, `show`, `find`, `log`, the gates. Then first use here.
2. The question flow: `new` and `answer` in format 2, the `ask` skill's two-part batch, the `instruct` skill's classification.
3. Preferences: the file, `prefs`, `prefer`, the chain, the setup skill.
4. Acceptance tests: the Gherkin reader, `trace`, `milestone`, the Cucumber JSON reader, reversals. First use with `godog`.
5. Migration: `migrate`, `convert`, run first on a mid-sized ledger of the suite.

## 13. Decided here, each reversible

- A milestone is a number and a title in the log, not a file; its tests are found by tag.
- A milestone may be accepted with tests of its own still `@pending`, except a reversing one; the acceptance prints them.
- The tool prints a skeleton and never writes into a repo's feature folder.
- For Python the recommended runner is `pytest-bdd`; the JSON that `behave` writes departs from the common shape.
- One area per ADR. A decision that spans two areas is two ADRs.
- No cap by count. The lint warns when one area of the live view passes 4,096 bytes, the amount `show --area` loads. When the block passes its ceiling, `block: areas` in the front matter lists one line per area in place of one per ADR.
- Drafts live in `decisions/proposed/` and stay open to an edit tool.
- An ADR has no cap on statements. `accept` warns past 12 statements or 4,096 bytes, the same amount as an area of the live view.
- In a public tree, an ADR's `source` names a date and a question number only, and the hygiene scan reads the log and the ADRs like any tracked file.
- The preferences and the acceptance tests are each optional: a format-2 ledger works with neither.

## 14. Questions for the owner

Each has the recommended answer first. "Take the recommendations" answers all eight.

1. **How the log is stored.** (a, recommended) One file per ADR, frozen at acceptance, with `decisions/log.jsonl` holding each file's digest. (b) One append-only file holding every ADR in sequence; fewer files, but a file no reader can open whole. (c) `log.jsonl` as the only source, with ADR pages generated; prose context then lives in JSON strings.
2. **Numbers at migration.** (a, recommended) Import entry N as ADR N, then convert it in place once; a citation of N keeps resolving, at the cost of one logged rewrite per imported ADR. (b) Never rewrite: a conversion is a new ADR that rewords `N.0`, so every converted entry takes a new number and `show N` forwards. (c) Convert everything before the cutover; the ledger stays format 1, and takes new entries in format 1, until the last batch.
3. **Reversal tests.** (a, recommended) `milestone accept` refuses while a statement removed by `replaces` or `retires` since the previous acceptance has no reversing test that passed, unless its ADR marked it `(unbuilt)`; a stale test refuses it too. (b) Only a stale test refuses it; a reversing test is offered as a skeleton and never required. (c) Nothing refuses; `trace` reports both.
4. **Where preferences may sit.** (a, recommended) Beside each ledger of the chain: the user's, the tree's, the repo's; the nearest wins. (b) One file per person. (c) Any folder, found by walking up from the working directory; a session then cannot tell which files apply without the walk.
5. **When a preference's meaning changes.** (a, recommended) The tool lists the statements drawn from it, all stay in force, and one question offers to keep all or revisit named ones. (b) The same list and no question; a statement is revisited when a session meets it. (c) Each drawn statement is marked under review in the live view until accepted again; sessions then read rules of uncertain standing.
6. **When a pick records statements.** (a, recommended) The recommended option of a question carries its drafted statements, so picking it records them at once; any other pick leaves a draft for the next batch. (b) Every pick records whatever the session drafts afterwards and prints it; an objection is a rewording ADR. (c) No pick records anything; every draft waits for the next batch.
7. **Where this repo's own log lives.** (a, recommended) In the public tree, as the shipped example; its preferences and question file stay in the private records folder. (b) All of it in the private records folder.
8. **The suite ledger's entries 9, 28, 31 and 8.** (a, recommended) Amend them before code: each binds format-1 ledgers as it reads today and names this design for format 2. (b) Leave them, and build format 2 as a trial that only this repo uses until its first use is judged.

Answers of 2026-12-07, each entered as the owner picked it:

| question | answer |
|---|---|
| 1 | (a), one file per ADR. He asked how large an ADR is and whether it holds several decisions: one decision, several statements; section 3 gives the sizes and the warning. |
| 2 | (a), import entry N as ADR N and convert it in place once. |
| 3 | (a), `milestone accept` refuses without a reversing test that passed, and on a stale test. |
| 4 | open. He rejected section 5's dated quotations and asked for an edited narrative, with a structure or a survey of taste where research and design support one. Section 5 is redesigned from two research reports, and the question returns with it. |
| 5 | (a), list the drawn statements and ask once. It holds for whichever unit of preference the redesign keeps. |
| 6 | (a), the recommended option carries its drafted statements. |
| 7 | (a), this repo's log in the public tree; its preferences and question file in the private records folder. |
| 8 | (a), amend the suite ledger's entries 9, 28, 31 and 8 before code. The suite's management session writes the amendment. |

## 15. Refuter round 1: what blocked, and the change

The report is `REFUTE-2026-12-07-d44-design-r1.md` in this repo's working records.

| finding | resolved by |
|---|---|
| F1 requirement codes were used unexplained | the table of section 1; the probe's claims are K1 to K7 |
| F2 the owner was asked twice in a session | one batch of two parts (section 7, question 6) |
| F3 `new` wrote into the generated file and reissued numbers | `new` in format 2 and the guard for older versions (section 8); I3 counts four places |
| F4 `convert` broke I1 and I4, and a second log line hid an edit | I1 allows one digest in force; I4 names the exception |
| F5 the front matter was outside the digest | the digest covers the file but its `status` line (section 3) |
| F6 two branches could accept the same number | where `accept` may run, `merge=union`, `renumber` (section 4) |
| F7 the precision check refused precise statements | code spans set aside; dates and test-shaped names warn (section 3) |
| F8 a tag on one examples table reached the whole outline | each table is a test with its own tags and row lines (section 6) |
| F9 a whole-ADR tag neither followed rewordings nor went stale | `@adr-N` covers every statement N ever added (section 6) |
| F10 a reversal was met by a test that never ran | a reversing test must have passed (section 6) |
| F11 the acceptance event did not identify what was proven; several repos | a digest of the files read, a clean folder, one acceptance per ledger (section 6) |
