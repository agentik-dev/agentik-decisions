"""`convert N --draft` (packet d67a R2): the conversion draft of an imported ADR N.

The draft is `decisions/proposed/` under the imported file's name: its front matter with
`status: proposed`, its heading and context, `propose`'s placeholder line in `## Decision`,
an empty `## Consequences`, and a `## Coverage` of one `- ?: <sentence>` row per sentence
of `N.0` as `ledger.sentences` cuts it. The verb reads and checks everything first, then
writes the one file under the write lock, in any checkout. d67c builds `convert N`, which
checks a draft and rewrites the imported file.
"""

import os

from . import adr, adrlog, format2, ledger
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
    with nothing written, no ADR N, an ADR N that is not imported and a draft of N present."""
    if not args.draft:
        raise Refusal("%s: only `convert N --draft` is built, which writes the conversion "
                      "draft of imported ADR N; nothing written" % VERB)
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
