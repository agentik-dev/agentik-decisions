"""`agentik decisions release FILE` (packet b2-release): each ADR of a format-2 ledger whose
decision holds operations is put in prose, its text from FILE or, for an imported ADR, from
its entry in `decisions/archive/`; its `## Coverage` section is removed; one release line per
ADR carries the status the fold read before. FILE's keys are documented in
`design/release.md`.

It runs after `agentik spec adopt` has taken the ledger's statements. s4f7: before any write,
and under `--preview` alike, `held` asks `agentik spec statements --json` whether the store
holds each statement the release removes, and the release refuses where it does not; this
module reads no file of agentik-spec.
"""

import json
import os
import re
import shutil
import subprocess

from . import adr, adrlog, common, format2, ledger, migrate
from .common import Refusal, commit_texts, line_end, read_text

__all__ = ["SCHEMA", "VERB", "load", "plan", "rewritten", "measured", "cmd_release",
           "released_at", "refuse_statements", "refuse_moved", "refuse_convert", "held"]

# R1: FILE's `schema`; a new key keeps version 1, a renamed or removed key takes version 2
SCHEMA = "agentik.decisions.release/1"
VERB = "release"
NUMBER = re.compile(r"^[1-9][0-9]*\Z")
# R1: the characters a text holds besides a line feed and a tab: none of C0, DEL, NEL or a
# Unicode line or paragraph separator
CONTROL = re.compile("[\x00-\x08\x0b-\x1f\x7f\x85  ]")
# stage B fix 1 (N4): the characters FILE's `source` holds none of: C0 and DEL, but a tab,
# a line feed and a carriage return, blanks that join into one space
SOURCE_CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
FROM_FILE, FROM_ARCHIVE = "file", "archive"
# s4f7 R2: the schema of `agentik spec statements --json`, which `held` reads
SPEC_SCHEMA = "agentik.spec.statements/1"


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
    if isinstance(source, str) and SOURCE_CONTROL.search(source):
        # stage B fix 1 (N4): the source is written to each release line as it is given
        raise Refusal("%s: the source of %s holds a control character; nothing written"
                      % (VERB, name))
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
    """R1: why `text` cannot be ADR `number`'s decision in prose: an empty text or a control
    character; then each text `accept` refuses in a decision in prose
    (`adrlog.prose_text_refusals`), and a line in the form of an operation. One sentence
    each; empty when it can."""
    if not text.strip():
        return ["ADR %d's text is empty." % number]
    if CONTROL.search(text):
        return ["ADR %d's text holds a control character." % number]
    # stage B fix 1 (B2): `accept`'s own check of a decision in prose, its placeholder line
    # and a heading line among it
    found = adrlog.prose_text_refusals(number, normal(text))
    lines = text.split("\n")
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
    # s4f4 R2: the file ends with one newline, also where the coverage section it drops
    # followed a blank line
    return ("".join(lines[:decision + 1]) + text + "\n\n" + "".join(tail)).rstrip(
        "\r\n") + "\n"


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
        old = state_text(folder, number)
        new = rewritten(old, text)
        if line_end(old.encode("utf-8")) == "\r\n":
            # stage B fix 1 (B3): as `commit_texts` writes it, every line end in CRLF where
            # the file's first line ends so, so the line's digest is the written bytes'
            new = re.sub(r"\r?\n", "\r\n", new)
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


def measured(path, text, before, after):
    """R2, R4: [(target, bytes, bytes after, ceiling, kind, tree)] of each block file beside
    the ledger at `path`, as `render` writes it, and, `tree` true, of the tree's file where
    the ledger holds the tree's area: what it loads, rendered from the fold `before` and
    from `after`, beside the ceiling of its kind."""
    from . import render, tree  # render imports format2; read late, as format2 does
    then, now = format2.View(text, before), format2.View(text, after)
    found = []
    for dest in (os.path.join(os.path.dirname(os.path.abspath(path)), render.TARGET),
                 render.companion_agents(path)):
        if dest is None or not os.path.isfile(dest) or render.is_ledger(dest, path):
            continue
        old = read_text(dest)
        if not render.holds_markers(old):
            continue
        texts = [render.apply(old, render.block(view, path, dest), format2.display(dest))
                 for view in (then, now)]
        figure, kind = tree.ceiling_for(dest, now, False)
        found.append((dest,) + tuple(tree.loaded_bytes(dest, t) for t in texts)
                     + (figure, kind, False))
    named = format2.TREE_SESSION.casefold()
    if any(area.name.casefold() == named for area in now.areas):
        dest, new = render.tree_file(now, path)
        old = render.tree_file(then, path)[1] if any(
            area.name.casefold() == named for area in then.areas) else ""
        figure, kind = tree.ceiling_for(dest, now, True)
        found.append((dest, tree.loaded_bytes(dest, old) if old else 0,
                      tree.loaded_bytes(dest, new), figure, kind, True))
    return found


def size_line(dest, before, after, figure, kind, _tree=False):
    """R2: one file's bytes before and after the release beside its ceiling; R4: and by how
    much it would pass it."""
    return ("%s: %s loads %s B now and %s B after the release; the ceiling for %s is %s B%s\n"
            % (VERB, format2.display(dest), "{:,}".format(before), "{:,}".format(after), kind,
               "{:,}".format(figure), "; over by {:,} B".format(after - figure)
               if passes(before, after, figure) else ""))


def passes(before, after, figure):
    """R4: True when the release takes a file past its ceiling: it loads more than the
    ceiling after the release, and more than it loads now."""
    return after > figure and after > before


def over(sizes):
    """R4: a Refusal naming each file the release would take past its ceiling, its bytes
    and its ceiling; None when there is none."""
    found = ["%s would load %s B after the release, past the ceiling of %s B for %s"
             % (format2.display(dest), "{:,}".format(after), "{:,}".format(figure), kind)
             for dest, before, after, figure, kind, _tree in sizes
             if passes(before, after, figure)]
    if found:
        return Refusal("%s: %s; nothing written" % (VERB, "; ".join(found)))
    return None


def released_at(path):
    """R5, R6: the line number of the first release line of the ledger at `path`, or None
    where its log holds none or cannot be read, which the verb's own read then reports."""
    try:
        events = adrlog.read(os.path.join(format2.folder_of(path), adrlog.LOG))
    except adrlog.Unreadable:
        return None
    found = [line for line, _event in adrlog.released(events).values()]
    return min(found) if found else None


def refuse_statements(path, verb):
    """R5: a Refusal of `new --statement` or `--retires` in a released ledger, which names
    `agentik spec propose`; nothing where the ledger holds no release line."""
    line = released_at(path)
    if line is not None:
        raise Refusal("%s: --statement and --retires draft an ADR with operations, and this "
                      "ledger was released at %s:%d, so it holds no statement; write the "
                      "statement with `agentik spec propose`; nothing written"
                      % (verb, adrlog.LOG, line))


def refuse_convert(path, verb):
    """Stage B fix 1 (B4): a Refusal of `convert` in a released ledger, since a conversion
    writes statements; it names `agentik spec propose`. Nothing where the ledger holds no
    release line."""
    line = released_at(path)
    if line is not None:
        raise Refusal("%s: a conversion writes statements, and this ledger was released at "
                      "%s:%d, so it holds no statement; write the statement with `agentik "
                      "spec propose`; nothing written" % (verb, adrlog.LOG, line))


# R6: the agentik-spec command that holds a released ledger's statements, by verb
SPEC_VERBS = {"trace": "agentik spec trace", "milestone": "agentik spec milestone",
              "statements": "agentik spec statements"}  # s4f6 R3


def refuse_moved(path, verb):
    """R6: a Refusal of `trace`, `milestone` or (s4f6 R3) `statements --export` in a
    released ledger, which names the agentik-spec command that holds its statements and
    runs neither tool; nothing where the ledger holds no release line."""
    line = released_at(path)
    if line is not None:
        raise Refusal("%s: this ledger was released at %s:%d, so it holds no statement; "
                      "`%s` reads its statements and milestones; nothing written"
                      % (verb, adrlog.LOG, line, SPEC_VERBS[verb]))


def id_key(ident):
    return tuple(int(part) for part in ident.split("."))


def held(path, state, after):
    """s4f7 R1 to R3: None where agentik-spec's store holds each statement in force in
    `state` that `after` no longer holds, with the ledger's text; else a Refusal, nothing
    written. The store is read by `agentik spec statements --json --repo TOP`, under the
    tool's git timeout; a release that removes no statement runs no command."""
    leaving = sorted((ident for ident in state.live if ident not in after.live), key=id_key)
    if not leaving:
        return None
    folder = os.path.dirname(os.path.abspath(path))
    top = common.git_top(folder) or folder
    argv = ["agentik", "spec", "statements", "--json", "--repo", top]
    said = "`%s`" % " ".join(argv)
    after_said = ("; the release removes %d statement%s from the live view, and agentik-spec "
                  "must hold each first; nothing written"
                  % (len(leaving), "" if len(leaving) == 1 else "s"))
    found = shutil.which("agentik")
    if found is None:
        raise Refusal("%s: %s cannot run: agentik is not on PATH%s" % (VERB, said, after_said))
    timeout = common.GIT_TIMEOUT
    try:
        code, text, _err = common.bounded_err([found] + argv[1:], timeout,
                                              stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise Refusal("%s: %s did not finish within %d s%s" % (VERB, said, timeout, after_said))
    except OSError as exc:
        raise Refusal("%s: %s cannot run (%s)%s"
                      % (VERB, said, exc.strerror or exc, after_said))
    if code != 0:
        raise Refusal("%s: %s exited %d%s" % (VERB, said, code, after_said))
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise Refusal("%s: %s printed no JSON object%s" % (VERB, said, after_said))
    if data.get("schema") != SPEC_SCHEMA:
        raise Refusal("%s: %s printed the `schema` %s, and release reads %s%s"
                      % (VERB, said, json.dumps(data.get("schema")), SPEC_SCHEMA, after_said))
    if data.get("ok") is not True:
        raise Refusal("%s: %s printed `ok` %s, not true%s"
                      % (VERB, said, json.dumps(data.get("ok")), after_said))
    rows = data.get("statements")
    if not isinstance(rows, list) or not all(
            isinstance(row, dict) and isinstance(row.get("id"), str)
            and isinstance(row.get("text"), str) for row in rows):
        raise Refusal("%s: %s printed `statements` that is not a list of objects, each with "
                      "an `id` and a `text`%s" % (VERB, said, after_said))
    store = {row["id"]: row["text"] for row in rows}
    wrong = [ident for ident in leaving if store.get(ident) != state.live[ident][0]]
    if not wrong:
        return None
    first = wrong[0]
    raise Refusal("%s: %d of the %d statements this release removes from the live view %s "
                  "not in agentik-spec's store as the ledger holds them; the first, %s, %s; "
                  "`agentik spec adopt` puts the ledger's statements in the store; nothing "
                  "written" % (VERB, len(wrong), len(leaving), "is" if len(wrong) == 1
                               else "are", first, "is absent there" if first not in store
                               else "is there with other text"))


def cmd_release(args, path, out, err):
    """R2: under the write lock, in the main working tree only, all or none: each ADR's file
    with its decision in prose and no coverage section, one release line per ADR in number
    order, then `DECISIONS.md` and the block rendered. `--preview` prints each ADR's number,
    status and the source of its text, and each block's bytes before and after beside its
    ceiling, and writes nothing. s4f8 R1: `--preview` resolves the records folder as the
    write's lock does, and refuses alike where it cannot, without taking the lock."""
    if args.preview:
        common.records_of(os.path.dirname(os.path.abspath(path)), VERB, write=True)
        return _release(args, path, out, err)
    format2.main_tree_only(path, VERB)
    with format2._lock(path, VERB, err):
        return _release(args, path, out, err)


def _release(args, path, out, err):
    from .ask import today
    from .render import gate_said
    folder = format2.folder_of(path)
    format2._sound(path, VERB)
    source, given = load(args.file)
    state = format2._read(folder, VERB)
    items = plan(folder, state, given, args.file)
    if not items:
        # s4f8 R4: one line, no write, and no command of the store check
        out.write("%s: no ADR holds operations, so there is nothing to release; nothing "
                  "written\n" % VERB)
        return 0
    date, adrs, events = today(), dict(state.adrs), []
    # s4f8 R3: the text of an ADR from the archive names the archive file as its source,
    # relative to the ledger's folder
    archive = format2._named(folder, os.path.join(folder, adrlog.ARCHIVE, format2.LEDGER_NAME))
    for number, status, _text, origin, new in items:
        adrs[number] = adr.parse(new)
        events.append({"event": VERB, "adr": number, "date": date,
                       "digest": adr.digest(new), "status": status,
                       "source": archive.replace(os.sep, "/") if origin == FROM_ARCHIVE
                       else source})
    after = adrlog._fold(adrs, state.events + events)
    text = read_text(path)
    sizes = measured(path, text, state, after)
    if not args.preview:
        refused = over(sizes)
        if refused is not None:
            raise refused
    held(path, state, after)  # s4f7 R1: before any write, and under --preview alike
    if args.preview:
        for number, status, _text, origin, _new in items:
            out.write("%s: ADR %d, %s, its text from %s\n"
                      % (VERB, number, status, origin_said(origin, args.file)))
        out.writelines(size_line(*each) for each in sizes)
        out.write("%s: --preview wrote nothing\n" % VERB)
        return 0
    names = {parsed.number: name for name, _data, parsed in adrlog._files(folder)}
    texts = [(os.path.join(folder, names[number]), new) for number, _s, _t, _o, new in items]
    texts.append(format2._log_text(folder, events))
    staged = format2._stage(path, text, after, VERB)
    commit_texts(texts + [(dest, new) for dest, _old, new in staged])
    format2._said(out, VERB, path, staged)
    out.write("Released: %s; %d statement%s left the live view.\n"
              % (", ".join("ADR %d" % item[0] for item in items), len(state.live),
                 "" if len(state.live) == 1 else "s"))
    for dest, before, now, _figure, _kind, tree in sizes:
        if tree and before != now:
            out.write("%s: the tree's file %s changes; `agentik decisions render --scope "
                      "tree` writes it\n" % (VERB, format2.display(dest)))
    gate_said(out, VERB, format2.list_gates(path, err, VERB))
    return 0
