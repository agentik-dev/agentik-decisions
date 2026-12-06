"""Tests for `ask --format agy`, dual `CLAUDE.md` + `AGENTS.md` rendering, and
`.agentik/vocabulary.yaml` checks in `new` (design/44 section 5.2)."""

import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest

import decisions
from decisions.render import BEGIN, END
from tests.hermetic import Hermetic


VOCAB_YAML = """\
version: 1
rules:
  no_bare_row_codes_to_owner: true
preferred:
  - term: "release slice"
    instead_of: ["dropzone"]
    severity: error
retired:
  - phrase: "window"
    severity: error
    fix: "retired metaphor; name the concrete phase or state"
"""


class DualBase(Hermetic):

    def setUp(self):
        super().setUp()
        self.tmp = tempfile.mkdtemp(prefix="decisions-agy-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.repo = os.path.join(self.tmp, "repo")
        os.makedirs(self.repo)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        subprocess.run(["git", "-C", self.repo, "init", "-q"], env=env, check=True)
        self.ledger = os.path.join(self.repo, "DECISIONS.md")
        self.claude_md = os.path.join(self.repo, "CLAUDE.md")
        self.agents_md = os.path.join(self.repo, "AGENTS.md")

    def cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        code = decisions.main(list(argv) + ["--ledger", self.ledger], out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def read(self, path):
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def write(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)


class AgyAskFormatTest(DualBase):

    def _add_question(self, idx):
        code, out, err = self.cli(
            "new",
            "--title", "Pick transport %d" % idx,
            "--stands", "Service %d uses plain HTTP today." % idx,
            "--choice", "Require mTLS for service %d?" % idx,
            "--option", "Require mTLS: Enforces mutual certificates",
            "--option", "Keep HTTP: Keeps local setup unchanged",
            "--recommend", "Require mTLS on every daemon.",
        )
        self.assertEqual(code, 0, err)

    def test_ask_format_agy_batches_and_prefixes_recommended(self):
        code, _out, err = self.cli("init")
        self.assertEqual(code, 0, err)
        for idx in range(1, 6):
            self._add_question(idx)

        code, out, err = self.cli("ask", "--format", "agy")
        self.assertEqual(code, 0, err)
        self.assertNotIn("\u2014", out)
        calls = json.loads(out)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(calls[0]["questions"]), 4)
        self.assertEqual(len(calls[1]["questions"]), 1)

        first = calls[0]["questions"][0]
        self.assertTrue(first["question"].startswith("[Decision 1: Pick transport 1] "))
        self.assertIs(first["is_multi_select"], False)
        self.assertTrue(first["options"][0].startswith(
            "(Recommended) Require mTLS: Enforces mutual certificates. "
            "Require mTLS on every daemon."
        ))
        self.assertEqual(first["options"][1], "Keep HTTP: Keeps local setup unchanged")

        # Default format remains Claude AskUserQuestion shape.
        code_c, out_c, err_c = self.cli("ask")
        self.assertEqual(code_c, 0, err_c)
        claude_calls = json.loads(out_c)
        q0 = claude_calls[0]["questions"][0]
        self.assertEqual(q0["header"], "Decision 1")
        self.assertIs(q0["multiSelect"], False)
        self.assertIsInstance(q0["options"][0], dict)


class DualAgentsRenderTest(DualBase):

    def test_init_agents_md_fresh_repo_and_answer_sync(self):
        self.write(self.claude_md, "# Repo contract\n\nKeep commits explicit.\n")
        code, out, err = self.cli("init", "--agents-md")
        self.assertEqual(code, 0, err)
        self.assertTrue(os.path.isfile(self.ledger))
        self.assertTrue(os.path.isfile(self.claude_md))
        self.assertTrue(os.path.isfile(self.agents_md))
        self.assertIn("render --into AGENTS.md", self.read(self.agents_md))
        gates = self.read(os.path.join(self.repo, ".claude", "edit-gates")).splitlines()
        self.assertIn("CLAUDE.md", gates)
        self.assertIn("AGENTS.md", gates)

        code, _out, err = self.cli(
            "new",
            "--title", "Pin interpreter",
            "--stands", "Python 3.12 runs the checks.",
            "--choice", "Pin Python 3.12?",
            "--option", "Pin 3.12: Keeps one interpreter.",
            "--option", "Track latest: Moves with upstream.",
            "--recommend", "Pin 3.12 across checks.",
        )
        self.assertEqual(code, 0, err)

        # Preview includes both CLAUDE.md and AGENTS.md.
        code, prev_out, err = self.cli(
            "answer", "1",
            "--pick", "Pin 3.12",
            "--source", "sitting",
            "--text", "Checks run on Python 3.12.",
            "--area", "Build",
            "--preview",
        )
        self.assertEqual(code, 0, err)
        self.assertIn("CLAUDE.md", prev_out)
        self.assertIn("AGENTS.md", prev_out)

        # Real answer updates both files and render --check passes on both.
        code, ans_out, err = self.cli(
            "answer", "1",
            "--pick", "Pin 3.12",
            "--source", "sitting",
            "--text", "Checks run on Python 3.12.",
            "--area", "Build",
        )
        self.assertEqual(code, 0, err)
        self.assertIn("- 1 Pin interpreter (Build)", self.read(self.claude_md))
        self.assertIn("- 1 Pin interpreter (Build)", self.read(self.agents_md))

        code, chk_out, err = self.cli("render", "--check")
        self.assertEqual(code, 0, err)

        # Tampering with AGENTS.md makes render --check exit 1, and render restores it.
        stale = self.read(self.agents_md).replace("- 1 Pin interpreter (Build)\n", "")
        self.write(self.agents_md, stale)
        code, _chk_out, _err = self.cli("render", "--check")
        self.assertEqual(code, 1)

        code, _ren_out, err = self.cli("render")
        self.assertEqual(code, 0, err)
        code, _chk_out2, err = self.cli("render", "--check")
        self.assertEqual(code, 0, err)

    def test_init_agents_md_seeds_existing_claude_repo(self):
        self.write(self.claude_md, "# Existing header\n\n- Keep explicit paths.\n")
        code, _out, err = self.cli("init")
        self.assertEqual(code, 0, err)
        self.assertFalse(os.path.exists(self.agents_md))

        code, out, err = self.cli("init", "--agents-md")
        self.assertEqual(code, 0, err)
        agents_text = self.read(self.agents_md)
        self.assertTrue(agents_text.startswith("# Existing header\n\n- Keep explicit paths.\n"))
        self.assertIn(BEGIN, agents_text)
        self.assertIn(END, agents_text)


class VocabularyCheckTest(DualBase):

    def setUp(self):
        super().setUp()
        code, _out, err = self.cli("init")
        self.assertEqual(code, 0, err)
        self.write(os.path.join(self.repo, ".agentik", "vocabulary.yaml"), VOCAB_YAML)

    def test_refuses_retired_word_and_bare_row_code(self):
        code, _out, err = self.cli(
            "new",
            "--title", "Hold the drain window",
            "--stands", "Daemons restart together.",
            "--choice", "Keep one drain phase?",
            "--option", "Yes: Keeps one phase.",
            "--option", "No: Splits phases.",
            "--recommend", "Keep one phase.",
        )
        self.assertEqual(code, 2)
        self.assertIn("retired metaphor", err)

        code2, _out2, err2 = self.cli(
            "new",
            "--title", "Settle transport choice",
            "--stands", "Row p8c found an mTLS mismatch.",
            "--choice", "Rotate leaf certs daily?",
            "--option", "Daily: Short lifetime.",
            "--option", "Weekly: Fewer renewals.",
            "--recommend", "Rotate daily.",
        )
        self.assertEqual(code2, 2)
        self.assertIn("p8c", err2)

    def test_allows_backticked_row_code_and_k8s(self):
        code, _out, err = self.cli(
            "new",
            "--title", "Settle k8s ingress",
            "--stands", "Packet `p8c` verified p2p mTLS.",
            "--choice", "Enable strict mTLS on k8s ingress?",
            "--option", "Enable: Enforces client certs.",
            "--option", "Defer: Leaves current config.",
            "--recommend", "Enable strict mTLS.",
        )
        self.assertEqual(code, 0, err)


if __name__ == "__main__":
    unittest.main()
