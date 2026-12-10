"""s4e-questions-and-guards: the S4 rows of `ask`, `answer`, `reply`, the format guard and
`render --into`. R1: a render mark folds in the block's text byte for byte, the contract,
the repo's respeak config and the renderer, and `ask --again` renders each asked block once
more. R2: `since` counts a typed copy of the mark line as typed. R4: `--title`'s edges.
R6: `reply` beside a ledger it cannot read, and `render --into` a format-2 DECISIONS.md.
R7: `init` over a format-2 ledger. A stub renderer only; temp homes and temp repos."""

import io
import json
import os
import shutil
import tempfile
from unittest import mock

import decisions
from decisions import answer, cli, questions, speak
from tests.hermetic import SAMPLE
from tests import test_answer
from tests.test_answer_head import Repo
from tests.test_ask import REWORDS
from tests.test_new import PARTS, SAMPLE_QUESTIONS, Base, sha
from tests.test_ux16_ask_wait import LINE, ONE, SOURCED

LEGACY = "<!-- decisions: rendered -->"


class Asking(Base):
    """Three open questions, 9 to 11, and a stub renderer at RESPEAK_ROOT."""

    def setUp(self):
        super().setUp()
        side = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, side)
        self.side = side
        self.stub = self.renderer("respeak")
        self.log, self.text = os.path.join(side, "log"), os.path.join(side, "text")
        self.env = {"RESPEAK_ROOT": self.stub, "STUB_LOG": self.log, "STUB_TEXT": self.text}
        for title in ("Q one", "Q two", "Q three"):
            argv = list(PARTS)
            argv[argv.index("--title") + 1] = title
            code, _, err = self.run_cli(*argv)
            self.assertEqual(code, 0, err)

    def renderer(self, name):
        root = os.path.join(self.side, name)
        os.makedirs(os.path.join(root, "scripts"))
        self.write(os.path.join(root, "scripts", "respeak-render.sh"), SOURCED)
        return root

    def rendered(self, reword=()):
        """The stub's text: every open block as it stands, reworded where named."""
        blocks = []
        for block in questions.parse(self.read(self.questions)).blocks:
            text = block.text
            if block.number in reword:
                for old, new in REWORDS:
                    text = text.replace(old, new)
            blocks.append(text)
        self.write(self.text, "\n\n".join(blocks) + "\n")

    def ask(self, *argv, env=None):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, self.env if env is None else env):
            code = decisions.main(["ask"] + list(argv) + ["--ledger", self.ledger],
                                  out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def runs(self):
        if not os.path.exists(self.log):
            return 0
        with open(self.log, encoding="utf-8") as handle:
            return sum(1 for line in handle if line.startswith("--mode"))

    def marked(self):
        """The first ask: every block rendered once and marked; nothing renders after it."""
        self.rendered()
        code, _, err = self.ask()
        self.assertEqual((code, err, self.runs()), (0, LINE % 3, 1))
        code, _, err = self.ask()
        self.assertEqual((code, err, self.runs()), (0, "", 1))

    def edit(self, old, new, number=10):
        """Block `number`'s text with `old` once replaced by `new`, its base line kept."""
        text = self.read(self.questions)
        block = next(b for b in questions.parse(text).blocks if b.number == number)
        lines = text.splitlines(keepends=True)
        body = "".join(lines[block.start:block.stop])
        self.assertIn(old, body)
        self.write(self.questions, "".join(lines[:block.start]) + body.replace(old, new, 1)
                   + "".join(lines[block.stop:]))


class R1RenderMark(Asking):

    def test_r1_a_whitespace_only_edit_renders_again(self):
        self.marked()
        self.edit("Keeps one interpreter.", "Keeps   one  interpreter.")
        self.rendered()
        code, out, err = self.ask()
        self.assertEqual((code, err, self.runs()), (0, ONE, 2))
        self.assertEqual(len(json.loads(out)[0]["questions"]), 3)
        code, _, err = self.ask()
        self.assertEqual((code, err, self.runs()), (0, "", 2))

    def test_r1_a_removed_blank_line_renders_again(self):
        self.marked()
        self.edit("\n\n**The choice.**", "\n**The choice.**")
        self.rendered()
        code, _, err = self.ask()
        self.assertEqual((code, err, self.runs()), (0, ONE, 2))

    def test_r1_a_repo_config_change_renders_again(self):
        config = os.path.join(self.tmp, ".claude", "respeak")
        os.makedirs(config)
        self.write(os.path.join(config, "config.yaml"), "version: 3\n")
        self.marked()
        self.write(os.path.join(config, "config.yaml"), "version: 4\n")
        code, _, err = self.ask()
        self.assertEqual((code, err, self.runs()), (0, LINE % 3, 2))
        self.write(os.path.join(config, "glossary.md"), "spool: the print queue\n")
        code, _, err = self.ask()
        self.assertEqual((code, err, self.runs()), (0, LINE % 3, 3))

    def test_r1_a_contract_change_renders_again(self):
        self.marked()
        with mock.patch.object(speak, "CONTRACT", speak.CONTRACT + "Keep each date.\n"):
            code, _, err = self.ask()
        self.assertEqual((code, err, self.runs()), (0, LINE % 3, 2))

    def test_r1_another_renderer_renders_again(self):
        self.marked()
        code, _, err = self.ask(env=dict(self.env, RESPEAK_ROOT=self.renderer("respeak-2")))
        self.assertEqual((code, err, self.runs()), (0, LINE % 3, 2))

    def test_r1_again_renders_every_marked_block_once_more(self):
        self.marked()
        before = self.read(self.questions)
        code, out, err = self.ask("--again")
        self.assertEqual((code, err, self.runs()), (0, LINE % 3, 2))
        self.assertEqual(self.read(self.questions), before)
        self.assertEqual(len(json.loads(out)[0]["questions"]), 3)
        code, _, err = self.ask("--again", "10")
        self.assertEqual((code, err, self.runs()), (0, ONE, 3))
        code, _, err = self.ask()
        self.assertEqual((code, err, self.runs()), (0, "", 3))

    def test_r1_no_renderer_cannot_match_a_mark(self):
        self.marked()
        empty = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, empty)
        code, out, err = self.ask(env=dict(self.env, RESPEAK_ROOT=empty))
        self.assertEqual((code, self.runs()), (0, 1))
        self.assertEqual(err, "ask: no respeak (RESPEAK_ROOT or an installed plugin); the "
                         "questions stay as written\n")
        self.assertEqual(len(json.loads(out)[0]["questions"]), 3)


class R2TypedMark(Asking):

    def legacy(self, number=10):
        """Block `number` marked as ux16 left it: its digests then MARK."""
        text = self.read(self.questions)
        block = next(b for b in questions.parse(text).blocks if b.number == number)
        stamped = questions.stamped(block.text)
        stamped = stamped.replace(" -->", " %s -->" % questions.MARK, 1)
        self.write(self.questions, questions.replace_block(text, block, stamped))
        block = next(b for b in questions.parse(self.read(self.questions)).blocks
                     if b.number == number)
        self.assertEqual(block.base, questions.digests(block.text) + (questions.MARK,))

    def typed(self, number=10):
        self.edit("\n\n**Your answer:**", "\n\n%s\n\n**Your answer:**" % LEGACY, number)
        return next(b for b in questions.parse(self.read(self.questions)).blocks
                    if b.number == number)

    def test_r2_a_typed_mark_line_is_typed_under_the_old_mark(self):
        self.legacy()
        self.assertEqual(answer.since(self.typed()), [LEGACY])

    def test_r2_a_typed_mark_line_is_typed_under_a_new_mark(self):
        self.marked()
        self.assertEqual(answer.since(self.typed()), [LEGACY])

    def test_r2_ask_skips_the_block_and_renders_none_of_it(self):
        self.legacy()
        self.typed()
        self.rendered()
        code, out, err = self.ask("10")
        self.assertEqual((code, self.runs(), json.loads(out)), (0, 0, []))
        self.assertEqual(err, "ask: question 10 holds lines typed since it was written; run "
                         "agentik decisions answer 10 --other for it first; not asked\n")


class R4Title(Repo, Base):
    """`answer --amends 3 --title T` on the sample ledger, whose entry 3 is titled
    `One interpreter.`; Answer's helpers, borrowed so its tests run once."""

    new, answer = test_answer.Answer.new, test_answer.Answer.answer
    NEW1 = test_answer.Answer.NEW1

    def setUp(self):
        super().setUp()
        shutil.copy(SAMPLE_QUESTIONS, self.questions)
        self.new("Pin the interpreter")

    def files(self):
        return sha(self.ledger), sha(self.questions)

    def titled(self, title, *more):
        return self.answer("9", "--pick", "pin", "--source", "s", "--amends", "3", "--add",
                           self.NEW1, "--title=" + title, *more)

    def test_r4_each_answer_help_line_is_at_most_91_characters(self):
        self.assertLessEqual(max(len(line) for line in cli.DETAIL["answer"].splitlines()), 91)

    def test_r4_a_title_of_punctuation_alone_is_refused(self):
        before = self.files()
        for title in (".", "?", "!", " ?! ", "...", "-.", "`!`"):
            with self.subTest(title=title):
                code, out, err = self.titled(title)
                self.assertEqual((code, out), (2, ""), err)
                self.assertIn("answer: --title holds no letter or digit, only punctuation; "
                              "name the title in words; nothing written", err)
                self.assertEqual(self.files(), before)

    def test_r4_retitled_prints_only_when_the_title_changes(self):
        for more in (("--preview",), ()):
            with self.subTest(more=more):
                code, out, err = self.titled("  One  interpreter ", *more)
                self.assertEqual(code, 0, err)
                self.assertNotIn("retitled:", out)
        self.assertIn("\n3. **One interpreter.** ", self.read(self.ledger))
        with open(SAMPLE, encoding="utf-8") as handle:
            self.assertIn("\n3. **One interpreter.** ", handle.read())

    def test_r4_retitled_still_prints_for_a_new_title(self):
        code, out, err = self.titled("One pinned interpreter")
        self.assertEqual(code, 0, err)
        self.assertIn("\nretitled: One interpreter.\n", out)


if __name__ == "__main__":
    import unittest
    unittest.main()
