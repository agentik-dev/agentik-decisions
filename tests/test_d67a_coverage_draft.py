"""d67a (design/packets/d67a-coverage-and-draft.md): the optional `## Coverage` section of
an ADR file, and `convert N --draft`, the conversion draft of an imported ADR. Fixture L is
d65's, imported in each test. Draft D2 converts ADR 2 to statements 2.1 to 2.3; d67b's and
d67c's test modules import it with `Base`. Rows r1, r2 and r2a are the packet's."""

import os
import shutil
import time

from decisions import adr, cli
from tests.test_d64_migrate_plan import E2, LEDGER, git
from tests.test_d65_migrate_import import Base as D65Base

# ADR 2's statement 2.0, as d64's fixture writes entry 2, cut by `ledger.sentences`
SENTENCE1 = ("The daemon keeps three limits: (1) at most ten jobs queued; (2) at most one "
             "printer per job; (3) no job older than a day.")
SENTENCE2 = "Each limit is a setting."
TAIL = "(2026-01-03; the owner; amended 2026-02-01, the review; amended 2026-03-01, the owner)"
FRONT = ("---\nadr: 2\ntitle: Three limits\nstatus: proposed\narea: Build\ndate: 2026-01-03\n"
         "source: the owner; amended 2026-02-01, the review; amended 2026-03-01, the owner\n"
         "---\n# ADR 2: Three limits\n\n## Context\n%s\n\n" % TAIL)
D2_NAME = "0002-three-limits.md"
D2 = FRONT + (
    "## Decision\n"
    "- 2.1 `spoold` MUST queue at most ten jobs, as `queue_max` sets.\n"
    "- 2.2 `spoold` MUST give a job at most one printer, as `printers_max` sets.\n"
    "- 2.3 `spoold` MUST drop a job older than a day, as `age_max` sets.\n\n"
    "## Consequences\n\n"
    "## Coverage\n"
    "- 2.1 to 2.3: %s\n"
    "- dropped (restates the settings file): %s\n" % (SENTENCE1, SENTENCE2))
# What `convert 2 --draft` writes: propose's placeholder line and one `?` row a sentence
PLACEHOLDER = ("Replace this line with one line a statement, `- 2.1 sentence` holding one "
               "RFC 2119 keyword, or `- retires A.B`.")
SKELETON = FRONT + ("## Decision\n%s\n\n## Consequences\n\n## Coverage\n- ?: %s\n- ?: %s\n"
                    % (PLACEHOLDER, SENTENCE1, SENTENCE2))
OWN = ("---\nadr: 9\ntitle: Limits as set\nstatus: proposed\narea: Build\ndate: 2026-12-01\n"
       "---\n# ADR 9: Limits as set\n\n## Context\nThe limits move to a file.\n\n"
       "## Decision\n- 9.1 `spoold` MUST read its limits from `spoold.conf`.\n\n"
       "## Consequences\n%s")


class Base(D65Base):
    """Fixture L imported, with a CLAUDE.md block, and committed; D2 and its writer."""

    D2, D2_NAME = D2, D2_NAME

    def converted_setup(self):
        """Fixture L imported and committed, so a linked worktree holds the import."""
        self.build(claude=True)
        self.imported()
        git(self.repo, "add", "DECISIONS.md", "CLAUDE.md", "decisions")
        git(self.repo, "commit", "-q", "-m", "import")

    def write_d2(self, text=None):
        """Draft D2, or `text`, at `decisions/proposed/0002-three-limits.md`."""
        os.makedirs(self.path("decisions", "proposed"), exist_ok=True)
        self.write(os.path.join("decisions", "proposed", D2_NAME), D2 if text is None else text)
        return self.path("decisions", "proposed", D2_NAME)


class Coverage(Base):
    """R1: the coverage section."""

    def test_r1_d2_parses_with_two_rows(self):
        parsed = adr.parse(D2)
        rows = parsed.coverage
        self.assertEqual([(r.target, r.kind, r.statements, r.reason, r.text, r.line)
                          for r in rows],
                         [("2.1 to 2.3", "statements", ("2.1", "2.2", "2.3"), None, SENTENCE1,
                           22),
                          ("dropped (restates the settings file)", "dropped", (),
                           "restates the settings file", SENTENCE2, 23)])
        self.assertIn("Coverage", parsed.sections)
        self.assertEqual(sorted(parsed.adds), ["2.1", "2.2", "2.3"])
        rows = adr.parse(SKELETON.replace(PLACEHOLDER, "- 2.1 `x` MUST hold.")).coverage
        self.assertEqual([(r.target, r.kind) for r in rows], [("?", "?"), ("?", "?")])

    def test_r1_each_target(self):
        rows = adr.parse(D2.replace("- dropped (restates the settings file): ",
                                    "- context: a: b\n- preference: x\n- 2.2: y\n- ?: ")).coverage
        self.assertEqual([(r.kind, r.statements, r.text) for r in rows[1:]],
                         [("context", (), "a: b"), ("preference", (), "x"),
                          ("statements", ("2.2",), "y"), ("?", (), SENTENCE2)])

    def test_r1_no_section_parses_as_at_the_pin(self):
        text = D2.split("\n## Coverage\n")[0] + "\n"
        parsed = adr.parse(text)
        self.assertEqual(parsed.coverage, ())
        self.assertNotIn("Coverage", parsed.sections)
        self.assertEqual(sorted(parsed.sections), ["Consequences", "Context", "Decision"])

    def test_r1_malformed_rows_name_the_line(self):
        for row in ("- 2.9 2.1: x", "- dropped (): x", "some prose", "- 2.3 to 2.1: x",
                    "- 2.1 to 3.2: x", "- dropped (a) b: x", "- context:x"):
            with self.subTest(row=row):
                with self.assertRaises(adr.Malformed) as caught:
                    adr.parse(D2 + row + "\n")
                self.assertEqual(caught.exception.line, 24)
                self.assertIn("coverage row", caught.exception.message)

    def test_r1_coverage_before_consequences(self):
        text = D2.replace("## Consequences\n\n## Coverage\n", "## Coverage\n").replace(
            "the settings file): %s\n" % SENTENCE2,
            "the settings file): %s\n\n## Consequences\n" % SENTENCE2)
        with self.assertRaises(adr.Malformed) as caught:
            adr.parse(text)
        self.assertEqual(caught.exception.line, 19)
        self.assertIn("`## Consequences` must come before `## Coverage`",
                      caught.exception.message)

    def test_r1_accept_refuses_a_coverage_section(self):
        self.build(claude=True)
        self.imported()
        code, out, err = self.run_cli("propose", "--title", "Limits as set", "--area", "Build")
        self.assertEqual(code, 0, out + err)
        name = os.listdir(self.path("decisions", "proposed"))[0]
        self.write(os.path.join("decisions", "proposed", name),
                   OWN % "\n## Coverage\n- 9.1: The limits move to a file.\n")
        said = self.refused("accept", "9", "--source", "the owner")
        self.assertIn("ADR 9 holds a `## Coverage` section", said)

    def test_r1_the_digest_covers_a_row(self):
        self.assertNotEqual(adr.digest(D2), adr.digest(D2.replace("Each limit", "Each limiT")))
        self.assertNotEqual(adr.digest(D2), adr.digest(D2.replace("(restates", "(restate")))


class Draft(Base):
    """R2: the conversion draft and `convert N --draft`."""

    def test_r2_the_draft_of_adr_2(self):
        self.converted_setup()
        code, out, err = self.run_cli("convert", "2", "--draft")
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(os.listdir(self.path("decisions", "proposed")), [D2_NAME])
        self.assertIn("decisions/proposed/%s" % D2_NAME, out)
        text = self.read("decisions", "proposed", D2_NAME).decode("utf-8")
        self.assertEqual(text, SKELETON)
        parsed_rows = [line[len("- ?: "):] for line in text.split("## Coverage\n")[1]
                       .splitlines()]
        imported = adr.parse(self.adr_file(2)).adds["2.0"]
        self.assertEqual(" ".join(parsed_rows), " ".join(imported.split()))
        self.check(0)
        self.write_d2()
        self.check(0)

    def test_r2_in_a_linked_worktree(self):
        self.converted_setup()
        linked = os.path.join(self.tmp, "linked")
        git(self.repo, "worktree", "add", "-q", "-b", "other", linked)
        os.chdir(linked)
        code, out, err = self.run_cli("--ledger", "DECISIONS.md", "convert", "2", "--draft")
        self.assertEqual(code, 0, out + err)
        with open(os.path.join(linked, "decisions", "proposed", D2_NAME), encoding="utf-8") as h:
            self.assertEqual(h.read(), SKELETON)

    def test_r2_refusals(self):
        self.converted_setup()
        self.assertEqual(self.run_cli("convert", "2", "--draft")[0], 0)
        said = self.refused("convert", "2", "--draft")
        self.assertIn("a draft of ADR 2 is already at decisions/proposed/%s" % D2_NAME, said)
        said = self.refused("convert", "6", "--draft")
        self.assertIn("ADR 6 is superseded, and only an imported ADR converts", said)
        said = self.refused("convert", "99", "--draft")
        self.assertIn("no ADR 99 is in decisions", said)

    def test_r2_a_draft_under_an_accepted_number_is_still_a_problem(self):
        self.converted_setup()
        code, out, err = self.run_cli("propose", "--title", "Limits as set", "--area", "Build")
        self.assertEqual(code, 0, out + err)
        name = os.listdir(self.path("decisions", "proposed"))[0]
        self.write(os.path.join("decisions", "proposed", name), OWN % "")
        code, out, err = self.run_cli("accept", "9", "--source", "the owner")
        self.assertEqual(code, 0, out + err)
        self.write(os.path.join("decisions", "proposed", "0009-x.md"), OWN % "")
        lines = self.check(1)
        self.assertTrue(any("ADR 9: one number names" in line for line in lines), lines)

    def test_r2_two_drafts_of_an_imported_number_are_a_problem(self):
        self.converted_setup()
        self.write_d2()
        self.write(os.path.join("decisions", "proposed", "0002-x.md"), D2)
        lines = self.check(1)
        self.assertTrue(any("ADR 2: one number names" in line for line in lines), lines)


class Fixes(Base):
    """Review 1's fix round (B1 to N9)."""

    def put(self, name, text):
        os.makedirs(self.path("decisions", "proposed"), exist_ok=True)
        self.write(os.path.join("decisions", "proposed", name), text)

    def named(self, number):
        return next(name for name in sorted(os.listdir(self.path("decisions")))
                    if name.startswith("%04d-" % number))

    def test_b1_only_r2s_file_is_the_exception(self):
        self.converted_setup()
        three = (OWN % "").replace("adr: 9", "adr: 3").replace("# ADR 9", "# ADR 3").replace(
            "- 9.1", "- 3.1")
        for name, text, number in (
                ("0011-x.md", three, 3), ("0002-x.md", three, 3),
                (D2_NAME, D2.replace("status: proposed", "status: accepted"), 2),
                (D2_NAME, D2.replace("status: proposed", "status: imported"), 2)):
            with self.subTest(name=name, number=number):
                shutil.rmtree(self.path("decisions", "proposed"), True)
                self.put(name, text)
                lines = self.check(1)
                self.assertIn("ADR %d: one number names %s, proposed/%s"
                              % (number, self.named(number), name), lines)

    def test_n1_a_rows_text_ends_before_its_trailing_blanks(self):
        plain = D2 + "- context: x\n"
        for tail in ("  ", "\t", " \t "):
            with self.subTest(tail=tail):
                text = D2 + "- context: x%s\n" % tail
                self.assertEqual(adr.parse(text).coverage[-1].text, "x")
                self.assertNotEqual(adr.digest(text), adr.digest(plain))

    def test_n3_renumber_refuses_a_conversion_draft(self):
        self.converted_setup()
        self.assertEqual(self.run_cli("convert", "2", "--draft")[0], 0)
        for text in (None, D2):
            with self.subTest(d2=text is not None):
                if text is not None:
                    self.write_d2(text)
                said = self.refused("propose", "--renumber", "2")
                self.assertIn("propose --renumber: draft ADR 2 holds a `## Coverage` "
                              "section, and a conversion draft keeps the number of the "
                              "ADR it converts; nothing written", said)

    def test_n4_ask_passes_over_a_conversion_draft(self):
        self.converted_setup()
        plain = self.run_cli("ask")
        self.assertEqual(plain[0], 0, plain)
        self.assertEqual(self.run_cli("convert", "2", "--draft")[0], 0)
        for text in (None, D2):
            with self.subTest(d2=text is not None):
                if text is not None:
                    self.write_d2(text)
                self.assertEqual(self.run_cli("ask"), plain)

    def test_n5_a_range_costs_no_time_that_grows_with_its_end(self):
        # bounds generous for a loaded machine; at b218691 these took hours
        for row in ("- 2.1 to 2.99999999999: x", "- 2.1 to 2.%s: x" % ("9" * 5000)):
            with self.subTest(row=row[:30]):
                start = time.monotonic()
                with self.assertRaises(adr.Malformed) as caught:
                    adr.parse(D2 + row + "\n")
                self.assertLess(time.monotonic() - start, 1.0)
                self.assertEqual(caught.exception.line, 24)
                self.assertIn("coverage row", caught.exception.message)
        start = time.monotonic()
        rows = adr.parse(D2 + "- 2.%s: x\n" % ("9" * 5000)).coverage
        self.assertLess(time.monotonic() - start, 1.0)
        self.assertEqual(rows[-1].statements, ("2.%s" % ("9" * 5000),))
        self.converted_setup()
        self.write_d2(D2 + "- 2.1 to 2.99999999999: x\n")
        start = time.monotonic()
        self.check(0)
        self.assertLess(time.monotonic() - start, 5.0)

    def test_n6_convert_runs_the_lint_first(self):
        self.converted_setup()
        os.rename(self.path("decisions", self.named(3)), self.path("decisions", "0007-zz.md"))
        self.put("0007-zz.md", "another draft\n")
        said = self.refused("convert", "3", "--draft")
        self.assertTrue(said.startswith("✗ convert refused convert: ADR "), said)
        self.assertIn("`agentik decisions render --check` lists every problem; nothing "
                      "written", said)
        self.assertEqual(self.read("decisions", "proposed", "0007-zz.md"), b"another draft\n")

    def test_n6_convert_refuses_anything_at_the_drafts_path(self):
        self.converted_setup()
        draft = self.path("decisions", "proposed", D2_NAME)
        elsewhere = os.path.join(self.tmp, "elsewhere.md")
        for kind in ("dangling link", "link", "folder"):
            with self.subTest(kind=kind):
                shutil.rmtree(self.path("decisions", "proposed"), True)
                os.makedirs(self.path("decisions", "proposed"))
                if kind == "folder":
                    os.makedirs(draft)
                else:
                    if kind == "link":
                        with open(elsewhere, "w", encoding="utf-8") as handle:
                            handle.write("elsewhere\n")
                    os.symlink(elsewhere, draft)
                code, out, err = self.run_cli("convert", "2", "--draft")
                self.assertEqual((code, out), (2, ""), err)
                self.assertIn("nothing written", err)
                self.assertEqual(os.path.lexists(elsewhere), kind == "link")
                if kind == "link":
                    with open(elsewhere, encoding="utf-8") as handle:
                        self.assertEqual(handle.read(), "elsewhere\n")
                    os.remove(elsewhere)
        said = " ".join(err.split())
        self.assertIn("convert: decisions/proposed/%s is a folder already; nothing written"
                      % D2_NAME, said)

    def test_n8_one_coverage_row(self):
        self.build(text=LEDGER.replace(E2, "2. **Three limits.** Each limit is a setting. "
                                           "(2026-01-03; the owner)"), claude=True)
        self.imported()
        self.assertEqual(self.run_cli("convert", "2", "--draft"), (
            0, "convert: wrote decisions/proposed/%s, the conversion draft of ADR 2: 1 coverage "
               "row, for the one sentence of 2.0, with the target `?`\n" % D2_NAME, ""))

    def test_n9_crlf_gives_the_same_rows(self):
        self.assertEqual(adr.parse(D2.replace("\n", "\r\n")).coverage, adr.parse(D2).coverage)

    def test_n9_accept_preview_and_except_of_a_coverage_draft(self):
        self.converted_setup()
        self.write_d2()
        for argv in (("accept", "2", "--preview"),
                     ("accept", "2", "--source", "the owner", "--except", "2.2"),
                     ("accept", "2", "--preview", "--except", "2.2")):
            with self.subTest(argv=argv):
                self.assertIn("nothing written", self.refused(*argv).lower())
        os.remove(self.path("decisions", "proposed", D2_NAME))
        code, out, err = self.run_cli("propose", "--title", "Limits as set", "--area", "Build")
        self.assertEqual(code, 0, out + err)
        name = os.listdir(self.path("decisions", "proposed"))[0]
        self.put(name, (OWN % "\n## Coverage\n- 9.1 to 9.2: The limits move to a file.\n")
                 .replace("`spoold.conf`.\n", "`spoold.conf`.\n- 9.2 `spoold` MUST log each "
                          "read of `spoold.conf`.\n"))
        for argv in (("accept", "9", "--preview"),
                     ("accept", "9", "--source", "the owner", "--except", "9.2"),
                     ("accept", "9", "--preview", "--except", "9.2")):
            with self.subTest(argv=argv):
                self.assertIn("ADR 9 holds a `## Coverage` section", self.refused(*argv))

    def test_n9_convert_outside_git_and_on_another_branch(self):
        self.converted_setup()
        git(self.repo, "checkout", "-q", "-b", "feature")
        self.assertEqual(self.run_cli("convert", "2", "--draft")[0], 0)
        self.assertEqual(self.read("decisions", "proposed", D2_NAME).decode("utf-8"), SKELETON)
        os.remove(self.path("decisions", "proposed", D2_NAME))
        copy = os.path.join(self.tmp, "outside", "spoold")
        shutil.copytree(self.repo, copy, ignore=shutil.ignore_patterns(".git"))
        os.chdir(copy)
        code, out, err = self.run_cli("--ledger", "DECISIONS.md", "convert", "2", "--draft")
        self.assertEqual((code, err), (0, ""), out)
        with open(os.path.join(copy, "decisions", "proposed", D2_NAME), encoding="utf-8") as h:
            self.assertEqual(h.read(), SKELETON)

    def test_n9_a_dropped_reason_holds_a_character_that_is_no_blank(self):
        for row in ("- dropped ( ): x", "- dropped (\t): x", "- dropped ( \t ): x"):
            with self.subTest(row=row):
                with self.assertRaises(adr.Malformed) as caught:
                    adr.parse(D2 + row + "\n")
                self.assertEqual(caught.exception.line, 24)
        self.assertEqual(adr.parse(D2 + "- dropped ( a ): x\n").coverage[-1].reason, " a ")

    def test_b1_the_pins_line(self):
        self.converted_setup()
        self.put("0011-x.md", (OWN % "").replace("adr: 9", "adr: 3").replace(
            "# ADR 9", "# ADR 3").replace("- 9.1", "- 3.1"))
        self.assertEqual(self.check(1), ["ADR 3: one number names %s, proposed/0011-x.md"
                                         % self.named(3)])


class Verb(Base):
    """R2a: the verb's surface in this packet."""

    def test_r2a_convert_without_draft(self):
        self.converted_setup()
        said = self.refused("convert", "2")
        self.assertIn("--draft", said)
        self.assertIn("nothing written", said)

    def test_r2a_format_1_is_refused(self):
        self.build()
        said = self.refused("convert", "2", "--draft")
        self.assertIn("format 1", said)

    def test_r2a_help_and_exits(self):
        code, out, _ = self.run_cli("--help")
        self.assertEqual(code, 0)
        line = next(line for line in out.splitlines() if line.startswith("  convert "))
        self.assertIn("--draft", line)
        code, out, _ = self.run_cli("convert", "--help")
        self.assertEqual(code, 0)
        self.assertIn("convert N --draft", out)
        self.assertIn("--draft", " ".join(case for _c, case in cli.EXITS["convert"]))
        self.assertIn("convert N --draft", cli.DETAIL["convert"])
