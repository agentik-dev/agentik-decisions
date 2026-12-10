"""s4b (design/packets/s4b-gherkin-and-results.md): the S4 rows of the Gherkin reader, the
results readers and `trace`. Each class is one ruling, R1 to R5; each case rebuilds a
review note's case from its words in a temp folder. The features are d64's spool daemon
`spoold`, made up."""

import json
import os
import socket
import subprocess
import sys
import time
import unittest

import decisions
from decisions import adrlog, cucumber, gherkin, results, trace
from decisions.common import Refusal
from tests.test_d60_trace import Base

LIB = os.path.dirname(os.path.dirname(os.path.abspath(decisions.__file__)))

ONE = """Feature: Spool
  Scenario: A job prints
    Given a job
"""
OUTLINE = """Feature: Spool sizes
  Scenario Outline: A job of <size> prints
    Given a job of <size>

    Examples:
      | size |
      | 1    |
      | 2    |
      | 3    |
"""
LATE_STEP = OUTLINE + "    Then the job prints\n"
LATE_BACKGROUND = """Feature: Spool
  Scenario: A job prints
    Given a job

  Background:
    Given a printer
"""
STEP_AFTER = "This line follows an Examples table's rows and is not a row; Gherkin refuses it."
BACKGROUND_AFTER = ("This Background follows a scenario or another Background; Gherkin "
                    "allows one, before the first scenario of its feature or rule.")


def many(index, count=10):
    """A feature of `count` scenarios, at lines 2, 4, and so on."""
    return "Feature: Spool %d\n" % index + "".join(
        "  Scenario: Job %d\n    Given a job\n" % n for n in range(count))


class Folder(Base):
    """A temp repo `spoold` without git: the rulings read files only."""

    def setUp(self):
        super().setUp()
        self.repo = os.path.join(self.tmp, "spoold")
        os.makedirs(self.repo)

    def path(self, *parts):
        return os.path.join(self.repo, *parts)

    def link(self, target, *parts):
        os.symlink(target, self.path(*parts))

    def read(self, *parts):
        """(sorted (path relative to the repo, line) of each test, problems)."""
        tests, problems = gherkin.read_folder(self.path(*parts))
        return sorted((os.path.relpath(t.path, self.repo), t.line) for t in tests), problems


class R1(Folder):
    """R1 (n220): `read_folder` reads each regular file once, passes over what is no
    regular file, and reports illegal Gherkin as a problem."""

    def test_r1_a_file_link_to_a_file_read_is_passed_over(self):
        self.write("features/a.feature", ONE)
        os.makedirs(self.path("features", "sub"))
        self.link(os.path.join("..", "a.feature"), "features", "sub", "dup.feature")
        self.assertEqual(self.read("features"), ([("features/a.feature", 2)], []))
        self.assertEqual(gherkin.feature_paths(self.path("features")),
                         [self.path("features", "a.feature")])

    def test_r1_a_file_link_to_a_file_the_walk_does_not_read_is_read_under_its_name(self):
        self.write("features/one.txt", ONE)
        self.link("one.txt", "features", "b.feature")
        self.assertEqual(self.read("features"), ([("features/b.feature", 2)], []))

    def test_r1_a_hard_link_is_read_once(self):
        self.write("features/a.feature", ONE)
        os.link(self.path("features", "a.feature"), self.path("features", "b.feature"))
        self.assertEqual(self.read("features"), ([("features/a.feature", 2)], []))

    def test_r1_a_fifo_is_passed_over_under_5_s(self):
        self.write("features/a.feature", ONE)
        os.mkfifo(self.path("features", "pipe.feature"))
        code = ("import sys; from decisions import gherkin; "
                "tests, problems = gherkin.read_folder(sys.argv[1]); "
                "print(len(tests), problems)")
        try:
            done = subprocess.run([sys.executable, "-c", code, self.path("features")],
                                  env=dict(os.environ, PYTHONPATH=LIB), capture_output=True,
                                  text=True, timeout=5)
        except subprocess.TimeoutExpired:
            self.fail("read_folder waited on the FIFO for 5 s")
        self.assertEqual((done.returncode, done.stdout), (0, "1 []\n"), done.stderr)

    def test_r1_a_socket_is_passed_over(self):
        self.write("features/a.feature", ONE)
        os.chdir(self.path("features"))
        held = socket.socket(socket.AF_UNIX)
        self.addCleanup(held.close)
        held.bind("sock.feature")
        self.assertEqual(self.read("features"), ([("features/a.feature", 2)], []))

    def test_r1_a_step_after_an_examples_tables_rows_is_a_problem(self):
        self.write("features/a.feature", ONE)
        self.write("features/late.feature", LATE_STEP)
        self.assertEqual(self.read("features"), (
            [("features/a.feature", 2)],
            ["%s:10: %s" % (self.path("features", "late.feature"), STEP_AFTER)]))

    def test_r1_a_background_after_a_scenario_is_a_problem(self):
        self.write("features/late.feature", LATE_BACKGROUND)
        self.assertEqual(self.read("features"), (
            [], ["%s:5: %s" % (self.path("features", "late.feature"), BACKGROUND_AFTER)]))

    def test_r1_legal_text_reads_as_before(self):
        self.write("features/o.feature", OUTLINE + "\n    # a comment\n    @slow\n"
                   "    Examples: more\n      Big jobs.\n      | size |\n      | 4    |\n")
        self.write("features/b.feature", "Feature: B\n  Background:\n    Given a printer\n"
                   "  Scenario: A\n    Given a job\n      | a |\n    Then it prints\n")
        self.assertEqual(self.read("features"), (
            [("features/b.feature", 4), ("features/o.feature", 5),
             ("features/o.feature", 13)], []))


if __name__ == "__main__":
    unittest.main()
