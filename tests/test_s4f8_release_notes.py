"""s4f8-release-notes (design/packets/s4f8-release-notes.md): four notes of stage B's review
on `release` and `statements --export`. Rows r1 to r4 are the packet's rulings; `unchanged`
is its acceptance line 5. Each release puts a stub `agentik` first on a temp PATH, as
s4f7's tests do; no test runs the real command. The project is the made-up print daemon
`spoold`; every folder is made under a temp dir."""

import hashlib
import json
import os
from unittest import mock

from decisions import adrlog, common
from tests.test_a2_prose_views import PROSE, Ledger
from tests.builders import RELEASE_SOURCE as SOURCE, Cli, text_of
from tests.test_d48_format2_writes import on_day
from tests.test_d67b_convert_log import D3
from tests.test_s4f7_release_guard import Guard, listed, matching_store, snapshot, stub, \
    written

UNSET = ("release: this repo keeps its records out of its tree and the key agentik.records "
         "is not set in its clone")
NONE = ("release: no ADR holds operations, so there is nothing to release; nothing "
        "written\n")


def release_lines(case):
    return [event for event in adrlog.read(case.path("decisions", adrlog.LOG))
            if event["event"] == "release"]


class R1Records(Guard):
    """R1 (n305): `--preview` resolves the records folder as the write does."""

    def test_r1_preview_refuses_as_the_write_does(self):
        matching_store(self, self.ledger)
        unset = {"state": "unset", "repo": self.repo, "records": None, "holder": None,
                 "prefix": None}
        before = snapshot(self.repo)
        with mock.patch.object(common, "records_answer", lambda folder: unset):
            said = [self.run_verb("release", *argv) for argv in
                    ((self.texts,), (self.texts, "--preview"))]
        self.assertEqual(snapshot(self.repo), before)
        for code, out, err in said:
            self.assertEqual((code, out), (2, ""), err)
            self.assertIn(UNSET, err)
        self.assertEqual(said[0], said[1])


class R2Retires(Guard):
    """R2 (n306): an N.0 whose conversion adds no statement leaves as retired."""

    def test_r2_a_conversion_to_no_statement_exports_retires(self):
        self.by_hand(3, draft=D3)
        removed = {each["id"]: each for each in json.loads(self.exported())["removed"]}
        self.assertEqual(removed["3.0"], {"id": "3.0", "how": "retires", "by": 3, "into": []})
        self.assertEqual(removed["2.0"], {"id": "2.0", "how": "rewords", "by": 2,
                                          "into": ["2.1", "2.2", "2.3"]})


class R3Source(Guard):
    """R3 (n307): an ADR whose text came from the archive names the archive file."""

    def test_r3_each_line_names_where_its_text_came_from(self):
        imported = {event["adr"] for event in adrlog.read(self.path("decisions", adrlog.LOG))
                    if event["event"] == "import"}
        code, out, err = self.release(self.texts)
        self.assertEqual((code, err), (0, ""), out)
        sources = {event["adr"]: event["source"] for event in release_lines(self)}
        archive = [n for n in sources if n in imported]
        given = [n for n in sources if n not in imported]
        self.assertTrue(archive and given, sources)
        for number in archive:
            self.assertEqual(sources[number], "decisions/archive/DECISIONS.md")
        for number in given:
            self.assertEqual(sources[number], SOURCE)
        code, out, err = self.run_verb("render", "--lint")
        self.assertEqual((code, err), (0, ""), out)
        code, out, err = self.lint()
        self.assertEqual((code, err), (0, ""), out)


class ProseOnly(Cli, Ledger):
    """a2's prose ADRs alone: no ADR holds operations."""

    ENTRIES = PROSE

    def test_r4_nothing_to_release(self):
        where = stub(self, listed(self.ledger), code=2)
        texts = self.file({})
        before = snapshot(self.tmp)
        for argv in ((texts,), (texts, "--preview")):
            code, out, err = self.run_verb("release", *argv)
            self.assertEqual((code, out, err), (0, NONE, ""))
            self.assertEqual(snapshot(self.tmp), before)
        self.assertFalse(os.path.exists(os.path.join(where, "argv")))


class Unchanged(Guard):
    # what the pin (dff1ec1) writes and prints on `release` of this fixture on 2027-04-01,
    # each text from FILE
    TREE = "1c3d9aeb155e48ab3edad8716118175dfa8ccadb157a3841819406cf4d0e1b75"
    OUT = ("release: wrote DECISIONS.md: 957 B to 845 B, -112 B\n"
           "release: wrote CLAUDE.md: 564 B to 529 B, -35 B; the block is loaded on every turn\n"
           "Released: ADR 1, ADR 2, ADR 3, ADR 4, ADR 9, ADR 10, ADR 11, ADR 13; 8 statements "
           "left the live view.\n")
    # sha256 of the pin's `removed` list of this fixture's export, its JSON as written
    REMOVED = "d8ce917022a79de94e9ab69cca2b83ddfe01ab662ffff3c25eeb24f8eb7e4a73"

    def test_unchanged_a_release_from_file_alone(self):
        on_day(self, "2027-04-01")
        texts = self.file({n: text_of(n) for n, p in adrlog.fold(
            self.path("decisions")).adrs.items() if p.prose is None})
        matching_store(self, self.ledger)
        before = snapshot(self.repo)
        code, out, err = self.run_verb("release", texts)
        self.assertEqual((code, err, out), (0, "", self.OUT))
        self.assertEqual(written(before, snapshot(self.repo)), self.TREE)
        self.assertEqual({event["source"] for event in release_lines(self)}, {SOURCE})

    def test_unchanged_the_export_of_a_rewording(self):
        removed = json.loads(self.exported())["removed"]
        self.assertEqual(hashlib.sha256(json.dumps(removed, ensure_ascii=False).encode(
            "utf-8")).hexdigest(), self.REMOVED)
        self.assertEqual([each["how"] for each in removed if each["id"] in (
            "%d.1" % self.a, "2.0")], ["rewords", "rewords"])
