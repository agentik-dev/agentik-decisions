"""Stage B fix 1 (history: REVIEW-2026-12-10-stage-b-r1, the coordinator's ruling): the
review's findings B1 to B4 and N1 to N5 against b1-statements-export and b2-release, and
b2's leftover in `format2.imported_line`. Rows f1 to f7 are the fix round's items. The
project is the made-up print daemon `spoold`; every folder is made under a temp dir."""

import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from unittest import mock

from decisions import adr, adrlog, format2
from tests.test_b1_statements_export import Full, tree
from tests.test_b2_release import Cli, released_texts, text_of
from tests.hermetic import REPO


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

    def test_f1_a_stale_view_is_refused(self):
        old = self.s["%d.1" % self.b]
        self.edit("DECISIONS.md", old, old.replace("size", "SIZE"))
        line = self.read("DECISIONS.md").decode("utf-8").split("\n").index(
            "- %d.1 %s" % (self.b, old.replace("size", "SIZE"))) + 1
        self.assertEqual(self.lint()[0], 1)
        err = self.refused("statements", "--export", self.out)
        self.assertIn("statements: DECISIONS.md differs from its render, first at line %d; "
                      "`agentik decisions render --check` shows the difference, and "
                      "`agentik decisions render` writes it; nothing written" % line, err)

    def test_f1_a_stale_block_is_refused(self):
        self.edit("CLAUDE.md", "- 1.0 `spoold` writes", "- 1.0 `spoold` WRITES")
        line = self.read("CLAUDE.md").decode("utf-8").split("\n").index(
            "- 1.0 `spoold` WRITES each job to the queue before it prints. A job that fails "
            "stays in the queue.") + 1
        self.assertEqual(self.lint()[0], 1)
        err = self.refused("statements", "--export", self.out)
        self.assertIn("statements: CLAUDE.md differs from its render, first at line %d; "
                      % line, err)

    def test_f1_a_fresh_ledger_exports(self):
        self.assertEqual(self.lint()[0], 0)
        self.exported()


class F2Placeholder(Fixture):
    """B2: `release` refuses each text `accept` refuses in a prose decision, propose's
    placeholder line among them, by `accept`'s own check."""

    def test_f2_the_placeholder_line_is_refused(self):
        texts = released_texts(self)
        first = sorted(texts)[0]
        for text in (format2.PLACEHOLDER % first, "  %s  \n" % (format2.PLACEHOLDER % 77)):
            texts[first] = text
            err = self.refused("release", self.file(texts))
            self.assertIn("ADR %d's `## Decision` is still propose's placeholder line; write "
                          "the decision in its place. Nothing written." % first, err)

    def test_f2_the_check_is_accepts(self):
        texts = released_texts(self)
        first = sorted(texts)[0]
        texts[first] = format2.PLACEHOLDER % first
        with mock.patch.object(adrlog, "prose_text_refusals",
                               wraps=adrlog.prose_text_refusals) as shared:
            self.refused("release", self.file(texts))
        self.assertIn(mock.call(first, format2.PLACEHOLDER % first), shared.call_args_list)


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

    def test_f3_a_crlf_file(self):
        data = self.released(self.ends(lambda old: old.replace(b"\n", b"\r\n")))
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
        self.assertIn(b"\r\n## Decision\r\n%s\r\n" % text_of(self.c).encode("utf-8"), data)

    def test_f3_a_file_of_mixed_line_ends(self):
        def mixed(old):
            head, tail = old.split(b"\n## Context", 1)
            return head + b"\n## Context" + tail.replace(b"\n", b"\r\n")
        data = self.released(self.ends(mixed))
        self.assertTrue(data.startswith(b"---\n"))
        self.assertIn(b"\r\n", data)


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

    def test_f4_convert_refuses(self):
        for argv in (["--draft"], ["--preview"], ["--source", "the owner"]):
            err = self.refused("convert", "1", *argv)
            self.assertIn("convert: a conversion writes statements, and this ledger was "
                          "released at log.jsonl:%d, so it holds no statement; write the "
                          "statement with `agentik spec propose`; nothing written" % self.at,
                          err)
        self.assertEqual(self.lint()[0], 0)

    def test_f4_reject_refuses_a_draft_with_operations(self):
        err = self.refused("reject", str(self.asked), "--reason", "not now")
        self.assertIn("reject: ADR %d holds operations, and this ledger was released at "
                      "log.jsonl:%d, so it holds no statement; write the statement with "
                      "`agentik spec propose`. Nothing written." % (self.asked, self.at), err)

    def test_f4_reject_takes_a_draft_in_prose(self):
        draft = self.path("decisions", "proposed",
                          next(n for n in os.listdir(self.path("decisions", "proposed"))
                               if n.startswith("%04d-" % self.asked)))
        with open(draft, encoding="utf-8") as handle:
            text = handle.read()
        head, rest = text.split("\n## Decision\n", 1)
        with open(draft, "w", encoding="utf-8") as handle:
            handle.write(head + "\n## Decision\nEach refused job is logged.\n"
                         + rest[rest.index("\n## Consequences\n"):])
        code, out, err = self.run_verb("reject", str(self.asked), "--reason", "not now")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.lint()[0], 0)

    def test_f4_answer_refuses_a_draft_with_operations(self):
        err = self.refused("answer", str(self.asked), "--pick", "Log", "--source", "the owner")
        self.assertIn("ADR %d holds operations, and this ledger was released at "
                      "log.jsonl:%d, so it holds no statement; write the statement with "
                      "`agentik spec propose`." % (self.asked, self.at), err)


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

    def test_f5_the_carried_status_is_the_folds(self):
        self.released()
        self.assertEqual(self.lint()[0], 0)
        for number, status, was in ((self.c, "superseded", "accepted"),
                                    (self.a, "accepted", "superseded"),
                                    (self.e, "accepted", "rejected"),
                                    (1, "accepted", "imported")):
            at = self.carry(number, status)
            code, out, _err = self.lint()
            self.assertEqual((code, out),
                             (1, "log.jsonl:%d: the release line of ADR %d carries the status "
                                 "%s, and the fold reads %s just before it\n"
                                 % (at, number, status, was)))
            self.carry(number, was)
            self.assertEqual(self.lint()[0], 0)

    def test_f5_a_source_with_a_control_character_is_refused(self):
        for source in ("the owner\x01", "the owner\x7f", "the\x00owner", "the owner\x1f"):
            err = self.refused("release", self.file(released_texts(self), source=source))
            self.assertIn("release: the source of %s holds a control character; nothing "
                          "written" % self.file(released_texts(self)), err)

    def test_f5_blanks_in_a_source_are_one_space(self):
        self.released_with("the\towner's\n batch")
        self.assertEqual({e["source"] for _a, e in adrlog.fold(
            self.path("decisions")).released.values()}, {"the owner's batch"})

    def released_with(self, source):
        code, out, err = self.release(self.file(released_texts(self), source=source))
        self.assertEqual((code, err), (0, ""), out)


# F6: the code `outputs` runs; the recorder in the fix round's scratch set it to a copy of
# the pin's `plugin/lib`, aeca6b6, to record the digests below
LIB = os.path.join(REPO, "plugin", "lib")
# The commit whose `decisions/` and `DECISIONS.md` are the input of `F6Unchanged`'s second
# proof: a fixed input, so that the digest recorded at the pin holds
INPUT = "20a72cb"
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

    # sha256 of `outputs(...)` at the pin, on `Full` and on this repo's `decisions/` at INPUT
    PIN_FULL = "64b7261441da70c126c1449f89fdafafe5fe7d84329271a67ed3ccaf8d28dbbd"
    PIN_OWN = "e0c09e40445bf2b700a92518b34be4c54d3d4a62e76925dd9dfeab833b9bf508"

    def full(self):
        # the log's lines `Full` writes today take one fixed day, so that `log`'s order and
        # text are the same on every day
        log = self.path("decisions", adrlog.LOG)
        with open(log, encoding="utf-8") as handle:
            text = handle.read()
        with open(log, "w", encoding="utf-8") as handle:
            handle.write(text.replace('"date":"%s"' % datetime.date.today().isoformat(),
                                      '"date":"%s"' % DAY))
        self.assertEqual(self.lint()[0], 0)
        reads = [["show", str(n)] for n in (1, 2, self.a, self.b, self.c, self.d, self.e)]
        reads += [["find", "jobs"], ["find", "queue"], ["log"], ["log", "1"], ["log", "2"],
                  ["log", str(self.b)], ["log", str(self.e)], ["render", "--check"],
                  ["render", "--lint"], ["trace"], ["trace", "--lint"],
                  ["milestone", "0"], ["questions"]]
        writes = [["render"], ["statements", "--export", "<top>/export.json"]]
        return outputs(LIB, self.ledger, self.repo, reads, writes)

    def test_f6_statements_of_every_kind(self):
        self.assertEqual(self.full().count("(['"), 7 + 13 + 2)
        self.assertEqual(digest_of(self.full()), self.PIN_FULL)

    def own(self):
        top = os.path.join(tempfile.mkdtemp(dir=self.tmp), "own")
        os.makedirs(top)
        done = subprocess.run("git -C %s archive %s decisions DECISIONS.md | tar -x -C %s"
                              % (REPO, INPUT, top), shell=True, capture_output=True)
        if done.returncode != 0 or not os.path.isfile(os.path.join(top, "DECISIONS.md")):
            self.skipTest("no commit %s in this checkout's history" % INPUT)
        ledger = os.path.join(top, "DECISIONS.md")
        self.assertEqual(adrlog.fold(os.path.join(top, "decisions")).released, {})
        reads = [["show", "1"], ["show", "6"], ["show", "9"], ["find", "ledger"], ["log"],
                 ["log", "1"], ["log", "7"], ["render", "--check"], ["render", "--lint"],
                 ["trace"], ["questions"]]
        writes = [["render"], ["statements", "--export", "<top>/export.json"]]
        return outputs(LIB, ledger, top, reads, writes)

    def test_f6_this_repos_decisions(self):
        self.assertEqual(digest_of(self.own()), self.PIN_OWN)


class F7Imported(Fixture):
    """b2's leftover: `render --lint` and `doctor` count no released imported ADR as not
    converted; before the release they count it."""

    def test_f7_before_the_release(self):
        code, out, _err = self.run_verb("render", "--lint")
        self.assertEqual(code, 0)
        self.assertIn("render: 3 imported ADRs are not converted: 1, 3, 4\n", out)
        self.assertTrue(format2.doctor_line(self.ledger)[1].endswith(", 3 imported"))

    def test_f7_after_the_release(self):
        code, out, err = self.release(self.file(released_texts(self)))
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(adrlog.fold(self.path("decisions")).status(1), "imported")
        code, out, _err = self.run_verb("render", "--lint")
        self.assertEqual(code, 0)
        self.assertNotIn("not converted", out)
        state, said = format2.doctor_line(self.ledger)
        self.assertEqual(state, "ok")
        self.assertNotIn("imported", said)
