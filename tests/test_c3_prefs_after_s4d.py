"""c3 (design/packets/c3-prefs-after-s4d.md): s4d's review notes on the preferences log
and the axes file, rulings R1 to R5. The log's fixtures are d50's, the two preferences of
the made-up print-queue daemon `spoold`; the axes file is d58's SMALL. Every file is made
under a temp folder."""

import os
import tempfile
import unittest
from unittest import mock

from decisions import axes, preferences
from decisions.common import Refusal
from tests import test_d58_preferences_axes as d58
from tests.test_d50_preferences_log import ADD1, ADD2, SEQUENCE
from tests.test_d55_preferences_verbs import P2_ADD, Fixture, add_argv


def refusals(log, event):
    return preferences.check(log, event)[0]


def bold(title, **more):
    """The bold head of P1's paragraph as the log of one add with `title` renders it."""
    rendered = preferences.render([dict(ADD1, title=title, **more)])
    line = [row for row in rendered.splitlines() if row.startswith("**P1. ")][0]
    return line[:line.index("** ") + 2]


class R1(unittest.TestCase):
    """R1 (review 1, N2): a title that ends in `.` or `?`, a blank after it or not, renders
    one stop."""

    def test_r1_a_title_ending_a_full_stop_and_a_blank_renders_one_stop(self):
        for title in ("Two. ", "Two.\n", "Two.\t", "Two."):
            with self.subTest(title=title):
                self.assertEqual(bold(title), "**P1. Two.**")

    def test_r1_a_title_ending_a_question_mark_keeps_it_and_adds_no_stop(self):
        for title in ("Why?", "Why? ", "Why?\n"):
            with self.subTest(title=title):
                self.assertEqual(bold(title), "**P1. Why?**")

    def test_r1_a_title_ending_a_question_mark_before_its_replaces(self):
        self.assertEqual(bold("Why?", replaces="user:P2"), "**P1. Why? (in place of user:P2)**")
        self.assertEqual(bold("Two. ", replaces="user:P2"), "**P1. Two (in place of user:P2).**")

    def test_r1_a_title_with_no_stop_still_gets_one(self):
        self.assertEqual(bold("Files before a service"), "**P1. Files before a service.**")

    def test_r1_the_file_still_equals_its_render(self):
        events = [dict(ADD1, title="Why? ")]
        self.assertEqual(preferences.lint(preferences.render(events), events), [])


if __name__ == "__main__":
    unittest.main()
