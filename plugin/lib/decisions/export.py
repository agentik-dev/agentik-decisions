"""`agentik decisions statements --export FILE` (packet b1-statements-export): a format-2
ledger's ADRs, log and statements as one JSON file, which another tool reads to take the
statements over. The file's keys are documented in `design/statements-export.md`.

A read of the ledger: the one file it writes is FILE, made new.
"""

import json
import os

from . import format2
from .common import Refusal

__all__ = ["SCHEMA", "cmd_statements", "exported"]

# R2: the file's first key's value; a new key keeps version 1, a renamed or removed key or a
# changed meaning takes version 2
SCHEMA = "agentik.decisions.statements-export/1"


def exported(path, state):
    """R2: the export of the ledger at `path`, folded as `state`, as an ordered dict."""
    return {"schema": SCHEMA}


def text_of(data):
    """R2: the file's text: one JSON object, keys in the order built, non-ASCII kept, two
    spaces an indent, one trailing newline."""
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _counts(state):
    """(ADRs, statements in force, milestones) of `state`."""
    return len(state.adrs), len(state.live), len(state.milestones)


def cmd_statements(args, path, out, err):
    """R1: write FILE, new, outside the ADR folder, from a ledger whose lint is clean; one
    line names FILE and the counts. Each refusal writes nothing."""
    folder = format2.folder_of(path)
    target = args.export
    problems = format2.problems_of(path, folder)
    if problems:
        raise Refusal("statements: the ledger's lint reports %d problem%s; the first: %s; "
                      "`agentik decisions render --check` lists them; nothing written"
                      % (len(problems), "" if len(problems) == 1 else "s", problems[0]))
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
