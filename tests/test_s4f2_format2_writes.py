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
from tests.test_d48_format2_writes import ADR3, ADR5, ADR9, ADR10, Base, git
from tests import test_d53_format2_questions as d53
from tests import test_d55_preferences_verbs as d55

HERE = os.path.dirname(os.path.abspath(__file__))
X15 = "`spoold` MUST serve `Diag.Dump` on the Unix socket `admin.sock`."
Y15 = "`spoold` SHOULD log each dump to `dumps.log` with its peer."
ADR15 = make(15, ["- 15.1 " + X15, "- 15.2 %s (rewords 3.2)" % Y15, "- retires 3.1"],
             status="proposed", title="Dumps over the admin socket")


class R1Render(Base):

    def stale(self):
        """Draft 3 accepted, then `DECISIONS.md` and the block both stale."""
        repo = self.repo(drafts={3: ADR3})
        self.ok("accept", "3", "--source", "s")
        self.ledger = os.path.join(repo, "DECISIONS.md")
        self.claude = os.path.join(repo, "CLAUDE.md")
        view = self.read(self.ledger)
        self.write(self.ledger, view.replace("3.1", "3.1 stale", 1))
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
        repo = self.repo(drafts={3: ADR3})
        path = os.path.join(self.decisions, "proposed", "0005-draft.md")
        with open(path, "wb") as handle:
            handle.write(ADR5.replace("Why 5.", "Why \xe9.").encode("latin-1"))
        said = self.refused(repo, "accept", "3", "5", "--source", "s")
        self.assertIn("accept: ADR 5: decisions/proposed/0005-draft.md: unreadable:", said)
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
