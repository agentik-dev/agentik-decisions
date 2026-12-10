"""c6 (design/packets/c6-batch-after-s4f2.md): review 1 of s4f2, notes N1 and N2, on
`Batch` and `Cut`. The fixture is d48's: a temp git repo made by `git init` and
`init --format 2`, with the design's drafts for the made-up print daemon `spoold`. Rows
r1 and r2 are the packet's rulings."""

import os

from tests.test_d45_format_guard import snapshot
from tests.test_d46_adr_log import S91, make
from tests.test_d48_format2_writes import ADR3, ADR5, ADR9, Base
from tests.test_s4f2_format2_writes import ADR15, X15, Y15

TWICE = "\u2717 accept refused accept: ADR %d is named twice in the batch. Nothing written."


class R1Twice(Base):
    """N1: a number named twice is reported before any fault of a `--except` cut."""

    def test_r1_twice_before_a_statement_the_draft_lacks(self):
        repo = self.repo(drafts={9: ADR9})
        for mode in (["--source", "s"], ["--preview"]):
            with self.subTest(mode=mode):
                said = self.refused(repo, "accept", "9", "9", "--except", "9.7", *mode)
                self.assertIn(TWICE % 9, said)
                self.assertNotIn("names no statement", said)

    def test_r1_twice_before_each_cut_fault(self):
        unparsable = make(5, ["- 5.1 `spoold` MUST stop.", "* not an operation"],
                          status="proposed")
        repo = self.repo(drafts={5: unparsable, 9: ADR9})
        cases = {
            "not an identifier": ("9", "--except", "nine"),
            "every statement cut": ("9", "--except", "9.1"),
            "an unparsable draft": ("5", "--except", "5.1"),
        }
        for name, (number, flag, ident) in sorted(cases.items()):
            for mode in (["--source", "s"], ["--preview"]):
                with self.subTest(case=name, mode=mode):
                    said = self.refused(repo, "accept", number, number, flag, ident, *mode)
                    self.assertEqual(said, TWICE % int(number))

    def test_r1_twice_among_others(self):
        repo = self.repo(drafts={3: ADR3, 9: ADR9})
        said = self.refused(repo, "accept", "3", "9", "3", "--except", "9.7", "--preview")
        self.assertEqual(said, TWICE % 3)


class R2Retires(Base):
    """N2: an ADR whose every statement `--except` cuts keeps its `retires` lines in its
    draft, and the preview says they go to the draft."""

    def test_r2_preview_lists_the_retires_lines(self):
        repo = self.repo(drafts={3: ADR3, 5: ADR5, 9: ADR9})
        self.ok("accept", "3", "--source", "s")
        before = snapshot(repo)
        out = self.ok("accept", "5", "9", "--except", "9.1", "--preview")
        self.assertEqual(snapshot(repo), before)
        self.assertIn("\nleft in a draft: 9.1 %s\nleft in a draft: retires 3.1\n"
                      "left in a draft: retires 3.2 (unbuilt)\n--- DECISIONS.md" % S91, out)
        self.assertIn("Not accepted: ADR 9, every statement it adds left out", out)

    def test_r2_preview_matches_what_is_written(self):
        self.repo(drafts={3: ADR3, 5: ADR5, 15: ADR15})
        self.ok("accept", "3", "--source", "s")
        draft = os.path.join(self.decisions, "proposed", "0015-draft.md")
        text = self.read(draft)
        out = self.ok("accept", "5", "15", "--except", "15.1", "--except", "15.2",
                      "--preview")
        self.assertIn("\nleft in a draft: 15.1 %s\nleft in a draft: 15.2 %s\n"
                      "left in a draft: retires 3.1\n--- DECISIONS.md" % (X15, Y15), out)
        out = self.ok("accept", "5", "15", "--except", "15.1", "--except", "15.2",
                      "--source", "s")
        self.assertIn("Not accepted: ADR 15, every statement it adds left out", out)
        self.assertEqual(self.read(draft), text)
        self.assertIn("- retires 3.1\n", text)
