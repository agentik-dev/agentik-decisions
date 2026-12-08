"""d55: `prefer` and `prefs` on a format-2 ledger, and I6 in `render` (design d44 section 5).

    prefer add --section S --title T --text X [--replaces user:P<n>|tree:P<n>] --source S
    prefer reword P<n> [--section S] [--title T] [--text X] --source S
    prefer reverse P<n> --title T --text X --source S
    prefer retire P<n> --source S
    prefs [P<n>...] [--lint]

`PREFERENCES.md` and its log `preferences/log.jsonl` are in the folder of the question
file, which for a repo that keeps its records outside its clone is the records folder.
`prefer` builds one event, refuses it as `preferences.check` does, and writes the log, one
line longer, and the file rendered from it by one `commit_texts` under the lock `new`
holds; with `--preview` it prints the line, the checklist, each warning and the file's
diff, and writes nothing. `prefer` issues the identifier of an `add`.
"""

import difflib
import os

from . import ask, preferences
from .common import Refusal, commit_texts, held, read_text, records_of
from .format2_questions import _records
from .ledger import display

__all__ = ["cmd_prefer", "cmd_prefs", "problems", "stale", "NAME", "LOG", "NO_LOG"]

NAME = "PREFERENCES.md"
LOG = os.path.join("preferences", "log.jsonl")
NONE = "prefs: no preferences beside this ledger"
NONE_IN_FORCE = "prefs: no preference in force beside this ledger"
# R5: a file with no log is one problem
NO_LOG = ("PREFERENCES.md: no preferences/log.jsonl beside it; the file is generated from "
          "that log")
# R2: the flags each kind takes beside --source and --preview
FLAGS = ("section", "title", "text", "replaces")
# R3: the four parts of a paragraph, printed beside every draft but a retirement's
CHECKLIST = ("A preference holds:\n"
             "  1. the choice, as \"X even over Y\", where Y is what a reasonable designer "
             "would pick\n"
             "  2. the reason\n"
             "  3. where it applies\n"
             "  4. where it yields, as a concrete case\n")
TAKES = {"add": ("section", "title", "text", "replaces"), "reword": ("section", "title", "text"),
         "reverse": ("title", "text"), "retire": ()}


def paths(home):
    """(PREFERENCES.md, its log) in the folder `home`."""
    return os.path.join(home, NAME), os.path.join(home, LOG)


def events_of(log, verb, tail="; nothing written"):
    """The events of the log at `log`, none where it is missing; a line that cannot be read
    is a Refusal naming the log and the line's number."""
    try:
        return preferences.read(log)
    except preferences.Unreadable as exc:
        raise Refusal("%s: %s%s" % (verb, exc, tail))


def home_of(path, verb):
    """The folder of the question file for a read, or None where the records are unset."""
    return records_of(os.path.dirname(os.path.abspath(path)), verb)


def _sound(events, verb):
    """R2: a Refusal when the log holds an event `check` would have refused."""
    problems = preferences.lint(preferences.render(events), events)
    if problems:
        raise Refusal("%s: %s Fix the log first; nothing written" % (verb, " ".join(problems)))


def _flag(name):
    return "--" + name


def event_of(args, events):
    """R2: the event of `prefer`'s arguments against the log `events`, dated today; a
    Refusal for a flag its kind does not take, an empty value or a missing identifier.
    What `preferences.check` refuses is left to it."""
    kind = args.kind
    given = dict((key, getattr(args, key)) for key in FLAGS if getattr(args, key) is not None)
    if args.source is not None:
        given["source"] = args.source
    empty = [_flag(key) for key, value in sorted(given.items()) if not value.strip()]
    if empty or args.source is None:
        raise Refusal("prefer: %s names it, and it is empty; nothing written"
                      % ", ".join(empty or ["--source"]))
    extra = [_flag(key) for key in FLAGS if key in given and key not in TAKES[kind]]
    if extra:
        raise Refusal("prefer %s takes no %s; nothing written" % (kind, ", ".join(extra)))
    if "title" in given and given["title"].rstrip().endswith("."):
        # review r1 N4: `**P5. Ends here..**` otherwise
        raise Refusal("prefer: a title takes no closing full stop, since the render adds it; "
                      "nothing written")
    if kind == "add":
        if args.ident is not None:
            raise Refusal("prefer add issues the identifier itself, and %s names one; nothing "
                          "written" % args.ident)
        ident = preferences.next_id(events)
    elif args.ident is None:
        raise Refusal("prefer %s names the preference it changes, P<n>; nothing written" % kind)
    else:
        ident = args.ident
    event = {"event": "prefer", "id": ident, "kind": kind, "date": ask.today()}
    event.update(given)
    return event


def _title(events, ident):
    """The title of `ident` as the log `events` last gave it, on one line."""
    title = ""
    for event in events:
        if event.get("id") == ident and isinstance(event.get("title"), str) \
                and event["title"].strip():
            title = event["title"]
    return " ".join(title.split())


def _built(args, log):
    """(events, event, warnings) of `prefer`'s arguments against the log at `log`, or a
    Refusal: the log's own first, then the event's, each sentence."""
    events = events_of(log, "prefer")
    _sound(events, "prefer")
    event = event_of(args, events)
    refusals, warnings = preferences.check(events, event)
    if refusals:
        raise Refusal("prefer: %s Nothing written." % " ".join(refusals))
    return events, event, warnings


def preview(out, target, events, event, warnings):
    """R3: the log line, the checklist but for a retirement, each warning and the unified
    diff of PREFERENCES.md; nothing written."""
    out.write(preferences.line(event) + "\n")
    if event["kind"] != "retire":
        out.write(CHECKLIST)
    out.writelines("prefer: warning: %s\n" % warning for warning in warnings)
    old = read_text(target) if os.path.exists(target) else ""
    name = display(target)
    out.writelines(difflib.unified_diff(old.splitlines(keepends=True),
                                        preferences.render(events + [event]).splitlines(
                                            keepends=True), name, name + " (rendered)"))
    return 0


def cmd_prefer(args, path, out, err):
    """R2, R3: one event appended to the log and the file rendered, both or neither; with
    `--preview`, what would be written, and nothing written."""
    home, _asked = _records(path, "prefer")
    target, log = paths(home)
    if args.preview:
        return preview(out, target, *_built(args, log))
    with held(os.path.join(home, ask.LOCK), ask.NEW_WAIT, err):
        events, event, warnings = _built(args, log)
        old = read_text(log) if os.path.exists(log) else ""
        if old and not old.endswith("\n"):
            old += "\n"
        after = events + [event]
        text = preferences.render(after)
        folder = os.path.dirname(log)
        made = not os.path.isdir(folder)
        try:
            # review r1 F1: a folder that cannot be made ends as a failed write does
            try:
                os.makedirs(folder, exist_ok=True)
            except OSError as exc:
                raise Refusal("%s: unwritable: %s" % (folder, exc))
            commit_texts([(log, old + preferences.line(event) + "\n"), (target, text)])
        except Refusal:
            if made and os.path.isdir(folder):
                try:
                    os.rmdir(folder)
                except OSError:
                    pass
            raise
    for warning in warnings:
        err.write("prefer: warning: %s\n" % warning)
    out.write("prefer: %s %s, %s; %s %d B\n" % (event["id"], event["kind"],
                                                _title(after, event["id"]), NAME,
                                                os.path.getsize(target)))
    return 0


def problems(path, verb):
    """R4, R5: each problem of PREFERENCES.md and its log beside the ledger at `path`:
    `preferences.lint` of the file's text, or of the empty string where the file is missing
    and the log is there; NO_LOG for a file with no log; none with neither."""
    home = home_of(path, verb)
    if home is None:
        return []
    target, log = paths(home)
    if not os.path.exists(log):
        return [NO_LOG] if os.path.exists(target) else []
    events = events_of(log, verb, "")
    return preferences.lint(read_text(target) if os.path.exists(target) else "", events)


def in_order(state):
    """The preferences in force of `state` in the file's order: by section as the log first
    names them, then by the number of the identifier."""
    return [state.live[ident] for section in state.sections
            for ident in sorted((i for i, p in state.live.items() if p.section == section),
                                key=lambda i: int(i[1:]))]


def _one_line(text):
    return " ".join((text or "").split())


def cmd_prefs(args, path, out, err):
    """R4: the preferences in force, or those named; with `--lint`, the file against its
    render and the log's events, exit 1 on a problem. Writes nothing."""
    home = home_of(path, "prefs")
    log = paths(home)[1] if home is not None else None
    events = events_of(log, "prefs", "") if log is not None else []
    if args.lint:
        if args.idents:
            raise Refusal("prefs: --lint checks the whole file and takes no P<n>")
        found = problems(path, "prefs")
        out.writelines(problem + "\n" for problem in found)
        err.writelines("prefs: warning: %s\n" % w for w in preferences.warnings(events))
        return 1 if found else 0
    state = preferences.fold(events)
    shown = in_order(state)
    if args.idents:
        missing = [ident for ident in args.idents if ident not in state.live]
        if missing:
            raise Refusal("prefs: %s %s not in force beside this ledger"
                          % (", ".join(missing), "is" if len(missing) == 1 else "are"))
        shown = [p for p in shown if p.id in set(args.idents)]
    elif not events:
        out.write(NONE + "\n")
        return 0
    elif not shown:
        out.write(NONE_IN_FORCE + "\n")
        return 0
    out.write("\n".join("%s %s (%s)\n%s\n" % (p.id, _one_line(p.title), p.section,
                                               _one_line(p.text)) for p in shown))
    return 0


def stale(path, verb, err):
    """R5: (PREFERENCES.md, its render from the log, True when the file equals it) beside the
    ledger at `path`, or None with no log; a file with no log gets one warning on `err` and
    is left as it is. A log with no event and no file is None too: nothing to write."""
    home = home_of(path, verb)
    if home is None:
        return None
    target, log = paths(home)
    if not os.path.exists(log):
        if os.path.exists(target):
            err.write("%s: warning: %s\n" % (verb, NO_LOG))
        return None
    events = events_of(log, verb)
    if not events and not os.path.exists(target):
        return None
    text = preferences.render(events)
    return target, text, os.path.exists(target) and read_text(target) == text
