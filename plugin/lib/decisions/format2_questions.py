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
            os.makedirs(os.path.dirname(draft), exist_ok=True)
        commit_texts(texts)
    if parsed is not None:
        warn(err, "new", parsed, codes)
    out.write("new: %d, `## %d. %s` in %s%s\n" % (
        number, number, title, display(asked),
        "; draft ADR %d at %s" % (number, display(draft)) if draft else ""))
    return 0
