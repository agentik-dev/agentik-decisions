"""`agentik decisions release FILE` (packet b2-release): each ADR of a format-2 ledger whose
decision holds operations is put in prose, its text from FILE or, for an imported ADR, from
its entry in `decisions/archive/`; its `## Coverage` section is removed; one release line per
ADR carries the status the fold read before. FILE's keys are documented in
`design/release.md`.

It runs after `agentik spec adopt` has taken the ledger's statements; that order is the
operator's, and this module reads no file of agentik-spec.
"""

import json
import re

from . import adr, adrlog, format2, ledger, migrate
from .common import Refusal

__all__ = ["SCHEMA", "VERB", "load", "plan", "rewritten", "cmd_release"]

# R1: FILE's `schema`; a new key keeps version 1, a renamed or removed key takes version 2
SCHEMA = "agentik.decisions.release/1"
VERB = "release"
NUMBER = re.compile(r"^[1-9][0-9]*\Z")
# R1: the characters a text holds besides a line feed and a tab: none of C0, DEL, NEL or a
# Unicode line or paragraph separator
CONTROL = re.compile("[\x00-\x08\x0b-\x1f\x7f\x85  ]")
FROM_FILE, FROM_ARCHIVE = "file", "archive"


def load(target):
    """R1: (source, {N: text}) of FILE at `target`, or a Refusal that writes nothing."""
    name = format2.display(target)
    try:
        with open(target, "rb") as handle:
            raw = handle.read()
    except OSError as exc:
        raise Refusal("%s: cannot read %s (%s); nothing written"
                      % (VERB, name, exc.strerror or exc))
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        data = None
    if not isinstance(data, dict):
        raise Refusal("%s: %s is not a JSON object; nothing written" % (VERB, name))
    if data.get("schema") != SCHEMA:
        raise Refusal("%s: %s has the schema %s, and release reads %s; nothing written"
                      % (VERB, name, json.dumps(data.get("schema")), SCHEMA))
    source = data.get("source")
    source = " ".join(source.split()) if isinstance(source, str) else ""
    if not source:
        raise Refusal("%s: %s names no source, who accepted its texts; nothing written"
                      % (VERB, name))
    texts = data.get("prose")
    if not isinstance(texts, dict) or not all(
            NUMBER.match(key) and isinstance(value, str) for key, value in texts.items()):
        raise Refusal("%s: the prose of %s is an object of ADR numbers and texts; nothing "
                      "written" % (VERB, name))
    return source, {int(key): value for key, value in texts.items()}


def archived(folder):
    """R1: {N: text} of each entry in force of the ledger in `archive/`, as `migrate` reads
    it: the entry without its number, its bold title and its closing parenthesis of date and
    source. Empty where the archive holds no ledger."""
    found = format2.archived_ledger(folder)
    texts = {}
    for entry in found[1].entries if found is not None else ():
        if entry.number is not None and entry.section == ledger.IN_FORCE:
            texts.setdefault(entry.number, migrate.paragraph(entry)[0])
    return texts


def normal(text):
    """`text` as a decision in prose holds it: each line without its trailing blanks, and
    no blank line before the first line or after the last."""
    return "\n".join(line.rstrip(" \t") for line in text.split("\n")).strip("\n")


def refusals_of(number, text):
    """R1: why `text` cannot be ADR `number`'s decision in prose, as `accept` refuses one:
    an empty text, a line that starts `#`, a line in the form of an operation, or a control
    character. One sentence each; empty when it can."""
    if not text.strip():
        return ["ADR %d's text is empty." % number]
    if CONTROL.search(text):
        return ["ADR %d's text holds a control character." % number]
    found = []
    lines = text.split("\n")
    heading = next((line for line in lines if line.startswith("#")), None)
    if heading is not None:
        found.append("ADR %d's text holds the line `%s`, which starts `#`; a decision in "
                     "prose holds no heading line." % (number, heading))
    operation = next((line for line in lines if adr.OPERATION_FORM.match(line)), None)
    if operation is not None:
        found.append("ADR %d's text holds the line `%s`, which is in the form of an "
                     "operation; a decision in prose holds none." % (number, operation))
    return found


def rewritten(old, text):
    """R2: the file `old` with `text` as its `## Decision` and no `## Coverage` section;
    every other byte kept."""
    lines = adr._lines(old)
    heads, fenced = {}, False
    for index, line in enumerate(lines):
        bare = adr._bare(line)
        if adr.CODE_FENCE.match(bare):
            fenced = not fenced
            continue
        match = None if fenced else adr.HEADING.match(bare)
        if match:
            heads.setdefault(match.group(1), index)
    decision, after = heads["Decision"], heads["Consequences"]
    tail = lines[after:heads.get(adr.COVERAGE, len(lines))]
    return "".join(lines[:decision + 1]) + text + "\n\n" + "".join(tail)


def plan(folder, state, given, target):
    """R1: [(N, status, text, origin, new file text)] of each ADR of `state` whose decision
    holds operations, by number, its text from `given` or, for an imported ADR, from the
    archive; or a Refusal naming every fault, which writes nothing."""
    if state.released:
        number, (line, _event) = min(state.released.items(), key=lambda item: item[1][0])
        raise Refusal("%s: %s:%d releases ADR %d already, and a ledger is released once; "
                      "nothing written" % (VERB, adrlog.LOG, line, number))
    refusals = []
    for number in sorted(given):
        if number not in state.adrs:
            refusals.append("%s names ADR %d, which no ADR file of the folder holds."
                            % (format2.display(target), number))
        elif state.adrs[number].prose is not None:
            refusals.append("%s names ADR %d, whose decision is in prose already."
                            % (format2.display(target), number))
    imported = {event["adr"] for _line, event in adrlog.adr_events(state.events)
                if event["event"] == "import"}
    archive = archived(folder) if imported else {}
    items = []
    for number, parsed in sorted(state.adrs.items()):
        if parsed.prose is not None:
            continue
        if number in given:
            text, origin = given[number], FROM_FILE
        elif archive.get(number, "").strip() and number in imported:
            text, origin = archive[number], FROM_ARCHIVE
        else:
            refusals.append("ADR %d holds operations, and %s gives no text for it%s."
                            % (number, format2.display(target),
                               ", nor does its archive entry" if number in imported else ""))
            continue
        found = refusals_of(number, text)
        if found:
            refusals += found
            continue
        text = normal(text)
        new = rewritten(state_text(folder, number), text)
        try:
            parsed_new = adr.parse(new)
        except adr.Malformed as exc:
            parsed_new, why = None, str(exc)
        if parsed_new is None or parsed_new.prose != text:
            refusals.append("ADR %d's text does not read back as its decision%s."
                            % (number, " (%s)" % why if parsed_new is None else ""))
            continue
        items.append((number, state.status(number), text, origin, new))
    if refusals:
        raise Refusal("%s: %s Nothing written." % (VERB, " ".join(refusals)))
    return items


def state_text(folder, number):
    """The text of ADR `number`'s file in `folder`, as `adrlog` reads it."""
    return next(data.decode("utf-8") for _name, data, parsed in adrlog._files(folder)
                if getattr(parsed, "number", None) == number)


def origin_said(origin, target):
    return "its entry in %s/%s" % (adrlog.ARCHIVE, format2.LEDGER_NAME) \
        if origin == FROM_ARCHIVE else format2.display(target)


def cmd_release(args, path, out, err):
    """R1: FILE read and checked against a ledger whose lint is clean; each ADR's number,
    status and the source of its text printed."""
    folder = format2.folder_of(path)
    format2._sound(path, VERB)
    source, given = load(args.file)
    state = format2._read(folder, VERB)
    items = plan(folder, state, given, args.file)
    del source
    for number, status, _text, origin, _new in items:
        out.write("%s: ADR %d, %s, its text from %s\n"
                  % (VERB, number, status, origin_said(origin, args.file)))
    return 0
