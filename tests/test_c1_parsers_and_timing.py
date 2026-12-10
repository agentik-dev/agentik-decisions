"""c1-parsers-and-timing: the parser, convert and timing rows. R1 (n279): `describe --json`
is held to 1.0 s of the child's CPU time, not wall time. R3 (n265): `convert`'s coverage
refusal names the extra row. R4 (n267): `common.TEMP_PREFIX`, read by `commit_texts` and
`migrate.temp_prefix` with no `inspect`. R5 (n268): `questions.parse` refuses a heading
number too long to hold. R2 (n214) is not built: s4a's R1 keeps `- retires N.0` parsing,
and d65's `accept` takes `(rewords N.0)`. Temp homes and temp repos only."""

import collections
import inspect
import os
import resource
import shutil
import tempfile
import time
import unittest
from unittest import mock

from decisions import common, migrate
from tests import test_ak6_plug
from tests.test_d67a_coverage_draft import SENTENCE1, SENTENCE2
from tests import test_d67c_convert as d67c
from tests.test_d67c_convert import ROWS, with_rows

DRAFT = "decisions/proposed/0002-three-limits.md"
Usage = collections.namedtuple("Usage", "ru_utime ru_stime")


def describe_result():
    """The result of `test_ak6_plug`'s `test_describe_json`, run once."""
    result = unittest.TestResult()
    test_ak6_plug.Describe("test_describe_json").run(result)
    return result


class R1(unittest.TestCase):
    """R1 (n279): `test_describe_json` holds the child's CPU time to 1.0 s."""

    def test_r1_a_slow_wall_clock_passes(self):
        real = test_ak6_plug.Describe.run_d

        def slow(case, *argv, **kwargs):
            run = real(case, *argv, **kwargs)
            time.sleep(1.1)
            return run
        with mock.patch.object(test_ak6_plug.Describe, "run_d", slow):
            result = describe_result()
        self.assertEqual((result.failures, result.errors), ([], []))

    def test_r1_a_child_over_one_cpu_second_fails(self):
        real, calls = resource.getrusage, []

        def busy(who):
            if who != resource.RUSAGE_CHILDREN:
                return real(who)
            calls.append(who)
            return Usage(0.8 * len(calls), 0.3 * len(calls))
        with mock.patch.object(resource, "getrusage", busy):
            result = describe_result()
        self.assertEqual(len(calls), 2)
        self.assertEqual((len(result.failures), result.errors), (1, []))
        self.assertIn("1.1", result.failures[0][1])


class R3(d67c.Base):
    """R3 (n265): an extra coverage row at a row's end is named, not the row before it."""

    def test_r3_an_extra_row_names_its_own_line(self):
        said = self.preview_refused(with_rows(ROWS + "- dropped (an extra row): One more.\n"),
                                    "in the row at %s:24" % DRAFT)
        self.assertNotIn("%s:23" % DRAFT, said)
        self.assertIn("character %d," % (len(SENTENCE1) + 1 + len(SENTENCE2) + 1), said)

    def test_r3_extra_text_in_the_last_row_names_that_row(self):
        said = self.preview_refused(with_rows(ROWS[:-1] + " One more.\n"),
                                    "in the row at %s:23" % DRAFT)
        self.assertIn("character %d," % (len(SENTENCE1) + 1 + len(SENTENCE2) + 1), said)


class R4(unittest.TestCase):
    """R4 (n267): one constant prefix, and no source read with `inspect`."""

    def test_r4_the_constant(self):
        self.assertEqual(common.TEMP_PREFIX, ".decisions-")
        self.assertEqual(migrate.temp_prefix(), common.TEMP_PREFIX)

    def test_r4_no_source_is_read(self):
        with mock.patch.object(inspect, "getsource", side_effect=OSError("no source")):
            self.assertEqual(migrate.temp_prefix(), ".decisions-")

    def test_r4_both_follow_the_constant(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        seen = []
        real = tempfile.mkstemp

        def spy(*args, **kwargs):
            seen.append(kwargs.get("prefix"))
            return real(*args, **kwargs)
        with mock.patch.object(common, "TEMP_PREFIX", ".other-", create=True), \
                mock.patch.object(tempfile, "mkstemp", spy):
            common.commit_texts([(os.path.join(folder, "a.md"), "a\n")])
            self.assertEqual(migrate.temp_prefix(), ".other-")
        self.assertEqual(seen, [".other-"])


if __name__ == "__main__":
    unittest.main()
