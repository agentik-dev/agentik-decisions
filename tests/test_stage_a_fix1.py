"""Stage A fix round 1 (review r1 of a1 to a3): rows f1 to f5. f1 `convert` refuses a
conversion draft whose decision is prose (B1); f2 `migrate --plan` and `--import` refuse an
entry whose paragraph is in the form of an operation (B2); f3 `accept` refuses a
`supersedes` that names an ADR of the same batch (N2); f4 the lint refuses `supersedes` on
a log line that is not an accept line (N3); f5 `accept` refuses a heading line in a
decision in prose (N1). The project is the made-up print daemon `spoold`; every folder is
made under a temp dir."""

from tests.test_d67a_coverage_draft import FRONT, SENTENCE1, SENTENCE2
from tests.test_d67c_convert import Base as ConvertBase

PROSE_DRAFT = FRONT + (
    "## Decision\n"
    "The daemon keeps three limits, each a setting.\n\n"
    "## Consequences\n\n"
    "## Coverage\n"
    "- dropped (restated in prose): %s\n"
    "- dropped (restated in prose): %s\n" % (SENTENCE1, SENTENCE2))
HOLDS_OPERATIONS = "a conversion draft's decision holds operations"


class F1Convert(ConvertBase):
    """B1: a conversion draft whose `## Decision` is prose is refused, nothing written."""

    def test_f1_preview_refuses_a_prose_draft(self):
        said = self.preview_refused(PROSE_DRAFT, HOLDS_OPERATIONS,
                                    "proposed/0002-three-limits.md:")
        self.assertNotIn("Traceback", said)

    def test_f1_source_refuses_a_prose_draft(self):
        self.converted_setup()
        self.write_d2(PROSE_DRAFT)
        said = self.refused("convert", "2", "--source", "the owner")
        self.assertIn(HOLDS_OPERATIONS, said)
        self.assertIn("nothing written", said)
