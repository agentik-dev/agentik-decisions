"""ux4-render-names: the generated block names only the full command forms, `agentik
decisions render` and `agentik decisions show N`, since the bare `decisions <verb>` alias
ends (commons GUIDE §10); and `--check` reads a block in the old words as stale (R2)."""

import os
import re
import shutil

from decisions.render import BEGIN, END
from tests.hermetic import SAMPLE
from tests.test_render import MARKED as MARKED_LINES
from tests.test_tree_scope import Tree

VERBS = ("render", "show", "init", "find", "new", "ask", "answer", "doctor", "backlog",
         "reply", "expire", "analyze", "audit", "rows")
BARE = re.compile(r"(?<!agentik )(?<![\w/@-])decisions (?:%s)\b" % "|".join(VERBS))


def block_of(text):
    """The lines from BEGIN to END in `text`, or the whole text where it holds no BEGIN."""
    if BEGIN not in text:
        return text
    return text[text.index(BEGIN):text.index(END) + len(END)]


class R1(Tree):
    """Each place a block is rendered: no bare `decisions <verb>` in it."""

    def blocks(self):
        """{place: the block's text} for every place render and init write one."""
        found = {}
        self.assertEqual(self.render()[0], 0)
        found["beside"] = self.read(os.path.join(self.repo, "CLAUDE.md"))
        sibling = os.path.join(self.repo, "AGENTS.md")
        self.write(sibling, MARKED_LINES)
        self.assertEqual(self.render("--into", sibling)[0], 0)
        found["sibling"] = self.read(sibling)
        user = os.path.join(self.home, ".claude", "CLAUDE.md")
        self.write(user, MARKED_LINES)
        self.assertEqual(self.render("--into", user)[0], 0)
        found["away"] = self.read(user)
        self.assertEqual(self.render("--scope", "tree")[0], 0)
        found["tree"] = self.read(self.target)
        fresh = os.path.join(self.home, "work", "pear")
        os.makedirs(fresh)
        shutil.copy(SAMPLE, os.path.join(fresh, "DECISIONS.md"))
        self.assertEqual(self.run_cli("init", ledger=os.path.join(fresh, "DECISIONS.md"))[0], 0)
        found["init"] = self.read(os.path.join(fresh, "CLAUDE.md"))
        return {place: block_of(text) for place, text in found.items()}

    def test_r1_no_bare_command_in_any_block(self):
        for place, text in self.blocks().items():
            with self.subTest(place=place):
                self.assertEqual(BARE.findall(text), [])

    def test_r1_each_block_names_the_full_forms(self):
        blocks = self.blocks()
        for place in ("beside", "sibling", "away", "init"):
            with self.subTest(place=place):
                self.assertIn("by `agentik decisions render", blocks[place])
                self.assertIn("`agentik decisions show N", blocks[place])
        self.assertIn("by `agentik decisions render --into AGENTS.md`;", blocks["sibling"])
        self.assertIn("by `agentik decisions render --ledger ~/work/orchard/orchard-hq/"
                      "DECISIONS.md --into ~/.claude/CLAUDE.md`;", blocks["away"])
        self.assertIn("`agentik decisions show N --ledger ~/work/orchard/orchard-hq/"
                      "DECISIONS.md` reads one", blocks["away"])

