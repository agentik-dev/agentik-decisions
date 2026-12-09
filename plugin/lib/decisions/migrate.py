"""d64 (design/packets/d64-migrate-plan.md): `migrate --plan [N]`, what an import of a
format-1 ledger as format 2 would do (design d44 section 9, step 1).

It reads the ledger and the question file beside it, and nothing else. It opens no file
for writing, takes no lock and starts no process of its own, so it runs in a linked
worktree, on any branch and outside git, and every file is byte-identical after it.
`migrate --import` is packet d65's.
"""

import os

from . import ledger
from .common import Refusal, read_text

__all__ = ["cmd_migrate", "plan", "refuse_format2"]


def plural(count, word):
    """`count` and `word`, with an `s` unless the count is 1."""
    return "%d %s%s" % (count, word, "" if count == 1 else "s")


def refuse_format2(named, cwd):
    """R1: a Refusal when the ledger `named` from `cwd` is format 2; nothing otherwise, and
    the caller keeps its own refusal."""
    path = ledger.where(named, cwd)
    try:
        text = read_text(path)
    except Refusal:
        return
    if ledger.format_of(text) == "2":
        raise Refusal("%s: this ledger is already format 2; `migrate --plan` reads a format-1 "
                      "ledger" % ledger.display(path, cwd))


def plan(found, path, cwd, number=None):
    """R1: (the plan's lines, its exit) for the Ledger `found` read from `path`."""
    in_force = [e for e in found.entries if e.section == ledger.IN_FORCE]
    head = "%s: %s in force in %s" % (found.path, plural(len(in_force), "entry"),
                                      plural(len(found.areas), "area"))
    return [head.replace("entrys", "entries")], 0


def cmd_migrate(args, path, out, err):
    """R1: the plan of the format-1 ledger at `path`; it writes nothing."""
    cwd = os.getcwd()
    lines, code = plan(ledger.load(path, cwd), path, cwd, args.plan)
    out.write("".join(line + "\n" for line in lines))
    return code
