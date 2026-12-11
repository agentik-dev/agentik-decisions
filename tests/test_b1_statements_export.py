"""b1-statements-export (design/packets/b1-statements-export.md): `agentik decisions
statements --export FILE`, the one JSON file that hands a ledger's statements to another
tool. Rows r1 to r3 are the packet's rulings: r1 the verb and its refusals, r2 the content,
r3 the schema page; `Own` exports a copy of this repo's `decisions/`. The project is the
made-up print daemon `spoold`; every folder is made under a temp dir."""

import io
import os

import decisions
from tests.test_a2_prose_views import Ledger
from tests.test_d46_adr_log import SOUND, make, name

FORMAT1 = "# Decisions\n\n## In force\n"


def tree(top):
    """{relative path: bytes} of every file under `top`."""
    found = {}
    for here, _dirs, files in os.walk(top):
        for each in files:
            path = os.path.join(here, each)
            with open(path, "rb") as handle:
                found[os.path.relpath(path, top)] = handle.read()
    return found


class Runs:
    """`statements` as the CLI runs it, its exit code, stdout and stderr."""

    def statements(self, *argv, ledger=None):
        out, err = io.StringIO(), io.StringIO()
        code = decisions.main(["--no-input", "statements", "--ledger", ledger or self.ledger]
                              + list(argv), out=out, err=err)
        return code, out.getvalue(), err.getvalue()


class R1Verb(Runs, Ledger):
    """R1: the verb writes FILE and nothing else, or refuses and writes nothing. d46's sound
    folder, whose lint is clean."""

    ENTRIES = SOUND

    def target(self):
        return os.path.join(self.tmp, "out", "export.json")

    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.tmp, "out"))

    def refused(self, *argv, ledger=None):
        before = tree(self.tmp)
        code, out, err = self.statements(*argv, ledger=ledger)
        self.assertEqual((code, out), (2, ""), err)
        self.assertEqual(tree(self.tmp), before)
        return err

    def test_r1_writes_the_file_and_one_line(self):
        before = tree(self.tmp)
        code, out, err = self.statements("--export", self.target())
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(out, "statements: wrote %s: 5 ADRs, 2 statements in force, "
                         "0 milestones\n" % self.target())
        after = tree(self.tmp)
        self.assertIn(os.path.join("out", "export.json"), after)
        del after[os.path.join("out", "export.json")]
        self.assertEqual(after, before)

    def test_r1_export_is_required(self):
        err = self.refused()
        self.assertIn("--export", err)

    def test_r1_refuses_a_format1_ledger(self):
        with open(self.ledger, "w", encoding="utf-8") as handle:
            handle.write(FORMAT1)
        err = self.refused("--export", self.target())
        self.assertIn("statements reads a format-2 ledger; this one is format 1", err)

    def test_r1_refuses_a_lint_problem_and_names_the_first(self):
        self.put(name(30), make(30, ["- 30.1 `spoold` MUST log each job."]))
        err = self.refused("--export", self.target())
        self.assertIn("the ledger's lint reports 1 problem; the first: ADR 30:", err)
        self.assertIn("render --check", err)

    def test_r1_refuses_a_file_that_exists(self):
        with open(self.target(), "w", encoding="utf-8") as handle:
            handle.write("kept\n")
        err = self.refused("--export", self.target())
        self.assertIn("exists", err)
        with open(self.target(), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "kept\n")

    def test_r1_refuses_a_file_inside_the_adr_folder(self):
        for place in (os.path.join(self.folder, "export.json"),
                      os.path.join(self.folder, "archive", "export.json"),
                      os.path.join(self.tmp, "out", "..", "decisions", "export.json")):
            err = self.refused("--export", place)
            self.assertIn("inside the ADR folder", err)

    def test_r1_refuses_a_folder_that_does_not_exist(self):
        err = self.refused("--export", os.path.join(self.tmp, "none", "export.json"))
        self.assertIn("cannot write", err)
