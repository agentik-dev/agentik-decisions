"""One ADR of format 2 (design d44 section 3): a file `decisions/NNNN-slug.md` with flat
front matter, a `# ADR N: Title` heading and the sections `## Context`, `## Decision` and
`## Consequences`, and a conversion draft's optional `## Coverage` after them (d67a R1).
Each line of `## Decision` is one operation on statements `N.K`.

`parse` reads a file's text into an `Adr`, or raises `Malformed` naming the line. A pure
library: it reads and writes no file.
"""

import collections
import datetime
import hashlib
import re

from . import ledger, vocab

__all__ = ["Adr", "Malformed", "Operation", "Row", "parse", "precise", "digest", "with_status",
           "STATUSES", "REQUIRED", "SECTIONS", "PREFERENCE_KEYS", "PREFERENCE_ID",
           "KINDS", "COVERAGE", "TARGETS"]

STATUSES = ("proposed", "accepted", "superseded", "rejected", "imported")
REQUIRED = ("adr", "title", "status", "area", "date")
SECTIONS = ("Context", "Decision", "Consequences")
# d67a R1: the optional fourth section, after `## Consequences`, and its rows' kinds
COVERAGE = "Coverage"
TARGETS = ("statements", "context", "preference", "dropped", "?")
# The kind of each operation: a plain add, an add that removes, and the two removals.
KINDS = ("adds", "rewords", "replaces", "retires", "unbuilt")

FENCE = "---"
# s4a R1: a UTF-8 byte-order mark, as `str` decoding with "utf-8" keeps it
BOM = "﻿"
BLANKS = " \t"
KEY = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*):(?:[ \t]+(.*))?$")
NUMBER = re.compile(r"^[1-9][0-9]*$")
DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
HEADING = re.compile(r"^## (.*?)\s*$")
CODE_FENCE = re.compile(r"^\s*(```|~~~)")
IDENT = re.compile(r"^([1-9][0-9]*)\.(0|[1-9][0-9]*)$")
ADD = re.compile(r"^- ([0-9]+\.[0-9]+) (.+?)(?: \((rewords|replaces) ([^()]+)\))?$")
RETIRE = re.compile(r"^- retires ([^ ()]+)( \(unbuilt\))?$")
# d65 R3: an imported statement `N.0`, its sentence every byte after `- N.0 `
IMPORTED = re.compile(r"^- ([0-9]+\.0) (.+)$")
# a1 R1: a line in the form of an operation; a `## Decision` with none is prose
OPERATION_FORM = re.compile(r"^- (?:[0-9]+\.[0-9]+ |retires )")
# N3: a `(rewords` or `(replaces` parenthetical, any case, left in a sentence by `ADD`.
STRAY = re.compile(r"\((?:rewords|replaces)\b", re.IGNORECASE)
# R3: `MUST NOT` and `SHOULD NOT` are one keyword each, tried before `MUST` and `SHOULD`.
KEYWORD = re.compile(r"\b(?:MUST\s+NOT|SHOULD\s+NOT|MUST|SHOULD|MAY)\b")
# s4a R2: `precise`'s keyword. `_MUST_` and `__MUST__` count, as `*MUST*` does; a keyword
# joined by `-` to a word, as `MUST-NOT`, is not that keyword. `migrate` keeps `KEYWORD`.
# r1 N2: underscores count in pairs alone, any number on each side, so `___MUST___` counts
# and a one-sided `_MUST` or `MUST_` is no keyword
PRECISE_KEYWORD = re.compile(r"(?<![\w-])(_*)(MUST\s+NOT|SHOULD\s+NOT|MUST|SHOULD|MAY)\1"
                             r"(?![\w-])")
# s4a R2: `verified-by` is the clause too
VERIFIED = re.compile(r"\bverified(?:(?:\s+|-)by\b|\s*:)", re.IGNORECASE)
TEST_SHAPED = re.compile(r"\b(?:Test[A-Z][A-Za-z0-9_]*|test_[A-Za-z0-9_]+)\b")
A_DATE = re.compile(r"\b[0-9]{4}-[0-9]{2}-[0-9]{2}\b")
# d56 R4: the two keys that name preferences, and the attribute each is read into
PREFERENCE_KEYS = (("drawn-from", "drawn_from"), ("departs-from", "departs_from"))
PREFERENCE = r"(?:(?:user|tree):)?P[1-9][0-9]*"
PREFERENCE_ID = re.compile(r"^%s\Z" % PREFERENCE)
PREFERENCES = re.compile(r"^%s(?:, %s)*\Z" % (PREFERENCE, PREFERENCE))
# d60 R6: an ADR whose statements have no executable form says `proof: none`
PROOF = "proof"
PROOFS = ("none",)
# a1 R2: the ADRs in prose an ADR in prose supersedes, `N` or `N, M`
SUPERSEDES = "supersedes"
NUMBERS = re.compile(r"^[1-9][0-9]*(?:, [1-9][0-9]*)*\Z")
# d67a R1: a coverage row `- <target>: <text>`, the text every byte after the `: `
ROW = re.compile(r"^- (\?|context|preference|dropped \(([^)]+)\)|([0-9]+\.[0-9]+)"
                 r"(?: to ([0-9]+\.[0-9]+))?): (.+)$")


class Malformed(ValueError):
    """An ADR's text that breaks the format: `line` is 1-based, `path` set by a reader."""

    def __init__(self, line, message, path=None):
        self.line, self.message, self.path = line, message, path
        super().__init__("%s:%d: %s" % (path, line, message) if path
                         else "line %d: %s" % (line, message))

    def at(self, path):
        """The same fault, naming `path`."""
        return Malformed(self.line, self.message, path)


# kind: one of KINDS; adds: the identifier added, or None; removes: the identifiers
# removed, in line order; sentence: the added statement's text, or None; line: 1-based.
Operation = collections.namedtuple("Operation", "kind adds removes sentence line")
# d67a R1: target: as written; kind: one of TARGETS; statements: the identifiers a
# `statements` target names, a range in order; reason: a `dropped` row's, else None;
# text: every byte after the target's `: `; line: 1-based.
Row = collections.namedtuple("Row", "target kind statements reason text line")


class Adr:
    """A parsed ADR: its front matter in file order (`keys`), the sections' text
    (`sections`, outer blank lines dropped; `Coverage` where the file has one), its
    `operations` and d67a's `coverage` rows in order, empty when the section is absent.
    a1 R1: `prose`, the text of an ADR in prose's `## Decision`, None for an ADR with
    operations."""

    def __init__(self, keys, sections, operations, coverage=(), prose=None):
        self.keys = keys
        self.prose = prose
        self.sections = sections
        self.operations = tuple(operations)
        self.coverage = tuple(coverage)
        self.number = int(keys["adr"])
        self.title, self.status = keys["title"], keys["status"]
        self.area, self.date = keys["area"], keys["date"]
        # d56 R4: the preferences named, in file order; empty where the key is absent
        for key, name in PREFERENCE_KEYS:
            setattr(self, name, tuple(keys[key].split(", ")) if keys.get(key) else ())
        # d60 R6: "none", or None where the key is absent
        self.proof = keys.get(PROOF)
        # a1 R2: the numbers `supersedes` names, in file order; empty where it is absent
        self.supersedes = tuple(int(n) for n in keys[SUPERSEDES].split(", ")) \
            if SUPERSEDES in keys else ()

    @property
    def adds(self):
        """`{identifier: sentence}` of the statements this ADR adds, in line order."""
        return {op.adds: op.sentence for op in self.operations if op.adds}

    @property
    def removes(self):
        """`{identifier: (kind, adding_identifier_or_None)}` of the statements removed."""
        return {old: (op.kind, op.adds) for op in self.operations for old in op.removes}

    def __repr__(self):
        return "Adr(%d, %r)" % (self.number, self.title)


def parse(text):
    """The `Adr` of one file's `text`, or `Malformed` naming the first line at fault. A line
    ends at `\n` and nowhere else, a `\r` before it belonging to the ending, as in `digest`
    and `with_status`. s4a R1: a byte-order mark at the start is `Malformed` at line 1."""
    if text.startswith(BOM):
        raise Malformed(1, "the file starts with a UTF-8 byte-order mark, and an ADR file "
                        "holds none")
    lines = [_bare(line) for line in _lines(text)]
    keys, body, lines_of = _front_matter(lines)
    expected = "# ADR %s: %s" % (keys["adr"], keys["title"])
    at = _next_text(lines, body)
    if at is None or lines[at].rstrip() != expected:
        raise Malformed(at + 1 if at is not None else len(lines),
                        "the heading must read %r, as the front matter says" % expected)
    sections, starts = _sections(lines, at + 1)
    if _is_prose(lines, starts["Decision"]):
        operations, prose = (), sections["Decision"]
    elif SUPERSEDES in keys:
        raise Malformed(lines_of[SUPERSEDES], "an ADR with operations holds no supersedes "
                        "key; an ADR in prose supersedes an ADR in prose")
    else:
        operations, prose = _operations(int(keys["adr"]), lines, starts["Decision"]), None
    coverage = _coverage(lines, starts[COVERAGE]) if COVERAGE in starts else ()
    return Adr(keys, sections, operations, coverage, prose)


def _is_prose(lines, span):
    """a1 R1: True when no line of `## Decision`, its lines `span`, is in the form of an
    operation; `Malformed` at the first such line when another non-blank line is not."""
    first, other = None, False
    for index in range(*span):
        raw = lines[index].rstrip()
        if OPERATION_FORM.match(raw):
            first = index if first is None else first
        elif raw.strip():
            other = True
    if first is not None and other:
        raise Malformed(first + 1, "an ADR's decision is all operations or all prose, and "
                        "this `## Decision` holds both")
    return first is None


def _front_matter(lines):
    """(keys, index of the first line after the closing `---`, {key: its 1-based line})."""
    if not lines or lines[0] != FENCE:
        raise Malformed(1, "the file must open with a `---` line of front matter")
    keys, lines_of = {}, {}
    for index in range(1, len(lines)):
        raw = lines[index]
        if raw == FENCE:
            break
        if not raw:
            continue
        match = KEY.match(raw)
        if not match:
            raise Malformed(index + 1, "front matter holds `key: value` lines only")
        key, value = match.group(1), (match.group(2) or "").strip(BLANKS)
        if key in keys:
            raise Malformed(index + 1, "the key %r is given twice" % key)
        keys[key], lines_of[key] = value, index + 1
    else:
        raise Malformed(len(lines), "the front matter has no closing `---` line")
    close = index + 1
    for key in REQUIRED:
        if not keys.get(key):
            raise Malformed(lines_of.get(key, close), "the front matter needs %r" % key)
    if not NUMBER.match(keys["adr"]):
        raise Malformed(lines_of["adr"], "adr must be an integer from 1, not %r" % keys["adr"])
    if keys["status"] not in STATUSES:
        raise Malformed(lines_of["status"], "status %r is not one of %s"
                        % (keys["status"], ", ".join(STATUSES)))
    if not _is_date(keys["date"]):
        raise Malformed(lines_of["date"], "date %r is not YYYY-MM-DD" % keys["date"])
    for key in keys:
        # s4a R4: a key that differs from a preference key in case or `_` for `-` alone
        like = key.lower().replace("_", "-")
        if key not in dict(PREFERENCE_KEYS) and like in dict(PREFERENCE_KEYS):
            raise Malformed(lines_of[key], "the key %r is spelled %r" % (key, like))
    for key, _name in PREFERENCE_KEYS:
        if key in keys and not PREFERENCES.match(keys[key]):
            raise Malformed(lines_of[key], "%s holds P<n>, user:P<n> or tree:P<n>, separated "
                            "by a comma and a space, not %r" % (key, keys[key]))
        named = keys[key].split(", ") if key in keys else []
        twice = next((ident for at, ident in enumerate(named) if ident in named[:at]), None)
        if twice is not None:
            # s4a R4: an identifier is named once in a key
            raise Malformed(lines_of[key], "%s names %s twice" % (key, twice))
    if PROOF in keys and keys[PROOF] not in PROOFS:
        raise Malformed(lines_of[PROOF], "proof holds none, or the key is absent, not %r"
                        % keys[PROOF])
    if SUPERSEDES in keys:
        named = keys[SUPERSEDES].split(", ")
        if not NUMBERS.match(keys[SUPERSEDES]) or len(set(named)) < len(named) \
                or keys["adr"] in named:
            # a1 R2: ADR numbers, each once, none the ADR's own
            raise Malformed(lines_of[SUPERSEDES], "supersedes holds ADR numbers N or N, M, "
                            "each once and none the ADR's own, not %r" % keys[SUPERSEDES])
    return keys, close, lines_of


def _is_date(value):
    if not DATE.match(value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _next_text(lines, start):
    """The index of the first non-blank line at or after `start`, or None."""
    for index in range(start, len(lines)):
        if lines[index].strip():
            return index
    return None


def _sections(lines, start):
    """({name: text}, {name: (index of its first content line, end)}) of the three
    sections and, d67a R1, a `## Coverage` after them."""
    headings, fenced = [], False
    for index in range(start, len(lines)):
        if CODE_FENCE.match(lines[index]):
            fenced = not fenced
        match = None if fenced else HEADING.match(lines[index])
        if match:
            name = match.group(1)
            if name not in SECTIONS + (COVERAGE,):
                raise Malformed(index + 1, "%r is not a section of an ADR (%s)"
                                % (name, ", ".join(SECTIONS)))
            if any(seen == name for seen, _ in headings):
                raise Malformed(index + 1, "the section %r is given twice" % name)
            headings.append((name, index))
        elif not headings and lines[index].strip():
            raise Malformed(index + 1, "text before `## Context`")
    names = [name for name, _ in headings]
    for position, want in enumerate(SECTIONS):
        if position < len(names) and names[position] == want:
            continue
        line = headings[position][1] + 1 if position < len(headings) else len(lines)
        if want in names:
            raise Malformed(line, "`## %s` must come before `## %s`" % (want, names[position]))
        raise Malformed(line, "no `## %s` section" % want)
    sections, starts = {}, {}
    for position, (name, index) in enumerate(headings):
        end = headings[position + 1][1] if position + 1 < len(headings) else len(lines)
        sections[name] = "\n".join(lines[index + 1:end]).strip("\n")
        starts[name] = (index + 1, end)
    return sections, starts


def _coverage(lines, span):
    """d67a R1: the rows of `## Coverage`, its lines `span` = (first, end) indexes."""
    rows = []
    for index in range(*span):
        raw = lines[index]
        if not raw.strip():
            continue
        match = ROW.match(raw)
        statements = ()
        if match and match.group(3) and not match.group(4):
            statements = (match.group(3),) if IDENT.match(match.group(3)) else ()
        elif match and match.group(3):
            first, last = IDENT.match(match.group(3)), IDENT.match(match.group(4))
            if first and last and first.group(1) == last.group(1):
                # r1 N5: each statement is a line, so a range ends at most at the count of
                # the file's lines; the length test keeps `int` off a long run of digits
                low, high = first.group(2), last.group(2)
                if len(high) > len(str(len(lines))) or int(high) > len(lines):
                    if len(high) > len(low) or (len(high) == len(low) and high > low):
                        raise Malformed(index + 1, "the coverage row's range %s names more "
                                        "statements than the file's %d lines can hold"
                                        % (match.group(1), len(lines)))
                elif len(high) > len(low) or (len(high) == len(low) and high > low):
                    # s4a R7: the start compared by its length first, as the end is
                    statements = tuple("%s.%d" % (first.group(1), k)
                                       for k in range(int(low), int(high) + 1))
        # r1 N9: a dropped row's reason holds at least one character that is no blank
        if not match or (match.group(3) and not statements) or (
                match.group(2) is not None and not match.group(2).strip(BLANKS)):
            raise Malformed(index + 1, "not a coverage row: `- <target>: <text>`, the target "
                            "N.K, N.K to N.M with M above K, context, preference, "
                            "dropped (<reason>) or ?")
        target = match.group(1)
        kind = "statements" if statements else "dropped" if match.group(2) else target
        rows.append(Row(target, kind, statements, match.group(2), match.group(5), index + 1))
    return rows


def _ident(raw, line, number=None):
    """`raw` as a canonical identifier `N.K`; an added one (`number` given) must be
    `number.K`. s4a R6: `IMPORTED` reads every `- N.0 text` line first, so an added `N.0`
    reaches here from that line alone (d65 R3)."""
    match = IDENT.match(raw.strip())
    if not match:
        raise Malformed(line, "%r is not a statement identifier N.K" % raw.strip())
    if number is not None:
        if int(match.group(1)) != number:
            raise Malformed(line, "statement %s is not ADR %d's: an ADR adds %d.K only"
                            % (raw, number, number))
    return match.group(0)


def _operations(number, lines, span):
    """The operations of `## Decision`, its lines `span` = (first, end) indexes."""
    found, added, removed = [], set(), set()
    for index in range(*span):
        raw = lines[index].rstrip()
        if not raw.strip():
            continue
        line = index + 1
        retire, add, whole = RETIRE.match(raw), ADD.match(raw), IMPORTED.match(raw)
        if whole and not retire:
            # d65 R3: no parenthetical is read from an imported statement's sentence
            ident = _ident(whole.group(1), line, number)
            op = Operation("adds", ident, (), whole.group(2), line)
            added.add(ident)
        elif retire:
            kind = "unbuilt" if retire.group(2) else "retires"
            op = Operation(kind, None, (_ident(retire.group(1), line),), None, line)
        elif add:
            ident, sentence, kind, olds = add.groups()
            ident = _ident(ident, line, number)
            if STRAY.search(sentence):
                raise Malformed(line, "a `(rewords A.B)` or `(replaces A.B)` parenthetical "
                                "is lower case, closes the line after a sentence, and is "
                                "given once")
            if ident in added:
                raise Malformed(line, "statement %s is added twice" % ident)
            added.add(ident)
            removes = tuple(_ident(old, line) for old in olds.split(",")) if olds else ()
            op = Operation(kind or "adds", ident, removes, sentence, line)
        else:
            raise Malformed(line, "not an operation: `- N.K sentence`, with `(rewords A.B)` "
                            "or `(replaces A.B)` at its end, or `- retires A.B`, with "
                            "`(unbuilt)` at its end")
        for old in op.removes:
            if old in removed:
                raise Malformed(line, "statement %s is removed twice" % old)
            removed.add(old)
        found.append(op)
    if any(op.adds and op.adds.endswith(".0") for op in found) and len(found) > 1:
        # d65 R3: an imported ADR's one operation is its `N.0`
        raise Malformed(span[0] + 1, "an ADR that adds %d.0 adds no other statement and "
                        "removes none" % number)
    return found


def precise(sentence, rules=None):
    """(refusals, warnings) of one statement's `sentence` (R3). Code spans and double-quoted
    text are set aside first, s4a R2: each that opens and closes in order; `rules` is
    `vocab.load_vocabulary`'s result. `parse` never runs it: a draft may be imprecise."""
    bare = vocab.in_order_aside(sentence)
    refusals, warnings = [], []
    keywords = [" ".join(match.group(2).split())
                for match in PRECISE_KEYWORD.finditer(bare)]
    if not keywords:
        refusals.append("no RFC 2119 keyword (MUST, MUST NOT, SHOULD, SHOULD NOT or MAY, "
                        "in capitals)")
    elif len(keywords) > 1:
        refusals.append("%d RFC 2119 keywords (%s), where one is allowed"
                        % (len(keywords), ", ".join(keywords)))
    if VERIFIED.search(bare):
        refusals.append("a `verified by` clause: the test names its statement, not the "
                        "reverse")
    refusals.extend("the retired term %r (%s)" % (term, fix)
                    for term, fix in _retired(bare, rules or ()))
    if not vocab.CODE_SPAN.search(sentence):
        warnings.append("no code span naming an identifier")
    for date in A_DATE.findall(bare):
        warnings.append("the date %s: history belongs in `## Context`" % date)
    for name in sorted(set(TEST_SHAPED.findall(sentence))):
        warnings.append("%s is shaped like a test name" % name)
    count = len(ledger.sentences(sentence))
    if count > 1:
        warnings.append("%d sentences, where a statement is one" % count)
    return refusals, warnings


def _set_aside(text):
    """`text` with its code spans, then its double-quoted text, each one space."""
    return vocab.QUOTED_SPAN.sub(" ", vocab.CODE_SPAN.sub(" ", text))


def _retired(bare, rules):
    """(term, fix) of each match of `rules` in `bare`, an exception in the sentence around
    a match clearing it, as `vocab.check_new_question` scans a part."""
    found = []
    for pattern, _label, fix, exceptions in rules:
        for match in pattern.finditer(bare):
            if exceptions:
                window = vocab._sentence_around(bare, match.start(), match.end())
                if any(exception.search(window) for exception in exceptions):
                    continue
            found.append((match.group(0), fix))
    return found


def digest(text):
    """`sha256:<hex>` of an ADR file's bytes (`text`, str as UTF-8, or bytes) without its
    front matter's `status:` line, that line's newline included (R4), so the status the
    tool rewrites never moves it."""
    data = text.encode("utf-8") if isinstance(text, str) else bytes(text)
    lines = _lines(data)
    index = _status_index(lines)
    if index is not None:
        del lines[index]
    return "sha256:" + hashlib.sha256(b"".join(lines)).hexdigest()


def with_status(text, status):
    """`text` with its front matter's `status:` line set to `status`, every other byte
    kept; `Malformed` when the front matter holds no such line. s4a R3: `text` is str, or
    bytes decoded as UTF-8, as `digest` takes it; a str is returned."""
    if status not in STATUSES:
        raise ValueError("status %r is not one of %s" % (status, ", ".join(STATUSES)))
    lines = _lines(text.decode("utf-8") if isinstance(text, bytes) else text)
    index = _status_index(lines)
    if index is None:
        raise Malformed(1, "the front matter holds no `status:` line")
    old = lines[index]
    lines[index] = "status: %s%s" % (status, old[len(old.rstrip("\r\n")):])
    return "".join(lines)


def _lines(text):
    """`text` (str or bytes) cut after each newline, every byte kept."""
    newline = "\n" if isinstance(text, str) else b"\n"
    parts = text.split(newline)
    return [part + newline for part in parts[:-1]] + ([parts[-1]] if parts[-1] else [])


def _bare(line):
    """`line` (str or bytes) without its `\n`, a `\r` before it, and trailing blanks."""
    newline, ret, blanks = ("\n", "\r", BLANKS) if isinstance(line, str) else (
        b"\n", b"\r", BLANKS.encode())
    if line.endswith(newline):
        line = line[:-1]
    if line.endswith(ret):
        line = line[:-1]
    return line.rstrip(blanks)


def _status_index(lines):
    """The index of the front matter's first `status:` line in `lines`, or None: the one
    line `parse` reads the status from, since it refuses a second."""
    fence, key = (FENCE, "status:") if lines and isinstance(lines[0], str) else (b"---",
                                                                                  b"status:")
    if not lines or _bare(lines[0]) != fence:
        return None
    for index in range(1, len(lines)):
        if _bare(lines[index]) == fence:
            return None
        if lines[index].startswith(key):
            return index
    return None
