"""s4f6-released-ledger (design/packets/s4f6-released-ledger.md): three gaps of a released
ledger. Rows r1 to r3 are the packet's rulings: r1 `propose`'s prose placeholder, r2 the live
view's line that names where the statements are, r3 `statements --export` refused;
`unchanged` is acceptance line 4, a ledger with no release line as at the pin. The project is
the made-up print daemon `spoold`; every folder is made under a temp dir."""

import os

from decisions import format2
from tests.builders import RELEASE_SOURCE as SOURCE, Released, Rendered, tree

TITLE, AREA = "Refused jobs", "Queue"
PROSE = "`spoold` logs each refused job, with its reason."


def draft_of(folder):
    """The one draft file under `folder`'s `proposed/`."""
    place = os.path.join(folder, format2.DRAFTS)
    names = sorted(os.listdir(place))
    return os.path.join(place, names[-1])


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


class Proposed:
    """`propose` run once on the fixture: (exit code, stdout, the draft's text, its number)."""

    def proposed(self):
        number = format2.next_number(self.ledger)
        code, out, err = self.run_verb("propose", "--title", TITLE, "--area", AREA)
        self.assertEqual((code, err), (0, ""), out)
        return code, out, read(draft_of(self.folder)), number


class R1Placeholder(Proposed, Released):
    """R1: on a released ledger `propose` asks for the decision in prose; `accept` refuses
    the line left in place and takes it once prose replaces it."""

    def test_r1_propose_writes_the_prose_placeholder(self):
        _code, out, text, number = self.proposed()
        self.assertIn("\n## Decision\n%s\n" % format2.PROSE_PLACEHOLDER, text)
        self.assertNotIn(format2.PLACEHOLDER % number, text)
        self.assertIn("this ledger was released at decisions/log.jsonl:%d, so write its "
                      "decision in prose" % self.at, out)

    def test_r1_accept_refuses_the_placeholder_left_in_place(self):
        number = self.proposed()[3]
        err = self.refused("accept", str(number), "--source", SOURCE)
        self.assertIn("ADR %d's `## Decision` is still propose's placeholder line; write the "
                      "decision in its place." % number, err)

    def test_r1_accept_takes_the_draft_once_prose_replaces_it(self):
        number = self.proposed()[3]
        draft = draft_of(self.folder)
        text = read(draft).replace(format2.PROSE_PLACEHOLDER, PROSE)
        with open(draft, "w", encoding="utf-8") as handle:
            handle.write(text)
        code, out, err = self.run_verb("accept", str(number), "--source", SOURCE)
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(self.state().status(number), "accepted")
        self.assertEqual(self.lint()[0], 0)


class R2Head(Released):
    """R2: the live view of a released ledger names its release line and the command that
    prints its statements, under the generated comment; the block is unchanged."""

    def line(self):
        return format2.RELEASED_HEAD % (format2.FOLDER, "log.jsonl", self.at)

    def test_r2_render_writes_the_line_under_the_comment(self):
        code, out, err = self.run_verb("render")
        self.assertEqual((code, err), (0, ""), out)
        view = read(self.ledger)
        self.assertIn("%s\n%s\n\n## In force\n" % (format2.COMMENT, self.line()), view)
        self.assertIn("`decisions/log.jsonl:%d`" % self.at, self.line())
        self.assertIn("`agentik spec statements`", self.line())
        self.assertNotIn("agentik spec statements", read(self.block))
        self.assertEqual(self.lint()[0], 0)


class R3Export(Released):
    """R3: `statements --export` on a released ledger refuses, names `agentik spec
    statements` and the release line, and writes nothing."""

    def test_r3_export_refuses(self):
        target = os.path.join(self.tmp, "export.json")
        before = tree(self.tmp)
        code, out, err = self.run_verb("statements", "--export", target)
        self.assertEqual((code, out, tree(self.tmp)), (2, "", before), err)
        self.assertFalse(os.path.lexists(target))
        self.assertIn("statements: this ledger was released at log.jsonl:%d, so it holds no "
                      "statement; `agentik spec statements` reads its statements and "
                      "milestones; nothing written" % self.at, " ".join(err.split()))


class Unchanged(Proposed, Rendered):
    """Acceptance line 4: a ledger with no release line, as at the pin."""
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_unchanged_propose",)

    def test_unchanged_propose(self):
        _code, out, text, number = self.proposed()
        self.assertIn("\n## Decision\n%s\n" % (format2.PLACEHOLDER % number), text)
        self.assertEqual(out, "propose: wrote %s, draft ADR %d; its number is provisional "
                         "until `accept` or `reject` logs it\n"
                         % (format2.display(draft_of(self.folder)), number))

    def test_unchanged_render(self):
        code, out, err = self.run_verb("render")
        self.assertEqual((code, err), (0, ""), out)
        view = read(self.ledger)
        self.assertIn("%s\n\n## In force\n" % format2.COMMENT, view)
        self.assertNotIn("agentik spec statements", view)

    def test_unchanged_export(self):
        target = os.path.join(self.tmp, "export.json")
        code, out, err = self.run_verb("statements", "--export", target)
        self.assertEqual((code, err), (0, ""), out)
        self.assertTrue(out.startswith("statements: wrote %s: " % target), out)
        self.assertTrue(os.path.isfile(target))
