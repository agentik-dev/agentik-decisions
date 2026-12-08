"""The decision log of format 2 (design d44 section 4): `decisions/log.jsonl`, one JSON
object per event, beside the ADR files it accepts or rejects.

`read`, `line` and `append` are the log's one reader and one writer. A library: `append`
is its only write.
"""

import json
import os
import re

from . import adr
from .common import read_text

__all__ = ["Unreadable", "State", "LOG", "EVENTS", "ORDER", "read", "line", "append", "record",
           "fold", "resolve", "check_accept"]

LOG = "log.jsonl"
EVENTS = ("accept", "reject")
# R5: a line's keys in this order; any other key follows them, sorted.
ORDER = ("event", "adr", "date", "digest", "adds", "retires", "source")
# R6: the ADR files of a folder, `[0-9]*.md` directly in it.
ADR_FILE = re.compile(r"^[0-9][^/]*\.md$")
WHOLE_ADR = re.compile(r"^[1-9][0-9]*$")


class Unreadable(ValueError):
    """A log line that is not an event this library knows: `line` is 1-based."""

    def __init__(self, path, line, message):
        self.path, self.line, self.message = path, line, message
        super().__init__("%s:%d: %s" % (path, line, message))


def read(path):
    """The events of the log at `path`, in file order; a missing file is none. A blank
    line, a line that is not a JSON object, or one whose `event` is unknown is
    `Unreadable`, so an event's index plus one is its line number."""
    if not os.path.exists(path):
        return []
    events = []
    for number, raw in enumerate(read_text(path).splitlines(), 1):
        events.append(_event(path, number, raw))
    return events


def _event(path, number, raw):
    if not raw.strip():
        raise Unreadable(path, number, "a blank line")
    try:
        event = json.loads(raw)
    except ValueError as exc:
        raise Unreadable(path, number, "not JSON (%s)" % exc)
    if not isinstance(event, dict):
        raise Unreadable(path, number, "not a JSON object")
    if event.get("event") not in EVENTS:
        raise Unreadable(path, number, "the event %r is not one of %s"
                         % (event.get("event"), ", ".join(EVENTS)))
    number_of = event.get("adr")
    if isinstance(number_of, bool) or not isinstance(number_of, int) or number_of < 1:
        raise Unreadable(path, number, "adr must be an integer from 1, not %r" % (number_of,))
    if not isinstance(event.get("digest"), str) or not event["digest"].startswith("sha256:"):
        raise Unreadable(path, number, "an %s line needs a `sha256:` digest" % event["event"])
    for key in ("adds", "retires"):
        value = event.get(key, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise Unreadable(path, number, "%s must be a list of statement identifiers" % key)
    return event


def line(event):
    """The one text of `event` as a log line: keys in `ORDER`, then any other key sorted,
    compact separators, non-ASCII kept, no newline."""
    keys = [key for key in ORDER if key in event]
    keys += sorted(key for key in event if key not in ORDER)
    return json.dumps({key: event[key] for key in keys}, ensure_ascii=False,
                      separators=(",", ":"))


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
    whatever the kind: the kind is read from the file. A reject line lists neither."""
    if kind not in EVENTS:
        raise ValueError("the event %r is not one of %s" % (kind, ", ".join(EVENTS)))
    event = {"event": kind, "adr": parsed.number, "date": date, "digest": adr.digest(text)}
    if kind == "accept":
        event["adds"] = list(parsed.adds)
        event["retires"] = list(parsed.removes)
    if source is not None:
        event["source"] = source
    return event


class State:
    """The fold of one decisions folder (R6).

    `adrs` {N: Adr} of every ADR file directly in the folder; `events` the log's events in
    file order and `logged` {N: [(line, event)]}; `live` {id: (sentence, N, area)} of the
    statements in force; `removed` {id: (kind, adding_id_or_None, removing_N)};
    `reworded` {old_id: {new_id}}."""

    def __init__(self, adrs, events, live, removed, reworded):
        self.adrs, self.events = adrs, events
        self.live, self.removed, self.reworded = live, removed, reworded
        self.logged = {}
        for number, event in enumerate(events, 1):
            self.logged.setdefault(event["adr"], []).append((number, event))

    def status(self, number):
        """`rejected` from a reject line; `superseded` when ADR `number` added a statement
        and none is in force; else `accepted`. KeyError when the log never names it."""
        kinds = {event["event"] for _, event in self.logged[number]}
        if "reject" in kinds:
            return "rejected"
        parsed = self.adrs.get(number)
        if parsed is not None and parsed.adds and not any(i in self.live for i in parsed.adds):
            return "superseded"
        return "accepted"


def fold(folder):
    """The `State` of `folder`: its `log.jsonl` and each `[0-9]*.md` directly in it, never
    `proposed/` or `archive/`. Only an ADR with an accept line and no reject line counts.
    `Unreadable` for the log and `adr.Malformed` for a file are raised; two files of one
    number keep the first by name, and a statement removed twice keeps the removal of the
    lowest ADR number, so the result never depends on the order of files or lines; `lint`
    names each of these faults."""
    events = read(os.path.join(folder, LOG))
    adrs = {}
    for name, _text, parsed in _files(folder):
        if isinstance(parsed, adr.Malformed):
            raise parsed
        adrs.setdefault(parsed.number, parsed)
    return _fold(adrs, events)


def _files(folder):
    """(name, text, Adr or Malformed) of each ADR file directly in `folder`, by name."""
    found = []
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if not ADR_FILE.match(name) or not os.path.isfile(path):
            continue
        text = read_text(path)
        try:
            parsed = adr.parse(text)
        except adr.Malformed as exc:
            parsed = exc.at(name)
        found.append((name, text, parsed))
    return found


def _fold(adrs, events):
    """The `State` of the parsed `adrs` and the log's `events`."""
    verdicts = {}
    for event in events:
        verdicts.setdefault(event["adr"], set()).add(event["event"])
    accepted = sorted(n for n, kinds in verdicts.items()
                      if n in adrs and "accept" in kinds and "reject" not in kinds)
    added, removals = {}, {}
    for number in accepted:
        parsed = adrs[number]
        for ident, sentence in parsed.adds.items():
            added[ident] = (sentence, number, parsed.area)
        for old, (kind, by) in parsed.removes.items():
            removals.setdefault(old, []).append((number, kind, by))
    removed, reworded = {}, {}
    for old, items in removals.items():
        number, kind, by = min(items, key=lambda item: item[0])
        removed[old] = (kind, by, number)
        if kind == "rewords":
            reworded.setdefault(old, set()).add(by)
    live = {ident: value for ident, value in added.items() if ident not in removed}
    return State(adrs, events, live, removed, reworded)


def resolve(ident, state):
    """The statements in force that a citation `ident` stands for (R7): `N.K` is itself
    while in force, the statements that reworded it, followed to the end, and nothing once
    replaced or retired; `N` (str or int) is the union over every statement ADR N added."""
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


def check_accept(state, parsed, rules=None):
    """Why ADR `parsed` cannot be accepted onto `state` (R8), one sentence each, empty when
    it can. An ADR the log names already gets that refusal alone, since its removals are in
    `state` already. `rules` is `vocab.load_vocabulary`'s result, for `adr.precise`."""
    number = parsed.number
    if number in state.logged:
        return ["ADR %d is in the log already." % number]
    refusals = []
    for old in parsed.removes:
        if old.split(".")[0] == str(number):
            refusals.append("ADR %d removes its own statement %s." % (number, old))
        elif old not in state.live:
            refusals.append("ADR %d removes %s, which is not in force." % (number, old))
    for ident, sentence in parsed.adds.items():
        refused = adr.precise(sentence, rules)[0]
        if refused:
            refusals.append("Statement %s is refused: %s." % (ident, "; ".join(refused)))
    if not parsed.adds and not parsed.removes:
        refusals.append("ADR %d adds no statement and removes none." % number)
    return refusals
