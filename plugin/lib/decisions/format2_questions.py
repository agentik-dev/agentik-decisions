"""d53: `new` and `answer` on a format-2 ledger (design d44 sections 7 and 8, question 6).

    new --title T --stands S --choice C --option "L: E" ... --recommend R [--report P]
        [--area A --statement S ... [--retires A.B] ...]
    answer N (--pick L | --other T) --source S [--area A | --no-entry] [--preview]

`new` runs format 1's checks on the question's parts and writes block N into the question
file as format 1 builds it, base line included, under `.new.lock`; N is
`format2.next_number`. No byte of `DECISIONS.md` changes, since that file is generated.
With `--area A` and a `--statement` or `--retires`, `new` also writes draft ADR N, the
question's own number, holding the recommended option's statements; the draft must pass
`adr.parse` and `adrlog.check_accept` first, and `new` then runs only in the main working
tree, since the draft's number is the question's.

`answer` reads block N and the owner's typed text as format 1 does. A pick of the first
option over draft N accepts the draft as `accept` does. Any other pick, or the first with
no draft, appends `- N. Title: LABEL (DATE; S)` to `decisions/answered.md` and leaves
draft N, its statements moved into its context, for the next batch. `--no-entry` writes
the answered line alone. Every outcome removes block N and writes its files by one
`commit_texts`, or none.
"""

import difflib
import os

from . import adr, adrlog, ask, format2, questions
from .answer import pick, since
from .common import Refusal, commit_texts, held, read_text, records_of
from .ledger import display

__all__ = ["cmd_new", "cmd_answer", "draft_text", "left_text"]

DRAFT = ("---\nadr: %d\ntitle: %s\nstatus: proposed\narea: %s\ndate: %s\n---\n"
         "# ADR %d: %s\n\n## Context\n%s\n\n## Decision\n%s\n\n## Consequences\n")


def draft_text(number, title, area, date, context, decision):
    """Draft ADR `number` as `propose` writes its skeleton, with `context` under
    `## Context` and the lines `decision` under `## Decision`."""
    return DRAFT % (number, title, area, date, number, title, context, "\n".join(decision))


def context_of(stands, choice, options):
    """R3: the draft's context from its question: where things stand, the choice, and one
    line per option as the block writes them."""
    return "%s\n\n%s\n\n%s" % (stands, choice, ask.option_lines(options))


def heading_of(title):
    return title[:-1] if title.endswith(".") else title


def _records(path, verb):
    home = records_of(os.path.dirname(os.path.abspath(path)), verb, write=True)
    return home, os.path.join(home, ask.QUESTIONS)


def _drafting(args):
    """(area, statements, retires) of R3's flags, each on one line, or None without them."""
    statements, retires = args.statements or [], args.retires or []
    if args.area is None:
        if statements or retires:
            raise Refusal("new: --statement and --retires draft ADR N, which needs --area A; "
                          "nothing written")
        return None
    if not statements and not retires:
        raise Refusal("new: --area drafts ADR N and needs at least one --statement or "
                      "--retires; nothing written")
    area = format2.one_line(args.area, "new", "--area")
    return (area, [format2.one_line(s, "new", "--statement") for s in statements],
            [format2.one_line(r, "new", "--retires") for r in retires])


def _drafted(path, number, title, context, drafting, rules):
    """(path, text, Adr) of draft `number`, or a Refusal holding each sentence of
    `adr.parse` or `adrlog.check_accept` against the ledger's present state."""
    area, statements, retires = drafting
    decision = ["- %d.%d %s" % (number, k, s) for k, s in enumerate(statements, 1)]
    decision += ["- retires %s" % r for r in retires]
    text = draft_text(number, title, area, ask.today(), context, decision)
    try:
        parsed = adr.parse(text)
    except adr.Malformed as exc:
        raise Refusal("new: draft ADR %d: %s. Nothing written." % (number, exc))
    folder = format2.folder_of(path)
    refusals = adrlog.check_accept(format2._state(folder, "new"), parsed, rules)
    if refusals:
        raise Refusal("new: %s Nothing written." % " ".join(refusals))
    name = "%04d-%s.md" % (number, format2.slug(title))
    return os.path.join(folder, format2.DRAFTS, name), text, parsed


def warn(err, verb, parsed, codes):
    """R3: `adr.precise`'s warnings and the session codes of each statement, on `err`,
    worded as `accept --preview` words them."""
    title = format2.session_codes(parsed.title, codes)
    if title:
        err.write("%s: warning: %s" % (verb, format2._warned(
            "ADR %d %s (%s)" % (parsed.number, parsed.title, parsed.area), title)))
    for ident, sentence in parsed.adds.items():
        notes = [format2.SHORT_WARNINGS.get(w, w) for w in adr.precise(sentence)[1]]
        notes += format2.session_codes(sentence, codes)
        if notes:
            err.write("%s: warning: %s" % (verb, format2._warned("%s %s" % (ident, sentence),
                                                                 notes)))


def cmd_new(args, path, out, err):
    """R2, R3: question N in the question file; with `--area`, draft ADR N beside it."""
    title, parts, options, report = ask.question_parts(args, path)
    drafting = _drafting(args)
    rules, codes = [], []
    if drafting is not None:
        format2.main_tree_only(path, "new")
        rules, codes = format2.vocabulary(path)
    home, asked = _records(path, "new")
    draft, parsed = None, None
    with held(os.path.join(home, ask.LOCK), ask.NEW_WAIT, err):
        old = read_text(asked) if os.path.exists(asked) else ask.FRESH
        ask.check_open(old, asked)
        number = format2.next_number(path)
        texts = [(asked, ask.insert_question(old, ask.question(number, title, parts, options,
                                                                report)))]
        if drafting is not None:
            context = context_of(parts["stands"], parts["choice"], options)
            draft, text, parsed = _drafted(path, number, heading_of(title), context,
                                           drafting, rules)
            texts.append((draft, text))
        _committed(texts, os.path.dirname(draft) if draft else None)
    if parsed is not None:
        warn(err, "new", parsed, codes)
    out.write("new: %d, `## %d. %s` in %s%s\n" % (
        number, number, title, display(asked),
        "; draft ADR %d at %s" % (number, display(draft)) if draft else ""))
    return 0


# R4: the flags of format 1's entry, refused on a format-2 ledger
FORMAT1_FLAGS = (("amends", "--amends"), ("text", "--text"), ("add", "--add"),
                 ("shorter", "--shorter"), ("title", "--title"), ("move_to", "--move-to"),
                 ("every_turn", "--every-turn"), ("into", "--into"))
DRAFTED = "These operations were drafted for the first option, `%s`, which was not picked."


def left_text(text, number, first):
    """R4: draft `number`'s `text` with its `## Decision` operations moved, verbatim and in
    a code fence under one sentence naming `first`, to the end of `## Context`, and
    `format2.PLACEHOLDER` as its decision; every other byte kept."""
    lines = adr._lines(text)
    fenced, at = False, {}
    for index, line in enumerate(lines):
        bare = adr._bare(line)
        if adr.CODE_FENCE.match(bare):
            fenced = not fenced
        match = None if fenced else adr.HEADING.match(bare)
        if match and match.group(1) in ("Decision", "Consequences"):
            at.setdefault(match.group(1), index)
    start, stop = at["Decision"], at["Consequences"]
    # s4f2 R4: each line as it stands, blank ones too; the blank lines around them go
    operations = [adr._bare(line) for line in lines[start + 1:stop]]
    while operations and not operations[0].strip():
        operations.pop(0)
    while operations and not operations[-1].strip():
        operations.pop()
    head = "".join(lines[:start]).rstrip()
    return "%s\n\n%s\n\n```\n%s\n```\n\n## Decision\n%s\n\n%s" % (
        head, DRAFTED % first, "\n".join(operations), format2.PLACEHOLDER % number,
        "".join(lines[stop:]))


def answered_title(title):
    """s4f2 R4: the title as the answered line holds it, in double quotes when it holds a
    colon, so the label's colon is the only bare one."""
    return '"%s"' % title if ":" in title else title


def _committed(texts, folder):
    """s4f2 R4: `commit_texts(texts)`, `folder` made first where it is missing and removed
    again when the write fails, so a failed write leaves no empty folder."""
    made = folder is not None and not os.path.isdir(folder)
    try:
        if made:
            try:
                os.makedirs(folder)
            except OSError as exc:
                raise Refusal("%s: unwritable: %s" % (display(folder), exc))
        commit_texts(texts)
    except Refusal:
        if made and os.path.isdir(folder):
            try:
                os.rmdir(folder)
            except OSError:
                pass
        raise


def _answer_args(args):
    """(source, area) of `answer`'s arguments, or a Refusal naming format 1's flags."""
    given = [flag for name, flag in FORMAT1_FLAGS if getattr(args, name, None) not in
             (None, False)]
    if given:
        raise Refusal("answer: %s write%s a format-1 entry, and on a format-2 ledger the "
                      "decision is draft ADR %d's statements; nothing written"
                      % (", ".join(given), "s" if len(given) == 1 else "", args.number))
    source = format2.one_line(args.source, "answer", "--source")
    area = None
    if args.area is not None:
        area = format2.one_line(args.area, "answer", "--area").lstrip("#").strip()
        if not area:
            raise Refusal("answer: empty --area; nothing written")
    return source, area


def cmd_answer(args, path, out, err):
    """R4: the owner's answer to question N: draft N accepted, left for the next batch, or
    the answered line alone; all its files by one `commit_texts`, or none."""
    source, area = _answer_args(args)
    number = args.number
    format2.main_tree_only(path, "answer")
    rules, codes = format2.vocabulary(path)
    folder = format2.folder_of(path)
    home, asked = _records(path, "answer")
    batch = left = answered = None
    with held(os.path.join(home, ask.LOCK), ask.NEW_WAIT, err):
        format2._sound(path, "answer")
        if not os.path.exists(asked):
            raise Refusal("answer: no %s beside the ledger; nothing written" % display(asked))
        old_q = read_text(asked)
        block = next((b for b in questions.parse(old_q).blocks if b.number == number), None)
        if block is None:
            raise Refusal("answer: no open question %d in %s; nothing written"
                          % (number, display(asked)))
        label = pick(block, args, since(block))
        title = heading_of(block.title)
        first = block.options[0][0] if block.options else None
        draft = format2._draft_of(folder, number, "answer")
        if draft is not None and area is not None:
            raise Refusal("answer: draft ADR %d at %s holds its own area, so pass no --area; "
                          "nothing written" % (number, display(draft)))
        if draft is not None and args.no_entry:
            raise Refusal("answer: draft ADR %d is at %s; run `agentik decisions reject %d "
                          "--reason R` first, or give the same answer without --no-entry, "
                          "which leaves the draft for the next batch; nothing written"
                          % (number, display(draft), number))
        state = format2._state(folder, "answer")
        if draft is None and not args.no_entry and (number in state.logged
                                                    or number in state.adrs):
            # review r1 F2: a skeleton under a decided ADR's number fails I3 from then on
            raise Refusal("answer: ADR %d is %s already, so question %d can leave no draft; "
                          "pass --no-entry, which writes the answered line alone; nothing "
                          "written" % (number, "in the log" if number in state.logged
                                       else "held by a file in the folder", number))
        new_q = questions.remove_block(old_q, block)
        date = ask.today()
        if draft is not None and label == first:
            batch = _record(args, path, (asked, new_q), draft, label, source, date,
                            (rules, codes), out, err)
            if batch is None:
                return 0
        else:
            line = "- %d. %s: %s (%s; %s)" % (number, answered_title(title), label, date,
                                              source)
            answered = os.path.join(folder, format2.ANSWERED)
            old_a = format2._bytes_text(answered) if os.path.exists(answered) else ""
            if old_a and not old_a.endswith("\n"):
                old_a += "\n"
            texts = [(asked, new_q), (answered, old_a + line + "\n")]
            left, text = _left(number, title, first, area, draft, block, line, date,
                               args.no_entry, folder)
            if left is not None:
                texts.append((left, text))
            if args.preview:
                out.write("answer --preview: %d, %s; nothing written\n" % (number, label))
                out.write("answered: %s\n" % line)
                if left is not None:
                    out.write("draft: %s\n" % display(left))
                return 0
            _committed(texts, os.path.dirname(left) if left is not None else None)
    if batch is not None:
        out.write("answer: %d, %s; ADR %d accepted\n" % (number, label, number))
        format2.recorded(out, batch)
    elif left is None:
        out.write("answer: %d, %s; no decision, the answered line in %s\n"
                  % (number, label, display(answered)))
    else:
        out.write("answer: %d, %s; draft ADR %d left at %s for the next batch\n"
                  % (number, label, number, display(left)))
    from .render import gate_said
    gate_said(out, "answer", format2.list_gates(path, err, "answer"))
    return 0


def _left(number, title, first, area, draft, block, line, date, no_entry, folder):
    """R4, left for the next batch: (path, text) of draft N as the answer leaves it, or
    (None, None) under --no-entry."""
    if no_entry:
        return None, None
    if draft is not None:
        text = format2._bytes_text(draft)
        try:
            adr.parse(text)
        except adr.Malformed as exc:
            raise Refusal("answer: ADR %d: %s. Nothing written." % (number,
                                                                     exc.at(display(draft))))
        return draft, left_text(text, number, first)
    if area is None:
        raise Refusal("answer: no draft ADR %d is in %s/%s/, so name its area with --area A, "
                      "or pass --no-entry for an answer that decides nothing; nothing written"
                      % (number, format2.FOLDER, format2.DRAFTS))
    context = context_of(block.parts.get(questions.LABELS[0], ""),
                         block.parts.get(questions.LABELS[1], ""),
                         [(label, effect) for label, _marked, effect in block.options])
    path = os.path.join(folder, format2.DRAFTS, "%04d-%s.md" % (number, format2.slug(title)))
    context += "\n\n" + line
    try:
        # review r1 F3: as `new` parses its draft; a context that opens a code fence hides
        # `## Decision` for good, so the skeleton is read with a statement in place
        adr.parse(draft_text(number, title, area, date, context,
                             ["- %d.1 `x` MUST hold." % number]))
    except adr.Malformed as exc:
        raise Refusal("answer: draft ADR %d: %s. Nothing written." % (number, exc))
    return path, draft_text(number, title, area, date, context,
                            [format2.PLACEHOLDER % number])


def _record(args, path, question, draft, label, source, date, vocabulary, out, err):
    """R4, recorded: draft N accepted as `accept` accepts it, with block N removed, by one
    `commit_texts`; the caller holds the write lock. The batch, or None after a preview."""
    rules, codes = vocabulary
    number = args.number
    batch = format2.Batch(path, [number], "answer", rules, date)
    if batch.refusals:
        raise Refusal("answer: %s Nothing written." % " ".join(batch.refusals))
    if args.preview:
        out.write("answer --preview: %d, %s; ADR %d would be accepted; nothing written\n"
                  % (number, label, number))
        format2.preview(path, batch, codes, out)
        # s4f2 R4: block N leaving the question file, after the ledger's and block's diffs
        asked, new_q = question
        old_q = read_text(asked)
        name = display(asked)
        out.writelines(difflib.unified_diff(old_q.splitlines(keepends=True),
                                            new_q.splitlines(keepends=True), name,
                                            name + " (after)"))
        return None
    texts, _staged = format2.accepted_texts(
        path, batch, "the owner's answer to question %d, %s" % (number, source), date,
        "answer")
    commit_texts([question] + texts)
    format2._unlink(draft, "answer", err)
    return batch
