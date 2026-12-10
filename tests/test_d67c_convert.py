"""d67c (design/packets/d67c-convert.md): `convert N`, an imported ADR rewritten in place
once, behind its coverage rows. Fixture L is d65's, imported in each test; draft D2 is
d67a's, which converts ADR 2 to statements 2.1 to 2.3. Rows r3, r4, r5 and r8 are the
packet's."""

import os
import shutil

from tests.test_d67a_coverage_draft import D2, SKELETON, Base as D67aBase
from tests.test_d67a_coverage_draft import SENTENCE1, SENTENCE2

# The coverage rows of D2, as d67a writes them
ROWS = "- 2.1 to 2.3: %s\n- dropped (restates the settings file): %s\n" % (SENTENCE1,
                                                                          SENTENCE2)
STATEMENT1 = "- 2.1 `spoold` MUST queue at most ten jobs, as `queue_max` sets.\n"
STATEMENT2 = "- 2.2 `spoold` MUST give a job at most one printer, as `printers_max` sets.\n"
STATEMENT3 = "- 2.3 `spoold` MUST drop a job older than a day, as `age_max` sets.\n"
# SENTENCE1 cut at one blank, so that two rows rebuild it
HEAD1, REST1 = SENTENCE1.split(" ", 1)[0], SENTENCE1.split(" ", 1)[1]


def with_rows(rows):
    """D2 with its coverage rows replaced by `rows`."""
    return D2.replace(ROWS, rows)


class Base(D67aBase):
    """Fixture L imported and committed; `convert` and its refusals."""

    def preview_refused(self, text=None, *names):
        """`convert 2 --preview` on draft `text` (none written when `text` is False): exit
        2, nothing written, each of `names` in the refusal."""
        self.converted_setup()
        if text is not False:
            self.write_d2(text)
        said = self.refused("convert", "2", "--preview")
        for name in names:
            self.assertIn(name, said)
        self.assertIn("nothing written", said)
        return said

    def fresh(self):
        """The repo removed, so that one test builds fixture L again."""
        os.chdir(self.tmp)
        shutil.rmtree(self.repo)


class Checks(Base):
    """R3: what `convert N` checks, each a refusal with nothing written."""

    def test_r3_no_draft(self):
        self.preview_refused(False, "no draft of ADR 2", "convert 2 --draft")

    def test_r3_the_skeleton_as_written(self):
        said = self.preview_refused(SKELETON, "proposed/0002-three-limits.md:15",
                                    "not an operation")
        self.assertNotIn("Traceback", said)

    def test_r3_a_question_mark_row(self):
        self.preview_refused(with_rows(ROWS.replace("- 2.1 to 2.3:", "- ?:")),
                             "proposed/0002-three-limits.md:22", "`?`")

    def test_r3_a_row_one_byte_short(self):
        said = self.preview_refused(with_rows(ROWS[:-2] + "\n"),
                                    "proposed/0002-three-limits.md:23")
        place = len(SENTENCE1) + 1 + len(SENTENCE2)
        self.assertIn("character %d" % place, said)

    def test_r3_a_row_removed(self):
        said = self.preview_refused(with_rows(ROWS.split("\n")[0] + "\n"),
                                    "proposed/0002-three-limits.md:22", "after the last row")
        self.assertIn("character %d" % (len(SENTENCE1) + 1), said)

    def test_r3_rows_in_another_order(self):
        first, second = ROWS.splitlines(keepends=True)
        self.preview_refused(with_rows(second + first), "proposed/0002-three-limits.md:22",
                             "character 1,")

    def test_r3_a_target_the_draft_does_not_add(self):
        for target in ("2.4", "3.1", "2.0"):
            with self.subTest(target=target):
                rows = ROWS.replace("- 2.1 to 2.3: %s" % SENTENCE1, "- 2.1 to 2.3: %s\n- %s: %s"
                                    % (HEAD1, target, REST1))
                self.preview_refused(with_rows(rows), "proposed/0002-three-limits.md:23",
                                     target, "does not add")
                self.fresh()
        said = self.preview_refused(with_rows(ROWS.replace("2.1 to 2.3", "2.1 to 2.4")),
                                    "proposed/0002-three-limits.md:22", "2.4")
        self.assertIn("does not add", said)

    def test_r3_statements_out_of_order(self):
        said = self.preview_refused(D2.replace(STATEMENT2, ""),
                                    "proposed/0002-three-limits.md:16", "2.3", "2.2")
        self.assertIn("in order", said)

    def test_r3_a_statement_with_no_keyword(self):
        self.preview_refused(D2.replace("MUST queue", "queues"), "2.1",
                             "no RFC 2119 keyword")

    def test_r3_a_retires_line(self):
        self.preview_refused(D2.replace(STATEMENT3, STATEMENT3 + "- retires 1.0\n"),
                             "proposed/0002-three-limits.md:18", "retires 1.0")

    def test_r3_a_rewording(self):
        self.preview_refused(D2.replace(STATEMENT3, STATEMENT3[:-1] + " (rewords 3.0)\n"),
                             "proposed/0002-three-limits.md:17", "rewords 3.0")

    def test_r3_the_area_changed(self):
        self.preview_refused(D2.replace("area: Build", "area: Transport"), "Transport",
                             "Build")

    def test_r3_no_coverage_section(self):
        self.preview_refused(D2.split("## Coverage")[0], "## Coverage")
