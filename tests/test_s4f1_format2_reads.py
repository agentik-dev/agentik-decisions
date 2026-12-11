"""s4f1 (design/packets/s4f1-format2-reads.md in the records): the S4 rows of the format-2
read verbs, the help and the README source's examples. One class per ruling, R1 to R5. The
fixtures are d47's, d48's and d66's, each a temp repo; the project is the made-up spool
daemon `spoold`."""

import json
import os
import re
import subprocess

from decisions import adr, adrlog
from tests.test_d45_format_guard import snapshot
from tests.test_d46_adr_log import S91, make, prose
from tests.test_d47_format2_reads import Base as D47Base
from tests.test_d48_format2_writes import S101, S102, Base as D48Base
from tests.test_d66_archive_readers import OLD_RULE, Base as D66Base

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S121 = "`spoold` MAY serve `Diag.Dump` on TCP port `7070`."
S211 = "`spoold` MUST rotate `dumps.log` each day."
BEGIN = "<!-- BEGIN GENERATED: decisions -->"
END = "<!-- END GENERATED: decisions -->"


def flat(text):
    return " ".join(text.split())


def dated(number, date, decision, title=None):
    """make()'s ADR `number` with `date` in its front matter."""
    text = make(number, decision, title=title)
    return re.sub(r"(?m)^date: .*$", "date: " + date, text, count=1)


class R1(D47Base):
    """n224: `log` in the help lists and `describe --json`; the block's first line on
    format 2; a format-2 ledger with no `decisions/`."""
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_r1_the_block_names_the_adr_folder",)

    def test_r1_log_in_the_help_lists(self):
        code, out, err = self.run_cli("help")
        self.assertEqual(code, 0, out + err)
        self.assertRegex(out + err, r"\bshow, find, log, ")
        code, out, err = self.run_cli("describe", "--json")
        self.assertEqual(code, 0, out + err)
        names = [verb["name"] for verb in json.loads(out)["verbs"]]
        self.assertIn("log", names)

    def test_r1_the_block_names_the_adr_folder(self):
        repo = self.repo()
        self.ok("render")
        text = self.read(os.path.join(repo, "CLAUDE.md"))
        first = text.split(BEGIN + "\n", 1)[1].split("\n", 1)[0]
        # d68 R1's line, which met s4f1 R1 at the chain's merge: the ADR folder is the source
        self.assertEqual(first, "Generated from `decisions/` by `agentik decisions render`; "
                                "change a rule with `agentik decisions propose`, never by "
                                "editing this block or `DECISIONS.md`.")
        self.assertNotIn("edit the ledger", text)

    def test_r1_no_adr_folder(self):
        repo = os.path.join(self.tmp, "bare")
        os.makedirs(repo)
        subprocess.run(["git", "-C", repo, "init", "-q"], check=True)
        self.write(os.path.join(repo, "DECISIONS.md"), "---\nformat: 2\n---\n# Decisions\n")
        os.chdir(repo)
        before = snapshot(repo)
        for argv in (["show", "1"], ["log"], ["render", "--check"]):
            code, out, err = self.run_cli(*argv)
            self.assertEqual(code, 2, out + err)
            said = flat(out + err)
            self.assertIn("DECISIONS.md: format 2 reads its ADRs from decisions/, and there is "
                          "no such folder", said)
            self.assertNotIn("is not read by", said)
        self.assertEqual(snapshot(repo), before)


class R2(D47Base):
    """n227: `show N` of a rejected or unlogged ADR; `log` by date; `log N` of a number whose
    file is gone; the paths in refusals."""
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_r2_log_a_date_no_calendar_reads",
             "test_r2_refusal_paths_relative_to_the_ledger_folder",)

    def test_r2_show_a_rejected_adr(self):
        self.repo()
        self.add(12, make(12, ["- 12.1 " + S121, "- retires 9.1"], status="rejected"),
                 event="reject")
        lines = self.ok("show", "12").splitlines()
        self.assertEqual(lines, ["ADR 12: Decision 12 (Transport; rejected)",
                                 "12.1 not in force: " + S121])

    def test_r2_show_an_unlogged_adr(self):
        self.repo()
        self.write(os.path.join(self.decisions, "0021-decision.md"),
                   make(21, ["- 21.1 " + S211], title="Rotation"))
        lines = self.ok("show", "21").splitlines()
        self.assertEqual(lines, ["ADR 21: Rotation (Transport; no log line)",
                                 "21.1 not in force: " + S211])

    def test_r2_log_by_date_then_file_order(self):
        self.repo()
        # two events of one date, appended 23 before 22
        self.add(23, dated(23, "2027-01-02", ["- 23.1 `spoold` MAY log `x`."]))
        self.add(22, dated(22, "2027-01-02", ["- 22.1 `spoold` MAY log `y`."]))
        lines = self.ok("log").splitlines()
        dates = [line.split()[0] for line in lines]
        self.assertEqual(dates, sorted(dates))
        said = [line.split()[3] for line in lines]
        self.assertLess(said.index("11"), said.index("9"))
        self.assertLess(said.index("23"), said.index("22"))
        self.assertEqual(said[:3], ["1", "23", "22"])

    def test_r2_log_a_date_no_calendar_reads(self):
        """review r1 N2: by the calendar date; a line whose date is no calendar date prints
        after the dated lines, in file order."""
        self.repo()
        for number, date in ((24, "2027-1-1"), (25, " 2000-01-01"), (26, "2026-12-10T00:00"),
                             (27, "2026-02-30"), (28, "2099-01-02")):
            text = prose(number, "`spoold` may log `x%d`." % number)  # c2 R1: in prose
            with open(os.path.join(self.decisions, "%04d-decision.md" % number), "wb") as h:
                h.write(text.encode("utf-8"))
            adrlog.append(os.path.join(self.decisions, adrlog.LOG),
                          adrlog.record("accept", adr.parse(text), text, date))
        said = [line.split()[3] for line in self.ok("log").splitlines()]
        self.assertEqual(said[-5:], ["28", "24", "25", "26", "27"])
        dated_lines = [line.split()[0] for line in self.ok("log").splitlines()][:-4]
        self.assertEqual(dated_lines, sorted(dated_lines))
        self.assertEqual([line.split()[3] for line in self.ok("log", "24").splitlines()],
                         ["24"])

    def test_r2_log_n_of_a_file_gone(self):
        repo = self.repo()
        self.add(24, make(24, ["- 24.1 `spoold` MAY rotate `dumps.log`."]))
        os.remove(os.path.join(self.decisions, "0024-decision.md"))
        before = snapshot(repo)
        for verb in ("show", "log"):
            code, out, err = self.run_cli(verb, "24")
            self.assertEqual(code, 2, out + err)
            self.assertIn("%s: no ADR 24 is in decisions" % verb, flat(err))
        self.assertEqual(snapshot(repo), before)

    def test_r2_refusal_paths_relative_to_the_ledger_folder(self):
        repo = self.repo()
        with open(os.path.join(self.decisions, "0011-decision.md"), "wb") as handle:
            handle.write(b"\xe9\n")
        code, out, err = self.run_cli("show", "9")
        self.assertEqual(code, 2, out + err)
        self.assertIn("show: decisions/0011-decision.md: not UTF-8", flat(err))
        self.assertNotIn(self.tmp, flat(err))
        self.write(os.path.join(self.decisions, "0011-decision.md"), "no front matter\n")
        code, out, err = self.run_cli("find", "spoold")
        self.assertEqual(code, 2, out + err)
        self.assertIn("find: decisions/0011-decision.md:1: ", flat(err))
        os.remove(os.path.join(self.decisions, "0011-decision.md"))
        sub = os.path.join(repo, "sub")
        os.makedirs(sub)
        os.chdir(sub)
        ledger = os.path.join(repo, "DECISIONS.md")
        for argv, said in ((["show", "99"], "show: no ADR 99 is in decisions, its proposed/ or "
                                            "its archive/"),
                           (["log", "99"], "log: no ADR 99 is in decisions, its proposed/ or "
                                           "its archive/"),
                           (["log", "--area", "Printing"], "log: no ADR in decisions has the "
                                                           "area")):
            code, out, err = self.run_cli(*argv, "--ledger", ledger)
            self.assertEqual(code, 2, out + err)
            self.assertIn(said, flat(err))


class R3(D47Base):
    """n228: `find --log` reads no link out of `decisions/`; `render --into` an ADR file."""
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_r3_find_log_reads_no_link_out",)

    def test_r3_find_log_reads_no_link_out(self):
        self.repo()
        outside = os.path.join(self.tmp, "outside.md")
        self.write(outside, "a zebra line\n")
        os.symlink(outside, os.path.join(self.decisions, "0030-link.md"))
        os.symlink(outside, os.path.join(self.decisions, "proposed", "0031-link.md"))
        os.symlink(outside, os.path.join(self.decisions, "archive", "notes.md"))
        os.symlink(os.path.join(self.decisions, "0009-decision.md"),
                   os.path.join(self.decisions, "proposed", "0032-inside.md"))
        self.assertEqual(self.ok("find", "--log", "zebra"), "")
        found = self.ok("find", "--log", "admin_uids").splitlines()
        self.assertTrue(any(line.startswith("decisions/proposed/0032-inside.md:")
                            for line in found), found)

    def test_r3_render_into_an_adr_file(self):
        self.repo()
        text = make(13, ["- 13.1 `spoold` MAY print `x`."]).replace(
            "Why 13.", "Why 13.\n\n%s\n%s" % (BEGIN, END))
        adr.parse(text)
        self.add(13, text)
        target = os.path.join(self.decisions, "0013-decision.md")
        code, out, err = self.run_cli("render", "--into", target)
        self.assertNotEqual(code, 0, out + err)
        with open(target, "rb") as handle:
            self.assertEqual(handle.read(), text.encode("utf-8"))

    def test_r3_render_into_by_identity(self):
        """review r1 B1: the folder is known by (st_dev, st_ino), not by its spelling: another
        letter case, a `..` after a link, a hard link."""
        self.repo()
        text = make(13, ["- 13.1 `spoold` MAY print `x`."]).replace(
            "Why 13.", "Why 13.\n\n%s\n%s" % (BEGIN, END))
        self.add(13, text)
        target = os.path.join(self.decisions, "0013-decision.md")
        top, base = os.path.split(self.decisions)
        upper = os.path.join(top, base.upper())
        elsewhere = os.path.join(self.tmp, "elsewhere")
        os.makedirs(elsewhere)
        os.symlink(os.path.join(self.decisions, "proposed"), os.path.join(elsewhere, "up"))
        hard = os.path.join(top, "hard.md")
        os.link(target, hard)
        for into, refused in ((os.path.join(upper, "0013-decision.md"), os.path.isdir(upper)),
                              (os.path.join(elsewhere, "up", "..", "0013-decision.md"), True),
                              (hard, False)):
            code, out, err = self.run_cli("render", "--into", into)
            if refused:
                self.assertEqual(code, 2, into + out + err)
                self.assertIn("render writes no file there; nothing written", flat(err))
            with open(target, "rb") as handle:
                self.assertEqual(handle.read(), text.encode("utf-8"), into)


class R4(D48Base):
    """n230: the union line matched after spaces and a leading `/`; `--title ---`; the README
    source's preview example as the tool prints it."""

    def test_r4_union_line_matched_loosely(self):
        for name, line in (("two", "decisions/log.jsonl  merge=union"),
                           ("slash", "/decisions/log.jsonl merge=union"),
                           ("tab", "decisions/log.jsonl\tmerge=union")):
            repo = os.path.join(self.tmp, name)
            os.makedirs(repo)
            subprocess.run(["git", "-C", repo, "init", "-q", "-b", "main"], check=True)
            os.chdir(repo)
            self.write(os.path.join(repo, ".gitattributes"), "*.md text\n" + line + "\n")
            out = self.ok("init", "--format", "2")
            self.assertEqual(self.read(os.path.join(repo, ".gitattributes")),
                             "*.md text\n" + line + "\n")
            self.assertNotIn(".gitattributes", out)

    def test_r4_title_of_dashes(self):
        self.repo(drafts={})
        self.ok("propose", "--title", "---", "--area", "Transport")
        drafts = os.listdir(os.path.join(self.decisions, "proposed"))
        self.assertEqual(len(drafts), 1, drafts)
        text = self.read(os.path.join(self.decisions, "proposed", drafts[0]))
        self.assertIn("\ntitle: ---\n", text)

    def test_r4_no_title_after_the_double_dash(self):
        """review r1 B3: a word after `--` is never read as `--title`'s value."""
        self.repo(drafts={})
        for argv in (("find", "--", "--title", "---"), ("log", "--", "--title", "---"),
                     ("propose", "--area", "Transport", "--", "--title", "---")):
            code, out, err = self.run_cli(*argv)
            self.assertEqual(code, 2, argv)
            self.assertNotIn("--title=", out + err, argv)
        self.assertEqual(os.listdir(os.path.join(self.decisions, "proposed")), [])

    def test_r4_the_rewrite_only_for_a_verb_with_title(self):
        """review r1 N1: a verb that takes no `--title` names the words as given."""
        self.repo(drafts={})
        for verb in ("show", "log", "find"):
            argv = (verb, "--title", "---") if verb != "find" else (verb, "x", "--title", "---")
            code, out, err = self.run_cli(*argv)
            self.assertEqual(code, 2, argv)
            self.assertIn("unrecognized arguments: --title ---", flat(err), argv)

    def test_r4_readme_preview_as_printed(self):
        self.repo()
        self.ok("accept", "3", "5", "--source", "s")
        printed = self.ok("accept", "9", "10", "--preview").splitlines()
        with open(os.path.join(REPO, "design", "readme", "source.md"), encoding="utf-8") as h:
            source = h.read()
        block = source.split("`accept 9 10 --preview` on another ledger prints:\n\n```\n",
                             1)[1].split("```", 1)[0].splitlines()
        self.assertEqual(block, printed[:len(block)])
        self.assertIn("  9.1  " + S91, block)
        self.assertIn("  10.1 " + S101, block)
        self.assertIn("  10.2 " + S102 + "  [no identifier]", block)
        self.assertNotIn("…", "\n".join(block))


class R5(D66Base):
    """n257: the archive's readers and fences, the area in force first, `07.`, the printed
    form of a legacy heading, one quote style."""
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_r5_a_fenced_heading_is_not_read",
             "test_r5_the_printed_form",
             "test_r5_zero_seven_and_a_fenced_seven",)

    def test_r5_a_fenced_heading_is_not_read(self):
        self.fixture("\n```\n### Fenced\n\nA fenced job.\n```\n", name="fenced")
        self.no("show", "--area", "Fenced")
        found = self.ok("find", "fenced").splitlines()
        self.assertTrue(found, found)
        self.assertTrue(all(line.endswith(" legacy 02.1 Old (legacy)") for line in found),
                        found)
        self.fixture("\n```\n### Open\n\nOpen text.\n", name="open")
        self.no("show", "--area", "Open")
        found = self.ok("find", "open").splitlines()
        self.assertFalse([line for line in found if "Open (legacy)" in line], found)

    def test_r5_the_area_in_force_first(self):
        self.fixture("\n### Build\n\nOld build text.\n", name="build")
        self.assertTrue(self.ok("show", "--area", "The Build").startswith("### Build\n- 2.0 "))
        self.assertTrue(self.ok("show", "--area", "Build").startswith("### Build\n- 2.0 "))

    def test_r5_a_prefix_of_the_area_in_force(self):
        """review r1 B2: an area in force wins over a legacy heading only by its exact name;
        a prefix of it picks among the legacy headings, as at the pin."""
        self.fixture("\n### Bu\n\nThe legacy Bu text.\n", name="shadow")
        self.assertEqual(self.ok("show", "--area", "Bu"), "### Bu\n\nThe legacy Bu text.\n")
        self.fixture("\n### Notes\n\nA.\n", name="prefix")
        self.assertIn("show: no area `Bui` is in force or in the archive's legacy text",
                      flat(self.no("show", "--area", "Bui")))
        self.fixture_n()
        self.assertIn("show: no area `Bui` is in force", flat(self.no("show", "--area", "Bui")))

    def test_r5_zero_seven_and_a_fenced_seven(self):
        self.fixture("\n07. a zero seven\n\n```\n7. a fenced seven\n```\n", name="seven")
        err = self.no("show", "7")
        self.assertNotIn("seven", err)
        self.assertIn(OLD_RULE, self.ok("show", "90"))

    def test_r5_the_printed_form(self):
        self.fixture()
        text = "### legacy 02.1 Old\n\nThe daemon once printed at once.\n\n%s\n" % OLD_RULE
        self.assertEqual(self.ok("show", "--area", "legacy 02.1 Old"), text)
        self.assertEqual(self.ok("show", "--area", "02.1 Old"), text)

    def test_r5_one_quote_style(self):
        self.fixture("\n### Notes\n\nA.\n\n### Notebook\n\nB.\n", name="quotes")
        for asked in ("nothing", "note"):
            err = flat(self.no("show", "--area", asked))
            self.assertIn("`%s`" % asked, err)
            self.assertNotIn("'%s'" % asked, err)
        self.fixture_n()
        err = flat(self.no("show", "--area", "nothing"))
        self.assertIn("show: no area `nothing` is in force; the areas are Build", err)
