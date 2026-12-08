"""d54: `ask` on a format-2 ledger (design d44 section 7).

    ask [N...] [--format claude|agy]

The open questions are asked as format 1's `ask` asks them (selector.py): the same skips
and warnings, the same render, and the same write-back of rendered text and base lines
under `.new.lock`. Only the question file is written: `DECISIONS.md` is generated, so no
byte of it changes and no Proposed line is looked for.

Then the acceptance part: the drafts in `decisions/proposed/` whose number is no open
question's, checked in number order by `format2.Batch`, each against the state the ones
before it leave: the first ready draft whatever its size, then drafts up to `LIMIT`
statements. A draft the check refuses, and each draft from the first that would take the
part past `LIMIT` on, gets one stderr line naming it and why; a draft whose question
is open gets none. With one draft or more ready, the payload's last question asks them, its
text the batch as `accept --preview` prints it. Each N goes to its part, an open
question's or a draft's; an N that is neither exits 2. With no N, both parts are whole.
"""

import json
import os

from . import ask, format2, questions, selector
from .common import Refusal, read_text, records_of
from .ledger import display

__all__ = ["cmd_ask", "ready", "accept_question", "LIMIT"]

LIMIT = 30
HEADER = "Accept"
CLOSE = "Record these as worded?"
OPTIONS = (("Accept all", "Records each statement above as worded."),
           ("Accept all but", "Name the statements to leave out. Each stays in a draft, and "
                              "the rest are recorded."),
           ("Discuss first", "Records nothing. The drafts stay as they are."))


def draft_numbers(folder):
    """The numbers of the files in `proposed/` named as ADRs, sorted, each once."""
    place = os.path.join(folder, format2.DRAFTS)
    names = sorted(os.listdir(place)) if os.path.isdir(place) else ()
    return sorted({int(format2.LEADING.match(name).group(1)) for name in names
                   if format2.adrlog.ADR_FILE.match(name)
                   and os.path.isfile(os.path.join(place, name))})


def ready(path, numbers, err):
    """The `format2.Batch` of drafts `numbers` that are ready, or None when none is: each
    checked in number order against the state the ones before it leave; the first ready one
    is taken whatever its size, and the part closes before a draft that would take it past
    `LIMIT` statements. Every draft left out gets one line on `err`."""
    problems = format2.problems_of(path, format2.folder_of(path))
    if problems:
        if numbers:
            err.write("ask: no draft is asked, since the folder fails the lint: %s; "
                      "`agentik decisions render --check` lists every problem\n" % problems[0])
        return None
    rules, _codes = format2.vocabulary(path)
    date = ask.today()
    taken, count, full, batch = [], 0, False, None
    for number in numbers:
        try:
            trial = format2.Batch(path, taken + [number], "ask", rules, date)
        except Refusal as exc:
            err.write("ask: draft ADR %d is not asked: %s\n" % (number, exc))
            continue
        if trial.refusals:
            err.write("ask: draft ADR %d is not asked: %s\n" % (number, " ".join(
                trial.refusals)))
            continue
        adds = len(trial.items[-1][3].adds)
        if full or (taken and count + adds > LIMIT):    # d54 F3: the first is taken whole
            full = True
            err.write("ask: draft ADR %d is not asked: its %d statement%s would take the "
                      "acceptance part past %d; it enters the next batch\n"
                      % (number, adds, "" if adds == 1 else "s", LIMIT))
            continue
        taken.append(number)
        count += adds
        batch = trial
    return batch


def accept_question(text, fmt="claude"):
    """The acceptance question over the batch `text`, in the form `selector.question_of`
    gives a block, or `selector.question_of_agy`'s with `fmt` agy."""
    body = text + CLOSE
    if fmt == "agy":
        options = ["%s%s: %s" % ("(Recommended) " if i == 0 else "", label, description)
                   for i, (label, description) in enumerate(OPTIONS)]
        return {"question": "[%s] %s" % (HEADER, body), "options": options,
                "is_multi_select": False}
    options = [{"label": label + (questions.RECOMMENDED if i == 0 else ""),
                "description": description} for i, (label, description) in enumerate(OPTIONS)]
    return {"header": HEADER, "question": body, "options": options, "multiSelect": False}


def cmd_ask(args, path, out, err):
    """R1, R2: the open questions, then the acceptance part, as one JSON list of calls."""
    path_q = os.path.join(records_of(os.path.dirname(path), "ask", write=True),
                          ask.QUESTIONS)
    text = read_text(path_q) if os.path.exists(path_q) else ""
    open_numbers = {b.number for b in questions.parse(text).blocks}
    drafts = [n for n in draft_numbers(format2.folder_of(path)) if n not in open_numbers]
    named = set(args.numbers)
    unknown = sorted(named - open_numbers - set(drafts))
    if unknown:
        raise Refusal("ask: %s %s no open question in %s and no draft in %s/%s/" % (
            ", ".join(map(str, unknown)), "is" if len(unknown) == 1 else "are",
            display(path_q), format2.FOLDER, format2.DRAFTS))
    asked = selector.asked_blocks(path, path_q, text, (named & open_numbers) if named
                                  else open_numbers, err, ledger=False)
    fmt = getattr(args, "format", "claude") or "claude"
    fn = selector.question_of_agy if fmt == "agy" else selector.question_of
    calls = [fn(b) for b in asked]
    batch = ready(path, [n for n in drafts if not named or n in named], err)
    if batch is not None:
        _rules, codes = format2.vocabulary(path)
        calls.append(accept_question(format2.batch_text(batch, codes), fmt))
    per = selector.PER_CALL
    payload = [{"questions": calls[i:i + per]} for i in range(0, len(calls), per)]
    out.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    return 0
