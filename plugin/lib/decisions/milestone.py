"""`milestone open` (packet d62, design d44 section 6): a milestone of a format-2 ledger,
opened in its log, and what it owes since the last acceptance.

`milestone open M --title T` appends the milestone's open line to `decisions/log.jsonl`,
in the main working tree on the ledger's branch, then prints the view. `milestone open M`
prints the view of an open milestone and writes nothing: each statement added since the
last milestone's acceptance and each removed since, as `trace` prints them, then the stale
tests. `milestone open M --skeleton` prints a feature with one tagged `Rule` per added
statement and per reversal owed. The module starts no process but git, through
`format2.main_tree_only`, and runs no test (ADR 4.1).

    cmd_milestone(args, path, out, err) -> exit code
"""

import argparse
import os

from . import adrlog, trace
from .common import Refusal, commit_texts, read_text
from .format2 import (_lock, _log_text, _sound, _state, folder_of, ident_key, list_gates,
                      main_tree_only, one_line)

VERB = "milestone open"
# R5: the removals a milestone owes a reversing test for
OWED = ("replaces", "retires")


def number(text):
    """r1 B3: M of `milestone open M`, an integer from 0 of at most 9 digits; argparse's
    usage error otherwise."""
    if trace.DIGITS.match(text) and len(text.lstrip("0")) <= 9:
        return int(text)
    raise argparse.ArgumentTypeError("%r is no milestone number, an integer from 0 of at "
                                     "most 9 digits" % text)


def last_acceptance(state):
    """The accept line of `state`'s log with the greatest line number, or None."""
    found = None
    for event in state.events:
        if event["event"] == "milestone-accept":
            found = event
    return found


class Owed:
    """R5: what the log owes since the last acceptance. `last` its accept event or None;
    `added` the statements in force now that were not at it; `removed` {id: sentence} of
    those removed since by `replaces` or `retires` that were in force at it or reworded one
    that was (r1 N1)."""

    def __init__(self, state):
        self.last = last_acceptance(state)
        if self.last is None:
            self.added, self.removed = sorted(state.live, key=ident_key), {}
            return
        # R5: what was in force is the fold of the ADR events among the first `log` lines
        then = adrlog._fold(state.adrs, state.events[:self.last["log"]])
        self.added = sorted((ident for ident in state.live if ident not in then.live),
                            key=ident_key)
        # r1 N1: a removal is owed when the statement was in force then, or reworded,
        # through one rewording or several, one that was: its meaning was delivered
        self.removed = {}
        for ident in sorted(state.removed, key=ident_key):
            if state.removed[ident][0] not in OWED:
                continue
            if ident in then.live:
                self.removed[ident] = then.live[ident][0]
            elif ident not in then.removed and _rewords(ident, state, then):
                self.removed[ident] = _sentence(ident, state)

    def since(self, word):
        """`<word> since milestone K's acceptance:`, or since the log's start."""
        if self.last is None:
            return "%s since the log's start:" % word
        return "%s since milestone %d's acceptance:" % (word, self.last["milestone"])


def _rewords(ident, state, then):
    """True when `ident` reworded, through one rewording or several, a statement in force
    in `then`."""
    seen, todo = set(), [ident]
    while todo:
        new = todo.pop()
        for old, by in state.reworded.items():
            if new in by and old not in seen:
                if old in then.live:
                    return True
                seen.add(old)
                todo.append(old)
    return False


def _sentence(ident, state):
    """The sentence an accepted ADR added as `ident`."""
    for parsed in state.adrs.values():
        if ident in parsed.adds:
            return parsed.adds[ident]
    return ""


def opened(state, number):
    """(title, open event) of milestone `number`; a Refusal when no line opens it or a line
    accepts it."""
    title, line, accepted = state.milestones.get(number, (None, None, None))
    if line is None:
        raise Refusal("%s: no line of the log opens milestone %d; `milestone open %d --title "
                      "T` opens it" % (VERB, number, number))
    if accepted is not None:
        raise Refusal("%s: milestone %d was accepted on %s; an accepted milestone owes "
                      "nothing" % (VERB, number, accepted[1]["date"]))
    return title, line[1]


def _ours(call, *args):
    """`call(*args)`, a `trace` reader, whose Refusal names this verb, not `trace` (r1 N4)."""
    try:
        return call(*args)
    except Refusal as exc:
        said = str(exc)
        if said.startswith("trace: "):
            raise Refusal("%s: %s" % (VERB, said[len("trace: "):])) from None
        raise


def read(path):
    """(base, `trace.Settings`, tests, problems) of the ledger at `path`: everything the
    view reads that can be refused, so `--title` reads it before the lock (r1 B2)."""
    base = os.path.dirname(os.path.abspath(path))
    found = _ours(trace.settings, read_text(path), base)
    tests, problems = _ours(trace.read_tests, found.folders)
    return base, found, tests, problems


def view(path, state, number, err, given=None):
    """R5: the lines of the view of the open milestone `number`; a problem of a test file
    read is one line on `err`. `given` is `read(path)`'s result, read again when None."""
    title, event = opened(state, number)
    base, found, tests, problems = given or read(path)
    numbers = trace.accepted(state)
    links = [trace.link(test, found.tags, state, numbers) for test in tests]
    for problem in problems:
        err.write(trace.relative(problem, base) + "\n")
    owed = Owed(state)
    lines = ["milestone %d: %s, opened %s" % (number, title, event["date"])]
    added = trace.live_lines(owed.added, state, links, base)
    if added:
        lines += [owed.since("added")] + added
    if owed.removed:
        lines += [owed.since("removed")] + [trace.removed_line(ident, state, links, base)
                                            for ident in owed.removed]
    return lines + trace.stale_lines(links, base)


def skeleton(path, state, number):
    """R6: the lines of a feature for the open milestone `number`, under the ledger's tag
    names: one `Rule` for each added statement but those of a `proof: none` ADR, then one
    for each removed statement, each with its tag."""
    title, _event = opened(state, number)
    base = os.path.dirname(os.path.abspath(path))
    names = _ours(trace.settings, read_text(path), base).tags
    owed = Owed(state)
    lines = ["@%s-%d" % (names["milestone"], number), "Feature: %s" % title]
    for ident in owed.added:
        sentence, adding, _area = state.live[ident]
        if state.adrs[adding].proof != "none":
            lines += ["", "  @%s-%s" % (names["adr"], ident),
                      "  Rule: %s %s" % (ident, sentence)]
    for ident, sentence in owed.removed.items():
        lines += ["", "  @%s-%s" % (names["reverses"], ident),
                  "  Rule: %s no longer holds: %s" % (ident, sentence)]
    return lines


def _open(path, number, title, err):
    """R4: append milestone `number`'s open line under the write lock, after the lint; a
    Refusal, nothing written, for a milestone the log names already or one not above every
    milestone it holds. Returns the state after the write."""
    from .ask import today
    folder = folder_of(path)
    with _lock(path, VERB, err):
        _sound(path, VERB)
        state = _state(folder, VERB)
        _title, line, _accepted = state.milestones.get(number, (None, None, None))
        if line is not None:
            raise Refusal("%s: milestone %d was opened on %s; `milestone open %d` without "
                          "--title prints its view; nothing written"
                          % (VERB, number, line[1]["date"], number))
        if state.milestones and number <= max(state.milestones):
            raise Refusal("%s: milestone %d is not above milestone %d, the highest the log "
                          "holds; nothing written" % (VERB, number, max(state.milestones)))
        event = {"event": "milestone-open", "milestone": number, "date": today(),
                 "title": title}
        commit_texts([_log_text(folder, [event])])
        return _state(folder, VERB)


def cmd_milestone(args, path, out, err):
    """R4 to R6: `milestone open M`, with `--title T` or `--skeleton`; see the docstring."""
    number = args.number
    if args.title is not None:
        title = one_line(args.title, VERB, "--title")
        if adrlog.CONTROL.search(title):
            raise Refusal("%s: --title holds a control character; nothing written" % VERB)
        main_tree_only(path, VERB)
        given = read(path)
        state = _open(path, number, title, err)
        out.writelines(line + "\n" for line in view(path, state, number, err, given))
        from .render import gate_said
        gate_said(out, VERB, list_gates(path, err, VERB))
        return 0
    state = _state(folder_of(path), VERB)
    lines = skeleton(path, state, number) if args.skeleton else view(path, state, number, err)
    out.writelines(line + "\n" for line in lines)
    return 0
