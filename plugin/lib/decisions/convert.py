"""`convert N --draft` (packet d67a R2): the conversion draft of an imported ADR N.

The draft is `decisions/proposed/` under the imported file's name: its front matter with
`status: proposed`, its heading and context, `propose`'s placeholder line in `## Decision`,
an empty `## Consequences`, and a `## Coverage` of one `- ?: <sentence>` row per sentence
of `N.0` as `ledger.sentences` cuts it. The verb reads and checks everything first, then
writes the one file under the write lock, in any checkout.

d67c: `convert N --preview` and `convert N --source S` check the draft (R3); the preview
prints the conversion and writes nothing (R4); `--source` rewrites the imported file in
place once, appends its `convert` line and renders, in one write (R5).
"""

import os

from . import adr, adrlog, common, format2, ledger, release
from .common import Refusal, commit_texts
from .ledger import display

__all__ = ["cmd_convert", "draft_text"]

VERB = "convert"


def draft_text(parsed):
    """The conversion draft of the imported ADR `parsed`."""
    number = parsed.number
    keys = dict(parsed.keys, status="proposed")
    front = "".join("%s: %s\n" % (key, value) for key, value in keys.items())
    rows = "".join("- ?: %s\n" % sentence
                   for sentence in ledger.sentences(parsed.adds.get("%d.0" % number, "")))
    return ("---\n%s---\n# ADR %d: %s\n\n## Context\n%s\n\n## Decision\n%s\n\n"
            "## Consequences\n\n## %s\n%s" % (front, number, parsed.title,
                                              parsed.sections["Context"],
                                              format2.PLACEHOLDER % number, adr.COVERAGE,
                                              rows))


def _imported(folder, number):
    """The name of ADR `number`'s file in `folder`, or None."""
    for name, _text, parsed in adrlog._files(folder):
        if isinstance(parsed, adr.Adr) and parsed.number == number:
            return name
    return None


def cmd_convert(args, path, out, err):
    """R2: `convert N --draft` writes the conversion draft of imported ADR N; it refuses,
    with nothing written, no ADR N, an ADR N that is not imported and a draft of N present.
    d67c: `--preview` and `--source` are `_convert`'s."""
    release.refuse_convert(path, VERB)  # stage B fix 1 (B4): a released ledger takes no statement
    preview, source = getattr(args, "preview", False), getattr(args, "source", None)
    if not args.draft:
        return _convert(args.number, path, preview, source, out, err)
    if preview or source is not None:
        raise Refusal("%s: --draft writes the conversion draft, and takes neither --preview "
                      "nor --source; nothing written" % VERB)
    number = args.number
    folder = format2.folder_of(path)
    with format2._lock(path, VERB, err):
        # r1 N6: the lint every write runs, refused on a problem as `accept` refuses
        format2._sound(path, VERB)
        state = format2._state(folder, VERB)
        name = _imported(folder, number)
        if number not in state.adrs or name is None:
            raise Refusal("%s: no ADR %d is in %s; nothing written"
                          % (VERB, number, display(folder)))
        status = state.status(number) if number in state.logged else state.adrs[number].status
        if status != "imported":
            raise Refusal("%s: ADR %d is %s, and only an imported ADR converts; nothing "
                          "written" % (VERB, number, status))
        found = format2._draft_of(folder, number, VERB)
        if found is not None:
            raise Refusal("%s: a draft of ADR %d is already at %s; nothing written"
                          % (VERB, number, display(found)))
        try:
            parsed = adr.parse(format2._bytes_text(os.path.join(folder, name)))
        except adr.Malformed as exc:
            raise Refusal("%s: %s; nothing written" % (VERB, exc.at(display(
                os.path.join(folder, name)))))
        place = os.path.join(folder, format2.DRAFTS)
        draft = os.path.join(place, name)
        if os.path.lexists(draft):
            # r1 N6: nothing is written over, or through, what stands at the draft's path
            raise Refusal("%s: %s is a %s already; nothing written" % (
                VERB, display(draft), "link" if os.path.islink(draft)
                else "folder" if os.path.isdir(draft) else "file"))
        text = draft_text(parsed)
        try:
            os.makedirs(place, exist_ok=True)
        except OSError as exc:
            raise Refusal("%s: cannot make %s (%s); nothing written"
                          % (VERB, display(place), exc.strerror))
        commit_texts([(draft, text)])
    rows = text.count("\n- ?: ")
    out.write("%s: wrote %s, the conversion draft of ADR %d: %s\n" % (
        VERB, display(draft), number,
        "1 coverage row, for the one sentence of %d.0, with the target `?`" % number
        if rows == 1 else "%d coverage rows, one per sentence of %d.0, each with the "
        "target `?`" % (rows, number)))
    return 0


def _imported_adr(folder, state, number):
    """(file name, Adr) of imported ADR `number`; a Refusal for no ADR `number`, one that is
    not imported, and a file that cannot be read or parsed."""
    name = _imported(folder, number)
    if number not in state.adrs or name is None:
        raise Refusal("%s: no ADR %d is in %s; nothing written" % (VERB, number, display(folder)))
    status = state.status(number) if number in state.logged else state.adrs[number].status
    if status != "imported":
        raise Refusal("%s: ADR %d is %s, and only an imported ADR converts; nothing written"
                      % (VERB, number, status))
    return name, state.adrs[number]


def _at(draft, line):
    return "%s:%d" % (display(draft), line)


def _first_difference(found, wanted):
    """The index of the first character where `found` and `wanted` differ, or None."""
    for index, (one, other) in enumerate(zip(found, wanted)):
        if one != other:
            return index
    return None if len(found) == len(wanted) else min(len(found), len(wanted))


def _snippet(text, index):
    part = text[index:index + 24]
    return '"%s"' % part if part else "the end"


def _check_rows(draft, parsed, imported, number):
    """R3's coverage checks of `parsed`, the draft at `draft`, against `imported`'s N.0."""
    rows = parsed.coverage
    for row in rows:
        if row.kind == "?":
            raise Refusal("%s: %s: the coverage row's target is `?`; give it a "
                          "statement, a range N.K to N.M, context, preference or dropped "
                          "(<reason>); nothing written" % (VERB, _at(draft, row.line)))
    wanted = " ".join(imported.adds.get("%d.0" % number, "").split())
    joined = " ".join(row.text for row in rows)
    index = _first_difference(joined, wanted)
    if index is not None:
        # a place at the end of the joined rows is after the last row, not in it
        start, place = 0, None
        listed = rows if index < len(joined) else rows[:-1]
        for at, row in enumerate(listed):
            if index <= start + len(row.text):
                # n265: past N.0's end at a row's end, the next row is the extra one
                extra = index == start + len(row.text) and index >= len(wanted) \
                    and at + 1 < len(listed)
                place = "in the row at %s" % _at(draft, listed[at + 1 if extra else at].line)
                break
            start += len(row.text) + 1
        if place is None:
            place = "after the last row, at %s" % _at(draft, rows[-1].line) if rows else \
                "and the section holds no row"
        raise Refusal("%s: the coverage rows, joined by one blank, differ from %d.0 at "
                      "character %d, %s: the rows read %s, %d.0 reads %s; nothing written"
                      % (VERB, number, index + 1, place, _snippet(joined, index), number,
                         _snippet(wanted, index)))
    for row in rows:
        for ident in row.statements:
            if ident not in parsed.adds:
                raise Refusal("%s: %s: the coverage row names %s, which the draft does not "
                              "add; nothing written" % (VERB, _at(draft, row.line), ident))


def _check_decision(draft, parsed, number, rules):
    """R3's checks of the draft's `## Decision`: `N.1` to `N.k` in order, each added once
    and precise, and nothing removed. Stage A fix 1 (B1): a `## Decision` in prose is refused,
    since a conversion draft's decision holds operations."""
    if parsed.prose is not None:
        # the decision's first line of text, as the pin's `not an operation` named it, else
        # the heading of an empty one
        lines = [adr._bare(raw).rstrip() for raw in adr._lines(format2._bytes_text(draft))]
        head = next((i for i, raw in enumerate(lines) if raw == "## Decision"), 0)
        line = next((i for i in range(head + 1, len(lines))
                     if lines[i].strip() and not lines[i].startswith("## ")), head) + 1
        raise Refusal("%s: %s: the `## Decision` is prose, and a conversion draft's decision "
                      "holds operations, `- %d.1 sentence` to `- %d.k sentence`; nothing "
                      "written" % (VERB, _at(draft, line), number, number))
    expected = 1
    for op in parsed.operations:
        if op.kind in ("retires", "unbuilt"):
            raise Refusal("%s: %s: `- retires %s`: a conversion draft removes nothing, since "
                          "its log line retires %d.0 alone; nothing written"
                          % (VERB, _at(draft, op.line), op.removes[0], number))
        if op.kind != "adds":
            raise Refusal("%s: %s: `(%s %s)` on %s: a conversion draft adds its statements "
                          "and removes nothing, since its log line retires %d.0 alone; "
                          "nothing written" % (VERB, _at(draft, op.line), op.kind,
                                               ", ".join(op.removes), op.adds, number))
        want = "%d.%d" % (number, expected)
        if op.adds != want:
            raise Refusal("%s: %s: the draft adds %s where %s is next; a conversion adds "
                          "%d.1 to %d.k in order, each once; nothing written"
                          % (VERB, _at(draft, op.line), op.adds, want, number, number))
        expected += 1
    for ident, sentence in parsed.adds.items():
        refused = adr.precise(sentence, rules)[0]
        if refused:
            raise Refusal("%s: statement %s is refused: %s; nothing written"
                          % (VERB, ident, "; ".join(refused)))


class Plan:
    """R3: imported ADR `number`'s draft, checked against `state`. `draft` its path, `text`
    its bytes, `parsed` its Adr; `name` the imported file's name, `imported` its Adr."""

    def __init__(self, path, number, rules):
        folder = format2.folder_of(path)
        self.state = state = format2._state(folder, VERB)
        self.name, self.imported = _imported_adr(folder, state, number)
        draft = format2._draft_of(folder, number, VERB)
        if draft is None:
            raise Refusal("%s: no draft of ADR %d is in %s/%s/; `agentik decisions convert %d "
                          "--draft` writes one; nothing written"
                          % (VERB, number, format2.FOLDER, format2.DRAFTS, number))
        self.draft, self.text = draft, format2._bytes_text(draft)
        try:
            self.parsed = parsed = adr.parse(self.text)
        except adr.Malformed as exc:
            raise Refusal("%s: %s; nothing written" % (VERB, exc.at(display(draft))))
        if parsed.number != number:
            raise Refusal("%s: the draft %s holds ADR %d, not ADR %d; nothing written"
                          % (VERB, display(draft), parsed.number, number))
        if parsed.area != self.imported.area:
            raise Refusal("%s: the draft's area is %s, and ADR %d's is %s; an ADR changes "
                          "area only by a new ADR; nothing written"
                          % (VERB, parsed.area, number, self.imported.area))
        _check_decision(draft, parsed, number, rules)
        if adr.COVERAGE not in parsed.sections:
            raise Refusal("%s: the draft %s holds no `## Coverage` section, which maps each "
                          "sentence of %d.0; nothing written" % (VERB, display(draft), number))
        _check_rows(draft, parsed, self.imported, number)
        self.number = number

    def rows(self, kind):
        return [row for row in self.parsed.coverage if row.kind == kind]

    def named(self):
        """The statements a coverage row names."""
        return {ident for row in self.parsed.coverage for ident in row.statements}

    def after(self, source, date):
        """(text, event, state): the imported file's new text, its `convert` line and the
        fold after both; the text's `source:` set where `source` is given, and its
        `status:` from that fold, as `accept` sets a moved draft's."""
        text = format2.with_keys(self.text, [("source", source)]) if source else self.text
        adrs = dict(self.state.adrs)
        adrs[self.number] = parsed = adr.parse(text)
        event = adrlog.record(adrlog.CONVERT, parsed, text, date, source)
        after = adrlog._fold(adrs, list(self.state.events) + [event])
        return adr.with_status(text, after.status(self.number)), event, after


def _today():
    from .ask import today
    return today()


def _count(number, word):
    return "%d %s%s" % (number, word, "" if number == 1 else "s")


def _preview(plan, codes, out):
    """R4: the head line, the dropped rows, the preference rows, the statements with
    `accept --preview`'s warnings, and a warning for each row of several sentences."""
    parsed, number = plan.parsed, plan.number
    dropped = plan.rows("dropped")
    out.write("Convert ADR %d %s (%s): %s of %d.0 to %s, %d to the context, %d to a "
              "preference, %d dropped.\n" % (
                  number, parsed.title, parsed.area, _count(len(parsed.coverage), "row"),
                  number, _count(len(parsed.adds), "statement"), len(plan.rows("context")),
                  len(plan.rows("preference")), len(dropped)))
    out.write("dropped:%s\n" % ("" if dropped else " none"))
    out.writelines("  %s: %s\n" % (row.reason, row.text) for row in dropped)
    out.writelines("preference: %s\n" % row.text for row in plan.rows("preference"))
    named = plan.named()
    wide = max([len(ident) for ident in parsed.adds] or [0])
    for ident, sentence in parsed.adds.items():
        notes = [format2.SHORT_WARNINGS.get(w, w) for w in adr.precise(sentence)[1]]
        notes += format2.session_codes(sentence, codes)
        if ident not in named:
            notes.append("from no sentence of %d.0" % number)
        out.write(format2._warned("  %-*s %s" % (wide, ident, sentence), notes))
    for row in parsed.coverage:
        count = len(ledger.sentences(row.text))
        if count > 1:
            out.write("warning: the coverage row at %s holds %d sentences; a row maps one "
                      "sentence or a clause of one\n" % (_at(plan.draft, row.line), count))


def _convert(number, path, preview, source, out, err):
    """d67c R3 to R5: the preview, or the conversion of imported ADR `number`."""
    rules, codes = format2.vocabulary(path)
    if preview:
        if source is not None:
            raise Refusal("%s: --preview writes nothing, so it takes no --source" % VERB)
        format2._sound(path, VERB)
        plan = Plan(path, number, rules)
        _preview(plan, codes, out)
        format2.staged_diff(path, plan.after(None, _today())[2], VERB, out)
        return 0
    if source is None:
        raise Refusal("%s: name who accepted the conversion with --source, print it with "
                      "--preview, or write its draft with --draft; nothing written" % VERB)
    source = format2.one_line(source, VERB, "--source")
    format2.main_tree_only(path, VERB)
    folder = format2.folder_of(path)
    with format2._lock(path, VERB, err):
        format2._sound(path, VERB)
        plan = Plan(path, number, rules)
        text, event, after = plan.after(source, _today())
        texts = [(os.path.join(folder, plan.name), text, True),
                 format2._log_text(folder, [event])]
        staged = format2._stage(path, format2.read_text(path), after, VERB)
        common.commit_texts(texts + [(dest, new) for dest, _old, new in staged])
        format2._unlink(plan.draft, VERB, err)
    parsed = plan.parsed
    out.write("Converted: ADR %d, %s, %d dropped.\n" % (
        number, _count(len(parsed.adds), "statement"), len(plan.rows("dropped"))))
    out.writelines("  %s added: %s\n" % item for item in parsed.adds.items())
    format2._said(out, VERB, path, staged)
    out.writelines("preference, not written; `agentik decisions prefer add` writes it: %s\n"
                   % row.text for row in plan.rows("preference"))
    from .render import gate_said
    gate_said(out, VERB, format2.list_gates(path, err, VERB))
    return 0
