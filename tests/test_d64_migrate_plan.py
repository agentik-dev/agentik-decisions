"""d64 (design/packets/d64-migrate-plan.md): `migrate --plan [N]`, what an import of a
format-1 ledger would do, read-only. Fixture L is the packet's: a temp git repo with one
commit, holding a format-1 DECISIONS.md and an OPEN-QUESTIONS.md beside it. The project is
the made-up print daemon `spoold`. Rows r1 to r6 are the packet's."""

import ast
import io
import os
import shutil
import subprocess
import tempfile

import decisions
from tests.hermetic import Hermetic
from tests.test_d45_format_guard import snapshot

PREAMBLE = ("The spool daemon's ledger.", "It holds the rules every session follows.")
E1 = ("1. **Queue first.** `spoold` writes each job to the queue before it prints. A job "
      "that fails stays in the queue. (2026-01-02; the owner)")
E2 = ("2. **Three limits.** The daemon keeps three limits: (1) at most ten jobs queued; (2) "
      "at most one printer per job; (3) no job older than a day. Each limit is a setting. "
      "(2026-01-03; the owner; amended 2026-02-01, the review; amended 2026-03-01, the owner)")
E3 = ("3. **Two principles.** Two principles hold. First, a job keeps its order. Second, a "
      "failed job is retried once, as RULE7 (2) asks. (2026-01-04; the owner)")
S4 = ("The folder moved on 2026-01-05.", "Commit 3f2a9c1 holds the change.",
      "The daemon MUST keep the folder.", "It reads `/var/spool/spoold/jobs` at start.")
E4 = "4. **Spool folder.** %s (2026-01-06; the owner)" % " ".join(S4)
E5 = ("5. **Retry count.** How many times a job is retried. (proposed 2026-02-02; "
      "OPEN-QUESTIONS.md)")
E6 = "6. **Old queue.** replaced by entry 1, 2026-01-02."
BULLET = "- A daily purge: lapsed with entry 2, 2026-01-03."
LEGACY = ("### 02.1 Old", "The daemon once printed at once.")
LEDGER = "\n".join(["# Decisions for spoold", "", PREAMBLE[0], PREAMBLE[1], "", "## In force",
                    "", "### Every session", "", E1, "", "### Build", "", E2, "", E3, "", E4,
                    "", "## Proposed", "", E5, "", "## Superseded", "", E6, BULLET, "",
                    "<!-- decisions: legacy below -->", "", LEGACY[0], "", LEGACY[1], ""])
QUESTIONS = "\n".join([
    "# Decisions for the owner", "", "## 7. Retry count", "",
    "**Where things stand.** A failed job is retried once.", "", "**Your answer:**", "",
    "## Answered", "", "- 8. Queue size: ten (2026-01-07; the owner)",
    "- Printer count: one (2026-01-08; the owner)", ""])


def git(repo, *argv):
    subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email="] + list(argv),
                   check=True, capture_output=True)


class Base(Hermetic):

    def setUp(self):
        super().setUp()
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="decisions-d64-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(os.chdir, os.getcwd())

    def build(self, text=LEDGER, questions=QUESTIONS, name="spoold"):
        """Fixture L, or a ledger `text` and a question file `questions` (None: none), in a
        temp git repo with one commit."""
        self.repo = os.path.join(self.tmp, name)
        os.makedirs(self.repo)
        git(self.repo, "init", "-q", "-b", "main")
        self.write("DECISIONS.md", text)
        if questions is not None:
            self.write("OPEN-QUESTIONS.md", questions)
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "fixture")
        os.chdir(self.repo)
        return self.repo

    def write(self, rel, text):
        with open(os.path.join(self.repo, rel), "w", encoding="utf-8", newline="") as handle:
            handle.write(text)

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        code = decisions.main(["--no-input"] + list(argv), out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def plan(self, *argv, code=0):
        found, out, err = self.run_cli("migrate", "--plan", *argv)
        self.assertEqual(found, code, out + err)
        return out.splitlines()

    def refused(self, *argv):
        before = snapshot(self.repo)
        code, out, err = self.run_cli(*argv)
        self.assertEqual((code, out), (2, ""), err)
        self.assertEqual(snapshot(self.repo), before)
        return " ".join(err.split())


class ReadOnly(Base):
    """R1: a verb of a format-1 ledger that writes nothing and runs in any checkout."""

    def test_r1_the_plan_writes_nothing(self):
        self.build()
        before = snapshot(self.repo)
        code, out, err = self.run_cli("migrate", "--plan")
        self.assertEqual((code, err), (0, ""), out)
        self.assertTrue(out)
        self.assertEqual(snapshot(self.repo), before)

    def test_r1_a_linked_worktree_and_a_copy_outside_git(self):
        self.build()
        want = self.plan()
        linked = os.path.join(self.tmp, "linked")
        git(self.repo, "worktree", "add", "-q", "-b", "other", linked)
        os.chdir(linked)
        before = snapshot(linked)
        self.assertEqual(self.plan(), want)
        self.assertEqual(snapshot(linked), before)
        copy = os.path.join(self.tmp, "outside", "spoold")
        shutil.copytree(self.repo, copy, ignore=shutil.ignore_patterns(".git"))
        os.chdir(copy)
        before = snapshot(copy)
        found, out, err = self.run_cli("--ledger", "DECISIONS.md", "migrate", "--plan")
        self.assertEqual((found, out.splitlines()), (0, want), err)
        self.assertEqual(snapshot(copy), before)

    def test_r1_a_format_2_ledger_is_refused(self):
        self.build(questions=None)
        os.remove(os.path.join(self.repo, "DECISIONS.md"))
        found, out, err = self.run_cli("init", "--format", "2")
        self.assertEqual(found, 0, out + err)
        said = self.refused("migrate", "--plan")
        self.assertIn("already format 2", said)

    def test_r1_migrate_alone_names_plan(self):
        self.build()
        self.assertIn("--plan", self.refused("migrate"))

    def test_r1_migrate_imports_no_subprocess(self):
        from decisions import migrate
        with open(migrate.__file__, encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import)
                    for alias in node.names}
        imported |= {node.module for node in ast.walk(tree)
                     if isinstance(node, ast.ImportFrom) and node.module}
        self.assertNotIn("subprocess", imported)
