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

from decisions import ledger
from tests.test_d45_format_guard import EMPTY
from tests.test_d45_format_guard import Base as D45Base

WRITE = ("a YAML reader takes `%s` as format 2, and this tool reads the ledger as format 1; "
         "write one lower-case `format:` key at the start of its line, inside a front matter "
         "closed by `---`; nothing written")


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


if __name__ == "__main__":
    unittest.main()
