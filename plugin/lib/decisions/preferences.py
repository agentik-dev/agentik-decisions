"""The preferences log, its fold, the generated file and its lint, as a library (d50).

A preference is one short paragraph of `PREFERENCES.md`: which of two reasonable choices
the owner prefers, why, where it applies and where it yields, under the identifier
`P<n>`. It guides a design and binds nothing. The file is generated from
`preferences/log.jsonl`, one JSON object per line and one line per event, so the log
holds every earlier wording and a hand edit of the file is found. No verb calls this
module yet; `append` is its one write.
"""

import collections
import datetime
import json
import os
import re

from .common import Refusal, read_text

__all__ = ["Unreadable", "Preference", "State", "KINDS", "read", "line", "append", "fold",
           "render", "PREAMBLE"]

KINDS = ("add", "reword", "reverse", "retire")
# The one order of a line's keys; `line` leaves an absent key out.
KEYS = ("event", "id", "kind", "date", "section", "title", "text", "replaces", "source")
# R2: what a line of each kind holds beside `id`, `date` and `source`, and which of the
# paragraph's parts it may change; a `reword` holds at least one of its three.
HOLDS = {"add": ("section", "title", "text"), "reword": (), "reverse": ("title", "text"),
         "retire": ()}
CHANGES = {"add": ("section", "title", "text"), "reword": ("section", "title", "text"),
           "reverse": ("title", "text"), "retire": ()}
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
IDENT = re.compile(r"P[1-9][0-9]*\Z")
BREAK = re.compile(r"[ \t]*(?:\r\n|\r|\n)\s*")
# The tool's own text under the heading, the design's three sentences on one line.
PREAMBLE = ("Guidance for design work, not rules. A design may depart from a paragraph below "
            "when its ADR names the paragraph in `departs-from` and gives the reason. What "
            "binds is in `DECISIONS.md`.")

# A paragraph in force; `revised` is the date of the last line that changed it.
Preference = collections.namedtuple("Preference", "id section title text replaces revised")
# The log folded: `live` {id: Preference}, `retired` a set of identifiers, `sections` the
# names in the order the log first names them, `revised` the last line's date or None.
State = collections.namedtuple("State", "live retired sections revised")


class Unreadable(Refusal):
    """A line of the log that is not a `prefer` object of a known kind; `lineno` from 1."""

    def __init__(self, path, lineno, why):
        Refusal.__init__(self, "%s:%d: %s" % (path, lineno, why))
        self.lineno = lineno


def read(path):
    """The events of the log at `path`, in file order; a missing file is no events."""
    if not os.path.exists(path):
        return []
    rows = read_text(path).split("\n")
    if rows and rows[-1] == "":
        rows.pop()
    events = []
    for lineno, row in enumerate(rows, 1):
        try:
            event = json.loads(row)
        except ValueError as exc:
            raise Unreadable(path, lineno, "not JSON: %s" % exc)
        if not isinstance(event, dict):
            raise Unreadable(path, lineno, "not a JSON object")
        if event.get("event") != "prefer":
            raise Unreadable(path, lineno, "the event is %r, not 'prefer'" % event.get("event"))
        if event.get("kind") not in KINDS:
            raise Unreadable(path, lineno, "the kind %r is none of %s"
                             % (event.get("kind"), ", ".join(KINDS)))
        events.append(event)
    return events


def line(event):
    """The one text of `event` as a log line, without its newline: the keys in KEYS order,
    an absent key left out, compact separators, non-ASCII kept."""
    unknown = sorted(set(event) - set(KEYS))
    if unknown:
        raise ValueError("a preferences line holds no key %s" % ", ".join(unknown))
    ordered = [(key, event[key]) for key in KEYS if key in event]
    return json.dumps(dict(ordered), ensure_ascii=False, separators=(",", ":"))


def _given(event, key):
    """True when `event` holds `key` as a string that is not blank."""
    value = event.get(key)
    return isinstance(value, str) and value.strip() != ""


def _dated(event):
    """True when `event`'s date is a calendar date written YYYY-MM-DD."""
    if not _given(event, "date") or not DATE.match(event["date"]):
        return False
    try:
        datetime.date(*(int(part) for part in event["date"].split("-")))
    except ValueError:
        return False
    return True


def _short(event):
    """The sentence naming what `event`, of a known kind, lacks of what R2 says it holds,
    or None."""
    kind = event["kind"]
    lacks = [key for key in ("id",) + HOLDS[kind] + ("source",) if not _given(event, key)]
    if not _dated(event):
        lacks.append("a date written YYYY-MM-DD")
    if kind == "reword" and not any(_given(event, key) for key in CHANGES[kind]):
        lacks.append("one of section, title and text")
    if not lacks:
        return None
    named = lacks[0] if len(lacks) == 1 else ", ".join(lacks[:-1]) + " and " + lacks[-1]
    return "This %s line lacks %s, which a line of its kind holds." % (kind, named)


class _Fold:
    """The log folded so far, one event at a time, so `check` and `lint` read each event
    against the state before it without folding the log again."""

    def __init__(self):
        self.live, self.retired, self.issued, self.sections = {}, set(), set(), []
        self.revised = None

    def apply(self, event):
        """Apply `event` when it can apply: an add of an identifier not yet issued, or a
        reword, reverse or retire of one in force. Any other event changes only `revised`.
        A part the event lacks is kept as it was; `check` refuses such a line."""
        self.revised = event.get("date")
        ident, kind = event.get("id"), event.get("kind")
        if not isinstance(ident, str) or not IDENT.match(ident) or kind not in KINDS:
            return
        if kind == "add":
            if ident in self.issued:
                return
            self.issued.add(ident)
            self.live[ident] = {"section": None, "title": "", "text": "",
                                "replaces": event["replaces"] if _given(event, "replaces")
                                else None}
        elif ident not in self.live:
            return
        elif kind == "retire":
            del self.live[ident]
            self.retired.add(ident)
            return
        paragraph = self.live[ident]
        paragraph.update((key, event[key]) for key in CHANGES[kind] if _given(event, key))
        paragraph["revised"] = event.get("date")
        if paragraph["section"] and paragraph["section"] not in self.sections:
            self.sections.append(paragraph["section"])

    def state(self):
        live = dict((ident, Preference(ident, p["section"], p["title"], p["text"],
                                       p["replaces"], p["revised"]))
                    for ident, p in self.live.items())
        return State(live, set(self.retired), list(self.sections), self.revised)


def _folded(events):
    acc = _Fold()
    for event in events:
        acc.apply(event)
    return acc


def fold(events):
    """The State of the log `events`. An event that cannot apply is passed over, as `lint`
    names it: a second add of an identifier, or a change to one not in force."""
    return _folded(events).state()


def _number(ident):
    return int(ident[1:])


def _one_line(text):
    return BREAK.sub(" ", text or "")


def _rendered(state):
    """The file of a log with at least one event, from its State."""
    out = ["---", "revised: %s" % (state.revised or ""), "---", "# Preferences", "", PREAMBLE]
    for section in state.sections:
        idents = sorted((ident for ident, p in state.live.items() if p.section == section),
                        key=_number)
        if not idents:
            continue
        out += ["", "## %s" % section]
        for ident in idents:
            p = state.live[ident]
            tail = " (in place of %s)" % p.replaces if p.replaces else ""
            out += ["", "**%s. %s%s.** %s" % (ident, _one_line(p.title), tail,
                                                _one_line(p.text))]
    return "\n".join(out) + "\n"


def render(events):
    """The whole of PREFERENCES.md as the log `events` renders it; no events, no text.
    Sections come in `fold`'s order, one with no paragraph in force is not written, and the
    paragraphs of a section come by the number of their identifier, each on one line."""
    if not events:
        return ""
    return _rendered(fold(events))


def append(path, event):
    """Append `event`'s line and a newline to the log at `path`."""
    text = line(event) + "\n"
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(text)
