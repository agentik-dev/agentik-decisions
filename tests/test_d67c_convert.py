"""d67c (design/packets/d67c-convert.md): `convert N`, an imported ADR rewritten in place
once, behind its coverage rows. Fixture L is d65's, imported in each test; draft D2 is
d67a's, which converts ADR 2 to statements 2.1 to 2.3. Rows r3, r4, r5 and r8 are the
packet's."""

import os
import shutil

from tests.test_d45_format_guard import snapshot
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


class Preview(Base):
    """R4: `convert N --preview` prints the conversion and writes nothing."""

    def previewed(self, text=None):
        self.converted_setup()
        self.write_d2(text)
        before = snapshot(self.repo)
        code, out, err = self.run_cli("convert", "2", "--preview")
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(snapshot(self.repo), before)
        return out.splitlines()

    def test_r4_d2(self):
        lines = self.previewed()
        self.assertEqual(lines[0], "Convert ADR 2 Three limits (Build): 2 rows of 2.0 to 3 "
                         "statements, 0 to the context, 0 to a preference, 1 dropped.")
        self.assertEqual(lines[1:3], ["dropped:", "  restates the settings file: %s"
                                      % SENTENCE2])
        self.assertEqual(lines[3:6], ["  " + line[2:-1] for line in
                                      (STATEMENT1, STATEMENT2, STATEMENT3)])
        diff = lines[6:]
        self.assertEqual(diff[:2], ["--- DECISIONS.md", "+++ DECISIONS.md (after)"])
        self.assertEqual(len([line for line in diff if line.startswith("-- 2.0 ")]), 1)
        for line in (STATEMENT1, STATEMENT2, STATEMENT3):
            self.assertIn("+" + line[:-1], diff)
        # the block names ADR 2 by its title alone, so only the live view changes
        self.assertEqual(len([line for line in diff if line.startswith("--- ")]), 1, diff)

    def test_r4_a_statement_from_no_sentence(self):
        lines = self.previewed(with_rows(ROWS.replace("2.1 to 2.3", "2.1 to 2.2")))
        self.assertEqual(lines[5], "  %s  [from no sentence of 2.0]" % STATEMENT3[2:-1])
        self.assertEqual(lines[3], "  " + STATEMENT1[2:-1])

    def test_r4_a_row_of_two_sentences_a_context_row_and_a_preference_row(self):
        rows = "- 2.1 to 2.3: %s Each limit\n- context: is a\n- preference: setting.\n" \
            % SENTENCE1
        lines = self.previewed(with_rows(rows))
        self.assertEqual(lines[:3], [
            "Convert ADR 2 Three limits (Build): 3 rows of 2.0 to 3 statements, 1 to the "
            "context, 1 to a preference, 0 dropped.", "dropped: none",
            "preference: setting."])
        self.assertIn("warning: the coverage row at decisions/proposed/0002-three-limits.md:22 "
                      "holds 2 sentences; a row maps one sentence or a clause of one",
                      lines)

    def test_r4_preview_takes_no_source(self):
        self.converted_setup()
        self.write_d2()
        said = self.refused("convert", "2", "--preview", "--source", "x")
        self.assertIn("--source", said)
