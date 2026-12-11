"""c6 (design/packets/c6-batch-after-s4f2.md): review 1 of s4f2, notes N1 and N2, on
`Batch` and `Cut`. The fixture is d48's: a temp git repo made by `git init` and
`init --format 2`, with the design's drafts for the made-up print daemon `spoold`. Rows
r1 and r2 are the packet's rulings."""


from tests.test_d46_adr_log import make
from tests.test_d48_format2_writes import ADR3, ADR9, Base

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
