"""Stage B fix 1 (history: REVIEW-2026-12-10-stage-b-r1, the coordinator's ruling): the
review's findings B1 to B4 and N1 to N5 against b1-statements-export and b2-release, and
b2's leftover in `format2.imported_line`. Rows f1 to f7 are the fix round's items. The
project is the made-up print daemon `spoold`; every folder is made under a temp dir."""

from unittest import mock

from decisions import adr, adrlog, format2
from tests.test_b1_statements_export import Full, tree
from tests.test_b2_release import Cli, released_texts, text_of


class Fixture(Cli, Full):
    """b1's `Full` fixture: statements of every kind, an imported ADR, milestone 0."""

    def refused(self, *argv):
        """`argv` run, exit 2 and nothing written: its stderr on one line."""
        before = tree(self.tmp)
        code, out, err = self.run_verb(*argv)
        self.assertEqual((code, out), (2, ""), err)
        self.assertEqual(tree(self.tmp), before)
        return " ".join(err.split())

    def edit(self, relative, old, new):
        """Replace `old` by `new` in the file at `relative`, once."""
        text = self.read(relative).decode("utf-8")
        self.assertIn(old, text)
        self.write(relative, text.replace(old, new, 1))


class F1Export(Fixture):
    """B1: `statements --export` refuses a ledger whose `DECISIONS.md` or block differs
    from its render (I5), naming the first difference; nothing written."""

    def test_f1_a_stale_view_is_refused(self):
        old = self.s["%d.1" % self.b]
        self.edit("DECISIONS.md", old, old.replace("size", "SIZE"))
        line = self.read("DECISIONS.md").decode("utf-8").split("\n").index(
            "- %d.1 %s" % (self.b, old.replace("size", "SIZE"))) + 1
        self.assertEqual(self.lint()[0], 1)
        err = self.refused("statements", "--export", self.out)
        self.assertIn("statements: DECISIONS.md differs from its render, first at line %d; "
                      "`agentik decisions render --check` shows the difference, and "
                      "`agentik decisions render` writes it; nothing written" % line, err)

    def test_f1_a_stale_block_is_refused(self):
        self.edit("CLAUDE.md", "- 1.0 `spoold` writes", "- 1.0 `spoold` WRITES")
        line = self.read("CLAUDE.md").decode("utf-8").split("\n").index(
            "- 1.0 `spoold` WRITES each job to the queue before it prints. A job that fails "
            "stays in the queue.") + 1
        self.assertEqual(self.lint()[0], 1)
        err = self.refused("statements", "--export", self.out)
        self.assertIn("statements: CLAUDE.md differs from its render, first at line %d; "
                      % line, err)

    def test_f1_a_fresh_ledger_exports(self):
        self.assertEqual(self.lint()[0], 0)
        self.exported()


class F2Placeholder(Fixture):
    """B2: `release` refuses each text `accept` refuses in a prose decision, propose's
    placeholder line among them, by `accept`'s own check."""

    def test_f2_the_placeholder_line_is_refused(self):
        texts = released_texts(self)
        first = sorted(texts)[0]
        for text in (format2.PLACEHOLDER % first, "  %s  \n" % (format2.PLACEHOLDER % 77)):
            texts[first] = text
            err = self.refused("release", self.file(texts))
            self.assertIn("ADR %d's `## Decision` is still propose's placeholder line; write "
                          "the decision in its place. Nothing written." % first, err)

    def test_f2_the_check_is_accepts(self):
        texts = released_texts(self)
        first = sorted(texts)[0]
        texts[first] = format2.PLACEHOLDER % first
        with mock.patch.object(adrlog, "prose_text_refusals",
                               wraps=adrlog.prose_text_refusals) as shared:
            self.refused("release", self.file(texts))
        self.assertIn(mock.call(first, format2.PLACEHOLDER % first), shared.call_args_list)


class F3LineEnds(Fixture):
    """B3: the release line's digest is the digest of the bytes written, whatever the
    file's line ends; `render --check` exits 0 after the release."""

    def ends(self, convert):
        """ADR C's file with its line ends made by `convert`, its log digest to match."""
        path = self.path("decisions", "%04d-job-logs.md" % self.c)
        with open(path, "rb") as handle:
            old = handle.read()
        new = convert(old)
        self.assertNotEqual(new, old)
        with open(path, "wb") as handle:
            handle.write(new)
        log = self.path("decisions", adrlog.LOG)
        with open(log, encoding="utf-8") as handle:
            text = handle.read()
        with open(log, "w", encoding="utf-8") as handle:
            handle.write(text.replace(adr.digest(old), adr.digest(new)))
        self.assertEqual(self.lint()[0], 0)
        return path

    def released(self, path):
        code, out, err = self.release(self.file(released_texts(self)))
        self.assertEqual((code, err), (0, ""), out)
        with open(path, "rb") as handle:
            data = handle.read()
        event = self.state().released[self.c][1]
        self.assertEqual(event["digest"], adr.digest(data))
        self.assertEqual(self.lint(), (0, self.lint()[1], ""))
        return data

    def state(self):
        return adrlog.fold(self.path("decisions"))

    def test_f3_a_crlf_file(self):
        data = self.released(self.ends(lambda old: old.replace(b"\n", b"\r\n")))
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
        self.assertIn(b"\r\n## Decision\r\n%s\r\n" % text_of(self.c).encode("utf-8"), data)

    def test_f3_a_file_of_mixed_line_ends(self):
        def mixed(old):
            head, tail = old.split(b"\n## Context", 1)
            return head + b"\n## Context" + tail.replace(b"\n", b"\r\n")
        data = self.released(self.ends(mixed))
        self.assertTrue(data.startswith(b"---\n"))
        self.assertIn(b"\r\n", data)
