"""The decision log of format 2 (design d44 section 4): `decisions/log.jsonl`, one JSON
object per event, beside the ADR files it accepts or rejects.

`read`, `line` and `append` are the log's one reader and one writer. A library: `append`
is its only write.
"""

import json
import os

from . import adr
from .common import read_text

__all__ = ["Unreadable", "LOG", "EVENTS", "ORDER", "read", "line", "append", "record"]

LOG = "log.jsonl"
EVENTS = ("accept", "reject")
# R5: a line's keys in this order; any other key follows them, sorted.
ORDER = ("event", "adr", "date", "digest", "adds", "retires", "source")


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
