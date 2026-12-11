"""The decision log of format 2 (design d44 section 4): `decisions/log.jsonl`, one JSON
object per event, beside the ADR files it accepts or rejects.

`read`, `line` and `append` are the log's one reader and one writer. A library: `append`
is its only write.
"""

import hashlib
import json
import os
import re

from . import adr

__all__ = ["Unreadable", "State", "LOG", "EVENTS", "MILESTONE_EVENTS", "MIGRATE", "CONVERT",
           "ORDER", "read", "line", "append", "record", "fold", "resolve", "check_accept",
           "lint", "adr_events", "converted", "rebuilt", "before", "superseded_by",
           "in_prose", "RELEASE", "RELEASED", "released", "prose_text_refusals"]

LOG = "log.jsonl"
# The events of an ADR; d62 R1: a milestone's two events, which no ADR's fold reads
EVENTS = ("accept", "reject", "import", "convert", "release")
# d67b R6: the line that rewrites an imported ADR in place, once, and removes its own N.0
CONVERT = "convert"
MILESTONE_EVENTS = ("milestone-open", "milestone-accept")
# b2 R2: the line that puts an ADR in prose once and carries the status the fold read
# before it; R3: its digest is the ADR's digest in force, and its status stands
RELEASE = "release"
RELEASED = ("accepted", "superseded", "rejected", "imported")
# d65 R5: the import's one line, first in the log, which is no ADR event
MIGRATE = "migrate"
ARCHIVE = "archive"
# r1 B3: the highest milestone number, 9 digits as in a `@milestone-M` tag
MILESTONE_MAX = 999999999
# s4a r1 B1: the most digits of a number in `archive/` that the lint compares with `next`
LONG = 30
# r1 N2: what a milestone line's title, source or date never holds: a C0 control
# character, DEL, NEL or a Unicode line or paragraph separator
CONTROL = re.compile("[\x00-\x1f\x7f\x85\u2028\u2029]")
# R5: a line's keys in this order; s4a R5: any other key follows them in the order the
# event holds it. d62 R1: a milestone
# line's keys among them, which no ADR line holds
ORDER = ("event", "adr", "milestone", "date", "digest", "status", "title", "adds",
         "retires", "supersedes", "source", "commits", "log")
# a1 R3: the accept line's key that names the ADRs in prose an ADR in prose supersedes
SUPERSEDES = adr.SUPERSEDES
# R6: the ADR files of a folder, `[0-9]*.md` directly in it.
ADR_FILE = re.compile(r"^[0-9][^/]*\.md$")
WHOLE_ADR = re.compile(r"^[1-9][0-9]*$")
PROPOSED = "proposed"
# F2: json's short escapes (`\n`, `\t`, ...), an even run of backslashes before them, and
# the characters `str.splitlines` breaks on that json keeps raw with `ensure_ascii=False`.
SHORT_ESCAPE = re.compile(r"(?<!\\)((?:\\\\)*)\\([bfnrt])")
SHORT = {"b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}
RAW_BREAK = re.compile("[\x00-\x1f\x85\u2028\u2029]")


class Unreadable(ValueError):
    """A log line that is not an event this library knows (`line` 1-based), or an ADR file
    that cannot be read or decoded (`line` None)."""

    def __init__(self, path, line, message):
        self.path, self.line, self.message = path, line, message
        super().__init__("%s:%d: %s" % (path, line, message) if line is not None
                         else "%s: %s" % (path, message))


def read(path, blanks=None):
    """The events of the log at `path`, in file order; a missing file is none. A line that
    is not a JSON object, or one whose `event` is unknown, is `Unreadable`, so an event's
    index plus one is its line number. e2 R2: a blank line is skipped, and its number is
    added to the list `blanks` when one is given; below it, an event's index plus one is
    its line number less the blank lines above it."""
    if not os.path.exists(path):
        return []
    with open(path, "rb") as handle:
        parts = handle.read().split(b"\n")
    if parts[-1] == b"":
        parts.pop()
    events = []
    for number, data in enumerate(parts, 1):
        try:
            raw = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise Unreadable(path, number, "not UTF-8 (%s)" % exc)
        if not raw.strip():
            if blanks is not None:
                blanks.append(number)
            continue
        events.append(_event(path, number, raw))
    return events


def _event(path, number, raw):
    try:
        event = json.loads(raw, object_pairs_hook=_unique)
    except _Twice as exc:
        raise Unreadable(path, number, "the key %r is given twice" % exc.args[0])
    except ValueError as exc:
        raise Unreadable(path, number, "not JSON (%s)" % exc)
    if not isinstance(event, dict):
        raise Unreadable(path, number, "not a JSON object")
    if event.get("event") in MILESTONE_EVENTS:
        return _milestone(path, number, event)
    if event.get("event") == MIGRATE:
        return _migrate(path, number, event)
    if event.get("event") not in EVENTS:
        raise Unreadable(path, number, "the event %r is not one of %s"
                         % (event.get("event"), ", ".join(EVENTS + MILESTONE_EVENTS
                                                          + (MIGRATE,))))
    number_of = event.get("adr")
    if isinstance(number_of, bool) or not isinstance(number_of, int) or number_of < 1:
        raise Unreadable(path, number, "adr must be an integer from 1, not %r" % (number_of,))
    if not isinstance(event.get("digest"), str) or not event["digest"].startswith("sha256:"):
        raise Unreadable(path, number, "%s %s line needs a `sha256:` digest"
                         % ("a" if event["event"] == CONVERT else "an", event["event"]))
    if not isinstance(event.get("date"), str):
        # s4a R8: `log` prints each ADR event's date
        raise Unreadable(path, number, "%s %s line needs a date"
                         % ("an" if event["event"][0] in "aeiou" else "a", event["event"]))
    for key in ("adds", "retires"):
        value = event.get(key, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise Unreadable(path, number, "%s must be a list of statement identifiers" % key)
    if event["event"] == RELEASE:
        # b2 R2: a release line carries the status the fold read before it, and no
        # statement key or supersedes
        if event.get("status") not in RELEASED:
            raise Unreadable(path, number, "a release line's status is one of %s, not %r"
                             % (", ".join(RELEASED), event.get("status")))
        held = [key for key in ("adds", "retires", SUPERSEDES) if key in event]
        if held:
            raise Unreadable(path, number, "a release line carries no %s" % " or ".join(held))
    value = event.get(SUPERSEDES, [1])
    if not isinstance(value, list) or not value or not all(
            _count(item) and item >= 1 for item in value):
        # a1 R4: the ADRs an accept line supersedes
        raise Unreadable(path, number, "supersedes must be a list of ADR numbers")
    return event


def _count(value):
    """True when `value` is an integer from 0; a boolean is no integer."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _milestone(path, number, event):
    """d62 R1: a `milestone-open` or `milestone-accept` line, or `Unreadable` at `number`."""
    kind = event["event"]
    # r1 B3: at most 9 digits, as a milestone tag's number
    if not _count(event.get("milestone")) or event["milestone"] > MILESTONE_MAX:
        raise Unreadable(path, number, "milestone must be an integer from 0 of at most 9 "
                         "digits, not %r" % (event.get("milestone"),))
    if not isinstance(event.get("date"), str):
        raise Unreadable(path, number, "a %s line needs a date" % kind)
    for key in ("title", "source", "date"):
        if isinstance(event.get(key), str) and CONTROL.search(event[key]):
            raise Unreadable(path, number, "the %s of a %s line holds a control character"
                             % (key, kind))
    if kind == "milestone-open":
        if not isinstance(event.get("title"), str) or not event["title"].strip():
            raise Unreadable(path, number, "a milestone-open line needs a title that is not "
                             "blank")
        return event
    if not isinstance(event.get("digest"), str) or not event["digest"].startswith("sha256:"):
        raise Unreadable(path, number, "a milestone-accept line needs a `sha256:` digest")
    if not isinstance(event.get("source"), str):
        raise Unreadable(path, number, "a milestone-accept line needs a source")
    if not _count(event.get("log")):
        raise Unreadable(path, number, "log must be an integer from 0, not %r"
                         % (event.get("log"),))
    commits = event.get("commits")
    if not isinstance(commits, dict) or not all(value is None or isinstance(value, str)
                                                for value in commits.values()):
        raise Unreadable(path, number, "commits must be an object whose values are strings "
                         "or null")
    return event


def _migrate(path, number, event):
    """d65 R5: a `migrate` line, or `Unreadable` at `number`: a date, the archive's files
    each with a `sha256:` digest, and the next free number."""
    if not isinstance(event.get("date"), str):
        raise Unreadable(path, number, "a migrate line needs a date")
    archive = event.get(ARCHIVE)
    if not isinstance(archive, dict) or not all(
            isinstance(v, str) and v.startswith("sha256:") for v in archive.values()):
        raise Unreadable(path, number, "a migrate line's archive maps each file to a "
                         "`sha256:` digest")
    if not _count(event.get("next")) or event["next"] < 1:
        raise Unreadable(path, number, "next must be an integer from 1, not %r"
                         % (event.get("next"),))
    return event


class _Twice(Exception):
    """A JSON object that gives one key twice (N7)."""


def _unique(pairs):
    found = {}
    for key, value in pairs:
        if key in found:
            raise _Twice(key)
        found[key] = value
    return found


def line(event):
    """The one text of `event` as a log line: keys in `ORDER`, then any other key in the
    order `event` holds it (s4a R5), compact separators, non-ASCII kept, but every C0
    control character and every character `str.splitlines` breaks on written as a
    `\\uXXXX` escape, so the line holds no line break of any kind."""
    keys = [key for key in ORDER if key in event]
    keys += [key for key in event if key not in ORDER]
    text = json.dumps({key: event[key] for key in keys}, ensure_ascii=False,
                      separators=(",", ":"))
    text = SHORT_ESCAPE.sub(lambda m: "%s\\u%04x" % (m.group(1), ord(SHORT[m.group(2)])),
                            text)
    return RAW_BREAK.sub(lambda m: "\\u%04x" % ord(m.group(0)), text)


def append(path, event):
    """Append `event`'s line and a newline to the log at `path`; a last line that lacks
    its newline gets one first, so two events never share a line."""
    text = line(event) + "\n"
    if os.path.exists(path) and os.path.getsize(path):
        with open(path, "rb") as handle:
            handle.seek(-1, os.SEEK_END)
            if handle.read(1) != b"\n":
                text = "\n" + text
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(text)


def record(kind, parsed, text, date, source=None):
    """The `kind` event (`accept` or `reject`) of the ADR `parsed` from `text`. An accept
    line lists the statements it adds and, under `retires`, every statement it removes,
    whatever the kind: the kind is read from the file. A reject line lists neither. d67b
    R6, r1 B2b: a convert line retires the ADR's own `N.0` alone, since a converted file
    removes nothing. a1 R3: an accept line carries `supersedes` where the file has the key."""
    if kind not in EVENTS:
        raise ValueError("the event %r is not one of %s" % (kind, ", ".join(EVENTS)))
    event = {"event": kind, "adr": parsed.number, "date": date, "digest": adr.digest(text)}
    if kind in ("accept", "import", CONVERT):
        event["adds"] = list(parsed.adds)
        event["retires"] = ["%d.0" % parsed.number] if kind == CONVERT \
            else list(parsed.removes)
    if kind == "accept" and parsed.supersedes:
        event[SUPERSEDES] = list(parsed.supersedes)
    if source is not None:
        event["source"] = source
    return event


def superseded_by(adrs, events):
    """a1 R3: {N: M} of each ADR N that the accept line of an accepted ADR M names in
    `supersedes`, the first such line's M where two do. An ADR is accepted, as `_fold` counts
    it, when `adrs` holds it and the log has an accept line and no reject line for it."""
    kinds, found = {}, {}
    for _line, event in adr_events(events):
        kinds.setdefault(event["adr"], set()).add(event["event"])
    for _line, event in adr_events(events):
        if event["event"] == "accept" and event["adr"] in adrs \
                and "reject" not in kinds[event["adr"]]:
            for old in event.get(SUPERSEDES, ()):
                found.setdefault(old, event["adr"])
    return found


def released(events):
    """b2 R3: {N: (line, event)} of each ADR N's first release line in `events`, the log's
    in file order; `lint` names a second one."""
    found = {}
    for number, event in adr_events(events):
        if event["event"] == RELEASE:
            found.setdefault(event["adr"], (number, event))
    return found


def in_prose(state):
    """a2 R1: [(N, Adr)] of each ADR in prose in force in `state`, by number: one with a log
    line whose status is `accepted`. a3 R2: an ADR imported in prose is among them until it
    is superseded; an ADR imported with `N.0` holds operations and never is. b2 R3: an
    imported ADR released in prose keeps the status `imported` and is among them."""
    return [(number, parsed) for number, parsed in sorted(state.adrs.items())
            if parsed.prose is not None and number in state.logged
            and state.status(number) in ("accepted", "imported")]


def adr_events(events):
    """d62 R2: (line, event) of each ADR event of `events`, the log's in file order, so a
    line number stays the file's when milestone lines are among them."""
    return [(number, event) for number, event in enumerate(events, 1)
            if event["event"] in EVENTS]


def converted(events):
    """d67b R6: {N: line} of each ADR N converted: its first convert line, where an import
    line of N comes before it. r1 B3b: the first such import line adds `N.0` alone. A later
    convert line, or a first one with no such import line before it, converts nothing;
    `lint` names each."""
    found, imported, seen = {}, {}, set()
    for number, event in adr_events(events):
        if event["event"] == "import":
            imported.setdefault(event["adr"], event)
        elif event["event"] == CONVERT and event["adr"] not in seen:
            seen.add(event["adr"])
            if event["adr"] in imported and \
                    imported[event["adr"]].get("adds") == ["%d.0" % event["adr"]]:
                found[event["adr"]] = number
    return found


class State:
    """The fold of one decisions folder (R6).

    `adrs` {N: Adr} of every ADR file directly in the folder; `events` the log's events in
    file order, milestone lines among them, and `logged` {N: [(line, event)]} of the ADR
    events; `live` {id: (sentence, N, area)} of the statements in force; `removed` {id:
    (kind, adding_id_or_None, removing_N)}; `reworded` {old_id: {new_id}}. d62 R2:
    `milestones` {M: (title, (line, open event), (line, accept event))}, the first line of
    each kind, None where no line of that kind names M. d67b R6: `converted` {N: line} of
    each ADR's convert line in force. a1 R4: `superseded_by` {N: M} of `superseded_by`.
    b2 R3: `released` {N: (line, event)} of `released`."""

    def __init__(self, adrs, events, live, removed, reworded):
        self.adrs, self.events = adrs, events
        self.live, self.removed, self.reworded = live, removed, reworded
        self.logged = {}
        self.converted = converted(events)
        self.released = released(events)
        self.superseded_by = superseded_by(adrs, events)
        for number, event in adr_events(events):
            self.logged.setdefault(event["adr"], []).append((number, event))
        found = {}
        for number, event in enumerate(events, 1):
            if event["event"] in MILESTONE_EVENTS:
                kinds = found.setdefault(event["milestone"], {})
                kinds.setdefault(event["event"], (number, event))
        self.milestones = {}
        for number, kinds in found.items():
            opened = kinds.get("milestone-open")
            self.milestones[number] = (opened[1]["title"] if opened else None, opened,
                                       kinds.get("milestone-accept"))

    def status(self, number):
        """`rejected` from a reject line; `superseded` when ADR `number` added a statement
        and none is in force; else `accepted`. A number with no log line, an unlogged
        file's among them, raises KeyError: no event decides its status. a1 R4: an ADR in
        prose that is not imported is `superseded` once an accepted ADR's accept line names
        it in `supersedes`, else `accepted`. a3 R2: so is an ADR imported in prose, one
        whose decision is not empty. b2 R3: a released ADR keeps the status its release
        line carries until an accepted ADR's `supersedes` names it."""
        kinds = {event["event"] for _, event in self.logged[number]}
        if number in self.released:
            carried = self.released[number][1]["status"]
            if carried != "rejected" and number in self.superseded_by:
                return "superseded"
            return carried
        if "reject" in kinds:
            return "rejected"
        if number in self.converted:
            # d67b R6: accepted while one of its statements is in force, one with none
            # superseded
            parsed = self.adrs.get(number)
            return "accepted" if parsed is not None and any(
                ident in self.live for ident in parsed.adds) else "superseded"
        parsed = self.adrs.get(number)
        prose = parsed is not None and parsed.prose is not None
        if "import" in kinds and not (prose and parsed.prose.strip()):
            # d65 R5: imported while its N.0 is in force; a3 R2: an import with an empty
            # decision, `migrate`'s superseded entry, stays superseded
            return "imported" if "%d.0" % number in self.live else "superseded"
        if prose:
            # a1 R4, a3 R2: an ADR in prose, imported in prose or accepted, is superseded
            # once an accepted ADR names it in `supersedes`
            return "superseded" if number in self.superseded_by else "accepted"
        if parsed is not None and parsed.adds and not any(i in self.live for i in parsed.adds):
            return "superseded"
        return "accepted"


def fold(folder):
    """The `State` of `folder`: its `log.jsonl` and each `[0-9]*.md` directly in it, never
    `proposed/` or `archive/`. Only an ADR with an accept line and no reject line counts.
    `Unreadable` for the log or a file that cannot be read or decoded, and `adr.Malformed`
    for a file, are raised; a folder that does not exist is empty; two files of one number
    keep the first by name, and a statement removed twice keeps the removal of the
    lowest ADR number, so the result never depends on the order of files or lines; `lint`
    names each of these faults."""
    events = read(os.path.join(folder, LOG))
    adrs = {}
    for name, _data, parsed in _files(folder):
        if isinstance(parsed, (adr.Malformed, Unreadable)):
            raise parsed
        adrs.setdefault(parsed.number, parsed)
    return _fold(adrs, events)


def _files(folder):
    """(name, bytes, Adr or Malformed) of each ADR file directly in `folder`, by name. A
    file is read as bytes, with no newline translation, so its digest is over the bytes on
    disk, and decoded as UTF-8 for `adr.parse`; a file that cannot be is `Unreadable`. A
    folder that does not exist holds none."""
    found = []
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else ():
        path = os.path.join(folder, name)
        if not ADR_FILE.match(name) or not os.path.isfile(path):
            continue
        data = b""
        try:
            with open(path, "rb") as handle:
                data = handle.read()
            parsed = adr.parse(data.decode("utf-8"))
        except OSError as exc:
            parsed = Unreadable(path, None, "unreadable (%s)" % exc.strerror)
        except UnicodeDecodeError as exc:
            parsed = Unreadable(path, None, "not UTF-8 (%s)" % exc)
        except adr.Malformed as exc:
            parsed = exc.at(name)
        found.append((name, data, parsed))
    return found


def _fold(adrs, events):
    """The `State` of the parsed `adrs` and the log's `events`."""
    verdicts = {}
    for _line, event in adr_events(events):
        verdicts.setdefault(event["adr"], set()).add(event["event"])
    accepted = sorted(n for n, kinds in verdicts.items()
                      if n in adrs and ("accept" in kinds or "import" in kinds)
                      and "reject" not in kinds)
    added, removals = {}, {}
    converts, gone = converted(events), released(events)
    for number in accepted:
        parsed = adrs[number]
        for ident, sentence in parsed.adds.items():
            added[ident] = (sentence, number, parsed.area)
        for old, (kind, by) in parsed.removes.items():
            if number not in converts:
                # d67b r1 B2b: a converted file removes nothing; `lint` names one that does
                removals.setdefault(old, []).append((number, kind, by))
        if number in converts and number not in gone:
            # d67b R6: a conversion rewords N.0 as every statement its file adds; b2 R3: a
            # released ADR's file adds none, and its N.0 leaves `removed`
            removals.setdefault("%d.0" % number, []).append((number, "rewords", None))
    removed, reworded = {}, {}
    for old, items in removals.items():
        number, kind, by = min(items, key=lambda item: item[0])
        removed[old] = (kind, by, number)
        if kind == "rewords":
            reworded.setdefault(old, set()).update(
                (by,) if by is not None else adrs[number].adds)
    live = {ident: value for ident, value in added.items() if ident not in removed}
    return State(adrs, events, live, removed, reworded)


def rebuilt(parsed):
    """m1 R1: the imported ADR that the converted file `parsed` was: its one statement `N.0`,
    the coverage rows' texts joined by one blank, as `convert` checks them."""
    sentence = " ".join(row.text for row in parsed.coverage)
    return adr.Adr(parsed.keys, parsed.sections,
                   [adr.Operation("adds", "%d.0" % parsed.number, (), sentence, 0)])


def before(state, count):
    """m1 R1: the fold of the first `count` lines of `state`'s log. An ADR whose convert
    line comes later holds `N.0`, rebuilt from its coverage rows, not its statements now.
    c5 R1: the log is read by its order of record: an import line is the migrate line's,
    which is the log's first, so each import line counts wherever it stands."""
    adrs = {number: rebuilt(parsed) if state.converted.get(number, 0) > count else parsed
            for number, parsed in state.adrs.items()}
    return _fold(adrs, state.events[:count] + [event for event in state.events[count:]
                                               if event["event"] == "import"])


def resolve(ident, state):
    """The statements in force that a citation `ident` stands for (R7): `N.K` is itself
    while in force, the statements that reworded it, followed to the end, and nothing once
    replaced or retired; `N` is the union over every statement ADR N added. `ident` is a
    str or an int; anything else, a bool or a float among them, raises TypeError."""
    if isinstance(ident, bool) or not isinstance(ident, (str, int)):
        raise TypeError("a citation is a str or an int, not %s" % type(ident).__name__)
    text = str(ident).strip()
    if WHOLE_ADR.match(text):
        parsed = state.adrs.get(int(text))
        found = set()
        for added in (parsed.adds if parsed else ()):
            found |= _follow(added, state, set())
        return found
    if not adr.IDENT.match(text):
        raise ValueError("%r is not a citation: N or N.K" % (ident,))
    return _follow(text, state, set())


def _follow(ident, state, seen):
    if ident in seen:
        return set()
    seen.add(ident)
    if ident in state.live:
        return {ident}
    found = set()
    for new in sorted(state.reworded.get(ident, ())):
        found |= _follow(new, state, seen)
    return found


def check_accept(state, parsed, rules=None, batch=()):
    """Why ADR `parsed` cannot be accepted onto `state` (R8), one sentence each, empty when
    it can. An ADR the log names already, or whose number a file in the folder holds, logged
    or not, gets that refusal alone. `rules` is `vocab.load_vocabulary`'s result, for `adr.precise`.
    Stage A fix 1 (N2): `batch` the numbers `accept` takes at once with it."""
    number = parsed.number
    if number in state.logged:
        return ["ADR %d is in the log already." % number]
    if number in state.adrs:
        return ["ADR %d's number is held already by a file in the folder." % number]
    refusals = []
    if "%d.0" % number in parsed.adds:
        # d65 R3: only `migrate --import` writes a statement N.0
        return ["ADR %d adds %d.0, which only `migrate --import` writes." % (number, number)]
    if adr.COVERAGE in parsed.sections:
        # d67a R1: only a conversion draft holds a coverage section
        return ["ADR %d holds a `## Coverage` section, which only a conversion draft of an "
                "imported ADR holds." % number]
    for old in parsed.removes:
        if old.split(".")[0] == str(number):
            refusals.append("ADR %d removes its own statement %s." % (number, old))
        elif old not in state.live:
            refusals.append("ADR %d removes %s, which is not in force." % (number, old))
    for ident, sentence in parsed.adds.items():
        refused = adr.precise(sentence, rules)[0]
        if refused:
            refusals.append("Statement %s is refused: %s." % (ident, "; ".join(refused)))
    if parsed.prose is not None:
        refusals += _prose_refusals(state, parsed, batch)
    elif not parsed.adds and not parsed.removes:
        refusals.append("ADR %d adds no statement and removes none." % number)
    return refusals


def prose_text_refusals(number, text):
    """Stage B fix 1 (B2): why `text` cannot be ADR `number`'s decision in prose, as
    `accept` refuses one: an empty text, propose's placeholder line, a line that starts
    `#`. One sentence each; empty when it can. `release` runs this check on each text."""
    return _text_refusals(number, text)[0]


def _text_refusals(number, text):
    """([sentence], whether it stands alone) of `prose_text_refusals`: an empty text and the
    placeholder line are the one refusal `accept` gives."""
    from .format2 import PLACEHOLDER, PROSE_PLACEHOLDER
    text = text.strip()
    if not text:
        return ["ADR %d's `## Decision` is empty." % number], True
    hint = re.compile(r"^%s\Z" % re.escape(PLACEHOLDER).replace(r"%d", r"[1-9][0-9]*"))
    if hint.match(text) or text == PROSE_PLACEHOLDER:  # s4f6 R1: either placeholder
        return ["ADR %d's `## Decision` is still propose's placeholder line; write the "
                "decision in its place." % number], True
    # stage A fix 1 (N1): a line starting `#` would render as a heading of `DECISIONS.md`
    heading = next((raw.rstrip() for raw in text.splitlines() if raw.startswith("#")), None)
    if heading is not None:
        return ["ADR %d's `## Decision` holds the line `%s`, which starts `#`; the headings "
                "of DECISIONS.md are its structure, so a decision in prose holds no heading "
                "line." % (number, heading)], False
    return [], False


def _prose_refusals(state, parsed, batch=()):
    """a1 R3: why the ADR in prose `parsed` cannot be accepted onto `state`: an empty
    `## Decision`, or one that is still propose's placeholder line; each ADR its `supersedes`
    names that no file holds, that holds operations, that an accepted ADR, one of the same
    batch among them, supersedes already, or that is not in force. Stage A fix 1 (N2): an ADR
    of `batch`, the same batch, is not in force; (N1) a line that starts `#` is refused."""
    number = parsed.number
    refusals, alone = _text_refusals(number, parsed.prose)
    if alone:
        return refusals
    by = superseded_by(state.adrs, state.events)
    for old in parsed.supersedes:
        said = "ADR %d supersedes ADR %d, which" % (number, old)
        if old in batch:
            refusals.append("%s is not in force: ADR %d is of this batch; accept it first."
                            % (said, old))
        elif old not in state.adrs:
            refusals.append("%s no file of the folder holds." % said)
        elif state.adrs[old].prose is None:
            refusals.append("%s holds operations; an ADR in prose supersedes an ADR in prose "
                            "alone." % said)
        elif old in by:
            refusals.append("%s ADR %d supersedes already." % (said, by[old]))
        elif old not in state.logged or state.status(old) not in ("accepted", "imported"):
            refusals.append("%s is not in force." % said)
    return refusals


def lint(folder):
    """The problems of `folder` (R9), one line each, `ADR N: ...` or `log.jsonl:L: ...`,
    sorted by number; empty when sound. I1 one digest line per ADR, matching its file, and a
    line's `adds` and `retires` are what its file adds and removes (N6); I2
    a line for each file and a file for each line, named `NNNN-slug.md`; I3 a number names
    one file across the folder and `proposed/`, a statement is added once; I4 a statement
    is removed at most once, by another ADR, after the accept line of the ADR that added it;
    d62 R3: a milestone is opened once and accepted once, after a line that opens it, with a
    `log` below the accept line's number. b2 R3: an ADR's digest in force may be that of its
    one release line, from which its earlier lines are read no more. A `status:` line is checked against the fold once the log and the files agree, and
    `proposed` outside `proposed/` is a problem."""
    blanks = []
    try:
        events = read(os.path.join(folder, LOG), blanks)
    except Unreadable as exc:
        return ["%s:%d: %s" % (LOG, exc.line, exc.message)]
    problems, adrs, texts, numbered, owners = [], {}, {}, {}, {}
    broken = set()
    for name, text, parsed in _files(folder):
        if isinstance(parsed, (adr.Malformed, Unreadable)):
            number = int(re.match(r"[0-9]+", name).group(0))
            broken.add(number)
            problems.append("ADR %d: %s" % (number, parsed) if isinstance(parsed, adr.Malformed)
                            else "ADR %d: %s: %s" % (number, name, parsed.message))
            continue
        number = parsed.number
        numbered.setdefault(number, []).append(name)
        for ident in parsed.adds:
            owners.setdefault(ident, []).append(name)
        if number in adrs:
            continue
        adrs[number], texts[number] = parsed, text
        if not name.startswith("%04d-" % number):
            problems.append("ADR %d: the file %s must be named %04d-<slug>.md"
                            % (number, name, number))
    problems += _against_the_log(adrs, texts, events, broken)
    agree = not problems
    problems += _numbers(folder, numbered, owners, adrs)
    state = _fold(adrs, events)
    problems += _removals(adrs, events)
    problems += _milestones(events)
    problems += _supersedes_lines(events)
    problems += _archive(folder, events)
    for number, parsed in sorted(adrs.items()):
        if parsed.status == "proposed":
            problems.append("ADR %d: status: proposed, outside proposed/" % number)
        elif agree and number in state.logged and parsed.status != state.status(number):
            problems.append("ADR %d: status: %s, where the log makes it %s"
                            % (number, parsed.status, state.status(number)))
    # e2 R2: each blank line is one problem, after `agree` is taken, as readers skip it
    problems += ["%s:%d: a blank line, which readers skip; delete it" % (LOG, n)
                 for n in blanks]
    return sorted(problems, key=_order)


def _supersedes_lines(events):
    """Stage A fix 1 (N3): `log.jsonl:L: ...` for each line of `events` that is not an accept
    line and carries `supersedes`, which an accept line alone carries."""
    return ["%s:%d: %s %s line carries %s, which an accept line alone carries"
            % (LOG, at, "an" if str(event.get("event"))[:1] in "aeiou" else "a",
               event.get("event"), SUPERSEDES)
            for at, event in enumerate(events, 1)
            if event.get("event") != "accept" and SUPERSEDES in event]


def _against_the_log(adrs, texts, events, broken):
    """I1 and I2: one digest line per ADR, its file's digest, a file for each line and a
    line for each file."""
    problems, lines, named = [], {}, set()
    for number, event in adr_events(events):
        lines.setdefault(event["adr"], []).append(number)
    converts, gone = converted(events), released(events)
    for number, at in sorted(lines.items()):
        # d67b R6: the digest in force is the import line's until its convert line; b2 R3:
        # the release line's from it on
        freed = [line for line in at if events[line - 1]["event"] == RELEASE]
        rest = [line for line in at if line not in freed]
        found, in_force = _convert_lines(number, rest, events, converts) if rest \
            else ([], None)
        if freed:
            more = _release_lines(number, rest, freed)
            carried, was = events[freed[0] - 1].get("status"), status_before(events, freed[0])
            if was is not None and carried != was:
                # stage B fix 1 (N3): the line carries the status the fold read before it
                more.append("%s:%d: the release line of ADR %d carries the status %s, and "
                            "the fold reads %s just before it" % (LOG, freed[0], number,
                                                                  carried, was))
            found, in_force = found + more, None if more else freed[0]
        problems += found
        # s4a R9: each of these problems opens `log.jsonl:L:`, L the line it names
        named.update(int(problem.split(":")[1]) for problem in found)
        if number in broken:
            continue
        if number not in adrs:
            problems.append("ADR %d: logged at %s:%d, and no file holds it" % (number, LOG, at[0]))
        elif in_force and adr.digest(texts[number]) != events[in_force - 1]["digest"]:
            problems.append("ADR %d: its file differs from the digest logged at %s:%d"
                            % (number, LOG, in_force))
        elif number in converts and "%d.0" % number in adrs[number].adds:
            problems.append("ADR %d: %s:%d converts it, and its file still adds %d.0"
                            % (number, LOG, converts[number], number))
        if number in adrs and number in gone and adrs[number].prose is None:
            # b2 R3: a release line puts the ADR's decision in prose
            problems.append("ADR %d: %s:%d releases it, and its file holds operations"
                            % (number, LOG, gone[number][0]))
        if number in adrs and number in converts and adrs[number].removes:
            # d67b r1 B2b: a converted file removes nothing; `_removals` passes over this
            problems.append("ADR %d: %s:%d converts it, and its file removes %s"
                            % (number, LOG, converts[number],
                               ", ".join(sorted(adrs[number].removes))))
    for number in sorted(set(adrs) - set(lines)):
        problems.append("ADR %d: its file has no line in %s" % (number, LOG))
    last = {event["adr"]: at for at, event in adr_events(events) if event["event"] == CONVERT}
    for at, event in adr_events(events):
        if event["event"] == "import" and last.get(event["adr"], 0) > at:
            # d67b R6: the file is the convert line's now, no longer the import line's; r1
            # B3b: `_convert_lines` names an import line that does not add N.0 alone
            continue
        if at in named:
            # s4a R9: a line `_convert_lines` names gets that one problem
            continue
        if event["event"] == RELEASE or at < gone.get(event["adr"], (0,))[0]:
            # b2 R3: the file is the release line's; a line before it is read no more
            continue
        parsed = adrs.get(event["adr"])
        if event["event"] == "accept" and parsed is not None and \
                "%d.0" % parsed.number in parsed.adds:
            # s4a R6: N.0 is added by an import line alone
            problems.append("ADR %d: %s:%d accepts it, and its file adds %d.0, which an "
                            "import line alone adds" % (parsed.number, LOG, at, parsed.number))
        problem = _listed(event, parsed, at)
        if problem:
            problems.append(problem)
        if event["event"] == "accept" and parsed is not None and \
                set(event.get(SUPERSEDES, ())) != set(parsed.supersedes):
            # a1 R4: an accept line supersedes what its file's `supersedes` names
            problems.append("ADR %d: %s:%d lists supersedes %s, where its file supersedes %s"
                            % (parsed.number, LOG, at, _numbered(event.get(SUPERSEDES, ())),
                               _numbered(parsed.supersedes)))
    return problems


def _numbered(numbers):
    return ", ".join("ADR %d" % n for n in sorted(numbers)) if numbers else "none"


def status_before(events, at):
    """Stage B fix 1 (N3): the status of the ADR of release line `at` (1-based) as the fold
    read it just before the release, from the log's lines before `at` alone, since the
    file holds the release's text now; release lines are passed over, as the verb reads
    every status before it writes the first. None where the lines cannot tell: an ADR
    imported with no statement, whose file decides it."""
    number, lines = events[at - 1]["adr"], []
    for line_at, event in adr_events(events[:at - 1]):
        if event["event"] != RELEASE:
            lines.append((line_at, event))
    own = [event for _at, event in lines if event["adr"] == number]
    kinds = {event["event"] for event in own}
    if "reject" in kinds:
        return "rejected"
    if not own:
        return None
    rejected = {event["adr"] for _at, event in lines if event["event"] == "reject"}
    added, gone = set(), set()
    for _at, event in lines:
        if event["adr"] not in rejected and event["event"] in ("accept", "import", CONVERT):
            added.update(event.get("adds", ()))
            gone.update(event.get("retires", ()))
    live = added - gone
    adds = set(own[-1].get("adds", ()))
    if number in converted(events[:at - 1]):
        # d67b R6: accepted while one of its statements is in force
        return "accepted" if adds & live else "superseded"
    if "import" in kinds:
        if adds != {"%d.0" % number}:
            return None
        return "imported" if adds & live else "superseded"
    if not adds:
        # a1 R4: an ADR in prose is superseded once an accept line names it
        named = {old for _at, event in lines if event["event"] == "accept"
                 and event["adr"] not in rejected for old in event.get(SUPERSEDES, ())}
        return "superseded" if number in named else "accepted"
    return "accepted" if adds & live else "superseded"


def _release_lines(number, rest, freed):
    """b2 R3: I1 for ADR `number`'s release lines `freed`, beside its other digest lines
    `rest`: one release line, after a line that accepts, imports or rejects the ADR, and
    no line of the ADR after it."""
    problems = ["%s:%d: a second release line for ADR %d, whose first is line %d"
                % (LOG, extra, number, freed[0]) for extra in freed[1:]]
    if not rest or rest[0] > freed[0]:
        problems.append("%s:%d: a release line for ADR %d, and no accept, import or reject "
                        "line of ADR %d comes before it" % (LOG, freed[0], number, number))
    problems += ["%s:%d: a line for ADR %d after its release line %d"
                 % (LOG, extra, number, freed[0]) for extra in rest if extra > freed[0]]
    return problems


def _convert_lines(number, at, events, converts):
    """I1 for ADR `number`'s digest lines at `at`: (problems, the line whose digest is in
    force, or None where a second digest line leaves none). d67b R6: one convert line,
    after an import line of the ADR, takes the digest over, and retires `N.0` alone."""
    problems, in_force, first = [], at[0], None
    for extra in at:
        event = events[extra - 1]
        if event["event"] != CONVERT:
            if extra != at[0]:
                problems.append("%s:%d: a second digest line for ADR %d, whose first is line "
                                "%d" % (LOG, extra, number, at[0]))
                in_force = None
            continue
        if first is not None:
            problems.append("%s:%d: a second convert line for ADR %d, whose first is line %d"
                            % (LOG, extra, number, first))
            in_force = None
            continue
        first = extra
        imports = [line for line in at if line < extra and events[line - 1]["event"] == "import"]
        if not imports:
            problems.append("%s:%d: a convert line for ADR %d, and no import line of ADR %d "
                            "comes before it" % (LOG, extra, number, number))
            in_force = None
        elif converts.get(number) != extra:
            # d67b r1 B3b: only an ADR imported as N.0 alone converts
            problems.append("%s:%d: a convert line for ADR %d, whose import line %s:%d adds %s, "
                            "not %d.0 alone" % (LOG, extra, number, LOG, imports[0],
                                                _ids(set(events[imports[0] - 1].get("adds", []))),
                                                number))
            in_force = None
        elif in_force is not None:
            in_force = extra
        if event.get("retires") != ["%d.0" % number]:
            problems.append("%s:%d: the convert line of ADR %d retires %s, where a convert "
                            "line retires %d.0 alone" % (LOG, extra, number,
                                                          _ids(set(event.get("retires", []))),
                                                          number))
    return problems, in_force


def _listed(event, parsed, at):
    """N6: the problem of a log line whose `adds` and `retires` differ, as sets, from what
    its ADR file adds and removes, or None. A reject line is checked for the keys it has.
    d67b R6: a convert line's `adds` alone, since its `retires` is the ADR's own `N.0`; r1
    B2a: as an accept line's, so a convert line with no `adds` lists none."""
    if parsed is None:
        return None
    pairs = [(key, set(event.get(key, [])), set(want))
             for key, want in (("adds", parsed.adds), ("retires", parsed.removes))
             if (event["event"] in ("accept", "import", CONVERT) or key in event)
             and not (event["event"] == CONVERT and key == "retires")]
    if all(listed == want for _, listed, want in pairs):
        return None
    return "ADR %d: %s:%d lists %s, where its file has %s" % (
        parsed.number, LOG, at,
        "; ".join("%s %s" % (key, _ids(listed)) for key, listed, _ in pairs),
        "; ".join("%s %s" % (key, _ids(want)) for key, _, want in pairs))


def _ids(found):
    return "[%s]" % ", ".join(sorted(found)) if found else "none"


def _numbers(folder, numbered, owners, adrs):
    """I3: a number names one file across `folder` and its `proposed/`; a statement is
    added by one file. d67a R2, r1 B1: an imported ADR's number also names its one
    conversion draft, `proposed/NNNN-*.md` with `adr: N` and `status: proposed`. s4a R3:
    every `*.md` of `proposed/`, whatever its name; one that does not parse is numbered by
    its leading digits, and one with none is passed over."""
    problems, conversions = [], set()
    drafts = os.path.join(folder, PROPOSED)
    for name in sorted(os.listdir(drafts)) if os.path.isdir(drafts) else ():
        path = os.path.join(drafts, name)
        if not name.endswith(".md") or not os.path.isfile(path):
            continue
        keys = None
        try:
            with open(path, "rb") as handle:
                text = handle.read().decode("utf-8")
            keys = adr._front_matter([adr._bare(line) for line in adr._lines(text)])[0]
            number = adr.parse(text).number
        except (OSError, UnicodeDecodeError, adr.Malformed):
            leading = re.match(r"[0-9]+", name)
            if leading is None:
                continue
            number = int(leading.group(0))
        numbered.setdefault(number, []).append("%s/%s" % (PROPOSED, name))
        if keys is not None and keys["adr"] == str(number) and keys["status"] == "proposed" \
                and name.startswith("%04d-" % number):
            conversions.add("%s/%s" % (PROPOSED, name))
    for number, names in sorted(numbered.items()):
        drafts_of = [name for name in names if name.startswith(PROPOSED + "/")]
        if len(names) == 2 and len(drafts_of) == 1 and drafts_of[0] in conversions \
                and number in adrs and adrs[number].status == "imported":
            continue
        if len(names) > 1:
            problems.append("ADR %d: one number names %s" % (number, ", ".join(names)))
    for ident, names in sorted(owners.items()):
        if len(names) > 1:
            problems.append("ADR %s: statement %s is added by %s"
                            % (ident.split(".")[0], ident, ", ".join(names)))
    return problems


def _removals(adrs, events):
    """I4: a statement is removed at most once, by another ADR, and the accept line of the
    ADR that added it comes before the line of the ADR that removes it. d67b R6: the one
    exception, a convert line's removal of its own ADR's `N.0`. r1 B2b: a converted file's
    own removals are passed over, since `_against_the_log` names them."""
    accepted, rejected = {}, set()
    for number, event in adr_events(events):
        if event["event"] == "reject":
            rejected.add(event["adr"])
        elif event["adr"] in adrs:
            accepted.setdefault(event["adr"], number)
    for number in rejected:
        accepted.pop(number, None)
    added = {ident for number in accepted for ident in adrs[number].adds}
    removers, converts, lines = {}, {}, converted(events)
    for number, at in accepted.items():
        for old in adrs[number].removes if number not in lines else ():
            removers.setdefault(old, []).append((at, number))
    for number, at in lines.items():
        if number in accepted:
            converts[number] = at
            added.add("%d.0" % number)
            removers.setdefault("%d.0" % number, []).append((at, number))
    problems, early = [], {}
    for old, items in sorted(removers.items()):
        items.sort()
        for _, number in items[1:]:
            problems.append("ADR %d: removes %s, which ADR %d removes already"
                            % (number, old, items[0][1]))
        owner = int(old.split(".")[0])
        for at, number in items:
            if owner == number:
                if converts.get(number) != at:
                    problems.append("ADR %d: removes its own statement %s" % (number, old))
            elif old not in added:
                problems.append("ADR %d: removes %s, which no accepted ADR adds" % (number, old))
            else:
                # d67b r1 B3a: N.K, K from 1, of a converted ADR N is added by its convert line
                kind, before = ("convert", converts[owner]) \
                    if owner in converts and old != "%d.0" % owner else ("accept", accepted[owner])
                if before > at:
                    early.setdefault((number, owner, kind, before), []).append(old)
    for (number, owner, kind, before), olds in sorted(early.items()):
        problems.append("ADR %d: its line %s:%d comes before ADR %d's %s line %s:%d, yet "
                        "it removes %s" % (number, LOG, accepted[number], owner, kind, LOG,
                                           before, ", ".join(olds)))
    return problems


def _milestones(events):
    """d62 R3: a milestone opened twice or accepted twice, each at the later line; an accept
    line whose milestone no earlier line opens (r1 N3); an accept line whose `log` is not
    below its own line number."""
    problems, first, opened = [], {}, set()
    for number, event in enumerate(events, 1):
        kind = event["event"]
        if kind not in MILESTONE_EVENTS:
            continue
        milestone = event["milestone"]
        verb = "opened" if kind == "milestone-open" else "accepted"
        earlier = first.setdefault((kind, milestone), number)
        if earlier != number:
            problems.append("%s:%d: milestone %d is %s again; its first %s line is line %d"
                            % (LOG, number, milestone, verb, kind, earlier))
        if kind != "milestone-accept":
            opened.add(milestone)
            continue
        if milestone not in opened:
            problems.append("%s:%d: milestone %d is accepted, and no earlier line opens it"
                            % (LOG, number, milestone))
        if event["log"] >= number:
            problems.append("%s:%d: the milestone-accept line names log %d, which is not "
                            "below its own line number %d" % (LOG, number, event["log"],
                                                              number))
    return problems


def _archive(folder, events):
    """d65 R5: one `migrate` line, the log's first; each file it names in `archive/` with
    that digest, and no other file there. A log with no `migrate` line has no check, unless
    it holds an `import` line (r1 N6) or `archive/` holds a file `show N` reads (s4a R10)."""
    at = [number for number, event in enumerate(events, 1) if event["event"] == MIGRATE]
    problems = []
    for number in at:
        if number != at[0]:
            problems.append("%s:%d: a second migrate line; the first is line %d"
                            % (LOG, number, at[0]))
        elif number != 1:
            problems.append("%s:%d: the migrate line is not the log's first" % (LOG, number))
    if not at:
        # r1 N6: an import line is the migrate line's; s4a R10: so is `archive/`
        imported = [n for n, event in enumerate(events, 1) if event["event"] == "import"]
        if imported:
            problems.append("%s:%d: an import line in a log with no migrate line"
                            % (LOG, imported[0]))
        else:
            # the import line's problem names the one missing line already; else a file
            # `show N` reads from `archive/`, where no other file there is the import's
            from . import format2  # format2 imports this module
            read = [name for name in (format2.LEDGER_NAME, format2.ANSWERED)
                    if os.path.isfile(os.path.join(folder, ARCHIVE, name))]
            if read:
                problems.append("%s/ holds %s, which show N reads, and %s holds no migrate "
                                "line" % (ARCHIVE, " and ".join(read), LOG))
        return problems
    named, place = events[at[0] - 1][ARCHIVE], os.path.join(folder, ARCHIVE)
    problems += _next(folder, events, at[0])
    try:
        listed = sorted(os.listdir(place)) if os.path.isdir(place) else []
    except OSError as exc:
        # s4a r1 N6: one problem, no traceback; no file in it can be checked
        problems.append("%s:%d: %s/ cannot be listed: %s"
                        % (LOG, at[0], ARCHIVE, exc.strerror or exc))
        return problems
    for name, digest in sorted(named.items()):
        path = os.path.join(place, name)
        if not os.path.isfile(path):
            problems.append("%s:%d: %s/%s is named by the migrate line and missing"
                            % (LOG, at[0], ARCHIVE, name))
            continue
        try:
            with open(path, "rb") as handle:
                found = "sha256:" + hashlib.sha256(handle.read()).hexdigest()
        except OSError as exc:
            # d66 r1 N8: one problem, no traceback
            problems.append("%s:%d: %s/%s cannot be read: %s"
                            % (LOG, at[0], ARCHIVE, name, exc.strerror or exc))
            continue
        if found != digest:
            problems.append("%s:%d: %s/%s differs from the digest the migrate line holds"
                            % (LOG, at[0], ARCHIVE, name))
    for name in listed:
        # r1 N7: a name that starts with `.` is a file manager's, no archive file
        if name not in named and not name.startswith("."):
            problems.append("%s:%d: %s/%s is a file the migrate line does not name"
                            % (LOG, at[0], ARCHIVE, name))
    return problems


def _next(folder, events, at):
    """s4a R6: the problem of a `migrate` line at `at` whose `next` is not above every
    number the archive holds, as `migrate --import` counts them, and every number an import
    line names; else none."""
    from . import format2, migrate, questions  # format2 imports this module
    archived, numbers, held = format2.archived_ledger(folder), [], []
    if archived is not None:
        parsed, on = archived[1], archived[3]
        numbers += [entry.number for entry in parsed.entries if entry.number is not None]
        for index, text in enumerate(parsed.legacy[1] if parsed.legacy else ()):
            match = migrate.NUMBERED.match(text)
            if match:
                held.append((match.group(1), format2.LEDGER_NAME, on[parsed.legacy[0] + index]))
    answered = format2.file_lines(os.path.join(folder, ARCHIVE, format2.ANSWERED))
    for index, text in enumerate(answered[1] if answered is not None else ()):
        match = questions.ANSWERED_LINE.match(text)
        if match:
            held.append((match.group(1), format2.ANSWERED, index))
    problems = []
    for digits, name, index in held:
        # s4a r1 B1: a number's length is read before `int`, as R7 reads a range's
        if len(digits) > LONG:
            problems.append("%s:%d: %s/%s:%d holds a number of %d digits, more than the %d "
                            "the lint compares" % (LOG, at, ARCHIVE, name, index + 1,
                                                   len(digits), LONG))
        else:
            numbers.append(int(digits))
    imported = [event["adr"] for event in events if event["event"] == "import"]
    high = max(numbers + imported, default=0)
    if events[at - 1]["next"] > high:
        return problems
    return problems + ["%s:%d: the migrate line's next %d is not above %d, a number %s"
                       % (LOG, at, events[at - 1]["next"], high,
                          "the archive holds" if high in numbers else "an import line names")]


def _order(problem):
    """`ADR N` problems by N, then `log.jsonl:L` problems by L, each then by text."""
    match = re.match(r"ADR ([0-9]+)", problem)
    if match:
        return (0, int(match.group(1)), problem)
    match = re.match(re.escape(LOG) + r":([0-9]+):", problem)
    return (1, int(match.group(1)) if match else 0, problem)
