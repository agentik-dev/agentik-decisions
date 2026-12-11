"""Stage A fix round 1 (review r1 of a1 to a3): rows f1 to f5. f1 `convert` refuses a
conversion draft whose decision is prose (B1); f2 `migrate --plan` and `--import` refuse an
entry whose paragraph is in the form of an operation (B2); f3 `accept` refuses a
`supersedes` that names an ADR of the same batch (N2); f4 the lint refuses `supersedes` on
a log line that is not an accept line (N3); f5 `accept` refuses a heading line in a
decision in prose (N1). The project is the made-up print daemon `spoold`; every folder is
made under a temp dir."""

import os
import shutil

from tests.test_d64_migrate_plan import E1, E3, E6
from tests.test_d65_migrate_import import Base as ImportBase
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


BODIES = (
    ("retires", "- retires the old cap. Each limit is a setting.", "`- retires `"),
    ("own", "- 2.5 `spoold` MUST keep three limits.", "`- 2.5 `"),
    ("other", "- 3.1 is the old rule, and the daemon keeps three limits.", "`- 3.1 `"))


def operation_ledger(body):
    """A format-1 ledger whose entry 2, on line 11, has the paragraph `body`."""
    entry = "2. **Three limits.** %s (2026-01-03; the owner)" % body
    return "\n".join(["# Decisions for spoold", "", "## In force", "", "### Every session", "",
                      E1, "", "### Build", "", entry, "", E3, "", "## Superseded", "", E6, ""])


class F2Import(ImportBase):
    """B2: an entry whose paragraph starts in the form of an operation is a problem that
    blocks the import: `--plan` lists it and exits 1, `--import` refuses it up front."""

    def fresh(self, body):
        """The ledger of `body` in a new repo, the last case's removed."""
        os.chdir(self.tmp)
        shutil.rmtree(os.path.join(self.tmp, "spoold"), True)
        self.build(operation_ledger(body), questions=None, claude=True)

    def test_f2_plan_lists_the_entry(self):
        for key, body, start in BODIES:
            with self.subTest(key=key):
                self.fresh(body)
                lines = self.plan(code=1)
                self.assertIn("these problems block the import:", lines)
                self.assertTrue(lines[-1].endswith(
                    ":11: entry 2's paragraph starts %s, the form of an operation, so it "
                    "cannot be the decision of an ADR in prose; reword its start" % start),
                    lines)

    def test_f2_import_refuses_up_front(self):
        for key, body, start in BODIES:
            with self.subTest(key=key):
                self.fresh(body)
                said = self.refused("migrate", "--import")
                self.assertIn(":11: entry 2's paragraph starts %s, the form of an operation"
                              % start, said)
                self.assertIn("nothing written", said)
                self.assertFalse(os.path.exists(self.path("decisions")))
