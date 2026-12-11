"""e8-group-summaries: row n287. R1: each verb on a group page (`help ledger`, `help records`,
`help system`, `help adr`) gets one summary that is a whole phrase, wrapped to at most two
lines of the page's text, in place of its description cut at the first `.`. The forms the page
lists, the verb pages, the top help, `help all` and `describe --json` are kept. Every case runs
in a temp home; no case reads a ledger."""

import hashlib
import io
from unittest import mock

import decisions
from decisions import cli, plug
from tests.hermetic import Hermetic

GROUP_NAMES = ("ledger", "records", "system", "adr")
INDENT = " " * 20

# The tails a summary cut inside a file name, an id or a sentence ends in (row n287)
CUT_TAILS = ("CLAUDE", "OPEN-QUESTIONS", "NICE_TO_HAVE", "history/NICE-overflow",
             "decisions/log", " N", "the")

# The pin's pages (e73ff34, 0.46.5), the version replaced by VERSION: sha256 of stdout.
# b1 R1: the pages once `statements` joins; each differs from the pin's (help ef4b6303,
# describe 3a0c15c6) by the new verb's lines alone: its line in the verb list and in the adr
# group, the count 28, and its entry in describe's verbs. b2 R1: `release` joins the same way,
# the count 29
PIN_UNCHANGED = {
    ("help",): "a8b48575bae57f4609fbcfed1286024d30a16e8a2a37341e50757896ee37bec3",
    ("describe", "--json"): "7d2265248da5b77d9b394d628b0c6a2cce7803fe786df153d627ec08a1ea4efd",
}
# The verb pages and `help all` are argparse's text, which differs between Python 3.9 and
# 3.12; so the pin is held on their sources: sha256 of the repr of each table at e73ff34.
# b1 R1: each table without the verb `statements`, which holds the others unchanged.
# s4f3, the coordinator's read: DETAIL moves with `find`'s help, which names the archived
# ledger's lines with no number
PIN_SOURCES = {
    "DETAIL": "23f8c20bb32500221ee7ea900d4b4eca23454654cf8963f709ea064935488117",
    "EXITS": "a52cfb702352910f2ea7497c6cac419b8a5536b974377089eb15479b7bd4ec52",
    "GROUPS": "45f033a300b04d08c4b71636dacdbd60f74394505d4d7a9271d2502dc1d19521",
}


# b2 R1: the verbs that joined after the pin
JOINED = ("statements", "release")


def without_statements(table):
    """b1 R1: a help table as it was before the verb `statements` joined it; b2 R1: and
    `release`."""
    if isinstance(table, dict):
        return {key: value for key, value in table.items() if key not in JOINED}
    return tuple((name, tuple(verb for verb in verbs if verb not in JOINED), summary)
                 for name, verbs, summary in table)


def parser_verbs():
    """The verbs `cli.build_parser` adds, in help's order."""
    return list(plug._subparsers(cli.build_parser()).choices)


def e7_forms(verb):
    """The form lines e7's group page prints for a verb: its stanza's unindented lines
    before the first indented one."""
    stanza = cli.DETAIL[verb].splitlines()
    nforms = next((i for i, ln in enumerate(stanza) if ln[:1].isspace()), len(stanza))
    return stanza[:max(nforms, 1)]


def digest(text):
    text = text.replace(cli.VERSION, "VERSION")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class GroupSummaries(Hermetic):

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("decisions.cli.locate", side_effect=AssertionError("unexpected locate")):
            code = decisions.main(list(argv), out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def page(self, group):
        """`help <group>` read as {verb: (forms, summary lines)}, in the page's order."""
        code, out, err = self.run_cli("help", group)
        self.assertEqual((code, err), (0, ""), group)
        lines = out.splitlines()
        self.assertEqual(lines[1:3], ["", "%s:" % group])
        body = lines[3:lines.index("", 3)]
        verbs = {}
        for line in body:
            if line[2:3] != " ":
                verb = line.split()[0]
                verbs[verb] = ([line[20:]], [])
            elif line[20:] in e7_forms(verb) and not verbs[verb][1]:
                verbs[verb][0].append(line[20:])
            else:
                self.assertTrue(line.startswith(INDENT), line)
                verbs[verb][1].append(line[20:])
        return verbs

    def pages(self):
        merged = {}
        for group in GROUP_NAMES:
            merged.update(self.page(group))
        return merged

    def test_r1_the_group_pages_hold_every_verb(self):
        pages = self.pages()
        self.assertEqual(sorted(pages), sorted(parser_verbs()))
        self.assertEqual(len(pages), 29)  # b1 R1: `statements` joins; b2 R1: `release`

    def test_r1_no_summary_ends_inside_a_name_an_id_or_a_sentence(self):
        for verb, (_, summary) in self.pages().items():
            text = " ".join(summary)
            self.assertTrue(text, verb)
            for tail in CUT_TAILS:
                self.assertFalse(text.endswith(tail), (verb, text))

    def test_r1_the_four_cut_summaries_of_the_row_are_whole(self):
        pages = self.pages()
        cut = {"render": "in the CLAUDE", "questions": "each repo's OPEN-QUESTIONS",
               "accept": "drafts N", "trace": "statements beside the"}
        for verb, tail in cut.items():
            text = " ".join(pages[verb][1])
            self.assertFalse(text.endswith(tail), (verb, text))
            self.assertNotIn("CLAUDE ", text + " ", verb)
            self.assertNotIn("OPEN-QUESTIONS ", text + " ", verb)

    def test_r1_each_summary_wraps_to_at_most_two_lines(self):
        for verb, (_, summary) in self.pages().items():
            self.assertIn(len(summary), (1, 2), (verb, summary))
            for line in summary:
                self.assertLessEqual(len(INDENT + line), 76, (verb, line))

    def test_r1_each_group_page_lists_every_form_line_e7_prints(self):
        for verb, (forms, _) in self.pages().items():
            self.assertEqual(forms, e7_forms(verb), verb)

    def test_r1_the_verb_pages_and_help_all_are_kept(self):
        for name, pinned in PIN_SOURCES.items():
            text = repr(without_statements(getattr(cli, name)))
            self.assertEqual(hashlib.sha256(text.encode("utf-8")).hexdigest(), pinned, name)
        parser = cli.build_parser()
        subs = plug._subparsers(parser).choices
        for verb in parser_verbs():
            for argv in (("help", verb), (verb, "--help")):
                code, out, err = self.run_cli(*argv)
                self.assertEqual((code, err), (0, ""), argv)
                self.assertEqual(out, subs[verb].format_help(), argv)
        code, out, err = self.run_cli("help", "all")
        self.assertEqual((code, err, out), (0, "", cli.all_help(parser)))

    def test_r1_the_top_help_and_describe_are_kept(self):
        for argv, pinned in PIN_UNCHANGED.items():
            code, out, err = self.run_cli(*argv)
            self.assertEqual((code, err), (0, ""), argv)
            self.assertEqual(digest(out), pinned, argv)
