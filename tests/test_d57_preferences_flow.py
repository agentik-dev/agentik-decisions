"""d57 (design/packets/d57-preferences-flow.md): the fifth log kind `confirm`, the question
`ask` puts after two departures from a preference, and the preference steps of the three
skills. The fixture is d56's: the made-up print daemon `spoold` with `P1` and `P2`, the
accepted ADRs 3 and 9 drawn from `P1`, and the files above it; then two accepted ADRs that
carry `departs-from: P1`, dated after `P1`'s last log line. Rows r1 to r5 are the packet's."""

import json
import os
from unittest import mock

from decisions import preferences
from tests.test_d45_format_guard import snapshot
from tests.test_d46_adr_log import make
from tests.test_d48_format2_writes import TODAY
from tests.test_d50_preferences_log import P1_TEXT, STATE
from tests.test_d55_preferences_verbs import P1_TITLE
from tests.test_d56_preferences_hierarchy import Fixture as D56, keyed

LATER = "2099-01-05"
CONFIRMED = "2099-01-10"


def departing(number, title, idents="P1", date=None):
    return keyed(make(number, ["- %d.1 `spoold` MAY keep `history.db` in SQLite." % number],
                      status="proposed", area="Queue", title=title),
                 "departs-from: %s" % idents)


class Fixture(D56):

    def departed(self, numbers=(12, 13), idents="P1"):
        """d56's repo, then the drafts `numbers` departing from `idents`, accepted on LATER."""
        repo = self.made()
        self.repo_dir = repo
        self.log_path = os.path.join(repo, "preferences", "log.jsonl")
        self.target = os.path.join(repo, "PREFERENCES.md")
        for number in numbers:
            self.draft(number, departing(number, "History in SQLite %d" % number, idents))
        with mock.patch("decisions.ask.today", return_value=LATER):
            self.ok("accept", *[str(n) for n in numbers] + ["--source", "q"])
        return repo

    def confirm(self, *argv, date=CONFIRMED):
        with mock.patch("decisions.ask.today", return_value=date):
            return self.run_cli("prefer", "confirm", *argv)

    def lines(self):
        return self.read(self.log_path).splitlines()


class R1(Fixture):

    def test_r1_confirm_appends_three_keys(self):
        self.departed()
        before = self.read(self.target)
        self.assertIn("prefs: 2 since P1's", self.ok("prefs", "--departs", "P1"))
        code, out, err = self.confirm("P1", "--source", "question 20")
        self.assertEqual((code, err), (0, ""), out + err)
        self.assertEqual(out, "prefer: P1 confirm, %s; PREFERENCES.md %d B\n"
                         % (P1_TITLE, os.path.getsize(self.target)))
        self.assertEqual(json.loads(self.lines()[-1]),
                         {"event": "prefer", "id": "P1", "kind": "confirm",
                          "date": CONFIRMED, "source": "question 20"})
        after = self.read(self.target)
        self.assertEqual(after, before.replace("revised: %s" % TODAY,
                                               "revised: %s" % CONFIRMED, 1))
        self.assertNotEqual(after, before)
        self.assertEqual(self.ok("prefs", "--departs", "P1"),
                         "prefs: 0 since P1's last change on %s\n" % CONFIRMED)
        self.assertEqual(preferences.fold(preferences.read(self.log_path)).live["P1"].revised,
                         CONFIRMED)

    def test_r1_confirm_preview_prints_no_checklist(self):
        repo = self.departed()
        before = snapshot(repo)
        code, out, err = self.confirm("P1", "--source", "q", "--preview")
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("A preference holds:", out)
        self.assertIn('"kind":"confirm"', out)
        self.assertIn("+revised: %s" % CONFIRMED, out)
        self.assertEqual(snapshot(repo), before)

    def test_r1_confirm_refusals(self):
        repo = self.departed()
        for argv, said in (
                (["prefer", "confirm", "P9", "--source", "s"], "P9 is not in force, so it "
                 "cannot be confirmed"),
                (["prefer", "confirm", "P1", "--text", "x", "--source", "s"],
                 "prefer confirm takes no --text"),
                (["prefer", "confirm", "--source", "s"], "names the preference")):
            with self.subTest(argv=argv):
                self.assertIn(said, self.refused(repo, *argv))
        events = preferences.read(self.log_path)
        hand = {"event": "prefer", "id": "P1", "kind": "confirm", "date": CONFIRMED,
                "text": "a even over b", "source": "s"}
        refusals, _warnings = preferences.check(events, hand)
        self.assertEqual(refusals, ["A confirm line holds id, date and source alone, and "
                                    "this one holds text."])
        retired = events + [{"event": "prefer", "id": "P2", "kind": "retire",
                             "date": CONFIRMED, "source": "s"}]
        self.assertEqual(preferences.check(retired, {"event": "prefer", "id": "P2",
                                                     "kind": "confirm", "date": CONFIRMED,
                                                     "source": "s"})[0],
                         ["P2 is not in force, so it cannot be confirmed."])
        with open(self.log_path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(hand) + "\n")
        said = self.refused(repo, "prefer", "confirm", "P1", "--source", "s")
        self.assertIn("(P1, confirm) would have been refused", said)

    def test_r1_log_without_confirm_renders_the_pins_bytes(self):
        events = [{"event": "prefer", "id": "P1", "kind": "add", "date": "2026-11-01",
                   "section": STATE, "title": P1_TITLE, "text": P1_TEXT, "source": "s"}]
        text = preferences.render(events)
        self.assertEqual(text, "---\nrevised: 2026-11-01\n---\n# Preferences\n\n%s\n\n## %s\n\n"
                         "**P1. %s.** %s\n" % (preferences.PREAMBLE, STATE, P1_TITLE, P1_TEXT))
        confirmed = events + [{"event": "prefer", "id": "P1", "kind": "confirm",
                               "date": "2026-12-01", "source": "s"}]
        self.assertEqual(preferences.render(confirmed),
                         text.replace("2026-11-01", "2026-12-01", 1))
        self.assertEqual(preferences.lint(preferences.render(confirmed), confirmed), [])


class R1Atomic(Fixture):

    def failing_at(self, step):
        real, calls = os.replace, []

        def replace(src, dst):
            calls.append(dst)
            if len(calls) == step:
                raise OSError(28, "No space left on device")
            return real(src, dst)
        return replace

    def test_r1_atomic(self):
        repo = self.departed()
        for step in (1, 2):
            with self.subTest(step=step):
                before = snapshot(repo)
                with mock.patch("os.replace", side_effect=self.failing_at(step)):
                    code, out, err = self.confirm("P1", "--source", "q")
                self.assertEqual(code, 2, out + err)
                self.assertIn("unwritable", out + err)
                self.assertEqual(snapshot(repo), before)
