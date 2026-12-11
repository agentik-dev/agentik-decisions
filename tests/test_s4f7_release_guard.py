"""s4f7-release-guard (design/packets/s4f7-release-guard.md): `release` writes only where
agentik-spec's store holds each statement the release removes from the live view, with the
ledger's text. Rows r1 to r3 are the packet's rulings; `unchanged` is its acceptance line 5.
Each test puts a stub `agentik` first on a temp PATH, a script that prints a fixed JSON; no
test runs the real command. The project is the made-up print daemon `spoold`; every folder
is made under a temp dir."""

import hashlib
import json
import os
import shutil
import tempfile
import types
from unittest import mock

from decisions import adrlog, common, format2, release
from tests.test_b1_statements_export import Full
from tests.test_b2_release import Cli, released_texts
from tests.test_d48_format2_writes import on_day

SPEC = "agentik.spec.statements/1"


def clean_path():
    """The test process's PATH without any folder that holds an `agentik`, so that only a
    stub can answer to that name."""
    return os.pathsep.join(
        part for part in os.environ.get("PATH", "").split(os.pathsep)
        if part and not os.path.exists(os.path.join(part, "agentik")))


def stub(case, answer=None, code=0, sleep=0, present=True):
    """A folder first on PATH for the rest of `case`, holding a stub `agentik` that records
    its arguments in `argv`, waits `sleep` seconds, prints `answer` (a JSON value, or a
    string as it is) and exits `code`; with `present` false the folder holds no stub."""
    where = tempfile.mkdtemp(prefix="s4f7-bin-")
    case.addCleanup(lambda: shutil.rmtree(where, ignore_errors=True))
    if present:
        said = answer if isinstance(answer, str) else json.dumps(answer)
        with open(os.path.join(where, "out"), "w", encoding="utf-8") as handle:
            handle.write(said + "\n")
        script = os.path.join(where, "agentik")
        with open(script, "w", encoding="utf-8") as handle:
            handle.write("#!/bin/sh\nprintf '%%s\\n' \"$*\" >> '%s/argv'\n%s/bin/cat '%s/out'\n"
                         "exit %d\n" % (where, "/bin/sleep %d\n" % sleep if sleep else "",
                                        where, code))
        os.chmod(script, 0o755)
    patch = mock.patch.dict(os.environ, {"PATH": where + os.pathsep + clean_path()})
    patch.start()                  # enterContext is 3.11; the floor is 3.9
    case.addCleanup(patch.stop)
    return where


def id_key(ident):
    return tuple(int(part) for part in ident.split("."))


def listed(ledger, drop=(), change=(), more=()):
    """agentik-spec's answer for the statements in force in `ledger`, without the ids of
    `drop`, with other text for those of `change`, and with the (id, text) pairs of `more`;
    a ledger whose lint fails lists none."""
    try:
        live = adrlog.fold(format2.folder_of(ledger)).live
    except Exception:              # a refusal test's ledger; the verb refuses before the store
        live = {}
    rows = [{"id": ident, "text": live[ident][0] + (" Or not." if ident in change else "")}
            for ident in sorted(live, key=id_key) if ident not in drop]
    rows += [{"id": ident, "text": text} for ident, text in more]
    return {"schema": SPEC, "ok": True, "statements": rows}


def matching_store(case, ledger):
    """The fixture of a test that releases: a stub whose store holds each statement in force
    in `ledger` with the ledger's text."""
    return stub(case, listed(ledger))


def snapshot(top):
    """{relative path: bytes} of every file under `top` but `.git`."""
    found = {}
    for here, dirs, files in os.walk(top):
        dirs[:] = [d for d in dirs if d != ".git"]
        for each in files:
            path = os.path.join(here, each)
            with open(path, "rb") as handle:
                found[os.path.relpath(path, top)] = handle.read()
    return found


def written(before, after):
    """sha256 of what a run wrote: each file it changed or added, by path, and of the log,
    which the fixture's own lines date by the clock, the lines it appended alone."""
    whole = hashlib.sha256()
    for key in sorted(after):
        old, new = before.get(key, b""), after[key]
        if old == new:
            continue
        if key == os.path.join("decisions", adrlog.LOG) and new.startswith(old):
            new = new[len(old):]
        whole.update(key.encode("utf-8") + b"\0" + new + b"\0")
    return whole.hexdigest()


class Guard(Cli, Full):
    """b1's `Full` fixture: statements of every kind, an imported ADR, milestone 0."""

    def setUp(self):
        super().setUp()
        self.texts = self.file(released_texts(self))
        self.live = adrlog.fold(self.path("decisions")).live
        self.ids = sorted(self.live, key=id_key)

    def refused(self, *more):
        """Both runs, `release FILE` and `release FILE --preview`, each exit 2 and write
        nothing; the error of the second run."""
        before = snapshot(self.repo)
        for argv in ((self.texts,), (self.texts, "--preview")):
            code, out, err = self.run_verb("release", *argv)
            self.assertEqual((code, out), (2, ""), err)
            self.assertEqual(snapshot(self.repo), before)
            for each in more:
                self.assertIn(each, err)
        return err


class R1Store(Guard):

    def test_r1_a_statement_accepted_after_the_list_was_made(self):
        last = "%d.1" % self.c     # ADR C, accepted after A and B
        where = stub(self, listed(self.ledger, drop=[last]))
        err = self.refused(last, "1 of the %d statements" % len(self.live),
                           "`agentik spec adopt`")
        self.assertIn("nothing written", err)
        with open(os.path.join(where, "argv"), encoding="utf-8") as handle:
            self.assertEqual(handle.read().splitlines(),
                             ["spec statements --json --repo %s" % os.path.realpath(self.repo)]
                             * 2)

    def test_r1_a_statement_with_other_text(self):
        first = "%d.1" % self.c
        stub(self, listed(self.ledger, change=[first]))
        self.refused(first, "other text", "`agentik spec adopt`")

    def test_r1_a_store_with_one_more_statement_passes(self):
        stub(self, listed(self.ledger, more=[("99.1", "`spoold` MAY rest.")]))
        code, out, err = self.run_verb("release", self.texts)
        self.assertEqual((code, err), (0, ""), out)
        self.assertIn("%d statements left the live view.\n" % len(self.live), out)


class R2Command(Guard):

    def test_r2_no_agentik_on_path(self):
        stub(self, present=False)
        self.refused("`agentik spec statements --json --repo ", "agentik is not on PATH")

    def test_r2_a_command_that_exits_2(self):
        stub(self, listed(self.ledger), code=2)
        self.refused("`agentik spec statements --json --repo ", "exited 2")

    def test_r2_ok_false_or_another_schema(self):
        stub(self, dict(listed(self.ledger), ok=False))
        self.refused("`agentik spec statements --json --repo ", "`ok`")
        stub(self, dict(listed(self.ledger), schema="agentik.spec.statements/2"))
        self.refused("`schema`", "agentik.spec.statements/2", SPEC)
        stub(self, "not json")
        self.refused("no JSON object")

    def test_r2_an_empty_store(self):
        stub(self, {"schema": SPEC, "ok": True, "statements": []})
        self.refused(self.ids[0], "%d of the %d statements" % (len(self.ids), len(self.ids)),
                     "`agentik spec adopt`")

    def test_r2_no_statement_in_force_runs_no_command(self):
        where = stub(self, listed(self.ledger), code=2)
        none = types.SimpleNamespace(live={})
        self.assertIsNone(release.held(self.ledger, none, none))
        self.assertFalse(os.path.exists(os.path.join(where, "argv")))


class R3Wait(Guard):

    def test_r3_a_command_past_the_timeout(self):
        stub(self, listed(self.ledger), sleep=5)
        with mock.patch.object(common, "GIT_TIMEOUT", 1):
            self.refused("`agentik spec statements --json --repo ", "did not finish within 1 s")


class Unchanged(Guard):
    # what the pin (5756254) writes and prints on `release` of this fixture on 2027-04-01;
    # s4f8 R3: each release line of an ADR from the archive names the archive file
    TREE = "9461b5be07e29acf48dc296b3b7704c12a12ba6e0ab5a44277446f26a61e2868"
    OUT = ("release: wrote DECISIONS.md: 957 B to 1159 B, +202 B\n"
           "release: wrote CLAUDE.md: 564 B to 578 B, +14 B; the block is loaded on every turn\n"
           "Released: ADR 1, ADR 2, ADR 3, ADR 4, ADR 9, ADR 10, ADR 11, ADR 13; 8 statements "
           "left the live view.\n")

    def test_unchanged_the_release_writes_as_at_the_pin(self):
        on_day(self, "2027-04-01")
        matching_store(self, self.ledger)
        before = snapshot(self.repo)
        code, out, err = self.run_verb("release", self.texts)
        self.assertEqual((code, err, out), (0, "", self.OUT))
        self.assertEqual(written(before, snapshot(self.repo)), self.TREE)
