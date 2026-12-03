"""ux8: `questions` reads a typed answer as `typed, not entered`; `reply`'s done line says
no sitting was told and names `agentik inbox answer`; `answer` takes `--dry-run` beside
`--preview`, and `reply` `-y` beside `--yes`."""

import hashlib
import json
import os

import decisions
from decisions.plug import _subparsers
from tests.test_in5a_reply import ANSWER, Reply

HEAD = "== pear  3 open, 0 answered, 0 decided without asking"
DONE = ("question %d: your answer is on its line; no sitting was told (agentik inbox answer "
        "tells it); the sitting enters it with agentik decisions answer %d\n")


def tree(folder):
    got = {}
    for top, _dirs, files in os.walk(folder):
        for name in files:
            path = os.path.join(top, name)
            with open(path, "rb") as handle:
                got[path] = hashlib.sha256(handle.read()).hexdigest()
    return got


class Words(Reply):

    def questions(self):
        code, out, err = self.run_tool("questions", self.pear)
        self.assertEqual(code, 0, out + err)
        return out.splitlines()

    def row(self, lines, number):
        return next(line for line in lines if line.startswith("%d  " % number))

    def state(self, number):
        seen = self.typed(number)
        return seen["state"], seen["why"]

    def test_r1_typed_on_the_line(self):
        self.assertEqual(self.reply(self.n, "--pick", "north gate", "--yes")[0], 0)
        lines = self.questions()
        self.assertEqual(lines[0], HEAD)
        self.assertTrue(self.row(lines, self.n).startswith(
            "%d  typed, not entered  Which gate stays red" % self.n), lines)
        self.assertTrue(self.row(lines, self.n).endswith("; typed on the answer line"), lines)
        self.assertTrue(self.row(lines, self.numbers[0]).startswith(
            "%d  open  " % self.numbers[0]), lines)
        self.assertEqual(self.state(self.n), ("answered", "typed on the answer line"))

    def test_r1_typed_above_the_line(self):
        self.fill(self.n, "Ask the neighbour first.\n\n" + ANSWER)
        lines = self.questions()
        self.assertEqual(lines[0], HEAD)
        self.assertTrue(self.row(lines, self.n).startswith(
            "%d  typed, not entered  " % self.n), lines)
        self.assertTrue(self.row(lines, self.n).endswith("; typed above the answer line"),
                        lines)
        self.assertEqual(self.state(self.n), ("answered", "typed above the answer line"))
        code, out, _err = self.run_tool("questions", self.pear, "--json")
        self.assertEqual(json.loads(out)["repos"][0]["answered"], 0)

    def test_r2_done_names_inbox_answer(self):
        code, out, err = self.reply(self.n, "--pick", "north gate", "--yes")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, DONE % (self.n, self.n))
        self.assertIn("no sitting was told", out)
        self.assertIn("agentik inbox answer", out)

    def test_r3_reply_y(self):
        q = self.read(self.file)
        code, out, err = self.reply(self.n, "--pick", "north gate", "-y")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, DONE % (self.n, self.n))
        self.assertEqual(self.changed(q, self.read(self.file)),
                         [(ANSWER, ANSWER + " North gate")])

    def test_r3_answer_dry_run(self):
        argv = ["answer", str(self.n), "--pick", "North gate", "--source", "chat",
                "--area", "Gates", "--text", "The north gate stays red.",
                "--ledger", self.ledger]
        before = tree(self.home)
        code, preview, err = self.run_tool(*argv + ["--preview"])
        self.assertEqual(code, 0, preview + err)
        self.assertEqual(tree(self.home), before)
        code, dry, err = self.run_tool(*argv + ["--dry-run"])
        self.assertEqual(code, 0, dry + err)
        self.assertEqual(tree(self.home), before)
        self.assertEqual(dry, preview)
        self.assertIn("nothing written", dry)

    def test_r3_help_names_both(self):
        verbs = _subparsers(decisions.cli.build_parser()).choices
        self.assertIn("--preview, --dry-run", verbs["answer"].format_help())
        self.assertIn("-y, --yes", verbs["reply"].format_help())
        self.assertIn("[--preview | --dry-run]", decisions.cli.__doc__)
        self.assertIn("[--dry-run] [-y | --yes]", decisions.cli.__doc__)
