"""d64 (design/packets/d64-migrate-plan.md): `migrate --plan [N]`, what an import of a
format-1 ledger as format 2 would do (design d44 section 9, step 1).

It reads the ledger and the question file beside it, and nothing else. It opens no file
for writing, takes no lock and starts no process of its own, so it runs in a linked
worktree, on any branch and outside git, and every file is byte-identical after it.
`migrate --import` is packet d65's.
"""

import os
import re

from . import adr, ledger, questions, vocab
from .common import Refusal, read_text, records_of

__all__ = ["cmd_migrate", "plan", "refuse_format2", "paragraph", "markers", "classify",
           "CLASSES"]

# R3: the three classes, in the order a line counts them
CLASSES = ("normative", "history", "evidence")
# R3: 7 to 40 hexadecimal digits, a digit and a letter among them
HASH = re.compile(r"\b(?=[0-9a-f]*[0-9])(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b", re.IGNORECASE)
VERIFIED = re.compile(r"\bverified\b", re.IGNORECASE)
# R3 and the packet's choices: a path, `was` and `until` are no sign of history
HISTORY = re.compile(r"\b[0-9]{4}-[0-9]{2}-[0-9]{2}\b"
                     r"|\b(?:measured|landed|retired|formerly)\b", re.IGNORECASE)
# R2 as review 1's B1 corrects it: `(k)` is a mention, and no clause, when the word before
# it, code spans kept, is an identifier with no punctuation after it: a code span, or a word
# that holds a digit, or a capital letter after its first letter
MARKER = re.compile(r"\(([0-9]+)\)")
IDENTIFIER = re.compile(r"[0-9]|(?<=\w)[A-Z]")
CLAUSE_END = ";,:."
ORDINALS = ("First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth",
            "Ninth", "Tenth", "Eleventh", "Twelfth")
ORDINAL = re.compile(r"\b(%s)," % "|".join(ORDINALS))
# R4: a front-matter key, and a legacy heading's identifier shaped like `N.K`
KEY = re.compile(r"^([A-Za-z0-9_][A-Za-z0-9_.-]*)[ \t]*:")
# N6: `N.K` and then a blank, `.` or `:` (but `.` and a digit) or the line's end
SHAPED = re.compile(r"^([0-9]+\.[0-9]+)(?=\s|$|:|\.(?![0-9]))")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
# N5: a numbered line of the legacy text
NUMBERED = re.compile(r"^([0-9]+)\. ")


def plural(count, word, many=None):
    """`count` and `word`, or `many` (else `word` and an `s`) unless the count is 1."""
    return "%d %s" % (count, word if count == 1 else many or word + "s")


def paragraph(entry):
    """(R2) the paragraph of `entry` between its bold title and its tail, and the tail's
    inside, or None when it has none."""
    titled = ledger.TITLED.match(entry.body)
    body = ((titled.group(3) or "") if titled else entry.body).rstrip()
    tail = ledger.final_parenthetical(body)
    return (body[:-(len(tail) + 2)] if tail is not None else body).strip(), tail


def mention(word):
    """B1: whether a marker after `word`, read with its code spans, is a mention."""
    if not word or word[-1] in CLAUSE_END:
        return False
    return word.endswith("`") or bool(IDENTIFIER.search(word.lstrip("\"'([")))


def masked(text):
    """`text` with its code spans, then its double-quoted text, each a run of NUL characters
    of the same length, so an offset in it is an offset in `text`."""
    blank = lambda m: "\0" * len(m.group(0))
    return vocab.QUOTED_SPAN.sub(blank, vocab.CODE_SPAN.sub(blank, text))


def markers(text):
    """R2: the clause markers of the paragraph `text`, those in code spans and quoted text
    set aside; with B1, `clauses (1) to (k)` from k = 2."""
    found = [int(m.group(1)) for m in MARKER.finditer(masked(text))
             if not mention((text[:m.start()].split() or [""])[-1])]
    if len(found) > 1 and found == list(range(1, len(found) + 1)):
        return "clauses (1) to (%d)" % len(found)
    bare = adr._set_aside(text)
    said = [m.group(1) for m in ORDINAL.finditer(bare)]
    if len(said) > 1 and said == list(ORDINALS[:len(said)]):
        return "ordinals First to %s" % said[-1]
    return "no clause marker"


def classify(sentence):
    """R3: the class of `sentence`, code spans and quoted text set aside, the first that fits."""
    bare = adr._set_aside(sentence)
    if HASH.search(bare) or adr.TEST_SHAPED.search(bare) or VERIFIED.search(bare):
        return "evidence"
    if HISTORY.search(bare):
        return "history"
    return "normative"


def entry_line(entry):
    """R2: the plan's line for `entry`, and its sentences, each (class, sentence)."""
    text, tail = paragraph(entry)
    said = [(classify(s), s) for s in ledger.sentences(text)]
    count = ledger.amended(tail or "")
    amended = ("not amended" if not count else "amended once" if count == 1
               else "amended %d times" % count)
    classes = ["%d %s" % (n, c) for c, n in ((c, sum(k == c for k, _s in said))
                                               for c in CLASSES) if n]
    line = "%d %s (%s): %s, %s, %s, %s" % (
        entry.number, entry.title, entry.area or "no area", plural(len(entry.text.encode("utf-8")), "byte"),
        plural(len(said), "sentence"), markers(text), amended)
    return ", ".join([line] + classes), said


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


def front(lines):
    """R4: (the index of the first line after the front matter, its keys or None)."""
    first = lines[0].lstrip("\ufeff") if lines else ""
    close = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None) \
        if first.strip() == "---" else None
    if close is None:
        return 0, None
    return close + 1, [m.group(1) for m in map(KEY.match, lines[1:close]) if m]


def size(lines):
    """R4: `lines`, blank ones aside, as `K lines, B bytes`."""
    kept = [line for line in lines if line.strip()]
    return "%s, %s" % (plural(len(kept), "line"),
                       plural(sum(len(line.encode("utf-8")) for line in kept), "byte"))


def shaped(lines):
    """R4 and N6: the `N.K` of each heading of `lines` shaped like one, outside a code
    fence, in order."""
    said, fence = [], None
    for line in lines:
        opens = FENCE.match(line)
        if fence is not None:
            if opens and opens.group(1)[0] == fence[0] and len(opens.group(1)) >= len(fence):
                fence = None
            continue
        if opens:
            fence = opens.group(1)
            continue
        head = ledger.HEADING.match(line.rstrip())
        found = SHAPED.match(head.group(2)) if head else None
        if found:
            said.append(found.group(1))
    return said


def left_out(found, text):
    """R4: the lines on what the import would not make an ADR with a statement."""
    lines = text.splitlines()
    if lines and lines[0].startswith("﻿"):
        # B2: one leading byte order mark is dropped, so the title is found behind it
        lines[0] = lines[0][1:]
    start, keys = front(lines)
    numbered = [e for e in found.entries if e.number is not None]
    superseded = [e.number for e in numbered if e.section == ledger.SUPERSEDED]
    proposed = [e.number for e in numbered if e.section == ledger.PROPOSED]
    bare = [e.line for e in found.entries if e.section == ledger.SUPERSEDED and e.number is None]
    stop = next((i for i in range(start, len(lines)) if lines[i].strip() == ledger.LEGACY
                 or lines[i].startswith("## ")), len(lines))
    preamble = [line for line in lines[start:stop] if not line.startswith("# ")]
    said = []
    if superseded:
        said.append("superseded, each an ADR with no statement: %s"
                    % ", ".join(map(str, superseded)))
    said.append("not imported as an ADR:")
    if proposed:
        said.append("  proposed, dropped since each question stays in the question file: %s"
                    % ", ".join(map(str, proposed)))
    if bare:
        said.append("  superseded with no number, kept in the archive: %s %s"
                    % ("line" if len(bare) == 1 else "lines", ", ".join(map(str, bare))))
    if any(line.strip() for line in preamble):
        said.append("  preamble, its title and blank lines aside: %s" % size(preamble))
    if found.legacy and any(line.strip() for line in found.legacy[1]):
        marker, below = found.legacy
        heads = shaped(below)
        part = "  legacy text below the marker at line %d: %s" % (marker, size(below))
        if heads:
            part += "; %s shaped like N.K: %s%s" % (
                plural(len(heads), "heading"), ", ".join(heads[:3]),
                ", and more" if len(heads) > 3 else "")
        said.append(part)
    said.append("  front matter: %s" % ("none" if keys is None else "no key" if not keys else
                                        "%s %s" % ("key" if len(keys) == 1 else "keys",
                                                   ", ".join(keys))))
    return said


def numbers(found, path, cwd):
    """R5: the line on the next free number, and the one on the Answered lines with no
    number, left out at 0. The question file is the one `records_of` finds, as
    `format2.next_number` finds it; with none, the ledger's numbers alone count."""
    taken = [(e.number, "a numbered line of %s" % found.path)
             for e in found.entries if e.number is not None]
    # N5: a line below the legacy marker that starts `N. ` counts, as design section 9's
    # check puts the next number above every number of the old ledger
    taken += [(int(m.group(1)), "a numbered line of the legacy text of %s" % found.path)
              for m in map(NUMBERED.match, found.legacy[1] if found.legacy else ()) if m]
    home = records_of(os.path.dirname(os.path.abspath(path)), "migrate")
    asked = os.path.join(home, questions.NAME) if home is not None else None
    bare = 0
    if asked is not None and os.path.isfile(asked):
        name, text = ledger.display(asked, cwd), read_text(asked)
        taken += [(int(m.group(1)), "a question heading of %s" % name)
                  for m in map(questions.QUESTION.match, text.splitlines()) if m]
        for _n, line in questions.parse(text).answered:
            found_number = questions.ANSWERED_LINE.match(line)
            if found_number:
                taken.append((int(found_number.group(1)), "an Answered line of %s" % name))
            elif line.startswith("- "):
                bare += 1
    if not taken:
        said = ["next free number: 1; no number is taken"]
    else:
        high, place = max(taken, key=lambda pair: pair[0])
        said = ["next free number: %d, 1 past %d, %s" % (high + 1, high, place)]
    if bare:
        said.append("Answered lines with no number in %s: %d" % (name, bare))
    return said


def plan(found, path, cwd, number=None):
    """R1: (the plan's lines, its exit) for the Ledger `found` read from `path`."""
    in_force = [e for e in found.entries if e.section == ledger.IN_FORCE]
    rows = [(e,) + entry_line(e) for e in in_force]
    if number is not None:
        # R3: entry N's line, then each of its sentences with its class
        chosen = next((r for r in rows if r[0].number == number), None)
        if chosen is None:
            raise Refusal("%s: no entry %d is in force; `migrate --plan` lists the entries in "
                          "force" % (found.path, number))
        return [chosen[1]] + ["  %s: %s" % pair for pair in chosen[2]], 0
    said = [pair for row in rows for pair in row[2]]
    # N9: the areas that hold an entry in force
    areas = {e.area for e in in_force if e.area is not None}
    counts = ", ".join("%d %s" % (sum(c == k for c, _s in said), k) for k in CLASSES)
    keyword = sum(1 for _c, s in said if adr.KEYWORD.search(adr._set_aside(s)))
    head = "%s: %s in force in %s, %s: %s; %s with an RFC 2119 keyword" % (
        found.path, plural(len(in_force), "entry", "entries"), plural(len(areas), "area"),
        plural(len(said), "sentence"), counts, plural(keyword, "sentence"))
    lines = [head] + [row[1] for row in rows] + left_out(found, read_text(path))
    lines += numbers(found, path, cwd)
    if not found.problems:
        return lines, 0
    # R5: the ledger's own lint problems, as the lint prints them, last
    lines.append("these lint problems block the import:")
    return lines + ["%s:%d: %s" % (found.path, n, m) for n, m in found.problems], 1


def cmd_migrate(args, path, out, err):
    """R1: the plan of the format-1 ledger at `path`; it writes nothing."""
    cwd = os.getcwd()
    lines, code = plan(ledger.load(path, cwd), path, cwd, args.plan)
    out.write("".join(line + "\n" for line in lines))
    return code
