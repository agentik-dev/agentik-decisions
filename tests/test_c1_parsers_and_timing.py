"""c1-parsers-and-timing: the parser, convert and timing rows. R1 (n279): `describe --json`
is held to 1.0 s of the child's CPU time, not wall time. R3 (n265): `convert`'s coverage
refusal names the extra row. R4 (n267): `common.TEMP_PREFIX`, read by `commit_texts` and
`migrate.temp_prefix` with no `inspect`. R5 (n268): `questions.parse` refuses a heading
number too long to hold. R2 (n214) is not built: s4a's R1 keeps `- retires N.0` parsing,
and d65's `accept` takes `(rewords N.0)`. Temp homes and temp repos only."""

import collections
import resource
import time
import unittest
from unittest import mock

from tests import test_ak6_plug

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


if __name__ == "__main__":
    unittest.main()
