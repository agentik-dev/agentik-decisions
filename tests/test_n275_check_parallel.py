"""n275: `make test` runs the venv run and the floor run at the same time.

Each test copies `Makefile`, `src/`, `plugin/lib/` and the harness into a temp repo
(test_makefile's `Gate`) and runs `make test` there with stdout and stderr in one
log. Both runs go through a wrapper script that names the run in N275_RUN and may
force its exit; the floor is such a wrapper over this python, so no real floor is
needed. Each run's stderr prints before its stdout, as tests/run.py writes them. The
fixture module tests/test_meet.py prints one line to each stream and,
when N275_MARKS names a folder, writes its run's marker there and waits for the
other run's marker: in series the first run waits in vain and fails.
"""

import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

from tests.test_makefile import Gate

MEET = """import os
import sys
import time
import unittest

RUN = os.environ.get("N275_RUN", "venv")


class Meet(unittest.TestCase):

    def test_meet(self):
        print("suite: the %s run, stdout" % RUN)
        sys.stdout.flush()
        sys.stderr.write("suite: the %s run, stderr\\n" % RUN)
        marks = os.environ.get("N275_MARKS")
        if marks:
            open(os.path.join(marks, RUN), "w").close()
            other = os.path.join(marks, "floor" if RUN == "venv" else "venv")
            deadline = time.monotonic() + 15
            while not os.path.exists(other):
                self.assertLess(time.monotonic(), deadline,
                                "the %s run: the other run never started" % RUN)
                time.sleep(0.05)
"""

WRAPPER = """#!/bin/sh
N275_RUN=%(name)s
export N275_RUN
"%(python)s" "$@"
code=$?
exit %(exit)s
"""


class Parallel(Gate):

    def setUp(self):
        super().setUp()
        self.write(os.path.join("tests", "test_meet.py"), MEET)
        self.commit("meet")
        self.bin = tempfile.mkdtemp(prefix="decisions-n275-bin-")
        self.addCleanup(shutil.rmtree, self.bin, True)
        self.marks = tempfile.mkdtemp(prefix="decisions-n275-marks-")
        self.addCleanup(shutil.rmtree, self.marks, True)

    def wrapper(self, name, exit=None):
        path = os.path.join(self.bin, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(WRAPPER % {"name": name, "python": sys.executable,
                                    "exit": "$code" if exit is None else exit})
        os.chmod(path, stat.S_IRWXU)
        return path

    def run_test(self, venv_exit=None, floor_exit=None, floor=None, meet=False):
        """`make test`, stdout and stderr in one log as a gate job keeps it."""
        if floor is None:
            floor = self.wrapper("floor", floor_exit)
        env = dict(os.environ, N275_MARKS=self.marks) if meet else dict(os.environ)
        return subprocess.run(["make", "--no-print-directory", "PY=" + self.wrapper("venv", venv_exit),
                               "FLOOR=" + floor, "test"], cwd=self.root, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, timeout=120, env=env)

    def assertExit(self, run, code):
        if code == 0:
            self.assertEqual(run.returncode, 0, run.stdout)
        else:
            self.assertEqual(run.returncode, 2, run.stdout)
            self.assertRegex(run.stdout, r"make: \*\*\* \[test\] Error %d\n" % code)

    def assertOrder(self, log, *lines):
        """Each of `lines` is in `log` once, in this order."""
        at = []
        for line in lines:
            self.assertEqual(log.count(line), 1, "%r in:\n%s" % (line, log))
            at.append(log.index(line))
        self.assertEqual(at, sorted(at), log)


class R1Parallel(Parallel):
    """R1: both runs start before either ends; the log prints the venv run whole, then the floor's."""

    def test_r1_both_runs_start_before_either_ends(self):
        run = self.run_test(meet=True)
        self.assertExit(run, 0)
        self.assertEqual(sorted(os.listdir(self.marks)), ["floor", "venv"])

    def test_r1_the_log_prints_the_venv_run_then_the_floor_run(self):
        floor = os.path.join(self.bin, "floor")
        run = self.run_test(meet=True)
        self.assertExit(run, 0)
        self.assertOrder(run.stdout, "test: tests/run.py at %s\n" % self.git("rev-parse", "HEAD"),
                         "suite: the venv run, stderr\n", "suite: the venv run, stdout\n",
                         "test: the floor, %s, tests/test_bounded.py excepted\n" % floor,
                         "suite: the floor run, stderr\n", "suite: the floor run, stdout\n")
        venv, _, floor_part = run.stdout.partition("test: the floor, ")
        self.assertEqual(len(re.findall(r"^skips: 0 allowed$", venv, re.M)), 1, run.stdout)
        self.assertEqual(len(re.findall(r"^skips: 0 allowed$", floor_part, re.M)), 1, run.stdout)


class R2Exit(Parallel):
    """R2: the exit is the venv run's when it is not 0, else the floor run's; a missing floor
    prints its line after the venv run and exits 2 when the venv run passed."""

    def test_r2_a_failing_venv_run_gives_its_own_code_and_the_floor_still_prints(self):
        run = self.run_test(venv_exit=3)
        self.assertExit(run, 3)
        self.assertOrder(run.stdout, "suite: the venv run, stdout\n",
                         "test: the floor, %s, tests/test_bounded.py excepted\n"
                         % os.path.join(self.bin, "floor"), "suite: the floor run, stdout\n")

    def test_r2_a_failing_floor_run_after_a_green_venv_run_gives_the_floors_code(self):
        self.assertExit(self.run_test(floor_exit=4), 4)

    def test_r2_when_both_fail_the_venv_runs_code_wins(self):
        self.assertExit(self.run_test(venv_exit=3, floor_exit=4), 3)

    def test_r2_both_green_is_0(self):
        self.assertExit(self.run_test(), 0)

    def test_r2_a_missing_floor_after_a_green_venv_run_is_2(self):
        absent = os.path.join(self.bin, "absent")
        run = self.run_test(floor=absent)
        self.assertExit(run, 2)
        self.assertOrder(run.stdout, "suite: the venv run, stdout\n", "skips: 0 allowed\n",
                         "test: the floor unrun, no %s\n" % absent)
        self.assertNotIn("test: the floor, ", run.stdout)

    def test_r2_a_missing_floor_after_a_failing_venv_run_prints_its_line_and_gives_the_venvs_code(self):
        absent = os.path.join(self.bin, "absent")
        run = self.run_test(venv_exit=3, floor=absent)
        self.assertExit(run, 3)
        self.assertOrder(run.stdout, "suite: the venv run, stdout\n",
                         "test: the floor unrun, no %s\n" % absent)


BOUNDED = """import os
import unittest


class Bounded(unittest.TestCase):

    def test_venv_only(self):
        run = os.environ.get("N275_RUN", "venv")
        print("bounded: the %s run" % run)
        self.assertEqual(run, "venv")
"""


class R3Fixture(Parallel):
    """R3: the module runs the recipe on a temp copy with a fake floor; the floor run
    still takes FLOOR_TESTS, each module but tests/test_bounded.py."""

    def test_r3_the_fake_floor_meets_the_venv_run_and_skips_test_bounded(self):
        self.write(os.path.join("tests", "test_bounded.py"), BOUNDED)
        self.commit("bounded")
        run = self.run_test(meet=True)
        self.assertExit(run, 0)
        self.assertEqual(sorted(os.listdir(self.marks)), ["floor", "venv"])
        venv, line, floor = run.stdout.partition(
            "test: the floor, %s, tests/test_bounded.py excepted\n" % os.path.join(self.bin, "floor"))
        self.assertTrue(line, run.stdout)
        self.assertIn("bounded: the venv run\n", venv)
        self.assertNotIn("bounded:", floor)
        self.assertIn("suite: the floor run, stdout\n", floor)
        # the runs' output files stay in the recipe's temp folder, outside the tree
        left = [line for line in self.git("status", "--porcelain").splitlines()
                if "__pycache__" not in line]
        self.assertEqual(left, [])
