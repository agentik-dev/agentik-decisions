"""s4f5 (design/packets/s4f5-test-today.md): no test fails because the run crosses
midnight. R1: the tool reads today's date at `common.today()` alone, looked up at call
time. The fixtures are d53's (the question of the made-up print daemon `spoold`) and
expire's (a temp repo with a dated NICE_TO_HAVE.md)."""

import datetime
import os
from unittest import mock

from decisions import common
from tests import test_d53_format2_questions as d53
from tests import test_expire

DAY = datetime.date(2031, 3, 4)


class R1Answer(d53.Fixture):
    """R1: one patch of `common.today` dates the line `answer` writes."""

    def test_r1_answer_writes_the_patched_day(self):
        with mock.patch.object(common, "today", return_value=DAY):
            self.made(accept=(3,))
            self.ok(*d53.new_argv(extra=d53.DRAFTED))
            self.ok("answer", "4", "--pick", "Keep TCP", "--source", "2027-01-02")
        self.assertEqual(self.read(os.path.join(self.decisions, "answered.md")),
                         "- 4. Diagnostics socket: Keep TCP (2031-03-04; 2027-01-02)\n")


class R1Expire(test_expire.Fixture):
    """R1: one patch of `common.today` sets the day `expire` reads ages against."""

    def test_r1_expire_takes_the_patched_day(self):
        with mock.patch.object(common, "today", return_value=DAY):
            v = self.view()
        self.assertEqual(v["today"], "2031-03-04")
        ages = {e["line"]: e["age"] for e in v["repos"][0]["expired"]}
        self.assertEqual(ages[10], (DAY - test_expire.TODAY).days + 15)
