"""d53 (design/packets/d53-format2-questions.md): `new` and `answer` on a format-2 ledger.
The fixture is d48's: a temp git repo made by `git init` and `init --format 2`, the
question file beside the ledger, and d48's drafts where a row needs statements in force.
The project is the made-up print daemon `spoold`. Rows r1 to r4 are the packet's."""

import os
import subprocess

from decisions import adr, adrlog, ask, format2, questions
from tests.test_d45_format_guard import snapshot
from tests.test_d48_format2_writes import ADR3, S101, S102, TODAY, Base, git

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


class Fixture(Base):

    def setUp(self):
        super().setUp()
        self.repo_dir = None

    def made(self, drafts=None, accept=()):
        repo = self.repo(drafts=drafts if drafts is not None else {3: ADR3})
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

    def draft_path(self, number):
        place = os.path.join(self.decisions, "proposed")
        found = [n for n in sorted(os.listdir(place)) if n.startswith("%04d-" % number)] \
            if os.path.isdir(place) else []
        return os.path.join(place, found[0]) if found else None


class Dispatch(Fixture):

    def test_r1_new_runs_and_ask_refuses(self):
        self.made()
        out = self.ok(*new_argv())
        self.assertIn("new: 4,", out)
        said = self.refused(os.path.dirname(self.ledger), "ask")
        self.assertIn("ask is not built for a format-2 ledger", said)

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
