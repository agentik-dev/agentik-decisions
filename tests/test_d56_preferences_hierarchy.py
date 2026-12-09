"""d56 (design/packets/d56-preferences-hierarchy.md): the two preferences files above a
repo's, the set in force across the three, the ADR keys `drawn-from` and `departs-from`, and
the views `prefs --drawn` and `prefs --departs`. The fixture: a temp home whose
`.claude/CLAUDE.md` names a format-2 ledger holding `P4`; the parent folder's `CLAUDE.md`
names a second one holding `P1`; under it the temp git repo of d55, the made-up print daemon
`spoold`, with the design's `P1` and `P2` and the design's ADR 9 drawn from `P1`. Rows r1 to
r7 and r1_render are the packet's."""

import os
import shutil
from unittest import mock

from decisions import preferences
from tests.test_d45_format_guard import snapshot
from tests.test_d48_format2_writes import ADR3, ADR9, FRONT, Base
from tests.test_d50_preferences_log import P1_TEXT, P2_TEXT, STATE
from tests.test_d55_preferences_verbs import P1_TITLE, P2_TITLE, P2_ADD, add_argv

BLOCK = ("<!-- BEGIN GENERATED: decisions -->\nGenerated from `%s` by `agentik decisions "
         "render`; edit the ledger and rerun it, never this block.\n"
         "<!-- END GENERATED: decisions -->\n")
P4_TITLE = "Structured logs"
P4_TEXT = ("Each tool logs one JSON object a line, even over free text, because a reader can "
           "filter it. It yields for a one-shot script.")
T1_TITLE = "One binary per tool"
T1_TEXT = ("Each tool ships one static binary, even over a runtime and its packages, because a "
           "host needs nothing else. It yields for a plugin of a host program.")
OPS = "Operations"


def keyed(text, *lines):
    """`text` with `lines` added last in its front matter."""
    return text.replace("\n---\n# ADR", "\n%s\n---\n# ADR" % "\n".join(lines), 1)


def event(ident, title, text, section=OPS, date="2026-11-01", **more):
    found = {"event": "prefer", "id": ident, "kind": "add", "date": date, "section": section,
             "title": title, "text": text, "source": "survey item 1"}
    found.update(more)
    return found


class Fixture(Base):

    def made(self, tree_names="hq/DECISIONS.md", user=True):
        """The repo with P1, P2 and the accepted ADRs 3 and 9, both drawn from P1; the
        user's ledger with P4 and the tree's with P1."""
        repo = self.repo(drafts={3: keyed(ADR3, "drawn-from: P1"),
                                 9: keyed(ADR9, "drawn-from: P1")})
        self.repo_path = repo
        self.home = os.environ["HOME"]
        self.user_ledger = os.path.join(self.home, "ledgers", "own", "DECISIONS.md")
        self.user_claude = os.path.join(self.home, ".claude", "CLAUDE.md")
        self.tree_ledger = os.path.join(self.tmp, "hq", "DECISIONS.md")
        self.tree_claude = os.path.join(self.tmp, "CLAUDE.md")
        if user:
            self.above(self.user_ledger, [event("P4", P4_TITLE, P4_TEXT)])
            self.write(self.user_claude, BLOCK % "~/ledgers/own/DECISIONS.md")
        self.above(self.tree_ledger, [event("P1", T1_TITLE, T1_TEXT)])
        self.write(self.tree_claude, BLOCK % tree_names)
        self.ok(*add_argv())
        self.ok(*P2_ADD)
        self.ok("accept", "3", "9", "--source", "question 9")
        return repo

    def above(self, ledger, events, front=FRONT):
        self.write(ledger, front + "# Decisions\n")
        self.write(os.path.join(os.path.dirname(ledger), "preferences", "log.jsonl"),
                   "".join(preferences.line(e) + "\n" for e in events))

    def user_log(self):
        return os.path.join(os.path.dirname(self.user_ledger), "preferences", "log.jsonl")

    def tilde(self, path):
        real, home = os.path.realpath(path), os.path.realpath(self.home)
        return "~" + real[len(home):] if real.startswith(home + os.sep) else real


REPO_PART = ("P1 %s (%s)\n%s\n\nP2 %s (%s)\n%s\n"
             % (P1_TITLE, STATE, P1_TEXT, P2_TITLE, STATE, P2_TEXT))


class Effective(Fixture):

    def user_part(self):
        return "user: %s\nuser:P4 %s (%s)\n%s\n" % (self.tilde(self.user_ledger), P4_TITLE,
                                                     OPS, P4_TEXT)

    def tree_part(self):
        return "tree: %s\ntree:P1 %s (%s)\n%s\n" % (self.tilde(self.tree_ledger), T1_TITLE,
                                                     OPS, T1_TEXT)

    def repo_part(self):
        return "repo: %s\n%s" % (self.tilde(os.path.join(self.repo_path, "DECISIONS.md")),
                                 REPO_PART)

    def test_r1_three_files_in_order(self):
        self.made()
        code, out, err = self.run_cli("prefs")
        self.assertEqual((code, err), (0, ""), out + err)
        self.assertEqual(out, "\n".join((self.user_part(), self.tree_part(), self.repo_part())))
        self.assertTrue(out.startswith("user: ~/ledgers/own/DECISIONS.md\n"), out)

    def test_r1_user_file_missing_format1_or_no_log(self):
        self.made()
        expected = "\n".join((self.tree_part(), self.repo_part()))
        cases = [lambda: os.remove(self.user_claude),
                 lambda: self.write(self.user_ledger, "# Decisions\n"),
                 lambda: os.remove(self.user_log())]
        for spoil in cases:
            self.above(self.user_ledger, [event("P4", P4_TITLE, P4_TEXT)])
            self.write(self.user_claude, BLOCK % "~/ledgers/own/DECISIONS.md")
            spoil()
            code, out, err = self.run_cli("prefs")
            self.assertEqual((code, out, err), (0, expected, ""))

    def test_r1_a_log_above_that_cannot_be_read(self):
        self.made()
        with open(self.user_log(), "ab") as handle:
            handle.write(b"{not json\n")
        code, out, err = self.run_cli("prefs")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(out, "\n".join((self.tree_part(), self.repo_part())))
        self.assertEqual(len(err.splitlines()), 1, err)
        self.assertTrue(err.startswith("prefs: warning: the user's preferences give nothing: "),
                        err)
        self.assertIn("log.jsonl:2", err)

    def test_r1_the_repo_is_the_tree(self):
        self.made(tree_names="spoold/DECISIONS.md")
        code, out, err = self.run_cli("prefs")
        self.assertEqual((code, err), (0, ""), out + err)
        self.assertEqual(out, "\n".join((self.user_part(), self.repo_part())))
        self.assertEqual(out.count("P2 "), 1)

    def test_r1_the_user_is_the_tree(self):
        self.made(tree_names=os.path.join(os.environ["HOME"], "ledgers", "own", "DECISIONS.md"))
        code, out, err = self.run_cli("prefs")
        self.assertEqual((code, err), (0, ""), out + err)
        self.assertEqual(out, "tree: %s\ntree:P4 %s (%s)\n%s\n\n%s"
                         % (self.tilde(self.user_ledger), P4_TITLE, OPS, P4_TEXT,
                            self.repo_part()))

    def test_r1_none_above_prints_as_d55(self):
        self.made(user=False)
        os.remove(self.tree_claude)
        self.assertEqual(self.ok("prefs"), REPO_PART)


P3_TITLE = "Logs as events"
P3_TEXT = ("`spoold` logs each job as one event line, even over a line of text, because the "
           "queue's tools read it back. It yields for a crash before the log opens.")
REPLACING = add_argv(P3_TITLE, P3_TEXT, "survey item 3", OPS, ["--replaces", "user:P4"])


class Replaces(Fixture):

    def test_r2_a_replaced_preference_is_left_out(self):
        repo = self.made()
        self.ok(*REPLACING)
        out = self.ok("prefs")
        self.assertNotIn("user:P4", out.replace("(in place of user:P4)", ""))
        self.assertNotIn("user: ", out)
        self.assertIn("P3 %s (in place of user:P4) (%s)\n" % (P3_TITLE, OPS), out)
        self.assertIn("**P3. %s (in place of user:P4).** " % P3_TITLE,
                      self.read(os.path.join(repo, "PREFERENCES.md")))
        self.assertEqual(self.ok("prefs", "user:P4"),
                         "user:P4 %s (%s)\n%s\n" % (P4_TITLE, OPS, P4_TEXT))
        self.assertEqual(self.ok("prefs", "P2", "tree:P1", "user:P4"),
                         "user:P4 %s (%s)\n%s\n\ntree:P1 %s (%s)\n%s\n\nP2 %s (%s)\n%s\n"
                         % (P4_TITLE, OPS, P4_TEXT, T1_TITLE, OPS, T1_TEXT, P2_TITLE, STATE,
                            P2_TEXT))
        self.assertIn("tree:P9 is not in force", self.refused(repo, "prefs", "tree:P9"))
        self.assertIn("user:P1, tree:P4 are not in force",
                      self.refused(repo, "prefs", "user:P1", "tree:P4"))

    def test_r2_lint_warns_for_a_replaces_with_nothing_above(self):
        self.made()
        self.ok(*REPLACING)
        self.assertEqual(self.run_cli("prefs", "--lint"), (0, "", ""))
        with open(self.user_log(), "a", encoding="utf-8") as handle:
            handle.write(preferences.line({"event": "prefer", "id": "P4", "kind": "retire",
                                           "date": "2026-11-02", "source": "q"}) + "\n")
        code, out, err = self.run_cli("prefs", "--lint")
        self.assertEqual((code, out), (0, ""), err)
        self.assertEqual(err, "prefs: warning: P3 replaces user:P4, which is not in force in "
                         "the user's file.\n")
        self.assertNotIn("in place of", self.ok("prefs").split("P3 ")[0])


class ReplacesRefused(Fixture):

    def unchanged(self, *argv):
        before = (snapshot(self.tmp), snapshot(self.home))
        code, out, err = self.run_cli(*argv)
        self.assertEqual(code, 2, out + err)
        self.assertEqual((snapshot(self.tmp), snapshot(self.home)), before)
        return " ".join((out + err).split())

    def test_r3_replaces_names_nothing_in_force_above(self):
        self.made()
        said = self.unchanged(*add_argv(P3_TITLE, P3_TEXT, "s", OPS, ["--replaces", "user:P9"]))
        self.assertIn("--replaces user:P9 names no preference in force in the user's file", said)
        self.assertIn("nothing written", said)
        os.remove(self.tree_claude)
        for preview in ([], ["--preview"]):
            said = self.unchanged(*add_argv(P3_TITLE, P3_TEXT, "s", OPS,
                                            ["--replaces", "tree:P4"] + preview))
            self.assertIn("--replaces tree:P4 names the tree's preferences file, and none is "
                          "found", said)
        self.ok(*add_argv(P3_TITLE, P3_TEXT, "s", OPS, ["--replaces", "user:P4", "--preview"]))
