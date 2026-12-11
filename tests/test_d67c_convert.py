"""d67c (design/packets/d67c-convert.md): `convert N`, an imported ADR rewritten in place
once, behind its coverage rows. Fixture L is d65's, imported in each test; draft D2 is
d67a's, which converts ADR 2 to statements 2.1 to 2.3. Rows r3, r4, r5 and r8 are the
packet's."""

import os
import shutil
from unittest import mock

from decisions import adr, cli, common, format2
from decisions.ask import today
from tests.test_d64_migrate_plan import git
from tests.test_d48_format2_writes import on_day
from tests.test_d45_format_guard import snapshot
from tests.test_d67a_coverage_draft import D2, D2_NAME, SKELETON, Base as D67aBase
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

    def setUp(self):
        on_day(self)               # s4f5 R2: the log's dates are one fixed day
        super().setUp()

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
        # stage A fix 1 (B1): the placeholder is prose, and a conversion draft holds operations
        said = self.preview_refused(SKELETON, "proposed/0002-three-limits.md:15",
                                    "a conversion draft's decision holds operations")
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


class Conversion(Base):
    """R5: `convert N --source S` rewrites the imported file once, in one write."""

    def imported_name(self):
        return next(name for name in os.listdir(self.path("decisions"))
                    if name.startswith("0002-"))

    def test_r5_d2(self):
        self.converted_setup()
        self.write_d2()
        name = self.imported_name()
        code, out, err = self.run_cli("convert", "2", "--source", "the owner")
        self.assertEqual((code, err), (0, ""), out)
        text = self.read("decisions", name).decode("utf-8")
        self.assertEqual(text, adr.with_status(format2.with_keys(D2, [("source", "the owner")]),
                                               "accepted"))
        self.assertIn("\nstatus: accepted\n", text)
        self.assertIn("\nsource: the owner\n", text)
        self.assertFalse(os.path.exists(self.path("decisions", "proposed", D2_NAME)))
        self.assertEqual(self.log()[-1], {
            "event": "convert", "adr": 2, "date": today(), "digest": adr.digest(text),
            "adds": ["2.1", "2.2", "2.3"], "retires": ["2.0"], "source": "the owner"})
        lines = out.splitlines()
        self.assertEqual(lines[:4], ["Converted: ADR 2, 3 statements, 1 dropped."] + [
            "  %s added: %s" % (line[2:5], line[6:-1])
            for line in (STATEMENT1, STATEMENT2, STATEMENT3)])
        self.assertTrue(lines[4].startswith("convert: wrote DECISIONS.md: "), lines)
        self.check(0)
        self.assertIn("ADR 2 is accepted", self.refused("convert", "2", "--source", "x"))
        self.assertIn("ADR 2 is accepted", self.refused("convert", "2", "--preview"))

    def test_r5_a_preference_row(self):
        self.converted_setup()
        self.write_d2(with_rows(ROWS.replace("- dropped (restates the settings file):",
                                             "- preference:")))
        code, out, err = self.run_cli("convert", "2", "--source", "the owner")
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(out.splitlines()[0], "Converted: ADR 2, 3 statements, 0 dropped.")
        self.assertIn("preference, not written; `agentik decisions prefer add` writes it: %s"
                      % SENTENCE2, out.splitlines())
        self.assertFalse(os.path.exists(self.path("PREFERENCES.md")))
        self.check(0)

    def test_r5_in_a_linked_worktree(self):
        self.converted_setup()
        linked = os.path.join(self.tmp, "linked")
        git(self.repo, "worktree", "add", "-q", "-b", "other", linked)
        os.makedirs(os.path.join(linked, "decisions", "proposed"))
        with open(os.path.join(linked, "decisions", "proposed", D2_NAME), "w",
                  encoding="utf-8") as handle:
            handle.write(D2)
        os.chdir(linked)
        before = snapshot(linked)
        code, out, err = self.run_cli("--ledger", "DECISIONS.md", "convert", "2", "--source",
                                      "x")
        self.assertEqual((code, out), (2, ""), err)
        self.assertIn("a linked worktree", err)
        self.assertEqual(snapshot(linked), before)

    def test_r5_on_another_branch(self):
        self.converted_setup()
        git(self.repo, "checkout", "-q", "-b", "feature")
        self.write_d2()
        self.assertIn("on branch feature", self.refused("convert", "2", "--source", "x"))

    def test_r5_no_source(self):
        self.converted_setup()
        self.write_d2()
        said = self.refused("convert", "2")
        for flag in ("--source", "--preview", "--draft"):
            self.assertIn(flag, said)

    def test_r5_a_failed_write(self):
        self.converted_setup()
        self.write_d2()
        real = common.commit_texts

        def failing(texts, *args, **kwargs):
            # one more text, in a folder that does not exist: the write fails after the
            # temps of the others are written, and every one is taken back
            return real(list(texts) + [(self.path("absent", "x.md"), "x")], *args, **kwargs)

        with mock.patch.object(common, "commit_texts", failing):
            said = self.refused("convert", "2", "--source", "the owner")
        self.assertIn("absent", said)
        self.assertTrue(os.path.exists(self.path("decisions", "proposed", D2_NAME)))


class Surface(Base):
    """R8: the help, the exits table and the README source name the verb and its flags."""

    FLAGS = ("--draft", "--preview", "--source")

    def test_r8_help_and_exits(self):
        code, out, _ = self.run_cli("--help")
        self.assertEqual(code, 0)
        line = next(line for line in out.splitlines() if line.startswith("  convert "))
        for flag in self.FLAGS:
            self.assertIn(flag, line)
        code, out, _ = self.run_cli("convert", "--help")
        self.assertEqual(code, 0)
        for flag in self.FLAGS:
            self.assertIn(flag, out)
        for form in ("convert N --draft", "convert N --preview", "convert N --source S"):
            self.assertIn(form, out)
            self.assertIn(form, cli.DETAIL["convert"])
        exits = " ".join(case for _code, case in cli.EXITS["convert"])
        for flag in self.FLAGS:
            self.assertIn(flag, exits)

    def test_r8_the_readme_source(self):
        source = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                              "design", "readme", "source.md")
        with open(source, encoding="utf-8") as handle:
            part = handle.read().split("### Migration\n", 1)[1].split("\n### ", 1)[0]
        self.assertNotIn("`convert`, which rewrites `N.0` as precise statements", part)
        # d64's test of this part keeps the words `not built yet`: they name the verb that
        # writes a preference row's text, which no packet builds, never the conversion
        for sentence in part.split(". "):
            if "not built" in sentence:
                self.assertIn("a verb that writes a preference row's text", sentence)
        for form in ("convert N --preview", "convert N --source"):
            self.assertIn(form, part)
