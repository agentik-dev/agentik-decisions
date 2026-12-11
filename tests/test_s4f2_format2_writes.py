"""s4f2 (design/packets/s4f2-format2-writes.md): the S4 rows of the format-2 write verbs.
The fixture is d48's: a temp git repo made by `git init` and `init --format 2`, with the
design's drafts for the made-up print daemon `spoold`; d53's question and d55's
preferences where a row needs them. Rows r1 to r8 are the packet's rulings."""

import os
import stat
from unittest import mock

from decisions import adr, adrlog, format2, preferences
from decisions.common import Refusal
from decisions.ledger import display
from tests.test_d45_format_guard import snapshot
from tests.test_d46_adr_log import S91, make
from tests.test_d48_format2_writes import (ADR3, ADR5, ADR9, ADR10, PROSE_ADR3, PROSE_ADR5,
                                          Base, git, in_prose)
from tests import test_d47_format2_reads as d47
from tests import test_d53_format2_questions as d53
from tests import test_d55_preferences_verbs as d55

HERE = os.path.dirname(os.path.abspath(__file__))
X15 = "`spoold` MUST serve `Diag.Dump` on the Unix socket `admin.sock`."
Y15 = "`spoold` SHOULD log each dump to `dumps.log` with its peer."
ADR15 = make(15, ["- 15.1 " + X15, "- 15.2 %s (rewords 3.2)" % Y15, "- retires 3.1"],
             status="proposed", title="Dumps over the admin socket")


class R1Render(Base):
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_r1_failed_block_write_leaves_no_file",
             "test_r1_lines_in_their_order",
             "test_r1_refused_block_leaves_no_file",)

    def stale(self):
        """Draft 3 accepted, then `DECISIONS.md` and the block both stale."""
        # c2 R1: ADR 3 in prose for a prose test, and its port the line made stale
        three, mark = (PROSE_ADR3, "TCP port") if in_prose(self) else (ADR3, "3.1")
        repo = self.repo(drafts={3: three})
        self.ok("accept", "3", "--source", "s")
        self.ledger = os.path.join(repo, "DECISIONS.md")
        self.claude = os.path.join(repo, "CLAUDE.md")
        view = self.read(self.ledger)
        self.assertIn(mark, view)
        self.write(self.ledger, view.replace(mark, mark + " stale", 1))
        block = self.read(self.claude)
        self.write(self.claude, block.replace("-->\n", "-->\nstale\n", 1))
        self.assertNotEqual(self.read(self.claude), block)
        return repo

    def test_r1_failed_block_write_leaves_no_file(self):
        repo = self.stale()
        before = snapshot(repo)
        real = os.replace

        def replace(src, dst):
            if os.path.basename(dst) == "CLAUDE.md":
                raise OSError(28, "No space left on device")
            return real(src, dst)
        with mock.patch("os.replace", side_effect=replace):
            code, out, err = self.run_cli("render")
        self.assertEqual(code, 2, out + err)
        self.assertEqual(snapshot(repo), before)

    def test_r1_refused_block_leaves_no_file(self):
        repo = self.stale()
        self.write(self.claude, "# spoold\n\nHand-written lines only.\n")
        said = self.refused(repo, "render")
        self.assertIn("only rewrites a block that is there", said)

    def test_r1_lines_in_their_order(self):
        self.stale()
        out = self.ok("render")
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("render: wrote DECISIONS.md: "), out)
        self.assertTrue(lines[1].startswith("render: wrote CLAUDE.md: "), out)
        self.ok("render", "--check")
        out = self.ok("render")
        self.assertTrue(out.startswith("render: DECISIONS.md is fresh\n"
                                       "render: CLAUDE.md is fresh\n"), out)


class R2Renumber(Base):
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_r2_non_utf8_draft", "test_r2_reject_of_a_non_utf8_draft")

    def test_r2_renumber_rewrites_the_hint(self):
        self.repo(drafts={3: ADR3})
        self.ok("propose", "--title", "Spool limits", "--area", "Queue")
        self.draft(5, ADR5)
        out = self.ok("propose", "--renumber", "4")
        self.assertIn("draft ADR 4 is now ADR 6", out)
        text = self.read(os.path.join(self.decisions, "proposed", "0006-spool-limits.md"))
        self.assertIn(format2.PLACEHOLDER % 6, text)
        self.assertNotIn(format2.PLACEHOLDER % 4, text)

    def test_r2_renumber_refuses_a_wrong_adr_key(self):
        repo = self.repo(drafts={3: ADR3})
        for key in ("0001", "7", "five"):
            with self.subTest(key=key):
                self.draft(5, ADR5.replace("adr: 5\n", "adr: %s\n" % key))
                said = self.refused(repo, "propose", "--renumber", "5")
                self.assertIn("`adr: %s`" % key, said)
                self.assertIn("0005-draft.md", said)
                self.assertIn("nothing written", said)

    def test_r2_reject_takes_a_skeleton(self):
        self.repo(drafts={3: ADR3})
        self.ok("propose", "--title", "Spool limits", "--area", "Queue")
        out = self.ok("reject", "4", "--reason", "abandoned")
        self.assertIn("reject: ADR 4 Spool limits is rejected", out)
        parsed = adr.parse(self.read(self.placed(4)))
        self.assertEqual(parsed.status, "rejected")
        self.assertEqual(parsed.operations, ())
        self.assertEqual(adrlog.lint(self.decisions), [])
        self.ok("render", "--check")

    def test_r2_non_utf8_draft(self):
        repo = self.repo(drafts={3: PROSE_ADR3})
        path = os.path.join(self.decisions, "proposed", "0005-draft.md")
        with open(path, "wb") as handle:
            handle.write(PROSE_ADR5.replace("Why 5.", "Why \xe9.").encode("latin-1"))
        said = self.refused(repo, "accept", "3", "5", "--source", "s")
        self.assertIn("accept: ADR 5: decisions/proposed/0005-draft.md: unreadable:", said)
        self.assertTrue(said.endswith("Nothing written."), said)


    def test_r2_reject_of_a_non_utf8_draft(self):
        # review r1 N3: `reject` names its verb and says nothing is written, as `accept` does
        repo = self.repo(drafts={3: PROSE_ADR3})
        path = os.path.join(self.decisions, "proposed", "0005-draft.md")
        with open(path, "wb") as handle:
            handle.write(PROSE_ADR5.replace("Why 5.", "Why \xe9.").encode("latin-1"))
        said = self.refused(repo, "reject", "5", "--reason", "r")
        self.assertIn("reject: ADR 5: decisions/proposed/0005-draft.md: unreadable:", said)
        self.assertTrue(said.endswith("Nothing written."), said)


class R3Twice(Base):

    def test_r3_named_twice(self):
        repo = self.repo()
        for numbers in (["9", "9"], ["3", "9", "3"]):
            with self.subTest(numbers=numbers):
                said = self.refused(repo, "accept", *numbers, "--source", "s")
                twice = numbers[0]
                self.assertIn("accept: ADR %s is named twice in the batch. Nothing written."
                              % twice, said)
                self.assertNotIn("not in force", said)
                self.assertNotIn("in the log already", said)
        said = self.refused(repo, "accept", "9", "9", "--preview")
        self.assertIn("ADR 9 is named twice in the batch.", said)


class R4Answer(d53.Fixture):
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_r4_colon_title_quoted",
             "test_r4_preview_shows_the_question_file",
             "test_r4_unlinked_draft_warns_as_accept",)

    def asked4(self, extra=d53.DRAFTED, title="Diagnostics socket"):
        return self.ask4(extra, title)

    def answer(self, *argv):
        return ["answer", "4"] + list(argv) + ["--source", "2027-01-02"]

    def test_r4_preview_shows_the_question_file(self):
        repo = self.asked4()
        before = snapshot(repo)
        out = self.ok(*self.answer("--pick", "Admin socket", "--preview"))
        self.assertEqual(snapshot(repo), before)
        self.assertIn("--- OPEN-QUESTIONS.md\n+++ OPEN-QUESTIONS.md (after)\n", out)
        self.assertIn("\n-## 4. Diagnostics socket", out)
        self.assertLess(out.index("--- DECISIONS.md"), out.index("--- OPEN-QUESTIONS.md"))

    def test_r4_new_area_failed_write_makes_no_folder(self):
        repo = self.made(drafts={})
        place = os.path.join(self.decisions, "proposed")
        if os.path.isdir(place):
            os.rmdir(place)  # `init` makes it; a repo can lose it, as git keeps no folder
        with mock.patch("decisions.format2_questions.commit_texts",
                        side_effect=Refusal("OPEN-QUESTIONS.md: unwritable")):
            said = self.refused(repo, *d53.new_argv(extra=["--area", "Transport",
                                                           "--statement", d53.S1]))
        self.assertIn("unwritable", said)
        self.assertFalse(os.path.isdir(place))

    def test_r4_left_text_keeps_blank_lines(self):
        self.asked4()
        path = self.draft_path(4)
        text = self.read(path)
        self.write(path, text.replace("\n- 4.2 ", "\n\n- 4.2 "))
        self.ok(*self.answer("--pick", "Keep TCP"))
        self.assertIn("```\n- 4.1 %s\n\n- 4.2 %s\n- retires 3.1\n```\n"
                      % (d53.S1, d53.S102), self.read(path))

    def test_r4_colon_title_quoted(self):
        title = "Should `Diag.Dump`: move?"
        self.asked4(title=title)
        self.ok(*self.answer("--pick", "Keep TCP"))
        self.assertEqual(self.read(os.path.join(self.decisions, "answered.md")),
                         "- 4. \"%s\": Keep TCP (%s; 2027-01-02)\n" % (title, d53.TODAY))

    def test_r4_unlinked_draft_warns_as_accept(self):
        self.asked4()
        place = os.path.join(self.decisions, "proposed")
        draft = self.draft_path(4)
        os.chmod(place, stat.S_IRUSR | stat.S_IXUSR)
        self.addCleanup(os.chmod, place, stat.S_IRWXU)
        code, out, err = self.run_cli(*self.answer("--pick", "Admin socket"))
        self.assertEqual(code, 0, out + err)
        self.assertIn("answer: warning: %s is still there (Permission denied); delete it by "
                      "hand\n" % display(draft), err)
        self.assertEqual(adr.parse(self.read(self.placed(4))).status, "accepted")


class ReviewOneR4(d53.Fixture):
    """Review 1, R4 note 1: outside any ledger, `answer` with no landing flag keeps
    argparse's required-argument error."""
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_r4_outside_any_ledger_answer_needs_a_landing_flag",)

    def test_r4_outside_any_ledger_answer_needs_a_landing_flag(self):
        empty = os.path.join(self.tmp, "empty")
        os.makedirs(empty)
        os.chdir(empty)
        argv = ["answer", "1", "--pick", "Admin socket", "--source", "s", "--text", "T."]
        for extra in ([], ["--ledger", os.path.join(empty, "DECISIONS.md")]):
            with self.subTest(extra=extra):
                said = self.refused(empty, *argv + extra)
                self.assertIn("one of the arguments --area --amends --no-entry is required",
                              said)
                self.assertNotIn("no ledger", said)
        # a format-2 ledger takes `answer` with none of the three, as d53 built it
        R4Answer.asked4(self)
        self.ok(*R4Answer.answer(self, "--pick", "Admin socket"))


class R5Cut(Base):

    def test_r5_except_into_an_unparsable_draft(self):
        repo = self.repo(drafts={3: ADR3, 5: make(5, ["- 5.1 `spoold` MUST stop.",
                                                       "* not an operation"],
                                                  status="proposed")})
        said = self.refused(repo, "accept", "3", "5", "--except", "5.1", "--source", "s")
        self.assertIn("all operations or all prose", said)  # a1 R1
        self.assertIn("0005-draft.md", said)
        self.assertNotIn("names no statement", said)

    def test_r5_preview_left_line_for_a_whole_adr(self):
        repo = self.repo(drafts={3: ADR3, 5: ADR5, 9: ADR9, 10: ADR10})
        self.ok("accept", "3", "5", "--source", "s")
        before = snapshot(repo)
        out = self.ok("accept", "9", "10", "--except", "9.1", "--preview")
        self.assertEqual(snapshot(repo), before)
        self.assertIn("\nleft in a draft: 9.1 %s\nleft in a draft: retires 3.1\n"
                      "left in a draft: retires 3.2 (unbuilt)\n--- DECISIONS.md" % S91, out)
        self.assertIn("Not accepted: ADR 9, every statement it adds left out", out)

    def test_r5_partial_cut_keeps_its_own_removals(self):
        self.repo(drafts={3: ADR3, 15: ADR15})
        self.ok("accept", "3", "--source", "s")
        ledger = os.path.join(self.decisions, os.pardir, "DECISIONS.md")
        out = self.ok("accept", "15", "--except", "15.1", "--source", "s")
        self.assertIn("  15.2 added: %s\n" % Y15, out)
        self.assertIn("  3.2 removed: reworded as 15.2\n", out)
        self.assertNotIn("3.1 removed", out)
        self.assertIn("Left in draft ADR 16: 16.1 (was 15.1) %s\n" % X15, out)
        self.assertIn("Left in draft ADR 16: retires 3.1 (was in ADR 15)\n", out)
        self.assertIn("3.1", self.read(ledger))
        fifteen = self.read(self.placed(15))
        self.assertNotIn("retires 3.1", fifteen)
        place = os.path.join(self.decisions, "proposed")
        sixteen = self.read(os.path.join(place, os.listdir(place)[0]))
        self.assertIn("- 16.1 %s\n- retires 3.1\n" % X15, sixteen)
        self.assertEqual(adrlog.lint(self.decisions), [])
        self.ok("accept", "16", "--source", "s")
        self.assertNotIn("- 3.1 ", self.read(ledger))

    def test_r5_partial_cut_preview(self):
        self.repo(drafts={3: ADR3, 15: ADR15})
        self.ok("accept", "3", "--source", "s")
        out = self.ok("accept", "15", "--except", "15.1", "--preview")
        self.assertIn("\nleft in a draft: 15.1 %s\nleft in a draft: retires 3.1\n" % X15, out)
        self.assertIn("  rewords 3.2\n", out)

    def test_r5_skill_says_where_accept_runs(self):
        with open(os.path.join(HERE, os.pardir, "plugin", "skills", "ask", "SKILL.md"),
                  encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("`accept` runs only in the main working tree, on the ledger's branch",
                      text)


class R6Prefs(d55.Fixture):

    def test_r6_format1_prefs_keeps_the_pins_refusal(self):
        # review r1 B4 withdraws R6's note (ADR 1.2): a format-1 ledger keeps the pin's line
        repo = os.path.join(self.tmp, "one")
        os.makedirs(repo)
        git(repo, "init", "-q", "-b", "main")
        os.chdir(repo)
        self.ok("init")
        for argv in (["prefs"], ["prefs", "--lint"], ["prefs", "--axes"]):
            with self.subTest(argv=argv):
                self.assertEqual(self.refused(repo, *argv),
                                 "✗ prefs refused DECISIONS.md: prefs writes a format-2 "
                                 "ledger; this one is format 1, where `new` asks and "
                                 "`answer` records")

    def test_r6_prefs_collapses_line_breaks_alone(self):
        self.made()
        text = d55.P1_TEXT.replace(" ", "  ", 1) + "\nIt yields to a tested library."
        self.ok(*d55.add_argv(text=text))
        out = self.ok("prefs")
        para = preferences._one_line(text)
        self.assertIn("  ", para)
        self.assertIn("\n%s\n" % para, out)
        self.assertIn(para, self.read(self.target))

    def test_r6_crlf_file_is_a_problem(self):
        self.made()
        self.ok(*d55.add_argv())
        with open(self.target, "rb") as handle:
            data = handle.read()
        with open(self.target, "wb") as handle:
            handle.write(data.replace(b"\n", b"\r\n"))
        for argv in (["prefs", "--lint"], ["render", "--check"]):
            with self.subTest(argv=argv):
                code, out, err = self.run_cli(*argv)
                self.assertEqual(code, 1, out + err)
                self.assertIn("PREFERENCES.md differs from its render from the log: its lines "
                              "end in CRLF", out)

    def test_r6_prefer_warns_on_a_hand_edit(self):
        repo = self.made()
        self.ok(*d55.add_argv())
        with open(self.target, "a", encoding="utf-8") as handle:
            handle.write("A hand-written line.\n")
        warning = ("prefer: warning: PREFERENCES.md differs from its render from the log; "
                   "this write replaces the hand edit\n")
        before = snapshot(repo)
        code, out, err = self.run_cli(*d55.P2_ADD + ["--preview"])
        self.assertEqual(code, 0, out + err)
        self.assertEqual(snapshot(repo), before)
        self.assertIn(warning, out)
        code, out, err = self.run_cli(*d55.P2_ADD)
        self.assertEqual(code, 0, out + err)
        self.assertIn(warning, err)
        self.rendered()
        code, out, err = self.run_cli("prefer", "confirm", "P1", "--source", "s")
        self.assertNotIn("warning", err)

    def test_r6_usage_points_at_the_verbs_help(self):
        repo = self.made()
        for argv, verb in ((["prefs", "--bogus"], "prefs"),
                           (["prefer", "retire", "P1", "P2", "--source", "s"], "prefer")):
            with self.subTest(argv=argv):
                said = self.refused(repo, *argv)
                self.assertIn("agentik decisions %s --help" % verb, said)
        said = self.refused(repo, "show", "--bogus")
        self.assertIn("fix agentik decisions --help", said)

    def test_r6_unreadable_log_is_one_problem(self):
        self.made()
        self.ok(*d55.add_argv())
        with open(self.log_path, "a", encoding="utf-8") as handle:
            handle.write("{not json\n")
        for flag in ("--check", "--lint"):
            with self.subTest(flag=flag):
                code, out, err = self.run_cli("render", flag)
                self.assertEqual(code, 1, out + err)
                self.assertIn("log.jsonl", out)
                self.assertEqual(len(out.splitlines()), 1, out)

    def test_r6_i6_names_the_records_path(self):
        repo = self.made()
        records = os.path.join(self.tmp, "records", "spoold")
        os.makedirs(records)
        git(repo, "config", "agentik.records", records)
        self.ok(*d55.add_argv())
        target = os.path.join(records, "PREFERENCES.md")
        with open(target, "a", encoding="utf-8") as handle:
            handle.write("A hand-written line.\n")
        code, out, err = self.run_cli("render", "--check")
        self.assertEqual(code, 1, out + err)
        self.assertIn("%s differs from its render from the log" % display(target), out)
        self.assertNotIn("\nPREFERENCES.md differs", "\n" + out)


class R7Reject(Base):

    def test_r7_reject_refuses_a_coverage_section(self):
        repo = self.repo(drafts={3: ADR3, 5: ADR5 + "\n## Coverage\n- 5.1: The bound.\n"})
        said = self.refused(repo, "reject", "5", "--reason", "r")
        self.assertIn("reject: ADR 5 holds a `## Coverage` section, which only a conversion "
                      "draft of an imported ADR holds. Nothing written.", said)


class R8Propose(Base):

    def test_r8_each_identifier_once(self):
        self.repo(drafts={})
        self.ok("propose", "--title", "Spool limits", "--area", "Queue", "--drawn-from", "P1",
                "--drawn-from", "P1", "--drawn-from", "P2", "--departs-from", "P3",
                "--departs-from", "P3")
        text = self.read(os.path.join(self.decisions, "proposed", "0001-spool-limits.md"))
        self.assertIn("\ndrawn-from: P1, P2\ndeparts-from: P3\n", text)
        parsed = adr.parse(text.replace(format2.PLACEHOLDER % 1, "- 1.1 `spoold` MUST stop."))
        self.assertEqual(parsed.drawn_from, ("P1", "P2"))


class ReviewOneB1(d55.Fixture):
    """Review 1 B1: a CRLF PREFERENCES.md is cleared by plain `render` and by `prefer`."""

    def crlf(self):
        repo = self.made()
        self.ok(*d55.add_argv())
        with open(self.target, "rb") as handle:
            data = handle.read()
        with open(self.target, "wb") as handle:
            handle.write(data.replace(b"\n", b"\r\n"))
        return repo, data

    def lf(self):
        with open(self.target, "rb") as handle:
            data = handle.read()
        self.assertNotIn(b"\r\n", data)
        return data

    def test_b1_crlf_cleared_by_render(self):
        _repo, data = self.crlf()
        out = self.ok("render")
        self.assertIn("render: wrote PREFERENCES.md", out)
        self.assertNotIn("PREFERENCES.md is fresh", out)
        self.assertEqual(self.lf(), data)
        code, out, err = self.run_cli("render", "--check")
        self.assertEqual(code, 0, out + err)

    def test_b1_crlf_cleared_by_prefer(self):
        self.crlf()
        code, out, err = self.run_cli(*d55.P2_ADD)
        self.assertEqual(code, 0, out + err)
        self.assertIn("prefer: warning: PREFERENCES.md differs from its render from the log; "
                      "this write replaces the hand edit\n", err)
        self.lf()
        code, out, err = self.run_cli("render", "--check")
        self.assertEqual(code, 0, out + err)


class ReviewOneB2(d47.Base):
    """Review 1 B2: `render --scope tree` writes the tree file in the ledger's one write."""
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_b2_failed_ledger_write_leaves_the_tree_file",)

    tree_repo = d47.ReviewR1.tree_repo

    def test_b2_failed_ledger_write_leaves_the_tree_file(self):
        repo, target = self.tree_repo()
        self.ok("render")
        self.ok("render", "--scope", "tree")
        ledger = os.path.join(repo, "DECISIONS.md")
        self.write(ledger, self.read(ledger).replace("plain words", "plain wordz", 1))
        self.write(target, self.read(target).replace("plain words", "plain wordz", 1))
        before = snapshot(os.path.dirname(target))
        real = os.replace

        def replace(src, dst):
            if os.path.basename(dst) == "DECISIONS.md":
                raise OSError(28, "No space left on device")
            return real(src, dst)
        with mock.patch("os.replace", side_effect=replace):
            code, out, err = self.run_cli("render", "--scope", "tree")
        self.assertEqual(code, 2, out + err)
        self.assertEqual(snapshot(os.path.dirname(target)), before)
        out = self.ok("render", "--scope", "tree")
        self.assertIn("render: wrote %s" % display(target), out)
        code, out, err = self.run_cli("render", "--check", "--scope", "tree")
        self.assertEqual(code, 0, out + err)


class ReviewOneB3(d55.Fixture):
    """Review 1 B3: a log that cannot be read for any reason is one problem, exit 1."""

    def test_b3_log_no_permission(self):
        self.made()
        self.ok(*d55.add_argv())
        os.chmod(self.log_path, 0)
        self.addCleanup(os.chmod, self.log_path, 0o644)
        for argv in (["render", "--check"], ["render", "--lint"], ["prefs", "--lint"]):
            with self.subTest(argv=argv):
                code, out, err = self.run_cli(*argv)
                self.assertEqual(code, 1, out + err)
                self.assertEqual(len(out.splitlines()), 1, out)
                self.assertIn("log.jsonl: unreadable: [Errno 13] Permission denied", out)
                self.assertEqual(err, "")

    def test_b3_prefs_lint_of_a_malformed_log(self):
        self.made()
        self.ok(*d55.add_argv())
        with open(self.log_path, "a", encoding="utf-8") as handle:
            handle.write("{not json\n")
        code, out, err = self.run_cli("prefs", "--lint")
        self.assertEqual(code, 1, out + err)
        self.assertEqual(len(out.splitlines()), 1, out)
        self.assertIn("log.jsonl:2: not JSON", out)
