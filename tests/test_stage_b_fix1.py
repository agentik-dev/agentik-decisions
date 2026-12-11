"""Stage B fix 1 (history: REVIEW-2026-12-10-stage-b-r1, the coordinator's ruling): the
review's findings B1 to B4 and N1 to N5 against b1-statements-export and b2-release, and
b2's leftover in `format2.imported_line`. Rows f1 to f7 are the fix round's items. The
project is the made-up print daemon `spoold`; every folder is made under a temp dir."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

from decisions import adr, adrlog, format2
from tests.builders import Cli, Full, released_texts, tree
from tests.hermetic import REPO
from tests.test_d48_format2_writes import on_day

# s4f8 R3: the source of a release line whose ADR took its text from the archive
ARCHIVED = "/".join(("decisions", adrlog.ARCHIVE, format2.LEDGER_NAME))


class Fixture(Cli, Full):
    """b1's `Full` fixture: statements of every kind, an imported ADR, milestone 0."""

    def refused(self, *argv):
        """`argv` run, exit 2 and nothing written: its stderr on one line."""
        before = tree(self.tmp)
        code, out, err = self.run_verb(*argv)
        self.assertEqual((code, out), (2, ""), err)
        self.assertEqual(tree(self.tmp), before)
        return " ".join(err.split())

    def edit(self, relative, old, new):
        """Replace `old` by `new` in the file at `relative`, once."""
        text = self.read(relative).decode("utf-8")
        self.assertIn(old, text)
        self.write(relative, text.replace(old, new, 1))


class F1Export(Fixture):
    """B1: `statements --export` refuses a ledger whose `DECISIONS.md` or block differs
    from its render (I5), naming the first difference; nothing written."""

class F2Placeholder(Fixture):
    """B2: `release` refuses each text `accept` refuses in a prose decision, propose's
    placeholder line among them, by `accept`'s own check."""

class F3LineEnds(Fixture):
    """B3: the release line's digest is the digest of the bytes written, whatever the
    file's line ends; `render --check` exits 0 after the release."""

    def ends(self, convert):
        """ADR C's file with its line ends made by `convert`, its log digest to match."""
        path = self.path("decisions", "%04d-job-logs.md" % self.c)
        with open(path, "rb") as handle:
            old = handle.read()
        new = convert(old)
        self.assertNotEqual(new, old)
        with open(path, "wb") as handle:
            handle.write(new)
        log = self.path("decisions", adrlog.LOG)
        with open(log, encoding="utf-8") as handle:
            text = handle.read()
        with open(log, "w", encoding="utf-8") as handle:
            handle.write(text.replace(adr.digest(old), adr.digest(new)))
        self.assertEqual(self.lint()[0], 0)
        return path

    def released(self, path):
        code, out, err = self.release(self.file(released_texts(self)))
        self.assertEqual((code, err), (0, ""), out)
        with open(path, "rb") as handle:
            data = handle.read()
        event = self.state().released[self.c][1]
        self.assertEqual(event["digest"], adr.digest(data))
        self.assertEqual(self.lint(), (0, self.lint()[1], ""))
        return data

    def state(self):
        return adrlog.fold(self.path("decisions"))

class F4Released(Fixture):
    """B4, N5: on a released ledger `convert` refuses and names `agentik spec propose`; so
    do `reject` and `answer` where they would bring an ADR with operations in."""

    NEW = ["new", "--title", "Refused jobs", "--stands", "Jobs are refused.", "--choice",
           "Log them?", "--option", "Log: each is logged", "--option", "Skip: none is",
           "--recommend", "Log", "--area", "Queue"]

    def setUp(self):
        super().setUp()
        self.asked = format2.next_number(self.ledger)
        code, out, err = self.run_verb(*(self.NEW + ["--statement",
                                                     "`spoold` MUST log each refused job."]))
        self.assertEqual(code, 0, out + err)
        code, out, err = self.release(self.file(released_texts(self)))
        self.assertEqual((code, err), (0, ""), out)
        self.at = min(at for at, _e in adrlog.fold(self.path("decisions")).released.values())

class F5Lint(Fixture):
    """N3: the lint refuses a release line whose `status` differs from the fold's status of
    that ADR just before it. N4: `release` refuses a FILE `source` holding a C0 control
    character or DEL."""

    def carry(self, number, status):
        """ADR `number`'s release line and its file's `status:` line made `status`, the
        digest to match, so that the line's status is the one fault."""
        folder = self.path("decisions")
        name = next(n for n in os.listdir(folder) if n.startswith("%04d-" % number))
        with open(os.path.join(folder, name), encoding="utf-8") as handle:
            old = handle.read()
        new = adr.with_status(old, status)
        with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
            handle.write(new)
        log = os.path.join(folder, adrlog.LOG)
        with open(log, encoding="utf-8") as handle:
            lines = handle.read().split("\n")
        at = adrlog.fold(folder).released[number][0]
        event = json.loads(lines[at - 1])
        event.update(status=status, digest=adr.digest(new))
        lines[at - 1] = adrlog.line(event)
        with open(log, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines))
        return at

    def released(self):
        code, out, err = self.release(self.file(released_texts(self)))
        self.assertEqual((code, err), (0, ""), out)

    def released_with(self, source):
        code, out, err = self.release(self.file(released_texts(self), source=source))
        self.assertEqual((code, err), (0, ""), out)


# F6: the code `outputs` runs; the recorder in the fix round's scratch set it to a copy of
# the pin's `plugin/lib`, aeca6b6, to record the digests below
LIB = os.path.join(REPO, "plugin", "lib")
DAY = "2026-12-01"


def outputs(lib, ledger, top, reads, writes):
    """[(argv, exit code, stdout, stderr)] of each verb of `reads` run on `ledger` by the
    code at `lib`, then of each of `writes` run on a copy of `top`, with the copy's files
    after it; every path under `top`, real or not, written `<top>`, and each git commit
    `<commit>`."""
    found = []

    def run(argv, where, cwd):
        done = subprocess.run([sys.executable, "-m", "decisions", "--no-input", argv[0],
                               "--ledger", where] + list(argv[1:]),
                              env=dict(os.environ, PYTHONPATH=lib), capture_output=True,
                              cwd=cwd, timeout=60)
        return done.returncode, done.stdout, done.stderr

    for argv in reads:
        found.append((argv,) + run(argv, ledger, top))
    for n, argv in enumerate(writes):
        copy = "%s-copy%d" % (top, n)
        shutil.copytree(top, copy, symlinks=True)
        try:
            argv = [os.path.join(copy, each[len("<top>/"):]) if each.startswith("<top>/")
                    else each for each in argv]
            done = run(argv, os.path.join(copy, os.path.relpath(ledger, top)), copy)
            files = sorted((name, data) for name, data in tree(copy).items()
                           if os.sep + ".git" + os.sep not in os.sep + name)
            found.append((argv,) + done + (files,))
        finally:
            shutil.rmtree(copy, True)
    text = repr(found)
    for each in sorted({top, os.path.realpath(top)}, key=len, reverse=True):
        text = text.replace(each + "-copy", "<top>-copy").replace(each, "<top>")
    # a git commit of the fixture differs by run; the edit gates `render` names gained
    # b3-gate-prefs' two files on main at 20a72cb
    text = re.sub(r"\b[0-9a-f]{40}\b", "<commit>", text)
    return text.replace(" and PREFERENCES.md and preferences/log.jsonl", "")


def digest_of(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class F6Unchanged(Fixture):
    """N2: b2's "Unchanged" ruling. On a ledger with no release line, every read verb and
    `render` and `statements --export` on a copy give the outputs the code at the pin, aeca6b6, gives: byte for byte, by the
    sha256 of their text, recorded from a copy of the pin's code."""

    # sha256 of `outputs(...)` at the pin, on `Full`; s4f3 R4: `questions` there counts the
    # 2 answered lines the import kept in `decisions/archive/answered.md`, where the pin
    # printed 0, and no other output differs. c1 R1: without `trace` and `milestone`, the
    # code at 3b04904 run on this fixture, its milestone lines written by hand (c1 R4)
    PIN_FULL = "3efc91745dfe30a61069daf31678f0d58160b8da8d213d3e98fc49eeb9e77726"

    def setUp(self):
        # s4f5 R2: the log's lines `Full` writes take one fixed day, so that `log`'s order
        # and text are the same on every day
        on_day(self, DAY)
        super().setUp()

    def full(self):
        self.assertEqual(self.lint()[0], 0)
        reads = [["show", str(n)] for n in (1, 2, self.a, self.b, self.c, self.d, self.e)]
        reads += [["find", "jobs"], ["find", "queue"], ["log"], ["log", "1"], ["log", "2"],
                  ["log", str(self.b)], ["log", str(self.e)], ["render", "--check"],
                  ["render", "--lint"], ["questions"]]
        writes = [["render"], ["statements", "--export", "<top>/export.json"]]
        return outputs(LIB, self.ledger, self.repo, reads, writes)

    # The same comparison on this repo's own `decisions/`, read from git at 20a72cb, was
    # green at 5212339 and is not kept: it needed the commit in the checkout's history, and
    # the suite allows no skip (review r1 N2; the coordinator's read).


class F7Imported(Fixture):
    """b2's leftover: `render --lint` and `doctor` count no released imported ADR as not
    converted; before the release they count it."""
