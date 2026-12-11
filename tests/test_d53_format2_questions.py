"""d53 (design/packets/d53-format2-questions.md): `new` and `answer` on a format-2 ledger.
The fixture is d48's: a temp git repo made by `git init` and `init --format 2`, the
question file beside the ledger, and d48's drafts where a row needs statements in force.
The project is the made-up print daemon `spoold`. Rows r1 to r4 are the packet's."""

import os
import subprocess
from unittest import mock

from decisions import adr, adrlog, ask, format2, format2_questions, questions
from decisions.common import Refusal
from tests.test_d45_format_guard import snapshot
from tests.test_d48_format2_writes import (ADR3, PROSE_ADR3, S101, S102, TODAY, Base, git,
                                          in_prose)

STANDS = "`spoold` serves `Diag.Dump` on TCP port `7070` to any peer."
CHOICE = "Which socket should serve `Diag.Dump`?"
ADMIN = "Admin socket: `Diag.Dump` moves to `admin.sock`, for admin peers only"
KEEP = "Keep TCP: `Diag.Dump` stays on port `7070`"
RECOMMEND = "Admin socket, since the TCP listener checks no peer."
S1 = "`spoold` MUST serve `Diag.Dump` only on the Unix socket `admin.sock`."


def new_argv(title="Diagnostics socket", options=(ADMIN, KEEP), choice=CHOICE, extra=()):
    argv = ["new", "--title", title, "--stands", STANDS, "--choice", choice]
    for option in options:
        argv += ["--option", option]
    return argv + ["--recommend", RECOMMEND] + list(extra)


DRAFTED = ["--area", "Transport", "--statement", S1, "--statement", S102,
           "--retires", "3.1"]
# c2 R1: the draft `new` writes with DRAFTED, in prose for a prose test, which `asked4` writes
# by hand beside the question: S1 and S102 without their RFC keywords; it supersedes nothing,
# since ADR 3 keeps 3.2 in force
P4 = ("`spoold` serves `Diag.Dump` only on the Unix socket `admin.sock`.\n\nThe client "
      "prints the queue's length on that exit.")


class Fixture(Base):

    def setUp(self):
        super().setUp()
        self.repo_dir = None

    def made(self, drafts=None, accept=()):
        if drafts is None:
            drafts = {3: PROSE_ADR3 if in_prose(self) else ADR3}
        repo = self.repo(drafts=drafts)
        for number in accept:
            self.ok("accept", str(number), "--source", "s")
        self.ledger = os.path.join(repo, "DECISIONS.md")
        self.asked = os.path.join(repo, "OPEN-QUESTIONS.md")
        return repo

    def committed(self, repo):
        git(repo, "add", "DECISIONS.md", "CLAUDE.md", ".gitattributes", "decisions")
        git(repo, "commit", "-q", "-m", "fixture")

    def linked(self, repo):
        self.committed(repo)
        linked = os.path.join(self.tmp, "linked")
        git(repo, "worktree", "add", "-q", "-b", "side", linked)
        os.chdir(linked)
        return linked

    def block(self, number):
        found = [b for b in questions.parse(self.read(self.asked)).blocks if b.number == number]
        return found[0] if found else None

    def ask4(self, extra=DRAFTED, title="Diagnostics socket"):
        """Question 4 after ADR 3 is accepted; with DRAFTED, draft ADR 4 beside it. c2 R1: a
        prose test's draft is P4, written by hand as `new` writes a draft, since `new` drafts
        only statements."""
        repo = self.made(accept=(3,))
        if extra is not DRAFTED or not in_prose(self):
            self.ok(*new_argv(title=title, extra=extra))
            return repo
        self.ok(*new_argv(title=title))
        heading = format2_questions.heading_of(title)
        options = [tuple(o.split(": ", 1)) for o in (ADMIN, KEEP)]
        context = format2_questions.context_of(STANDS, CHOICE, options)
        self.write(os.path.join(self.decisions, "proposed",
                                "0004-%s.md" % format2.slug(heading)),
                   format2_questions.draft_text(4, heading, "Transport", TODAY, context,
                                                P4.split("\n")))
        return repo

    def draft_path(self, number):
        place = os.path.join(self.decisions, "proposed")
        found = [n for n in sorted(os.listdir(place)) if n.startswith("%04d-" % number)] \
            if os.path.isdir(place) else []
        return os.path.join(place, found[0]) if found else None


class Dispatch(Fixture):

    def test_r1_new_runs(self):
        self.made()
        out = self.ok(*new_argv())
        self.assertIn("new: 4,", out)

    def format1(self):
        repo = os.path.join(self.tmp, "one")
        os.makedirs(repo)
        subprocess.run(["git", "-C", repo, "init", "-q", "-b", "main"], check=True)
        os.chdir(repo)
        self.ok("init")
        return repo

    def test_r1_format1_refuses_the_new_flags(self):
        repo = self.format1()
        for extra in (["--statement", S1], ["--area", "Transport"], ["--retires", "3.1"]):
            with self.subTest(extra=extra):
                said = self.refused(repo, *new_argv(extra=extra))
                self.assertIn("only a format-2 ledger holds", said)

    def test_r1_format1_answer_needs_a_landing_flag(self):
        repo = self.format1()
        self.ok(*new_argv())
        said = self.refused(repo, "answer", "1", "--pick", "Admin socket", "--source", "s",
                            "--text", "T.")
        self.assertIn("one of the arguments --area --amends --no-entry is required", said)


class New(Fixture):
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_r2_block_and_ledger",)

    def test_r2_block_and_ledger(self):
        repo = self.made()
        before = self.read(self.ledger)
        out = self.ok(*new_argv())
        self.assertEqual(out, "new: 4, `## 4. Diagnostics socket` in OPEN-QUESTIONS.md\n")
        self.assertEqual(self.read(self.ledger), before)
        text = self.read(self.asked)
        parts = {"stands": STANDS, "choice": CHOICE, "recommend": RECOMMEND}
        options = [tuple(o.split(": ", 1)) for o in (ADMIN, KEEP)]
        self.assertIn(ask.question(4, "Diagnostics socket", parts, options), text)
        self.assertIn("## 4. Diagnostics socket\n\n<!-- decisions: base ", text)
        block = self.block(4)
        self.assertIsNotNone(block.base)
        self.assertEqual([o[0] for o in block.options], ["Admin socket", "Keep TCP"])
        self.assertIsNone(self.draft_path(4))
        self.assertFalse(os.path.exists(os.path.join(self.decisions, "answered.md")))
        self.ok("render", "--check")
        self.assertTrue(repo)

    def test_r2_number_across_the_places(self):
        repo = self.made(drafts={4: "x"})
        self.write(os.path.join(self.decisions, "0009-placed.md"), "x")
        adrlog.append(os.path.join(self.decisions, adrlog.LOG),
                      {"event": "accept", "adr": 9, "date": TODAY, "digest": "sha256:0",
                       "adds": [], "retires": []})
        self.write(self.asked, "# Decisions for the owner\n\n## 12. Which socket?\n\nText.\n\n"
                   "## Decided without asking\n")
        self.write(os.path.join(self.decisions, "answered.md"), "- 15. no entry; 2027-01-02\n")
        self.assertIn("new: 16,", self.ok(*new_argv()))
        self.assertIsNotNone(self.block(16))
        self.assertTrue(repo)

    def test_r2_format1_refusals(self):
        repo = self.made()
        for number in range(5):
            self.ok(*new_argv(title="Question %d" % number))
        said = self.refused(repo, *new_argv(title="A sixth"))
        self.assertIn("five questions are open", said)
        os.remove(self.asked)
        said = self.refused(repo, *new_argv(choice="Which socket serves dumps"))
        self.assertIn("the choice must end in `?`", said)
        said = self.refused(repo, *new_argv(options=(ADMIN,)))
        self.assertIn("1 option(s); `new` takes 2 to 4 options", said)

    def test_r2_linked_worktree(self):
        repo = self.made()
        linked = self.linked(repo)
        out = self.ok(*new_argv())
        self.assertIn("new: 4,", out)
        self.assertTrue(os.path.isfile(os.path.join(linked, "OPEN-QUESTIONS.md")))


class Draft(Fixture):

    def test_r3_draft(self):
        repo = self.made(accept=(3,))
        before = self.read(self.ledger)
        code, out, err = self.run_cli(*new_argv(extra=DRAFTED))
        self.assertEqual(code, 0, out + err)
        path = self.draft_path(4)
        self.assertEqual(os.path.basename(path), "0004-diagnostics-socket.md")
        self.assertIn("; draft ADR 4 at decisions/proposed/0004-diagnostics-socket.md", out)
        parsed = adr.parse(self.read(path))
        self.assertEqual((parsed.number, parsed.title, parsed.status, parsed.area, parsed.date),
                         (4, "Diagnostics socket", "proposed", "Transport", TODAY))
        self.assertEqual(parsed.adds, {"4.1": S1, "4.2": S102})
        self.assertEqual(parsed.removes, {"3.1": ("retires", None)})
        context = parsed.sections["Context"]
        for part in (STANDS, CHOICE, "- **Admin socket (Recommended).** ",
                     "- **Keep TCP.** "):
            self.assertIn(part, context)
        self.assertEqual(parsed.sections["Consequences"], "")
        self.assertIn("4.2 %s  [no identifier]" % S102, err)
        self.assertEqual(self.read(self.ledger), before)
        self.assertIsNotNone(self.block(4))
        self.assertTrue(repo)

    def test_r3_title_period_and_kinds(self):
        self.made(accept=(3,))
        self.ok(*new_argv(title="Dumps move.", extra=[
            "--area", "Transport", "--statement", S101 + " (rewords 3.2)",
            "--retires", "3.1 (unbuilt)"]))
        parsed = adr.parse(self.read(self.draft_path(4)))
        self.assertEqual(parsed.title, "Dumps move")
        self.assertEqual(parsed.removes, {"3.2": ("rewords", "4.1"),
                                          "3.1": ("unbuilt", None)})

    def test_r3_refusals(self):
        repo = self.made(accept=(3,))
        cases = [(["--statement", S1], "needs --area A"),
                 (["--area", "Transport"], "needs at least one --statement"),
                 (["--area", "Transport", "--statement", "`spoold` serves dumps."],
                  "Statement 4.1 is refused: no RFC 2119 keyword"),
                 (["--area", "Transport", "--statement", S1, "--retires", "7.1"],
                  "ADR 4 removes 7.1, which is not in force.")]
        for extra, sentence in cases:
            with self.subTest(extra=extra):
                said = self.refused(repo, *new_argv(extra=extra))
                self.assertIn(sentence, said)
        self.assertFalse(os.path.exists(self.asked))

    def test_r3_linked_worktree(self):
        repo = self.made(accept=(3,))
        linked = self.linked(repo)
        said = self.refused(linked, *new_argv(extra=DRAFTED))
        self.assertIn("linked worktree", said)
        self.assertIn("main working tree", said)
        self.assertIsNone(self.draft_path(4))


GATED = ["DECISIONS.md", "decisions/log.jsonl", "decisions/answered.md",
         "decisions/[0-9]*.md", "decisions/archive/*"]
FORMAT1 = [["--amends", "3"], ["--text", "T."], ["--add", "S."], ["--shorter"],
           ["--title", "T"], ["--move-to", "Queue"], ["--every-turn"], ["--into", "x.md"]]


class Answer(Fixture):
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_r1_answer_runs",
             "test_r4_atomic",
             "test_r4_left_skeleton_must_parse",
             "test_r4_left_under_a_decided_number",
             "test_r4_no_entry",
             "test_r4_no_entry_beside_a_draft",
             "test_r4_owner_line_above",
             "test_r4_owner_names_another_option",
             "test_r4_refuse",)

    def asked4(self, extra=DRAFTED):
        return self.ask4(extra)

    def answer(self, *argv):
        return ["answer", "4"] + list(argv) + ["--source", "2027-01-02"]

    def gates(self, repo):
        return [l.strip() for l in self.read(os.path.join(repo, ".claude", "edit-gates"))
                .splitlines() if l.strip() and not l.startswith("#")]

    def test_r1_answer_runs(self):
        self.asked4()
        self.assertIn("answer: 4, Admin socket; ADR 4 accepted",
                      self.ok(*self.answer("--pick", "Admin socket")))

    def test_r4_record(self):
        repo = self.asked4()
        out = self.ok(*self.answer("--pick", "Admin socket"))
        self.assertTrue(out.startswith("answer: 4, Admin socket; ADR 4 accepted\n"
                                       "Recorded: ADR 4.\n"), out)
        self.assertIn("  4.1 added: %s\n" % S1, out)
        self.assertIn("  3.1 removed: retired by ADR 4\n", out)
        self.assertIsNone(self.draft_path(4))
        parsed = adr.parse(self.read(self.placed(4)))
        self.assertEqual(parsed.status, "accepted")
        self.assertEqual(parsed.keys["source"], "the owner's answer to question 4, 2027-01-02")
        accepts = [e for e in self.log() if e["adr"] == 4]
        self.assertEqual([e["event"] for e in accepts], ["accept"])
        self.assertEqual(adrlog.lint(self.decisions), [])
        view = self.read(self.ledger)
        self.assertIn("- 4.1 %s" % S1, view)
        self.assertNotIn("3.1", view)
        self.assertIn("4 Diagnostics socket (Transport)",
                      self.read(os.path.join(repo, "CLAUDE.md")))
        self.assertIsNone(self.block(4))
        self.assertFalse(os.path.exists(os.path.join(self.decisions, "answered.md")))
        self.ok("render", "--check")
        for line in GATED:
            self.assertEqual(self.gates(repo).count(line), 1)

    def test_r4_left_second_option(self):
        for argv in (["--pick", "Keep TCP"], ["--other", "Both sockets, for a release"]):
            with self.subTest(argv=argv):
                self.tearDown_repo()
                repo = self.asked4()
                out = self.ok(*self.answer(*argv))
                label = "Keep TCP" if argv[0] == "--pick" else "Other: Both sockets, for a release"
                path = self.draft_path(4)
                self.assertEqual(out.splitlines()[0], "answer: 4, %s; draft ADR 4 left at "
                                 "decisions/proposed/0004-diagnostics-socket.md for the next "
                                 "batch" % label)
                for line in GATED:
                    self.assertEqual(self.gates(repo).count(line), 1)
                self.assertIsNone(self.block(4))
                self.assertEqual(self.read(os.path.join(self.decisions, "answered.md")),
                                 "- 4. Diagnostics socket: %s (%s; 2027-01-02)\n"
                                 % (label, TODAY))
                text = self.read(path)
                self.assertIn("## Decision\n%s\n\n## Consequences\n"
                              % (format2.PLACEHOLDER % 4), text)
                self.assertIn("drafted for the first option, `Admin socket`, which was not "
                              "picked.\n\n```\n- 4.1 %s\n- 4.2 %s\n- retires 3.1\n```\n\n"
                              "## Decision\n" % (S1, S102), text)
                self.assertIn(STANDS, text.split("## Decision")[0])
                said = self.refused(repo, "accept", "4", "--source", "s")
                self.assertIn("ADR 4", said)
                self.assertEqual(format2.next_number(self.ledger), 5)

    def tearDown_repo(self):
        if os.path.isdir(os.path.join(self.tmp, "spoold")):
            os.chdir(self.tmp)
            subprocess.run(["rm", "-rf", os.path.join(self.tmp, "spoold")], check=True)

    def test_r4_left_first_without_draft(self):
        repo = self.asked4(extra=())
        said = self.refused(repo, *self.answer("--pick", "Admin socket"))
        self.assertIn("--area A", said)
        self.assertIn("--no-entry", said)
        out = self.ok(*self.answer("--pick", "Admin socket", "--area", "Transport"))
        self.assertIn("draft ADR 4 left at decisions/proposed/0004-diagnostics-socket.md",
                      out)
        text = self.read(self.draft_path(4))
        self.assertTrue(text.startswith("---\nadr: 4\ntitle: Diagnostics socket\nstatus: "
                                        "proposed\narea: Transport\ndate: %s\n---\n"
                                        "# ADR 4: Diagnostics socket\n\n## Context\n%s\n\n%s"
                                        % (TODAY, STANDS, CHOICE)), text)
        self.assertIn("- **Admin socket (Recommended).** ", text)
        self.assertIn("\n\n- 4. Diagnostics socket: Admin socket (%s; 2027-01-02)\n\n"
                      "## Decision\n%s\n\n## Consequences\n" % (TODAY, format2.PLACEHOLDER % 4),
                      text)

    def test_r4_no_entry(self):
        repo = self.asked4(extra=())
        before = self.read(self.ledger)
        out = self.ok(*self.answer("--other", "Not now", "--no-entry"))
        self.assertIn("answer: 4, Other: Not now; no decision", out)
        self.assertEqual(self.read(os.path.join(self.decisions, "answered.md")),
                         "- 4. Diagnostics socket: Other: Not now (%s; 2027-01-02)\n" % TODAY)
        self.assertIsNone(self.draft_path(4))
        self.assertEqual(self.read(self.ledger), before)
        self.assertIsNone(self.block(4))
        self.assertTrue(repo)

    def test_r4_no_entry_beside_a_draft(self):
        repo = self.asked4()
        said = self.refused(repo, *self.answer("--pick", "Keep TCP", "--no-entry"))
        self.assertIn("agentik decisions reject 4 --reason R", said)

    def type_line(self, old, new):
        self.write(self.asked, self.read(self.asked).replace(old, new))

    def test_r4_owner_names_another_option(self):
        repo = self.asked4()
        self.type_line("**Your answer:**", "**Your answer:** Keep TCP")
        said = self.refused(repo, *self.answer("--pick", "Admin socket"))
        self.assertIn("names the option `Keep TCP`", said)

    def test_r4_owner_line_above(self):
        repo = self.asked4()
        self.type_line("checks no peer.\n", "checks no peer.\nOnly for admin peers, please.\n")
        said = self.refused(repo, *self.answer("--pick", "Admin socket"))
        self.assertIn("lines typed since", said)
        self.ok(*self.answer("--other", "Admin socket for admin peers"))
        self.assertIn("Other: Admin socket for admin peers; the owner's line: Only for admin "
                      "peers, please.", self.read(os.path.join(self.decisions, "answered.md")))

    def test_r4_refuse(self):
        repo = self.asked4()
        for flags in FORMAT1:
            with self.subTest(flags=flags):
                said = self.refused(repo, *self.answer("--pick", "Admin socket", *flags))
                self.assertIn("writes a format-1 entry", said)
        said = self.refused(repo, "answer", "9", "--pick", "Admin socket", "--source", "s")
        self.assertIn("no open question 9", said)
        said = self.refused(repo, *self.answer("--pick", "Admin socket", "--area", "Queue"))
        self.assertIn("holds its own area", said)
        self.committed(repo)
        git(repo, "checkout", "-q", "-b", "other")
        said = self.refused(repo, *self.answer("--pick", "Admin socket"))
        self.assertIn("branch other", said)
        git(repo, "checkout", "-q", "main")
        linked = self.linked_existing(repo)
        said = self.refused(linked, *self.answer("--pick", "Admin socket"))
        self.assertIn("linked worktree", said)

    def linked_existing(self, repo):
        linked = os.path.join(self.tmp, "linked")
        git(repo, "worktree", "add", "-q", "-b", "side", linked)
        os.chdir(linked)
        return linked

    def test_r4_refuse_a_removal_not_in_force(self):
        repo = self.asked4()
        path = self.draft_path(4)
        self.write(path, self.read(path).replace("- retires 3.1", "- retires 3.9"))
        said = self.refused(repo, *self.answer("--pick", "Admin socket"))
        self.assertIn("ADR 4 removes 3.9, which is not in force.", said)

    def test_r4_atomic(self):
        repo = self.asked4()
        before = snapshot(repo)
        with mock.patch("decisions.format2_questions.commit_texts",
                        side_effect=Refusal("DECISIONS.md: cannot be written")):
            code, out, err = self.run_cli(*self.answer("--pick", "Admin socket"))
        self.assertEqual(code, 2, out + err)
        self.assertIn("cannot be written", out + err)
        self.assertEqual(snapshot(repo), before)
        self.assertIsNotNone(self.draft_path(4))

    def test_r4_preview(self):
        repo = self.asked4()
        out = self.refused_ok(repo, *self.answer("--pick", "Admin socket", "--preview"))
        self.assertTrue(out.startswith("answer --preview: 4, Admin socket; ADR 4 would be "
                                       "accepted; nothing written\nAccept: 1 ADR, 2 "
                                       "statements.\n"), out)
        self.assertIn("+- 4.1 %s" % S1, out)
        out = self.refused_ok(repo, *self.answer("--pick", "Keep TCP", "--preview"))
        self.assertEqual(out, "answer --preview: 4, Keep TCP; nothing written\nanswered: - 4. "
                         "Diagnostics socket: Keep TCP (%s; 2027-01-02)\ndraft: decisions/"
                         "proposed/0004-diagnostics-socket.md\n" % TODAY)

    def refused_ok(self, repo, *argv):
        """`argv`'s output, exit 0, every file byte-identical."""
        before = snapshot(repo)
        out = self.ok(*argv)
        self.assertEqual(snapshot(repo), before)
        return out

    def test_r4_left_under_a_decided_number(self):
        # review r1 F2: after `reject 4`, question 4 can leave no draft under ADR 4's number
        repo = self.asked4()
        self.ok("reject", "4", "--reason", "drafted wrong")
        said = self.refused(repo, *self.answer("--pick", "Keep TCP", "--area", "Transport"))
        self.assertIn("ADR 4 is in the log already", said)
        self.assertIn("--no-entry", said)
        self.assertIn("ADR 4 is in the log already",
                      self.refused(repo, *self.answer("--pick", "Keep TCP")))
        self.ok(*self.answer("--pick", "Keep TCP", "--no-entry"))
        self.assertIsNone(self.draft_path(4))
        self.ok("render", "--check")

    def test_r4_left_skeleton_must_parse(self):
        # review r1 F3: a context line that opens a code fence would hide `## Decision`
        repo = self.made(accept=(3,))
        self.ok(*new_argv(choice="```Which socket?"))
        said = self.refused(repo, *self.answer("--pick", "Admin socket", "--area",
                                               "Transport"))
        self.assertIn("draft ADR 4", said)
        self.assertIn("## Decision", said)
