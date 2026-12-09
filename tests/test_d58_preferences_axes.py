"""d58 (design/packets/d58-preferences-axes.md): the axes file the plugin ships, its form and
its seven problems (r1), and `prefs --axes` (r3, r3_render). The fixture is d56's: a temp
home whose `.claude/CLAUDE.md` names a format-2 ledger, the parent folder's `CLAUDE.md`
naming a second one, and under it the temp git repo of the made-up print daemon `spoold`."""

import unittest

from decisions import axes

# A file in R1's form, two axes, made-up for the problems below
SMALL = """\
# Design axes

Two made-up axes.

## 1. Queues or a lock
- Order the jobs through a queue.
- Order the jobs through a lock file.

Shows in: two writers of one spool directory.

## 2. Polling or a signal
- Poll the spool directory.
- Wait for a signal from the writer.
Shows in: a daemon that picks up new jobs.
"""


# R2: the twelve titles, the design's four first
TWELVE = ["Files or a service", "Flags or a configuration language", "Own code or a dependency",
          "Stop on failure or continue degraded", "Refuse malformed input or repair it",
          "The case at hand or a general mechanism", "Keep the old interface or change it once",
          "Output for a person or for a program", "Measure before optimising or design for speed",
          "Deny by default or allow inside the boundary", "One platform or every platform",
          "A manual step with a check or an automated job"]


def axis(number, title="Axis", designs=2, shows=True):
    """The text of one axis part."""
    return "## %d. %s %d\n%s%s\n" % (number, title, number,
                                     "".join("- Design %d.\n" % k for k in range(designs)),
                                     "Shows in: a place.\n" if shows else "")


class Form(unittest.TestCase):

    def test_r1_parse_gives_the_axes_in_order(self):
        found = axes.parse(SMALL)
        self.assertEqual([(a.number, a.title, a.line) for a in found],
                         [(1, "Queues or a lock", 5), (2, "Polling or a signal", 11)])
        self.assertEqual(found[1].designs, ["Poll the spool directory.",
                                            "Wait for a signal from the writer."])
        self.assertEqual(found[0].shows, "two writers of one spool directory.")
        self.assertEqual(axes.problems(SMALL), [])

    def test_r1_no_axis(self):
        self.assertEqual(axes.problems("# Design axes\n\nNone yet.\n"),
                         [(1, "no axis; each starts with a line `## <n>. <Title>`")])

    def test_r1_more_than_twelve(self):
        text = "# Design axes\n\n" + "".join(axis(n) for n in range(1, 14))
        heads = [a.line for a in axes.parse(text)]
        self.assertEqual(axes.problems(text),
                         [(heads[12], "axis 13 is one more than the 12 a file holds")])

    def test_r1_a_number_out_of_order(self):
        text = "# Design axes\n\n" + axis(1) + axis(3)
        self.assertEqual(axes.problems(text), [(
            axes.parse(text)[1].line,
            "axis 2 is numbered 3; axes are numbered from 1 with no gap")])

    def test_r1_a_title_used_twice(self):
        text = SMALL.replace("Polling or a signal", "Queues or a lock")
        self.assertEqual(axes.problems(text), [
            (11, "the title Queues or a lock is used twice; axis 1 holds it first")])

    def test_r1_fewer_than_two_or_more_than_three_designs(self):
        one = SMALL.replace("- Order the jobs through a lock file.\n", "")
        self.assertEqual(axes.problems(one), [(5, "axis 1 has 1 design; an axis has two or "
                                                  "three")])
        four = SMALL.replace("- Poll the spool directory.\n",
                             "- Poll.\n- Watch.\n- Wait.\n")
        self.assertEqual(axes.problems(four), [(11, "axis 2 has 4 designs; an axis has two "
                                                    "or three")])

    def test_r1_a_missing_shows_in_line(self):
        for text in (SMALL.replace("Shows in: a daemon that picks up new jobs.\n", ""),
                     SMALL.replace("Shows in: a daemon that picks up new jobs.", "Shows in:")):
            self.assertEqual(axes.problems(text), [(11, "axis 2 has no `Shows in:` line")])

    def test_r1_a_design_that_holds_recommended(self):
        text = SMALL.replace("Wait for a signal from the writer.",
                             "Wait for a signal from the writer (Recommended).")
        self.assertEqual(axes.problems(text), [(13, "a design of axis 2 holds (Recommended); "
                                                    "no design is marked as the better one")])

    def test_r1_the_shipped_file(self):
        with open(axes.SHIPPED, encoding="utf-8") as handle:
            text = handle.read()
        self.assertTrue(text.startswith("# Design axes\n\n"), text[:40])
        self.assertEqual(axes.problems(text), [])
        found = axes.parse(text)
        self.assertEqual([a.title for a in found], TWELVE)
        for a in found:
            self.assertIn(len(a.designs), (2, 3), a)
            self.assertTrue(a.shows, a)
        self.assertEqual(len(found[0].designs), 3)
        for design in (d for a in found for d in a.designs):
            self.assertNotRegex(design.lower(), r"recommend|better|best|prefer|should")

    def test_r1_problems_come_by_line(self):
        text = SMALL.replace("## 2. Polling or a signal", "## 3. Queues or a lock").replace(
            "- Order the jobs through a queue.", "- Order the jobs (Recommended).")
        self.assertEqual([line for line, _sentence in axes.problems(text)], [6, 11, 11])
