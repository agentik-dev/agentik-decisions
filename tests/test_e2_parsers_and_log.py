"""e2-parsers-and-log: rows n211, n217 (N14) and n280 (c1's N1 to N4). R1 (n211): a front
matter that a YAML reader reads as `format: 2` while `format_of` reads format 1 is refused by
the guard of a verb that writes, naming the file and the line; the read guard is unchanged.
R2 (n217 N14): a blank line in `decisions/log.jsonl` is skipped by every reader and is one
problem of `render --check`. R3 (n280 N1, N4): both `next_number`s compare a number's length
before they convert it, and `questions.parse` takes `migrate.MAX_DIGITS`. R4 (n280 N2):
`expire` writes its temp file with `common.TEMP_PREFIX`. Temp homes and temp repos only; the
fixture is the made-up spool daemon `spoold`."""

import os
import unittest

from decisions import adrlog, ledger
from tests.test_d45_format_guard import EMPTY
from tests.test_d45_format_guard import Base as D45Base
from tests.test_d47_format2_reads import Base as D47Base

WRITE = ("a YAML reader takes `%s` as format 2, and this tool reads the ledger as format 1; "
         "write one lower-case `format:` key at the start of its line, inside a front matter "
         "closed by `---`; nothing written")
BLANK = "log.jsonl:3: a blank line, which readers skip; delete it"


class R1(D45Base):
    """R1 (n211): the five front matters a YAML reader reads as format 2."""

    def guarded(self, head, line, said):
        repo = self.repo("spoold", head + EMPTY)
        path = os.path.join(repo, "DECISIONS.md")
        self.assertEqual(ledger.format_of(head + EMPTY), "1")
        self.assertEqual(ledger.format_guard(path, repo), path)
        with self.assertRaises(ledger.FormatRefusal) as caught:
            ledger.format_guard(path, repo, write=True)
        self.assertEqual(str(caught.exception), "DECISIONS.md:%d: " % line + WRITE % said)

    def test_r1_a_second_format_key(self):
        self.guarded("---\nformat: 1\nformat: 2\n---\n", 3, "format: 2")

    def test_r1_an_unclosed_front_matter(self):
        self.guarded("---\nstatus: current\nformat: 2\n", 3, "format: 2")

    def test_r1_a_capital_key(self):
        self.guarded("---\nFormat: 2\n---\n", 2, "Format: 2")

    def test_r1_an_indented_key(self):
        self.guarded("---\nstatus: current\n  format: '2'\n---\n", 3, "format: '2'")

    def test_r1_a_flow_mapping(self):
        self.guarded("---\n{status: current, format: 2}\n---\n", 2,
                     "{status: current, format: 2}")

    def test_r1_no_yaml_reader_reads_format_2(self):
        heads = ["", "---\nformat: 1\n---\n", "---\nformats: 2\n---\n",
                 "---\n# format: 2\n---\n", "---\nstatus: current\n---\nformat: 2\n",
                 "---\n{formats: 2}\n---\n", "---\nformat: 1 # 2\n---\n"]
        for k, head in enumerate(heads):
            repo = self.repo("spoold-%d" % k, head + EMPTY)
            path = os.path.join(repo, "DECISIONS.md")
            with self.subTest(head=head):
                self.assertEqual(ledger.format_guard(path, repo, write=True), path)


class R2(D47Base):
    """R2 (n217 N14): one blank line in the log."""

    def blank(self, at):
        repo = self.repo()
        log = os.path.join(self.decisions, adrlog.LOG)
        lines = self.read(log).split("\n")
        lines.insert(at, "")
        self.write(log, "\n".join(lines))
        return repo, log

    def test_r2_readers_skip_a_blank_line(self):
        _repo, log = self.blank(2)
        blanks = []
        self.assertEqual([e["adr"] for e in adrlog.read(log, blanks)], [1, 3, 5, 9, 11])
        self.assertEqual(blanks, [3])
        self.assertEqual(len(adrlog.read(log)), 5)
        self.ok("show", "3")
        self.ok("log", "5")
        self.ok("find", "spoold")

    def test_r2_a_trailing_blank_line(self):
        _repo, log = self.blank(5)
        self.assertTrue(self.read(log).endswith("\n\n"))
        self.ok("show", "11")

    def test_r2_render_check_names_the_line(self):
        self.blank(2)
        self.assertEqual(adrlog.lint(self.decisions), [BLANK])
        code, out, err = self.run_cli("render", "--check")
        self.assertEqual(code, 1, out + err)
        self.assertIn(BLANK, out + err)
        self.assertNotIn("Traceback", out + err)


if __name__ == "__main__":
    unittest.main()
