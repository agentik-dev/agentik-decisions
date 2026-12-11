"""a2-prose-views (design/packets/a2-prose-views.md): `DECISIONS.md`, the block, `show`,
`find` and `log` read ADRs in prose. Rows r1 to r4 are the packet's rulings: r1 the live
view, r2 the block, r3 `show` and `find`, r4 `log` and `accept --preview`. The flow case runs
`propose`, `accept` and `render` in a temp git repo; `Unchanged` holds the bytes of a ledger
with no prose ADR to those printed at the pin. The project is the made-up print daemon
`spoold`; every folder is made under a temp dir."""

import hashlib
import io
import os

import decisions
from decisions import adrlog, format2
from tests.test_d46_adr_log import ADR3, ADR5, ADR9, ADR11, ADR12, S91, Folder, make, name,\
    prose
from tests.test_d48_format2_writes import FRONT

S61 = "Every session MUST read `spool.conf` before it starts a job."
ADR6 = make(6, ["- 6.1 " + S61], area="Every session", title="Sessions read the config")
S141 = "`spoold` MUST hold at most `max_jobs` jobs, queued or running. (replaces 11.1)"
ADR14 = make(14, ["- 14.1 " + S141], area="Queue", title="Running jobs count")
S251 = "Every session of the tree MUST keep `spool.d/` sorted."
ADR15 = make(15, ["- 15.1 " + S251], area="Every session of the tree", title="Sorted")
# Statements of each kind: adds, rewords (11.1), replaces (14.1), retires and unbuilt (9),
# rejected (12), Every session (6) and the tree's (15)
STATEMENTS = [(3, ADR3.replace("superseded", "accepted"), "accept"), (5, ADR5, "accept"),
              (6, ADR6, "accept"), (9, ADR9, "accept"), (11, ADR11, "accept"),
              (12, ADR12, "reject"), (14, ADR14, "accept"), (15, ADR15, "accept")]
DRAFT = make(16, ["- 16.1 `spoold` MUST log each refused job.", "- retires 14.1"],
             status="proposed", area="Queue", title="Refusals are logged")

P20 = "`spoold` keeps each job's spool file until the job ends.\n\nA reader acts on it."
P21 = "Each session reads `spool.conf` before it starts a job."
P22 = "Each session reads `spool.conf` and `spool.d/` before it starts a job."
P23 = "`spoold` names each spool file by its job's number."
P24 = "`spoold` names each spool file by its owner."
P25 = "Each session of the tree keeps `spool.d/` free of temp files."
PROSE = [(20, prose(20, P20, title="Spool files are kept"), "accept"),
         (21, prose(21, P21, area="Every session", title="Sessions read the config file",
                    status="superseded"), "accept"),
         (22, prose(22, P22, area="Every session", title="Sessions read both config places",
                    supersedes="21"), "accept"),
         (23, prose(23, P23, area="Spool", title="Spool files are numbered"), "accept"),
         (24, prose(24, P24, area="Spool", title="Spool files are named", status="rejected"),
          "reject"),
         (25, prose(25, P25, area="Every session of the tree", title="No temp files"),
          "accept")]


class Ledger(Folder):
    """A ledger beside its folder: `STATEMENTS`, then (in `Mixed`) `PROSE`."""

    ENTRIES = STATEMENTS

    def setUp(self):
        super().setUp()
        for number, text, event in self.ENTRIES:
            self.put(name(number), text)
            self.log(number, text, event)
        self.ledger = os.path.join(self.tmp, "DECISIONS.md")
        with open(self.ledger, "w", encoding="utf-8") as handle:
            handle.write(FRONT)

    def state(self):
        return adrlog.fold(self.folder)

    def cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        code = decisions.main(["--no-input", argv[0], "--ledger", self.ledger] + list(argv[1:]),
                              out=out, err=err)
        self.assertEqual(code, 0, out.getvalue() + err.getvalue())
        return out.getvalue()


class Mixed(Ledger):

    ENTRIES = STATEMENTS + PROSE


class R1LiveView(Mixed):
    """R1: each prose ADR in force under its area's heading, after the statements."""

    def test_r1_the_live_view(self):
        view = format2.live_view(FRONT, self.state())
        self.assertTrue(view.endswith("### Transport\n- 9.1 %s\n\n#### ADR 20: Spool files are "
                                      "kept\n\n%s\n" % (S91, P20)), view)
        self.assertIn("### Every session\n- 6.1 %s\n\n#### ADR 22: Sessions read both config "
                      "places\n\n%s\n" % (S61, P22), view)
        self.assertIn("### Spool\n\n#### ADR 23: Spool files are numbered\n\n%s\n" % P23, view)
        for absent in (P21, P24, "ADR 21", "ADR 24"):
            self.assertNotIn(absent, view)

    def test_r1_the_order_of_areas_is_kept(self):
        view = format2.live_view(FRONT, self.state())
        heads = [line for line in view.split("\n") if line.startswith("### ")]
        self.assertEqual(heads, ["### Every session", "### Every session of the tree",
                                 "### Queue", "### Spool", "### Transport"])





def unchanged_bytes(case):
    """What the verbs write and print on `case`'s ledger, which holds no prose ADR."""
    state = case.state()
    said = [format2.live_view(FRONT, state),
            repr(format2.block_lines(FRONT, state)),
            repr(format2.block_lines("---\nformat: 2\nblock: areas\n---\n", state)),
            repr(format2.View(FRONT, state).tree_lines),
            repr([area.name for area in format2.View(FRONT, state).areas])]
    for argv in (("show",), ("show", "3", "5", "6", "9", "11", "12", "14", "15"),
                 ("show", "--full", "11"), ("show", "--area", "queue"), ("find", "spoold"),
                 ("find", "admin"), ("log",), ("log", "11"), ("log", "5.1"), ("log", "3"),
                 ("log", "--area", "Queue")):
        said.append(case.cli(*argv))
    case.put("proposed/0016-draft.md", DRAFT)
    said.append(format2.batch_text(format2.Batch(case.ledger, [16], "accept", None,
                                                 "2027-03-02"), ()))
    return "\x00".join(said)


# The sha256 of `unchanged_bytes` at the pin, 950289a, before any ruling of this packet.
PIN_DIGEST = "e296016cb002908e100d4a26e480848b50898027d612712e95bd8ed4d69d607f"


class Unchanged(Ledger):
    """On a ledger with no prose ADR, every byte these verbs write or print is the pin's."""

    def test_unchanged_bytes(self):
        found = hashlib.sha256(unchanged_bytes(self).encode("utf-8")).hexdigest()
        self.assertEqual(found, PIN_DIGEST)
