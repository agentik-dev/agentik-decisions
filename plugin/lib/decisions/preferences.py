"""The preferences log, its fold, the generated file and its lint, as a library (d50).

A preference is one short paragraph of `PREFERENCES.md`: which of two reasonable choices
the owner prefers, why, where it applies and where it yields, under the identifier
`P<n>`. It guides a design and binds nothing. The file is generated from
`preferences/log.jsonl`, one JSON object per line and one line per event, so the log
holds every earlier wording and a hand edit of the file is found. No verb calls this
module yet; `append` is its one write.
"""

import datetime
import json
import os
import re

from .common import Refusal, read_text

__all__ = ["Unreadable", "KINDS", "read", "line", "append"]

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


def append(path, event):
    """Append `event`'s line and a newline to the log at `path`."""
    text = line(event) + "\n"
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(text)
