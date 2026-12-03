"""ux7 (the UX review of 2026-12-03): a pushed row's `next:` names the verb that closes it,
and an owed box by its text. Every home, repo and row is made here under the temp folder,
with made-up names."""

from tests.test_rw2b_close import Depot

# R3: main's keys at the pin, 002fda3, written out rather than read from the module.
MAIN_KEYS = ("row", "repo", "level", "from", "depends_on", "waits", "state", "stale", "branch",
             "worktree", "tip", "dirty", "past", "record", "head", "gate", "ruling", "owed",
             "next", "cut", "asks")


class Next(Depot):

    def line(self, name):
        code, out, _ = self.rows()
        self.assertEqual(code, 0, out)
        return next(l for l in out.splitlines() if l.startswith(name + "  "))

    def test_r1_every_box_ticked_names_the_close(self):
        self.pushed("p1-crate", owed=("- [x] the install", "- [x] the line"))
        got = self.view()["p1-crate"]
        self.assertEqual(got["state"], "pushed")
        self.assertEqual(got["next"], {"text": "agentik decisions rows close p1-crate",
                                       "command": None})
        self.assertTrue(self.line("p1-crate").endswith(
            "  next: agentik decisions rows close p1-crate"), self.line("p1-crate"))

    def test_r1_no_owed_section_names_the_close(self):
        self.pushed("p2-crate", owed=())
        self.assertEqual(self.view()["p2-crate"]["next"]["text"],
                         "agentik decisions rows close p2-crate")
