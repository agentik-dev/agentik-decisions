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
