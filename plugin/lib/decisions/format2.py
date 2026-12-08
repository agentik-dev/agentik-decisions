"""The verbs of a format-2 ledger (design d44 sections 4 and 8; packet d47).

A ledger whose front matter says `format: 2` keeps its decisions as ADR files in
`decisions/` beside it, accepted by the lines of `decisions/log.jsonl`; `DECISIONS.md` is
the live view, generated from them by `render` and never edited. `cli.main` dispatches such
a ledger here: `render`, `show`, `find` and `log`. `adr` parses an ADR, `adrlog` folds the
folder and lints it; this module reads them and writes only `DECISIONS.md` and the block.
"""

import collections
import difflib
import os
import re

from . import adr, adrlog, questions
from .ask import LOCK, NEW_WAIT
from .common import Refusal, commit_texts, disk_text, held, keeps_crlf, read_text, records_of
from .ledger import EVERY_SESSION, TREE_SESSION, display, format_of, scalar, where

__all__ = ["FOLDER", "folder_of", "located", "front_matter", "front_value", "live_view",
           "areas", "block_lines", "View", "problems_of", "cmd_render", "cmd_show",
           "cmd_find", "cmd_log", "doctor_line"]

FORMAT = "2"
# R2: the ADR folder beside the ledger file; its drafts and its archive below it
FOLDER = "decisions"
DRAFTS, ARCHIVE = "proposed", "archive"
# R5: how long `render` waits on a held `.new.lock`, as `new` does
WAIT = NEW_WAIT


def folder_of(path):
    """R2: the ADR folder of the ledger at `path`."""
    return os.path.join(os.path.dirname(os.path.abspath(path)), FOLDER)


def located(ledger, cwd):
    """R1: the path of the ledger `ledger` names from `cwd` when it is a format-2 ledger
    this version reads: `format: 2` in its front matter and a `decisions/` folder beside it.
    None otherwise, and the caller keeps d45's refusal: a format-2 file with no ADR folder
    is not a ledger these verbs can read, and `render` would empty it."""
    path = where(ledger, cwd)
    try:
        text = read_text(path)
    except Refusal:
        return None
    if format_of(text) != FORMAT or not os.path.isdir(folder_of(path)):
        return None
    return path


def _fence(lines):
    """The index of the line closing the front matter of `lines`, or None."""
    first = lines[0].lstrip("﻿") if lines else ""
    if first.strip() != "---":
        return None
    return next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)


def front_matter(text):
    """The front matter of `text`, its fences included, byte for byte; "" when none."""
    lines = text.splitlines(keepends=True)
    close = _fence(lines)
    if close is None:
        return ""
    front = "".join(lines[:close + 1])
    return front if front.endswith("\n") else front + "\n"


def front_value(text, key):
    """The value of the front matter's first `key:` line, read as `format_of` reads its own;
    None when there is none."""
    lines = text.splitlines()
    close = _fence(lines)
    found = re.compile(r"%s[ \t]*:(.*)$" % re.escape(key))
    for line in lines[1:close] if close is not None else ():
        match = found.match(line)
        if match:
            return scalar(match.group(1))
    return None


# R3: the live view's one comment line, after its title
COMMENT = ("<!-- Generated from decisions/ by `agentik decisions render`; never edit this "
           "file. -->")


def ident_key(ident):
    """A statement identifier `N.K` as numbers, for ordering."""
    return tuple(int(part) for part in ident.split("."))


def area_key(name):
    """R3: `Every session` first, `Every session of the tree` second, the others by name,
    case folded."""
    folded = name.casefold()
    rank = 0 if folded == EVERY_SESSION.casefold() else \
        1 if folded == TREE_SESSION.casefold() else 2
    return rank, folded, name


def areas(state):
    """[(area, [(N.K, sentence)])] of the statements in force of `state`, in R3's order."""
    found = collections.defaultdict(list)
    for ident, (sentence, _number, area) in state.live.items():
        found[area].append((ident, sentence))
    return [(area, sorted(found[area], key=lambda item: ident_key(item[0])))
            for area in sorted(found, key=area_key)]


def area_text(area, items):
    """One area of the live view: its heading and its statements."""
    return "### %s\n%s" % (area, "".join("- %s %s\n" % item for item in items))


def live_view(ledger_text, state):
    """R3: `DECISIONS.md` as rendered from `state`: the front matter of `ledger_text` byte
    for byte, the title, the comment line, `## In force`, then each area with a statement
    in force."""
    parts = [front_matter(ledger_text) + "# Decisions\n", COMMENT + "\n", "## In force\n"]
    parts += [area_text(area, items) for area, items in areas(state)]
    return "\n".join(parts)


# R4: the lead line before the block's second part, with format 1's `show N` command
LEAD = "The other ADRs in force, one line each; `%s` reads one."
LEAD_AREAS = "The other areas in force, one line each, with their ADRs; `%s` reads one ADR."
Named = collections.namedtuple("Named", "name")


def _every(found, area):
    return [line for name, items in found if name.casefold() == area.casefold()
            for line in ("- %s %s" % item for item in items)]


def block_lines(ledger_text, state):
    """R4: (the Every session statements verbatim, one line per other ADR in force or, with
    `block: areas` in the front matter, per other area, the lead line) for `render.block`.
    The tree's area is the folder file's, never the block's."""
    found = areas(state)
    rest = [(name, items) for name, items in found if area_key(name)[0] == 2]
    if front_value(ledger_text, "block") == "areas":
        others = ["- %s: ADRs %s" % (name, ", ".join(str(n) for n in sorted(
            {state.live[ident][1] for ident, _ in items}))) for name, items in rest]
        return _every(found, EVERY_SESSION), others, LEAD_AREAS
    numbers = sorted({state.live[ident][1] for _, items in rest for ident, _ in items})
    others = ["- %d %s (%s)" % (n, state.adrs[n].title, state.adrs[n].area) for n in numbers]
    return _every(found, EVERY_SESSION), others, LEAD


class View:
    """What format 1's `render.render_block` reads of a Ledger, for a format-2 ledger: the
    live view's `areas` by name, no entries (so `title_warnings` finds nothing), and the
    lines of the block and of the tree's file (R4)."""

    def __init__(self, ledger_text, state):
        self.areas = [Named(name) for name, _ in areas(state)]
        self.entries = []
        self.block_lines = block_lines(ledger_text, state)
        self.tree_lines = _every(areas(state), TREE_SESSION)


def problems_of(path, folder, cwd=None):
    """R5: the lint of the ADR folder (`adrlog.lint`, I1 to I4), then the question file's
    own lint where the records keep one, as format 1 reads it; one line each."""
    problems = list(adrlog.lint(folder))
    home = records_of(os.path.dirname(os.path.abspath(path)), "lint")
    beside = os.path.join(home, questions.NAME) if home is not None else None
    if beside is not None and os.path.isfile(beside):
        name = display(beside, cwd)
        problems += ["%s:%d: %s" % (name, n, m)
                     for n, m in questions.parse(read_text(beside)).problems]
    return problems


def cmd_render(args, path, out, err):
    """R5, R6: the lint, then `DECISIONS.md` from the ADR folder, then the block as format 1
    writes it. A plain run holds the write lock; `--check` and `--lint` write nothing."""
    if getattr(args, "fold_tails", False):
        raise Refusal("render: --fold-tails rewrites a format-1 ledger's tails, and a format-2 "
                      "ledger has none; nothing written")
    if getattr(args, "draft", None) is not None:
        raise Refusal("render: --draft is not built for a format-2 ledger; nothing written")
    if args.check or args.lint:
        return _render(args, path, out, err)
    home = records_of(os.path.dirname(os.path.abspath(path)), "render", write=True)
    with held(os.path.join(home, LOCK), WAIT, err):
        return _render(args, path, out, err)


def _render(args, path, out, err):
    from . import render  # render imports nothing of this module; read late all the same
    folder = folder_of(path)
    problems = problems_of(path, folder)
    if problems:
        out.writelines(problem + "\n" for problem in problems)
        return 1
    text = read_text(path)
    state = adrlog.fold(folder)
    view = live_view(text, state)
    stale = 0
    if args.lint:
        # R6: an area past AREA_LIMIT bytes, a warning on stderr
        render.warn(err, ["the area %s of %s is %s B, past %s B" % (
            area, display(path), "{:,}".format(size), "{:,}".format(AREA_LIMIT))
            for area, size in area_sizes(state) if size > AREA_LIMIT])
    elif args.check:
        # R6, I5: the live view as rendered, a unified diff as for a block
        if text != view:
            name = display(path)
            out.writelines(difflib.unified_diff(text.splitlines(keepends=True),
                                                view.splitlines(keepends=True),
                                                name, name + " (rendered)"))
            stale = 1
    elif text == view:
        out.write("render: %s is fresh\n" % display(path))
    else:
        was, crlf = disk_text(path), keeps_crlf(path)
        commit_texts([(path, view)])
        out.write("render: wrote %s: %s\n" % (display(path), render.growth(was, view, crlf)))
    code = render.render_block(args, View(text, state), path, out, err)
    return 1 if stale or code else code


# R6: the bytes past which `render --lint` warns on an area of the live view
AREA_LIMIT = 4096


def area_sizes(state):
    """[(area, bytes of its part of the live view, heading included)]."""
    return [(area, len(area_text(area, items).encode("utf-8"))) for area, items in areas(state)]
