"""c5 (design/packets/c5-milestone-after-m1.md): m1's review notes N1, N3 and N4 on a
milestone's view across a conversion and on nested repos. R1 and R2 use fixture L, d65's,
imported, and m1's ADR 2 converted to 2.1 to 2.4; R3 uses d63's fixture D. The project is
the made-up print daemon `spoold`. Classes R1 to R3 are the packet's rulings."""

import os

from decisions import adr, adrlog
from tests.test_d63_milestone_accept import EXTRA, Base as D63Base
from tests.test_d64_migrate_plan import git
from tests.test_d67a_coverage_draft import OWN
from tests.test_d67b_convert_log import DATE, Base as D67bBase
from tests import test_m1_milestone_rows as m1
from tests.test_m1_milestone_rows import DROPPED, LIMITS, REVERSAL, SOURCE


def retiring(ident):
    """ADR 9 with its statement 9.1 and `retires ident`."""
    return (OWN % "").replace("from `spoold.conf`.\n",
                              "from `spoold.conf`.\n- retires %s\n" % ident, 1)


class Fixture(D67bBase):
    """m1's fixture L with milestone 1 accepted, and its conversion of ADR 2."""

    # m1's helpers, without importing m1's class R1, whose tests would run here too
    milestone, log_of, commit, first, convert = (
        m1.R1.milestone, m1.R1.log_of, m1.R1.commit, m1.R1.first, m1.R1.convert)

    def events(self):
        return adrlog.read(self.path("decisions", adrlog.LOG))

    def put(self, events):
        with open(self.path("decisions", adrlog.LOG), "w", encoding="utf-8") as handle:
            handle.write("".join(adrlog.line(event) + "\n" for event in events))

    def clean(self):
        code, out, err = self.run_cli("render", "--check")
        self.assertEqual(code, 0, out + err)


class R1(Fixture):
    """R1 (N1): a hand-edited log, lint clean, with ADR 2's import line after milestone 1's
    acceptance owes what the log `migrate` writes owes, where that import line is first."""

    def moved(self, events):
        """`events` with ADR 2's import line moved after milestone 1's acceptance, and that
        acceptance's `log` one less, so the lint stays clean."""
        events = [dict(event) for event in events]
        at = next(n for n, e in enumerate(events) if e["event"] == "import" and e["adr"] == 2)
        line = events.pop(at)
        accept = next(n for n, e in enumerate(events) if e["event"] == "milestone-accept")
        events[accept]["log"] -= 1
        events.insert(accept + 1, line)
        return events

    def views(self, *numbers):
        """What `log --milestone 1` prints but its accept line, whose `log` the edit
        changes, and what `milestone open M` prints for each M of `numbers`."""
        log = "".join(line for line in self.log_of(1).splitlines(True)
                      if " milestone-accept 1 " not in line)
        return [log] + [self.milestone("open", str(m))[1] for m in numbers]

    def both(self, *numbers):
        """The views of the log in date order, then of the same log hand-edited."""
        ordered = self.events()
        before = self.views(*numbers)
        self.put(self.moved(ordered))
        self.clean()
        after = self.views(*numbers)
        self.put(ordered)
        return before, after

    def test_r1_an_import_after_an_acceptance_owes_as_in_date_order(self):
        self.first()
        self.milestone("open", "2", "--title", "Second")
        before, after = self.both(2)
        self.assertIn("2.0   in force\n", before[0])
        self.assertNotIn("since", before[1])
        self.assertEqual(after, before)

    def test_r1_after_the_conversion_the_next_milestone_owes_as_in_date_order(self):
        self.first()
        self.milestone("open", "2", "--title", "Second")
        self.commit("decisions")
        self.convert()
        self.milestone("open", "3", "--title", "Third")
        before, after = self.both(2, 3)
        self.assertNotIn("since", before[1])
        self.assertEqual(before[2].splitlines()[1:5], [
            "added since milestone 1's acceptance:", "2.4   uncited",
            "removed since milestone 1's acceptance:", DROPPED])
        self.assertEqual(after, before)
