"""e5-guard-and-leftovers: rows n281 and n283, and e1's leftover. R1 (n283, N2): the write
guard also refuses a flow mapping over two lines, an explicit `? format` key, a merge key or
an alias beside a `format` key, and a `format` value a YAML 1.1 reader takes as the integer
2. R2 (n283, N4): in a records repo, `new`'s refusal of a question heading's number names the
questions file where it is. R3 (n281): a legacy ledger line's number is measured before it is
converted; on format 2, `render` and `init` refuse a CLAUDE.md that is a link to nothing and
name its target. R4 (e1's leftover): `init --format 2` on a format-2 ledger refuses as 0.46.1
did. Temp homes and temp repos only; the fixture is the made-up spool daemon `spoold`."""

import os
import shutil

from decisions import ask, ledger
from decisions.common import Refusal
from decisions.ledger import LEGACY
from tests.test_c2_block_and_tree import Base as C2Base
from tests.test_d45_format_guard import EMPTY, NEW, QUESTIONS
from tests.test_d45_format_guard import Base as D45Base
from tests.test_dc1_init import snapshot
from tests.test_rr4_records import Records, read, write
from tests.test_new import PARTS

LONG = "8" * 5000
WRITE = ("a YAML reader takes `%s` as format 2, and this tool reads the ledger as format 1; "
         "write one lower-case `format:` key at the start of its line, inside a front matter "
         "closed by `---`; nothing written")
ANCHOR = ("a YAML reader may take `%s` as format 2: this tool does not follow an alias or a "
          "merge key, and it reads the ledger as format 1; write the front matter with no "
          "alias or merge key; nothing written")
TOO_LONG = ("%s number has 5000 digits, more than the 4299 a number of the ledger can hold; "
            "nothing written")
LINK = ("%s: CLAUDE.md is a link to %s, which is not there; remove the link or create its "
        "target; nothing written")


def said(out, err):
    return " ".join((out + err).split())


class R1Guard(D45Base):
    """R1 (n283, N2): each form a YAML 1.1 reader takes as format 2: `new` refuses, naming
    the file and the line, and writes nothing; at the pin it writes."""

    def refused(self, head, line, quoted, form=WRITE):
        repo = self.repo("spoold", head + EMPTY)
        self.assertEqual(ledger.format_of(head + EMPTY), "1")
        before = snapshot(repo)
        code, out, err = self.run_cli(*NEW)
        self.assertEqual(code, 2, out + err)
        self.assertIn("DECISIONS.md:%d: " % line + form % quoted, said(out, err))
        self.assertEqual(snapshot(repo), before)
        path = os.path.join(repo, "DECISIONS.md")
        self.assertEqual(ledger.format_guard(path, repo), path)  # the read guard passes

    def test_r1_a_flow_mapping_over_two_lines(self):
        self.refused("---\n{status: current,\n format: 2}\n---\n", 2,
                     "{status: current, format: 2}")

    def test_r1_an_explicit_key(self):
        self.refused("---\nformat: 1\n? format\n: 2\n---\n", 3, "? format : 2")

    def test_r1_a_merge_key(self):
        self.refused("---\nbase: &b {format: 2}\n<<: *b\n---\n", 3, "<<: *b", ANCHOR)

    def test_r1_an_alias(self):
        self.refused("---\nbase: &b 2\nformat: 1\nformat: *b\n---\n", 4, "format: *b", ANCHOR)

    def test_r1_an_integer_02(self):
        self.refused("---\nformat: 1\nformat: 02\n---\n", 3, "format: 02")

    def test_r1_an_integer_plus_2(self):
        self.refused("---\nformat: 1\nformat: +2\n---\n", 3, "format: +2")

    def test_r1_an_integer_0x2(self):
        self.refused("---\nformat: 1\nformat: 0x2\n---\n", 3, "format: 0x2")

    def test_r1_an_integer_0o2(self):
        self.refused("---\nformat: 1\nformat: 0o2\n---\n", 3, "format: 0o2")

    def test_r1_an_integer_0b10(self):
        self.refused("---\nformat: 1\nformat: 0b10\n---\n", 3, "format: 0b10")

    def test_r1_no_form_is_unchanged(self):
        heads = ["---\nformat: 1\nformat: '02'\n---\n", "---\n{status: current,\n kind: 2}\n---\n",
                 "---\n? status\n: 2\n---\n", "---\ntags: &t [a]\nmore: *t\n---\n",
                 "---\nformat: 1\nformat: 0x3\n---\n", "---\nformat: 1\nformat: 2.5\n---\n",
                 "---\nformat: 1\nnote: '*b'\n---\n", "---\n{status: current,\n format: 1}\n---\n",
                 "---\nformat: 1\nnote: see *spool* and a << b # *c\n---\n",
                 "---\nformat: 1\n? format\n: 1\n---\n", "---\nformat: 1\nformat: 2_0\n---\n"]
        for k, head in enumerate(heads):
            repo = self.repo("spoold-%d" % k, head + EMPTY)
            path = os.path.join(repo, "DECISIONS.md")
            with self.subTest(head=head):
                self.assertEqual(ledger.format_guard(path, repo, write=True), path)
                code, out, err = self.run_cli(*NEW)
                self.assertEqual(code, 0, out + err)


class R2Records(Records):
    """R2 (n283, N4): in a records repo, the refusal of a question heading's number names
    the questions file in the records folder, as the refusal of a sixth question does."""

    def test_r2_new_names_the_records_file(self):
        self.out()
        self.ledger()
        questions = os.path.join(self.records, "OPEN-QUESTIONS.md")
        write(questions, QUESTIONS.replace("## 8.", "## %s." % LONG, 1))
        before = read(questions)
        code, out, err = self.run_cli("new", *PARTS)
        self.assertEqual(code, 2, out + err)
        shown = ledger.display(questions, self.repo)
        self.assertNotEqual(shown, "OPEN-QUESTIONS.md")
        self.assertIn("new: %s:3: " % shown + TOO_LONG % "a question heading's", said(out, err))
        self.assertEqual(read(questions), before)
        self.assertFalse(os.path.exists(os.path.join(self.repo, "OPEN-QUESTIONS.md")))

