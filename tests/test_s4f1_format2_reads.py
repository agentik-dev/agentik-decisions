"""s4f1 (design/packets/s4f1-format2-reads.md in the records): the S4 rows of the format-2
read verbs, the help and the README source's examples. One class per ruling, R1 to R5. The
fixtures are d47's, d48's and d66's, each a temp repo; the project is the made-up spool
daemon `spoold`."""

import json
import os
import re
import subprocess

from decisions import adr
from tests.test_d45_format_guard import snapshot
from tests.test_d46_adr_log import S91, make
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
        self.assertEqual(first, "Generated from `DECISIONS.md` by `agentik decisions render`; "
                                "change an ADR in `decisions/` and rerun it, never this block.")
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
