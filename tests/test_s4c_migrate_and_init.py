"""s4c (design/packets/s4c-migrate-and-init.md): the S4 rows of `migrate` and `init`. The
fixtures are d64's and d65's fixture L, a temp git repo holding the made-up spool daemon
`spoold`'s format-1 ledger. Classes r1 to r6 are the packet's rulings."""

import os

from tests.test_d64_migrate_plan import LEDGER, QUESTIONS as BROKEN
from tests.test_d65_migrate_import import QUESTIONS, Base

# R1: a second entry 1, and an entry 5 whose paragraph ends in a parenthetical with no date
TWICE = "1. **Queue twice.** Again. (2026-01-09; the owner)"
SMALL = "5. **Small.** The queue stays small (it is small)"
PROBLEMS = LEDGER.replace("### Build\n", "### Build\n\n%s\n\n%s\n" % (TWICE, SMALL))


class R1(Base):
    """R1 (n247): `--plan N` and the plan's problems."""

    def test_r1_plan_n_exits_1_and_counts_the_problems(self):
        self.build(PROBLEMS)
        lines = self.plan("4", code=1)
        self.assertTrue(lines[0].startswith("4 Spool folder (Build): "), lines)
        self.assertEqual(lines[-1], "DECISIONS.md: 3 problems block the import; `agentik "
                         "decisions migrate --plan` lists them")
        self.assertEqual(len(lines), 6, lines)

    def test_r1_one_problem_is_said_once(self):
        self.build(LEDGER.replace("### Build\n", "### Build\n\n%s\n" % TWICE))
        lines = self.plan("4", code=1)
        self.assertEqual(lines[-1], "DECISIONS.md: 1 problem blocks the import; `agentik "
                         "decisions migrate --plan` lists it")

    def test_r1_a_clean_ledger_plan_n_exits_0(self):
        self.build()
        self.assertEqual(len(self.plan("4")), 5)

    def test_r1_a_number_named_twice_prints_its_entry_once(self):
        self.build(PROBLEMS)
        lines = self.plan("1", code=1)
        self.assertEqual([line for line in lines if line.startswith("1 ")],
                         [line for line in lines if line.startswith("1 Queue first ")])
        self.assertEqual(len(set(lines)), len(lines), lines)

    def test_r1_an_entry_with_no_tail_keeps_its_parenthetical(self):
        self.build(PROBLEMS)
        lines = self.plan("5", code=1)
        self.assertEqual(lines[1], "  normative: The queue stays small (it is small)")
        self.assertIn(" %d bytes, " % len(SMALL.encode("utf-8")), lines[0])

    def test_r1_a_tail_with_a_date_stays_the_tail(self):
        self.build()
        lines = self.plan("2")
        self.assertIn("amended 2 times", lines[0])
        self.assertNotIn("2026", "".join(lines[1:]))

    def test_r1_question_file_problems_give_one_line(self):
        self.build(questions=BROKEN)
        lines = self.plan()
        said = [line for line in lines if "OPEN-QUESTIONS.md" in line and "problem" in line]
        self.assertEqual(said, ["OPEN-QUESTIONS.md has 2 lint problems of its own, which "
                                "block the import; `agentik decisions render --lint` lists "
                                "them"])
        self.assertEqual(len(set(lines)), len(lines), lines)

    def test_r1_a_whole_question_file_gives_no_line(self):
        self.build(questions=QUESTIONS)
        self.assertFalse([line for line in self.plan() if "lint problem" in line])

    def test_r1_the_whole_plan_still_lists_each_problem(self):
        self.build(PROBLEMS)
        lines = self.plan(code=1)
        self.assertEqual(lines[-4], "these lint problems block the import:")
        self.assertTrue(os.path.isfile(self.path("DECISIONS.md")))
