---
description: Put a question to the owner in four parts, with its Proposed line
argument-hint: "--title T --stands S --choice C --option \"L: E\" ... --recommend R [--report P] [--area A --statement S ... [--retires A.B] ...]"
allowed-tools: Bash(agentik-decisions *)
disable-model-invocation: true
---

Run `agentik-decisions new $ARGUMENTS` and relay its output verbatim. When a part is
missing, ask for it in plain words first: where things stand, the choice, what
each answer sets in motion, and the recommendation. Two to four
`--option "Label: effect"` flags name the answers, the first the recommended one.
Word each part as the voice of a question in the `decisions` skill says.
On a format-2 ledger `new` writes the question alone, since `DECISIONS.md` is
generated. With `--area A`, each `--statement S` (it may end `(rewords A.B)` or
`(replaces A.B)`) and each `--retires A.B` also go into draft ADR N, the question's
number: the recommended option's statements, which the owner's pick of it accepts.
Pass them only for statements the session has worded; the draft is checked as
`accept` checks it, and `new` then runs only in the main working tree.
