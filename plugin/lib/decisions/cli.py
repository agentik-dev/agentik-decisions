"""agentik decisions - six verbs over one sectioned DECISIONS.md per repo, plus init, doctor,
backlog, questions, reply, expire, analyze and audit.

Verbs
    show <n>... | --area NAME     entries verbatim under their heading, or a whole
                                  `###` subsection (a case-insensitive prefix;
                                  a leading "The " may be left out)
    find WORD                     `N Title (area or section)` of each entry holding
                                  WORD: the area for an entry in force
    new --title T --stands S --choice C --option "L: E" ... --recommend R
        [--report P]              the four-part question in OPEN-QUESTIONS.md, 2 to
                                  4 options the first recommended, and its Proposed
                                  line in the ledger
    ask [N...]                    the open questions, rendered once through respeak
                                  and written back, as AskUserQuestion calls (JSON)
    answer N (--pick L | --other T) --source S [--text P | --add S]
        (--area A | --amends M [--shorter] [--move-to A] | --no-entry)
        [--into PATH] [--every-turn] [--preview | --dry-run]
                                  the owner's answer: entry N, an amendment or
                                  none; the question leaves, an Answered line stays;
                                  A resolves as `show --area` does, or is new;
                                  --move-to moves the amended entry under A;
                                  --every-turn lets it grow the block under
                                  Every session, or the tree's file; --preview
                                  prints the entry, each diff and the bytes
                                  and writes nothing
    render [--scope tree] [--into PATH] [--check | --lint | --fold-tails]
        [--ceiling]               the lint, then the generated block in the
                                  CLAUDE.md beside the ledger, or in PATH;
                                  --scope tree writes the ledger's `Every
                                  session of the tree` alone, the whole file,
                                  into the CLAUDE.md of the folder that holds
                                  the repo; --check and --lint print the
                                  file's loaded bytes beside its ceiling, and
                                  --ceiling fails a file over it; --fold-tails
                                  first writes each tail in force in form T2,
                                  once HEAD holds the ledger
    init                          an empty ledger at the git top, or at --ledger,
                                  and its block in the CLAUDE.md beside it; both
                                  go on the edit-gates list; refused where a
                                  ledger is
    doctor [--json]               the interpreter, the tool, the plugin, the
                                  provider, the ledger and respeak
    rows [check] [--json] [--root DIR] [REPO...]
                                  each build row's stage, read from its folder
                                  under DIR (history/rows at the git top) and
                                  from git, with its next act and what a cut
                                  builder's charter left, and each open ask in
                                  the sessions folder beside DIR, S1 first;
                                  `check` walks open and closed rows for
                                  contradictions; both write nothing
    rows --handbacks | --lines [--root DIR] [REPO...]
                                  --handbacks: each built or to-rule row's
                                  record, its table and its findings' titles,
                                  1,536 bytes a row; --lines: each ready row's
                                  landing line and --push --install, one train
                                  line for a repo's ready rows where the
                                  session tool's `gate train` takes --push
    rows close ROW [--withdrawn WHY] [--root DIR] [--repo DIR] [--dry-run] [-y]
                                  a pushed row that owes nothing: its `done`
                                  cell and its line in history/handoff-done.md,
                                  both or neither; --withdrawn gives any open
                                  row up, its cell alone; it asks first at a
                                  terminal, and -y writes without asking
    describe --json | describe config --json [KEY]
                                  this tool as one JSON object for the suite: its
                                  verbs, needs and reads; `config` each setting it
                                  reads here (no settings file): its value, where
                                  it comes from and what changes it; writes nothing
    install-cli [--prefix P] [--force]
                                  freeze this plugin's lib/ and write the launcher,
                                  its `decisions` link and the `agentik` door
                                  under P (default ~/.local): 0, or 1 it could not;
                                  a newer command install-cli placed is left, one
                                  line says so and exits 0; --force places this
                                  one over it
    backlog [REPO...] [--order FILE] [--json]
                                  each repo's NICE_TO_HAVE.md placed against its
                                  HANDOFF.md build order, or FILE's steps for that
                                  repo or `suite`; writes nothing
    backlog --check --order FILE [REPO...] [--write] [--json]
                                  each row's state cell held against git in its
                                  repo (`hq` and `suite` rows in FILE's checkout;
                                  a row of a REPO absent or not named is skipped);
                                  --write moves a landed `building` row out to
                                  history/handoff-done.md
    questions [REPO...] [--json]  each repo's OPEN-QUESTIONS.md as one read: each
                                  question's state (open, answered or unreadable,
                                  as `ask` judges it), its options, its Proposed
                                  date and its block as written, the Answered and
                                  Decided counts; a REPO with no file is skipped;
                                  no lock, no render; writes nothing
    reply N (--pick L | --say T) [--dry-run] [-y | --yes]
                                  the owner's answer, at a terminal, typed onto
                                  question N's own answer line under .new.lock:
                                  an option's label or one line of text, and
                                  nothing else in either file; asks once unless
                                  --yes; `answer N` then enters it
    expire [REPO...] [--order FILE] [--days N] [--write] [--json]
                                  the closed NICE items and the S4 ones older
                                  than N days (14) on no open step; --write
                                  appends them to history/NICE-overflow.md
                                  and takes them out, once HEAD holds the file;
                                  dry without it
    analyze [churn] [REPO...] [--since Nd|YYYY-MM-DD] [--until YYYY-MM-DD] [--json]
                                  churn from each repo's git history over the
                                  window (14 days to now by default): the share
                                  of lines in records, record commits a landing,
                                  commits a charter, NICE_TO_HAVE.md's rows;
                                  writes nothing
    audit [REPO...] [--tree FILE] [--json]
                                  the ledger's retire and rewrite candidates,
                                  marks P1 to P6 and P8 a lead, Every session
                                  first with each line's bytes in the block;
                                  P5 reads the tree, each REPO, FILE's repos or
                                  the ledger's git top; writes nothing
    audit --edits C [REPO] [--json]
                                  each commit after C that touches instruction
                                  text (CLAUDE.md, DECISIONS.md, AGENTS.md,
                                  .claude/rules, .claude/settings*.json at the
                                  top) without an `instruct:` subject; needs
                                  no ledger; writes nothing

The ledger is `--ledger PATH`, else DECISIONS.md at the git top level of the
working directory; `backlog`, `expire`, `analyze`, `rows` and `describe` read no ledger and
ignore it, and `questions` ignores it, reading the DECISIONS.md beside each REPO's file.
A repo's records (OPEN-QUESTIONS.md and its .new.lock, NICE_TO_HAVE.md, HANDOFF.md, the
done and overflow files under history/, and history/rows) are at its git top, or under the
folder its clone's git config key `agentik.records` names; a clone whose tree says its
records are out and that sets no key reads none and writes none, and a key that does not
resolve refuses. --ledger, --into, --root and --order still name their own paths.
`--version` prints the version, which `doctor` compares with the tool on PATH.

The tool is `agentik-decisions`, run as `agentik decisions`; the old name
`decisions` is a second entry point until 2026-12-31 and, with stderr a
terminal, says so in one stderr line before anything else (agentik-r1 4.3).

Exit codes
    0  the answer; `find` with no match too; `backlog` whenever its files could be
       read; `questions` whenever its read ran, a lint problem or a skipped REPO
       too; `describe` whenever its read ran; `expire` whenever its view printed or
       its move was made; `analyze` and `audit` whenever its view printed; `answer`
       whose block write failed
       after both files were written (a warning on stderr names `agentik decisions
       render`)
    1  `render`: a lint problem, with --check a stale block or an absent tree's
       file, or under --ceiling a file over its ceiling; `backlog --check`: a
       stale state cell left; `rows check`: a stale row; `reply`: any refusal (no
       block N, a filled answer line, no base line or two, a lint problem of block
       N, an unknown or ambiguous label, a --say refused, a held lock, no terminal
       without --yes, a declined question)
    2  usage, an unknown verb, entry or area, an unreadable ledger, a `new` or
       `answer` refusal, an `ask` for an unknown N or under a held lock, a `render`
       target that is the ledger itself, a failed `doctor` check (a `warn` never
       changes the exit; a `--ledger` naming an absent file fails), or a `backlog`
       REPO that is not a directory or a file it cannot read as UTF-8, or an
       `analyze` window it cannot read or argument that is neither an analysis
       nor a directory, or an `expire` REPO not a directory, `--order` FILE it
       cannot read, --days under 1, or a --write whose NICE_TO_HAVE.md HEAD does
       not hold, whose files changed under it, or that failed, or an `audit`
       REPO that is not a directory or `--tree` FILE it cannot read, or an
       `--edits` commit name git cannot resolve, or a `describe` without --json or
       with a word other than `config`, or a `rows close` refused, declined, or
       with neither -y nor --dry-run where it cannot ask
"""

import argparse
import contextlib
import os
import sys

from .analyze import cmd_analyze
from .answer import cmd_answer
from .audit import cmd_audit, cmd_edits
from .backlog import cmd_backlog
from .questions_read import cmd_questions
from .reply import cmd_reply
from .expire import cmd_expire
from .ask import cmd_new
from .selector import cmd_ask
from .common import VERSION, Refusal, records_reset
from .doctor import cmd_doctor
from .init import cmd_init
from .ledger import locate
from .lookup import cmd_find, cmd_show
from .plug import answer_failure, cmd_describe
from .plug import schema_of as plug_schema
from .render import cmd_render
from .rows import cmd_rows

__all__ = ["build_parser", "main", "alias_note", "VERBS", "ALIAS", "NOTE"]

# agentik-r1 4.3: the old name runs the same code until 2026-12-31; a person at a
# terminal is told once, and pipes, hooks and gates see nothing.
ALIAS = "decisions"
NOTE = "decisions: renamed; use 'agentik decisions \u2026' (ends 2026-12-31)\n"


def build_parser():
    ledger = argparse.ArgumentParser(add_help=False)
    ledger.add_argument("--ledger", default=argparse.SUPPRESS,
                        help="the ledger's file, never a folder; the default is DECISIONS.md "
                             "at the git top level")
    parser = argparse.ArgumentParser(prog="agentik decisions", description=__doc__, parents=[ledger],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version="agentik-decisions %s" % VERSION)
    subs = parser.add_subparsers(dest="verb", metavar="{%s}" % ",".join(VERBS))

    show = subs.add_parser("show", parents=[ledger],
                           help="entries verbatim under their heading, or one area")
    show.add_argument("numbers", nargs="*", type=int, metavar="n")
    show.add_argument("--area", default=None)

    find = subs.add_parser("find", parents=[ledger],
                           help="the title line of each entry holding a word",
                           description="`N Title (area or section)` for each entry whose "
                           "title or body holds WORD, ignoring case: the area for an entry "
                           "in force, else its section; `L<line> <heading> (legacy)` for a "
                           "block below the legacy marker that holds it")
    find.add_argument("word")

    new = subs.add_parser("new", parents=[ledger],
                          help="the four-part question and its Proposed line")
    new.add_argument("--title", required=True)
    new.add_argument("--stands", required=True, help="where things stand")
    new.add_argument("--choice", required=True, help="the choice, ending in `?`")
    new.add_argument("--option", action="append", dest="options", metavar="'LABEL: EFFECT'",
                     help="an answer and what it sets in motion; 2 to 4, the first "
                          "is the recommendation")
    new.add_argument("--recommend", required=True, help="the recommendation")
    new.add_argument("--report", default=None, help="the report the question rests on")

    asks = subs.add_parser("ask", parents=[ledger],
                           help="the open questions as AskUserQuestion calls, in JSON")
    asks.add_argument("numbers", nargs="*", type=int, metavar="N")

    answer = subs.add_parser("answer", parents=[ledger],
                             help="the owner's answer to question N, into the ledger")
    answer.add_argument("number", type=int, metavar="N")
    chosen = answer.add_mutually_exclusive_group(required=True)
    chosen.add_argument("--pick", default=None, metavar="LABEL", help="an option's label")
    chosen.add_argument("--other", default=None, metavar="TEXT",
                        help="the owner's own answer, restated")
    answer.add_argument("--source", required=True, help="where the owner answered")
    answer.add_argument("--text", default=None, metavar="P",
                        help="the entry's body only, without its bold title or its (date; "
                        "source) tail, which answer writes; with --amends, the whole body in "
                        "force after the answer")
    answer.add_argument("--add", default=None, metavar="S",
                        help="with --amends, in place of --text: sentences appended to the "
                        "paragraph as it stands")
    lands = answer.add_mutually_exclusive_group(required=True)
    lands.add_argument("--area", default=None, metavar="A",
                       help="entry N last under ### A: an exact name, else a unique prefix, a "
                       "leading \"The\" left out; a name no heading matches is a new area")
    lands.add_argument("--amends", type=int, default=None, metavar="M",
                       help="replace entry M's paragraph")
    lands.add_argument("--no-entry", action="store_true", help="an answer that sets no entry")
    answer.add_argument("--shorter", action="store_true",
                        help="with --amends: let through a --text that drops a sentence of "
                        "the old paragraph")
    answer.add_argument("--move-to", default=None, metavar="A",
                        help="with --amends: move the amended entry last under ### A, "
                        "resolved as --area is")
    answer.add_argument("--every-turn", action="store_true",
                        help="let through an answer that makes the block, loaded on every "
                        "turn, larger under Every session, or the tree's file larger")
    answer.add_argument("--into", default=None,
                        help="the CLAUDE.md block's target; the default is beside the ledger")
    # ux8 R3: --dry-run, every other verb's spelling, beside --preview
    answer.add_argument("--preview", "--dry-run", dest="preview", action="store_true",
                        help="make every check, then print the entry, the diff of each file "
                        "render would change and its bytes beside the ceiling; write nothing")

    render = subs.add_parser("render", parents=[ledger],
                             help="the lint, then the generated block rewritten in a CLAUDE.md "
                             "that holds one; `init` adds it")
    render.add_argument("--into", default=None,
                        help="the target; the default is the CLAUDE.md beside the ledger, "
                        "or under --scope tree the folder's")
    render.add_argument("--scope", choices=("repo", "tree"), default="repo",
                        help="tree: the ledger's `Every session of the tree` alone, the whole "
                        "file, into the CLAUDE.md of the folder that holds the repo")
    render.add_argument("--draft", default=None, metavar="DRAFT",
                        help="with --lint: also what the target would load with DRAFT's "
                        "text in its place, its own block and its folder's imports; "
                        "writes nothing")
    render.add_argument("--ceiling", action="store_true",
                        help="with --check or --lint: exit 1 when the file loads more than "
                        "its ceiling")
    mode = render.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true",
                      help="write nothing; print the diff, exit 1 when stale")
    mode.add_argument("--lint", action="store_true", help="the lint alone")
    mode.add_argument("--fold-tails", action="store_true",
                      help="rewrite each tail in force in form T2, then the block")

    subs.add_parser("init", parents=[ledger],
                    help="an empty ledger and its block in the CLAUDE.md beside it; "
                    "where a ledger is, its block alone")

    doctor = subs.add_parser("doctor", parents=[ledger],
                             help="check this machine and this repo")
    doctor.add_argument("--json", action="store_true")

    backlog = subs.add_parser("backlog", parents=[ledger],
                              help="each repo's NICE_TO_HAVE.md against its build order")
    backlog.add_argument("repos", nargs="*", metavar="REPO",
                         help="a repo's directory; the default is the git top level")
    backlog.add_argument("--order", metavar="FILE",
                         help="one HANDOFF.md for every REPO: its steps whose `repo` cell "
                              "is the repo's name less `agentik-`, or `suite`")
    backlog.add_argument("--json", action="store_true")
    backlog.add_argument("--check", action="store_true",
                         help="with --order: each row's state cell against git; exit 1 "
                              "on a stale one")
    backlog.add_argument("--write", action="store_true",
                         help="with --check: move each landed `building` row out to "
                              "history/handoff-done.md")

    questions = subs.add_parser("questions", parents=[ledger],
                                help="each repo's open questions as one read; writes nothing")
    questions.add_argument("repos", nargs="*", metavar="REPO",
                           help="a repo's directory; the default is the git top level")
    questions.add_argument("--json", action="store_true")

    reply = subs.add_parser("reply", parents=[ledger],
                            help="the owner's answer typed onto question N's own answer line, "
                            "at a terminal; enters nothing")
    reply.add_argument("number", type=int, metavar="N")
    typed = reply.add_mutually_exclusive_group(required=True)
    typed.add_argument("--pick", default=None, metavar="LABEL", help="an option's label")
    typed.add_argument("--say", default=None, metavar="TEXT",
                       help="the owner's own answer, one line")
    reply.add_argument("--dry-run", action="store_true",
                       help="every check, then the line before and after; writes nothing")
    reply.add_argument("-y", "--yes", action="store_true", help="write without asking")

    expire = subs.add_parser("expire", parents=[ledger],
                             help="move closed and old S4 NICE items to history/NICE-overflow.md")
    expire.add_argument("repos", nargs="*", metavar="REPO",
                        help="a repo's directory; the default is the git top level")
    expire.add_argument("--order", metavar="FILE",
                        help="one HANDOFF.md for every REPO, as backlog takes it")
    expire.add_argument("--days", type=int, default=14, metavar="N",
                        help="an open S4 item older than N days expires; the default is 14")
    expire.add_argument("--write", action="store_true",
                        help="make the move; without it nothing is written")
    expire.add_argument("--json", action="store_true")

    analyze = subs.add_parser("analyze", parents=[ledger],
                              help="what a repo's history says: churn, from git; writes nothing")
    analyze.add_argument("repos", nargs="*", metavar="[churn] REPO",
                         help="the analysis, `churn`, then each repo's directory; the "
                              "default is every analysis of the git top level")
    analyze.add_argument("--since", default=None, metavar="Nd|YYYY-MM-DD",
                         help="the window's start, 00:00:00 UTC; the default is 14d before "
                              "--until")
    analyze.add_argument("--until", default=None, metavar="YYYY-MM-DD",
                         help="the window's end, 00:00:00 UTC; the default is now")
    analyze.add_argument("--json", action="store_true")

    audit = subs.add_parser("audit", parents=[ledger],
                            help="the ledger's retire and rewrite candidates; writes nothing")
    audit.add_argument("repos", nargs="*", metavar="REPO",
                       help="a repo of the tree P5 and P6 read; the default is the ledger's "
                            "git top")
    audit.add_argument("--tree", default=None, metavar="FILE",
                       help='a file {"repos": [{"name": N, "path": P}]} naming the tree\'s repos')
    audit.add_argument("--edits", default=None, metavar="C",
                       help="list each commit after C that touches instruction text without "
                            "an `instruct:` subject, in REPO or the working directory's repo")
    audit.add_argument("--json", action="store_true")

    rows = subs.add_parser("rows", parents=[ledger],
                           help="each build row's stage from its records and git; the read "
                                "and `check` write nothing, `close` writes a row's done cell "
                                "and its done line")
    rows.add_argument("words", nargs="*", metavar="[check] REPO | close ROW",
                      help="`check` first walks open and closed rows for contradictions; "
                           "then each repo's directory a row's repo cell may name; `close` "
                           "first writes ROW's done cell and its line in "
                           "history/handoff-done.md, both or neither")
    rows.add_argument("--root", default=None, metavar="DIR",
                      help="the folder of row folders; the default is history/rows at the "
                           "working directory's git top, whose git top is the home, or under "
                           "the folder its clone's agentik.records names")
    rows.add_argument("--json", action="store_true")
    rows.add_argument("--handbacks", action="store_true",
                      help="each built or to-rule row's record: its first table's lines and its "
                           "findings' titles, at most 1,536 bytes a row; no --json")
    rows.add_argument("--lines", action="store_true",
                      help="each ready row's landing line and --push --install, alone, the "
                           "oldest first; a repo's ready rows as one train line where the "
                           "session tool's `gate train` takes --push; no --json")
    rows.add_argument("--withdrawn", default=None, metavar="WHY",
                      help="close: give the open row up, `withdrawn <today>: WHY`, one line "
                           "with no |; no done line")
    rows.add_argument("--repo", default=None, metavar="DIR",
                      help="close: the row's checkout, whatever its name")
    rows.add_argument("--dry-run", action="store_true",
                      help="close: print what would be written and write nothing")
    rows.add_argument("-y", "--yes", action="store_true",
                      help="close: write without asking")

    describe = subs.add_parser("describe", parents=[ledger],
                               help="this tool and its settings here, as JSON for the suite; "
                                    "writes nothing")
    describe.add_argument("words", nargs="*", metavar="[config [KEY]]",
                          help="`config`: each setting read here; KEY: that one alone")
    describe.add_argument("--json", action="store_true",
                          help="required: the one form, a JSON object on stdout")

    install = subs.add_parser("install-cli",
                              help="put this plugin's launcher on the terminal's PATH (GUIDE section 10)")
    install.add_argument("--prefix", default=None,
                         help="where bin/ and share/ go; the default is ~/.local")
    install.add_argument("--force", action="store_true",
                         help="place this plugin's command over a newer one install-cli placed")
    return parser


def alias_note(argv0, err):
    """The one renamed line, when the tool runs under its old name and `err` is a terminal."""
    isatty = getattr(err, "isatty", None)
    if os.path.basename(argv0 or "") == ALIAS and isatty is not None and isatty():
        err.write(NOTE)


def main(argv=None, out=None, err=None):
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err
    if argv is None:
        # the launcher's record of what Apple's python added, undone before any child (GUIDE 10)
        with contextlib.suppress(ImportError):
            import agentik_install
            agentik_install.restore_parent_env()
        alias_note(sys.argv[0], err)
        argv = sys.argv[1:]
    argv = list(argv)
    records_reset()  # rr4: each call resolves a repo's records afresh
    try:
        # argparse prints --help and its usage errors itself: into `out` and `err`.
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            parser = build_parser()
            # rw2 review 1 F1: `rows` takes its words and options in any order; every
            # other verb's leftover words are refused as `parse_args` refuses them. ak6:
            # `describe config --json KEY` too.
            args, extra = parser.parse_known_args(argv)
            words = args.verb in ("rows", "describe")
            if extra and words and not any(w.startswith("-") for w in extra):
                args.words = list(args.words or []) + extra
            elif extra:
                parser.error("unrecognized arguments: %s" % " ".join(extra))
    except SystemExit as exc:
        return 2 if exc.code else 0
    if not args.verb:
        err.write("decisions: name a verb: %s\n" % ", ".join(VERBS))
        return 2
    if args.verb == "install-cli":
        return cmd_install_cli(args, out, err)
    try:
        if args.verb == "init":
            # dc1: `init` writes the ledger `locate` would refuse as absent
            return cmd_init(args, out, err)
        if args.verb == "describe":
            # ak6: `describe` answers where there is no ledger, and reads none.
            return cmd_describe(args, out, err)
        if args.verb == "doctor":
            # `doctor` finds the ledger for itself and reports its absence as a check.
            return cmd_doctor(args, out, err)
        if args.verb == "backlog":
            # `backlog` reads NICE_TO_HAVE.md and HANDOFF.md, never a ledger.
            return cmd_backlog(args, out, err)
        if args.verb == "questions":
            # in1: `questions` reads each REPO's OPEN-QUESTIONS.md, never the --ledger path.
            return cmd_questions(args, out, err)
        if args.verb == "expire":
            # `expire` reads and writes NICE_TO_HAVE.md, never a ledger.
            return cmd_expire(args, out, err)
        if args.verb == "analyze":
            # `analyze` reads git and NICE_TO_HAVE.md, never a ledger.
            return cmd_analyze(args, out, err)
        if args.verb == "rows":
            # `rows` reads row folders and git, never a ledger.
            return cmd_rows(args, out, err)
        if args.verb == "audit" and getattr(args, "edits", None) is not None:
            # d37: `audit --edits` reads git's history, never a ledger
            return cmd_edits(args, out, err)
        path = locate(getattr(args, "ledger", None), os.getcwd())
        return VERBS[args.verb](args, path, out, err)
    except Refusal as exc:
        err.write("decisions: %s\n" % exc)
        return 2
    except (OSError, UnicodeError) as exc:
        # ak6 review 1 R1-F1: one of the plug's reads that cannot run answers the contract's
        # §2 object, exit 2; any other run fails as it did
        schema = plug_schema(args)
        if schema is None:
            raise
        return answer_failure(schema, exc, out)


def cmd_install_cli(args, out, err):
    """The canonical install-cli (agentik_install, beside the package in lib/): 0 or 1."""
    import agentik_install
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        return agentik_install.install_cli(args.prefix, force=args.force, takes_force=True)


VERBS = {"show": cmd_show, "find": cmd_find, "new": cmd_new, "ask": cmd_ask,
         "answer": cmd_answer, "render": cmd_render, "init": cmd_init, "doctor": cmd_doctor,
         "backlog": cmd_backlog, "questions": cmd_questions, "reply": cmd_reply,
         "expire": cmd_expire,
         "analyze": cmd_analyze, "audit": cmd_audit,
         "rows": cmd_rows, "describe": cmd_describe, "install-cli": cmd_install_cli}
