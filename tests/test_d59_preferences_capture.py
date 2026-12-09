"""d59 (design/packets/d59-preferences-capture.md): the skill `/decisions:preferences`, which
builds a first preferences file (r1), and the plugin's five skills (r1_plugin). The fixture
is d56's: a temp home whose `.claude/CLAUDE.md` names a format-2 ledger, the parent folder's
`CLAUDE.md` naming a second one, and under it the temp git repo of the made-up print daemon
`spoold`. Each `agentik decisions ...` line of the page runs there as `python -m decisions`."""

import os
import re
import shlex
import unittest

from tests.test_d45_format_guard import snapshot
from tests.test_d48_format2_writes import git
from tests.test_d53_format2_questions import S1, Fixture as Questions, new_argv
from tests.test_d56_preferences_hierarchy import Fixture

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, "plugin", "skills")
PAGE = os.path.join(SKILLS, "preferences", "SKILL.md")
FIVE = ["ask", "audit-claude-md", "decisions", "instruct", "preferences"]
ADD = 'agentik decisions prefer add --section S --title T --text X --source "survey item N"'
# R1: each command line the page names, in the page's order, and the exit it gives there
LINES = [("agentik decisions prefs", 0), ("agentik decisions prefs --axes", 0),
         (ADD + " --preview", 0), (ADD, 0), ("agentik decisions prefs --lint", 0)]
OPTIONS = ["`Keep (Recommended)`", "`Reword`", "`Too strong`", "`Drop`"]


def read(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return handle.read()


def front_matter(text):
    """The front matter's `key: value` lines of a skill page, as a dict."""
    lines = text.splitlines()
    end = lines.index("---", 1)
    return dict(line.split(": ", 1) for line in lines[1:end] if ": " in line)


def flat(text):
    """`text` with each run of white space made one space."""
    return " ".join(text.split())


def parts(text):
    """Each `## ` part of a page, by its heading, as written."""
    pieces = re.split(r"(?m)^## (.+)\n", text)
    return dict(zip(pieces[1::2], pieces[2::2]))


def source(number):
    """Step 1's source `number`, as one line."""
    body = parts(read(PAGE))["1. Read what exists"]
    found = dict(re.findall(r"(?m)^(\d)\. (.+(?:\n   .+)*)", body))
    return flat(found[str(number)])


def command_lines(text):
    """Each `agentik decisions ...` code span of `text`, once, in the order of the page."""
    found = []
    for span in re.findall(r"`(agentik decisions [^`]*)`", text):
        if span not in found:
            found.append(span)
    return found


class Page(unittest.TestCase):

    def test_r1_front_matter(self):
        front = front_matter(read(PAGE))
        self.assertEqual(front["name"], "preferences")
        self.assertEqual(front["disable-model-invocation"], "true")
        self.assertEqual(front["allowed-tools"],
                         "Bash(agentik decisions *), Bash(agentik-decisions *), AskUserQuestion")
        description = front["description"]
        # one sentence: one full stop, at its end
        self.assertTrue(description.endswith("."), description)
        self.assertEqual(description.count(". "), 0, description)
        self.assertEqual(description.count("."), 1, description)

    def test_r1_size_and_names(self):
        with open(PAGE, "rb") as handle:
            raw = handle.read()
        self.assertLessEqual(len(raw), 6144)
        text = raw.decode("utf-8")
        for needed in ("`agentik decisions prefs --axes`", "prefer add", "--preview",
                       '--source "survey item N"', "`It depends on`",
                       "`preferences/candidates.md`", "`AskUserQuestion`"):
            self.assertIn(needed, text, needed)
        self.assertIn("prefer add --section S --title T --text X --source \"survey item N\" "
                      "--preview", text)
        places = [text.find(option) for option in OPTIONS]
        self.assertNotIn(-1, places, places)
        self.assertEqual(places, sorted(places))
        self.assertEqual(text.count("(Recommended)"), 1)
        self.assertLess(places[0], text.index("(Recommended)"))

    def test_r1_the_five_parts_in_order(self):
        heads = re.findall(r"(?m)^## (.+)$", read(PAGE))
        self.assertEqual(heads, ["Before", "1. Read what exists", "2. The survey",
                                 "3. Draft and confirm once", "Write"])

    def test_r1_the_page_names_these_command_lines(self):
        self.assertEqual(command_lines(read(PAGE)), [line for line, _ in LINES])


class Lines(Fixture):

    def run_line(self, line):
        argv = shlex.split(line)
        self.assertEqual(argv[:2], ["agentik", "decisions"], line)
        return self.run_cli(*argv[2:])

    def test_r1_every_command_line_runs_as_written(self):
        self.made()
        exits = dict(LINES)
        for line in command_lines(read(PAGE)):
            exit_code = exits[line]
            with self.subTest(line=line):
                before = (snapshot(self.tmp), snapshot(self.home))
                code, out, err = self.run_line(line)
                self.assertEqual(code, exit_code, out + err)
                if line != ADD:
                    # the reads and the preview write nothing
                    self.assertEqual((snapshot(self.tmp), snapshot(self.home)), before, line)
        # the add issued P3 under section S, and the last line the page names lists it
        code, out, err = self.run_line("agentik decisions prefs")
        self.assertEqual(code, 0, err)
        self.assertIn("P3 T (S)\nX\n", out)
        self.assertIn(out.index("P3 T (S)"), range(out.index("repo: "), len(out)), out)

    def test_r1_the_add_prints_a_prefer_line(self):
        self.made()
        text = read(PAGE)
        self.assertIn("each `prefer:` line the tool printed", " ".join(text.split()))
        code, out, err = self.run_line(ADD)
        self.assertEqual(code, 0, err)
        self.assertTrue(out.startswith("prefer: P3 add, "), out)

    def test_r1_a_format1_ledger_ends_it(self):
        repo = os.path.join(self.tmp, "one")
        os.makedirs(repo)
        git(repo, "init", "-q", "-b", "main")
        os.chdir(repo)
        self.ok("init")
        self.assertIn("On a format-1\nledger both exit 2: state the tool's sentence", read(PAGE))
        for line in ("agentik decisions prefs", "agentik decisions prefs --axes"):
            with self.subTest(line=line):
                said = self.refused(repo, *shlex.split(line)[2:])
                self.assertIn("this one is format 1", said)


class Sources(Questions):
    """Step 1's sources, where a format-2 ledger keeps them: d53's question 4 on `spoold`,
    whose recommended option is `Admin socket`."""

    def test_b1_the_answers_file_the_page_names_holds_the_answer(self):
        repo = self.made(accept=(3,))
        self.ok(*new_argv(extra=["--area", "Transport", "--statement", S1, "--retires", "3.1"]))
        # the person takes the option that is not recommended
        self.ok("answer", "4", "--pick", "Keep TCP", "--source", "2027-01-02")
        self.assertNotIn("OPEN-QUESTIONS.md", read(PAGE), "the page names the question file")
        named = re.findall(r"`([^`]+)`", source(2))
        self.assertEqual(named, ["decisions/answered.md", "decisions/proposed/"], source(2))
        self.assertIn("4. Diagnostics socket: Keep TCP", self.read(os.path.join(repo, named[0])))
        drafts = os.listdir(os.path.join(repo, named[1]))
        self.assertEqual([n for n in drafts if n.startswith("0004-")],
                         ["0004-diagnostics-socket.md"], drafts)

    def test_b2_the_adr_folder_the_page_names_keeps_a_retired_adr(self):
        repo = self.made(accept=(3,))
        self.ok(*new_argv(extra=["--area", "Transport", "--statement", S1,
                                 "--retires", "3.1", "--retires", "3.2"]))
        # ADR 4 retires each statement of ADR 3
        self.ok("answer", "4", "--pick", "Admin socket", "--source", "2027-01-02")
        view = self.read(os.path.join(repo, "DECISIONS.md"))
        self.assertNotIn("## Superseded", view)
        self.assertNotIn("3.1", view)
        self.assertNotIn("## Superseded", read(PAGE), "the page names a format-1 section")
        named = re.findall(r"`([^`]+)`", source(1))
        self.assertEqual(named, ["decisions/"], source(1))
        files = sorted(n[:5] for n in os.listdir(os.path.join(repo, named[0]))
                       if re.match(r"\d{4}-", n))
        self.assertEqual(files, ["0003-", "0004-"])


class Plugin(unittest.TestCase):

    def test_r1_plugin_five_skills(self):
        self.assertEqual(sorted(os.listdir(SKILLS)), FIVE)

    def test_r1_plugin_two_disable_model_invocation(self):
        found = sorted(name for name in os.listdir(SKILLS)
                       if front_matter(read(os.path.join(SKILLS, name, "SKILL.md")))
                       .get("disable-model-invocation") == "true")
        self.assertEqual(found, ["audit-claude-md", "preferences"])


if __name__ == "__main__":
    unittest.main()
