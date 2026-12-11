"""`agentik decisions statements --export FILE` (packet b1-statements-export): a format-2
ledger's ADRs, log and statements as one JSON file, which another tool reads to take the
statements over. The file's keys are documented in `design/statements-export.md`.

A read of the ledger: the one file it writes is FILE, made new.
"""

import json
import os

from . import adr, adrlog, audit, format2
from .common import Refusal, read_text

__all__ = ["SCHEMA", "cmd_statements", "exported"]

# R2: the file's first key's value; a new key keeps version 1, a renamed or removed key or a
# changed meaning takes version 2
SCHEMA = "agentik.decisions.statements-export/1"


def exported(path, state):
    """R2: the export of the ledger at `path`, folded as `state`, as a dict whose keys are in
    the file's order: the schema, the tag names, `next`, the ADRs, the log lines, the
    milestones, the statements in force and those removed."""
    text = read_text(path)
    return {
        "schema": SCHEMA,
        # each tag's front-matter key and its name, the default where the key is absent
        "tags": {key: format2.front_value(text, key) or default
                 for key, default in audit.TAG_KEYS},
        "next": format2.next_number(path),
        "adrs": [_adr(number, parsed, state) for number, parsed in sorted(state.adrs.items())],
        # each line whole, its keys in the order the file holds them
        "log": [{"line": number, "event": event} for number, event in
                enumerate(state.events, 1)],
        "milestones": [_milestone(number, held)
                       for number, held in sorted(milestones(state.events).items())],
        "in_force": [{"id": ident, "text": sentence, "adr": number, "area": area}
                     for ident, (sentence, number, area) in sorted(
                         state.live.items(), key=lambda item: format2.ident_key(item[0]))],
        "removed": [_removed(ident, state) for ident in sorted(
            state.removed, key=format2.ident_key)],
    }


def _adr(number, parsed, state):
    """R2: ADR `number`'s entry: its front matter, its status and digest in force as the
    fold reads them, each statement it adds and each it retires, and its coverage text."""
    return {
        "adr": number, "title": parsed.title, "area": parsed.area, "date": parsed.date,
        "source": parsed.keys.get("source"),
        "status": state.status(number),
        # the digest of its last ADR line, which the lint holds equal to the file's
        "digest": state.logged[number][-1][1]["digest"],
        "proof": parsed.proof,
        "supersedes": list(parsed.supersedes),
        "superseded_by": state.superseded_by.get(number),
        "prose": parsed.prose is not None,
        "statements": [{"id": op.adds, "text": op.sentence,
                        "rewords": list(op.removes) if op.kind == "rewords" else [],
                        "replaces": list(op.removes) if op.kind == "replaces" else []}
                       for op in parsed.operations if op.adds],
        "retires": [{"id": old, "unbuilt": op.kind == "unbuilt"}
                    for op in parsed.operations if not op.adds for old in op.removes],
        "coverage": parsed.sections.get(adr.COVERAGE),
    }


def milestones(events):
    """c1 R4: {M: (title, (line, open event), (line, accept event))} of the log's `events`,
    the first line of each kind, None where no line of that kind names M; the fold kept it
    as `State.milestones` until c1."""
    found = {}
    for number, event in enumerate(events, 1):
        if event["event"] in adrlog.MILESTONE_EVENTS:
            kinds = found.setdefault(event["milestone"], {})
            kinds.setdefault(event["event"], (number, event))
    held = {}
    for number, kinds in found.items():
        opened = kinds.get("milestone-open")
        held[number] = (opened[1]["title"] if opened else None, opened,
                        kinds.get("milestone-accept"))
    return held


def _milestone(number, held):
    """R2: milestone `number`'s title and the positions of its open and accept lines, with
    the accept line's `log`, the count of log lines its fold reads; null where absent."""
    title, opened, accepted = held
    return {"milestone": number, "title": title,
            "open": opened[0] if opened else None,
            "accept": accepted[0] if accepted else None,
            "log": accepted[1].get("log") if accepted else None}


def _removed(ident, state):
    """R2: how statement `ident` left, the ADR whose file removed it, and the statements
    that took its place: the one that rewords or replaces it, or every statement a
    converted ADR adds for its `N.0`; none for a retired one. s4f8 R2: an `N.0` whose
    converted ADR adds no statement left as retired."""
    kind, by, number = state.removed[ident]
    if kind in ("rewords", "replaces"):
        into = [by] if by is not None else sorted(state.adrs[number].adds,
                                                  key=format2.ident_key)
        if not into:
            kind = "retires"
    else:
        into = []
    return {"id": ident, "how": kind, "by": number, "into": into}


def text_of(data):
    """R2: the file's text: one JSON object, keys in the order built, non-ASCII kept, two
    spaces an indent, one trailing newline."""
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _counts(state):
    """(ADRs, statements in force, milestones) of `state`."""
    return len(state.adrs), len(state.live), len(milestones(state.events))


def cmd_statements(args, path, out, err):
    """R1: write FILE, new, outside the ADR folder, from a ledger whose lint is clean; one
    line names FILE and the counts. Each refusal writes nothing. s4f6 R3: a released
    ledger is refused, since agentik-spec holds its statements."""
    from .release import refuse_moved  # release imports format2, as this module does
    refuse_moved(path, "statements")
    folder = format2.folder_of(path)
    target = args.export
    problems = format2.problems_of(path, folder)
    if problems:
        raise Refusal("statements: the ledger's lint reports %d problem%s; the first: %s; "
                      "`agentik decisions render --check` lists them; nothing written"
                      % (len(problems), "" if len(problems) == 1 else "s", problems[0]))
    stale = format2.stale_of(path)
    if stale is not None:
        # stage B fix 1 (B1): I5 as `render --check` reads it, so the text exported is the
        # text the live view and the block hold
        raise Refusal("statements: %s; `agentik decisions render "
                      "--check` shows the difference, and `agentik decisions render` writes "
                      "it; nothing written" % stale)
    if format2.inside(target, folder):
        raise Refusal("statements: %s is inside the ADR folder %s; name a file outside it; "
                      "nothing written" % (target, format2._named(folder, folder)))
    if os.path.lexists(target):
        raise Refusal("statements: %s exists; the export writes a new file only; nothing "
                      "written" % target)
    state = format2._read(folder, "statements")
    data = text_of(exported(path, state)).encode("utf-8")
    try:
        with open(target, "xb") as handle:
            handle.write(data)
    except OSError as exc:
        raise Refusal("statements: cannot write %s (%s); nothing written"
                      % (target, exc.strerror or exc))
    out.write("statements: wrote %s: %d ADRs, %d statements in force, %d milestones\n"
              % ((target,) + _counts(state)))
    return 0
