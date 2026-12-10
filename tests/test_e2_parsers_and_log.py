"""e2-parsers-and-log: rows n211, n217 (N14) and n280 (c1's N1 to N4). R1 (n211): a front
matter that a YAML reader reads as `format: 2` while `format_of` reads format 1 is refused by
the guard of a verb that writes, naming the file and the line; the read guard is unchanged.
R2 (n217 N14): a blank line in `decisions/log.jsonl` is skipped by every reader and is one
problem of `render --check`. R3 (n280 N1, N4): both `next_number`s compare a number's length
before they convert it, and `questions.parse` takes `migrate.MAX_DIGITS`. R4 (n280 N2):
`expire` writes its temp file with `common.TEMP_PREFIX`. Temp homes and temp repos only; the
fixture is the made-up spool daemon `spoold`."""

import os
import shutil
import tempfile
import unittest
from unittest import mock

from decisions import adrlog, ask, common, expire, format2, ledger, migrate, questions
from decisions.common import Refusal
from tests.test_d45_format_guard import EMPTY, NEW, QUESTIONS, snapshot
from tests.test_d45_format_guard import Base as D45Base
from tests.test_d47_format2_reads import Base as D47Base

LONG = "8" * 5000
TOO_LONG = ("a question heading's number has 5000 digits, more than the 4299 a number of the "
            "ledger can hold; nothing written")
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
        # r1 B1: indented under no less-indented line, so the key is the root mapping's
        self.guarded("---\n  status: current\n  format: '2'\n---\n", 3, "format: '2'")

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


class R1Nested(D45Base):
    """r1 B1: a `format` key under a less-indented line, or inside a `|` or `>` block
    scalar, is no key of the root mapping, so no YAML reader reads format 2 there: `new`
    writes, as it did at 8028ad3."""

    def wrote(self, head, name):
        repo = self.repo(name, head + EMPTY)
        path = os.path.join(repo, "DECISIONS.md")
        self.assertEqual(ledger.format_guard(path, repo, write=True), path)
        before = snapshot(repo)
        code, out, err = self.run_cli(*NEW)
        self.assertEqual(code, 0, out + err)
        self.assertNotEqual(snapshot(repo)[path], before[path])

    def test_r1_a_literal_block_scalar(self):
        self.wrote("---\nnote: |\n  format: 2\n---\n", "spoold-literal")

    def test_r1_a_nested_mapping(self):
        self.wrote("---\nmeta:\n  format: 2\n---\n", "spoold-nested")

    def test_r1_a_folded_description(self):
        self.wrote("---\ndescription: >\n  The spool daemon keeps its queue on disk in its own\n"
                   "  format: 2\n---\n", "spoold-folded")

    def test_r1_a_block_scalar_at_the_root_indent(self):
        # the lines of a block scalar are skipped, and a key after it counts again
        self.wrote("---\n  note: >-\n    {format: 2}\n    format: 2\n---\n", "spoold-root")
        repo = self.repo("spoold-after", "---\n  note: |\n    text\n  format: 2\n---\n" + EMPTY)
        with self.assertRaises(ledger.FormatRefusal):
            ledger.format_guard(os.path.join(repo, "DECISIONS.md"), repo, write=True)


class R1b(D45Base):
    """R1 (n211), wired: each format-1 verb that writes the ledger file refuses the five
    front matters and a quoted key, naming the file and the line; a read verb does not."""

    def refused(self, head, line, said, argv=NEW, name="spoold"):
        repo = self.repo(name, head + EMPTY)
        before = snapshot(repo)
        code, out, err = self.run_cli(*argv)
        text = " ".join((out + err).split())
        self.assertEqual(code, 2, text)
        self.assertIn("DECISIONS.md:%d: " % line + WRITE % said, text)
        self.assertEqual(snapshot(repo), before)

    def test_r1_new_a_second_format_key(self):
        self.refused("---\nformat: 1\nformat: 2\n---\n", 3, "format: 2")

    def test_r1_new_an_unclosed_front_matter(self):
        self.refused("---\nstatus: current\nformat: 2\n", 3, "format: 2")

    def test_r1_new_a_capital_key(self):
        self.refused("---\nFormat: 2\n---\n", 2, "Format: 2")

    def test_r1_new_an_indented_key(self):
        self.refused("---\n  status: current\n  format: '2'\n---\n", 3, "format: '2'")

    def test_r1_new_a_flow_mapping(self):
        self.refused("---\n{status: current, format: 2}\n---\n", 2,
                     "{status: current, format: 2}")

    def test_r1_new_a_quoted_key(self):
        self.refused("---\n\"format\": 2\n---\n", 2, "\"format\": 2")

    def test_r1_the_other_writing_verbs(self):
        for k, argv in enumerate((["answer", "8", "--pick", "Both", "--source", "me", "--text",
                      "The ferry also runs at night.", "--area", "Transport"],
                                  ["ask"], ["render", "--fold-tails"], ["migrate", "--import"])):
            with self.subTest(argv=argv):
                self.refused("---\nFormat: 2\n---\n", 2, "Format: 2", argv, "spoold-%d" % k)

    def test_r1_a_read_verb_is_unchanged(self):
        self.repo("spoold", "---\nFormat: 2\n---\n" + EMPTY)
        for argv in (["show", "1"], ["render", "--check"], ["render", "--lint"],
                     ["migrate", "--plan"]):
            code, out, err = self.run_cli(*argv)
            with self.subTest(argv=argv):
                self.assertNotIn("a YAML reader", out + err)
                self.assertNotIn("Traceback", out + err)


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


class R3(D45Base):
    """R3 (n280 N1, N4): a number too long to hold is never `int()`ed by `next_number`."""

    add = D47Base.add  # `D47Base.repo` adds the format-2 fixture's ADRs with it

    def test_r3_format1_new_refuses_a_long_heading(self):
        repo = self.repo("spoold", EMPTY)
        self.write(os.path.join(repo, "OPEN-QUESTIONS.md"),
                   QUESTIONS.replace("## 8.", "## %s." % LONG, 1))
        before = snapshot(repo)
        code, out, err = self.run_cli(*NEW)
        said = " ".join((out + err).split())
        self.assertEqual(code, 2, said)
        self.assertIn("new: OPEN-QUESTIONS.md:3: " + TOO_LONG, said)
        self.assertEqual(snapshot(repo), before)

    def test_r3_format1_an_answered_line(self):
        text = QUESTIONS + "\n## Answered\n\n- %s. A night ferry: Both.\n" % LONG
        at = text.splitlines().index("- %s. A night ferry: Both." % LONG) + 1
        with self.assertRaises(Refusal) as caught:
            ask.next_number(ledger.parse(EMPTY), text, EMPTY)
        self.assertEqual(str(caught.exception), "new: OPEN-QUESTIONS.md:%d: an Answered line's"
                         % at + TOO_LONG[len("a question heading's"):])

    def test_r3_format2_next_number(self):
        repo = D47Base.repo(self)
        self.write(os.path.join(repo, "OPEN-QUESTIONS.md"),
                   QUESTIONS.replace("## 8.", "## %s." % LONG, 1))
        with self.assertRaises(Refusal) as caught:
            format2.next_number(os.path.join(repo, "DECISIONS.md"))
        self.assertEqual(str(caught.exception), "OPEN-QUESTIONS.md:3: " + TOO_LONG)

    def test_r3_a_heading_of_4299_digits_counts(self):
        text = QUESTIONS.replace("## 8.", "## %s." % ("8" * 4299), 1)
        self.assertEqual(ask.next_number(ledger.parse(EMPTY), text, EMPTY), int("8" * 4299) + 1
                         if len("8" * 4299) <= migrate.MAX_DIGITS else None)

    def test_r3_parse_takes_the_bound_of_migrate(self):
        with mock.patch.object(migrate, "MAX_DIGITS", 3):
            parsed = questions.parse(QUESTIONS.replace("## 8.", "## 1234.", 1))
        self.assertEqual(parsed.blocks, [])
        self.assertIn((3, "a question heading's number has 4 digits, more than the 3 a number "
                          "of the ledger can hold"), parsed.problems)


class R4(unittest.TestCase):
    """R4 (n280 N2): `expire`'s temp file takes `common.TEMP_PREFIX`."""

    def test_r4_expire_follows_the_constant(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        path = os.path.join(folder, "NICE_TO_HAVE.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("# Rows\n")
        seen, real = [], tempfile.mkstemp

        def spy(*args, **kwargs):
            seen.append(kwargs.get("prefix"))
            return real(*args, **kwargs)
        with mock.patch.object(common, "TEMP_PREFIX", ".other-"), \
                mock.patch.object(tempfile, "mkstemp", spy):
            expire.replaced(path, b"# Rows\n\nOne.\n")
        self.assertEqual(seen, [".other-"])
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "# Rows\n\nOne.\n")


if __name__ == "__main__":
    unittest.main()
