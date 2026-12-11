"""b2-release (design/packets/b2-release.md): `agentik decisions release FILE`, which puts each
ADR with operations in prose and appends one release line per ADR, so that the ledger's
statements leave it. Rows r1 to r6 are the packet's rulings: r1 the input, r2 the write, r3
the fold and the lint, r4 the ceiling, r5 the refusals after the release, r6 `trace` and
`milestone`; `line2` and `line3` are the packet's acceptance lines 2 and 3. The project is
the made-up print daemon `spoold`; every folder is made under a temp dir."""

import io
import json
import os

import decisions
from decisions import adr, adrlog
from tests.test_a2_prose_views import Mixed
from tests.test_b1_statements_export import Full
from tests.test_d46_adr_log import name, prose

SCHEMA = "agentik.decisions.release/1"
SOURCE = "the owner's batch"
DAY = "2027-04-01"
KEYS = ["event", "adr", "date", "digest", "status", "source"]


def text_of(number):
    """The made-up prose of ADR `number`."""
    return "`spoold` keeps decision %d as one paragraph." % number


def by_hand(folder, number, text, status, date=DAY):
    """ADR `number`'s file in `folder` with `text` as its decision and no coverage section,
    as the release writes it, and its release line appended; the line is returned."""
    path = os.path.join(folder, next(n for n in sorted(os.listdir(folder))
                                     if n.startswith("%04d-" % number)))
    with open(path, encoding="utf-8") as handle:
        old = handle.read()
    head, rest = old.split("\n## Decision\n", 1)
    tail = rest[rest.index("\n## Consequences\n"):]
    tail = tail.split("\n## Coverage\n", 1)[0] + ("\n" if "\n## Coverage\n" in tail else "")
    new = "%s\n## Decision\n%s\n%s" % (head, text, tail)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(new)
    event = {"event": "release", "adr": number, "date": date, "digest": adr.digest(new),
             "status": status, "source": SOURCE}
    adrlog.append(os.path.join(folder, adrlog.LOG), event)
    return event


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as handle:
        return handle.read()


def statuses(state):
    return {number: state.status(number) for number in sorted(state.logged)}


class Cli:
    """A verb as the CLI runs it on `self.ledger`: (exit code, stdout, stderr)."""

    def run_verb(self, *argv, ledger=None):
        out, err = io.StringIO(), io.StringIO()
        code = decisions.main(["--no-input", argv[0], "--ledger", ledger or self.ledger]
                              + list(argv[1:]), out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def lint(self, ledger=None):
        return self.run_verb("render", "--check", ledger=ledger)

    def release(self, *argv, ledger=None):
        return self.run_verb("release", *argv, ledger=ledger)

    def file(self, prose_texts=None, schema=SCHEMA, source=SOURCE, where=None):
        """FILE, written outside the ADR folder, with `prose_texts` {N: text}."""
        where = where or os.path.join(self.tmp, "release.json")
        data = {"schema": schema, "source": source,
                "prose": {str(n): t for n, t in (prose_texts or {}).items()}}
        with open(where, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        return where


class Base(Cli, Mixed):
    """a2's mixed folder: statements of every kind, beside ADRs in prose, each file's
    status the fold's, so that its lint is clean."""

    def setUp(self):
        super().setUp()
        state = self.state()
        for number in state.logged:
            path = os.path.join(self.folder, name(number))
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            self.put(name(number), adr.with_status(text, state.status(number)))

    def operations(self):
        """The numbers of the ADRs with operations, by number."""
        return sorted(n for n, parsed in self.state().adrs.items() if parsed.prose is None)

    def all_texts(self):
        return {number: text_of(number) for number in self.operations()}


class R3Fold(Base):
    """R3: a release line's digest is in force, its status stands, and the ADR's
    statements leave the live view and `removed`."""

    def release_all(self):
        before = self.state()
        for number in self.operations():
            by_hand(self.folder, number, text_of(number), before.status(number))
        return before

    def test_r3_statuses_stand_and_statements_leave(self):
        numbers = self.operations()
        before = self.release_all()
        after = self.state()
        self.assertEqual(statuses(after), statuses(before))
        self.assertIn("superseded", statuses(before).values())
        self.assertIn("rejected", statuses(before).values())
        self.assertEqual(after.live, {})
        self.assertEqual(after.removed, {})
        self.assertEqual(sorted(after.released), numbers)
        self.assertEqual(adrlog.lint(self.folder), [])

    def test_r3_the_released_adrs_in_force_are_in_prose(self):
        before = self.release_all()
        shown = [n for n, _parsed in adrlog.in_prose(self.state())]
        want = sorted(n for n in before.logged if before.status(n) == "accepted")
        self.assertEqual(shown, want)

    def test_r3_a_second_release_line_fails_the_lint(self):
        self.release_all()
        event = dict(adrlog.read(os.path.join(self.folder, adrlog.LOG))[-1])
        adrlog.append(os.path.join(self.folder, adrlog.LOG), event)
        count = len(adrlog.read(os.path.join(self.folder, adrlog.LOG)))
        first = count - 1
        self.assertEqual(adrlog.lint(self.folder), [
            "log.jsonl:%d: a second release line for ADR %d, whose first is line %d"
            % (count, event["adr"], first)])

    def test_r3_a_release_line_before_any_other_line_of_its_adr(self):
        self.put(name(27), prose(27, text_of(27)))
        text = read(self.folder, name(27))
        adrlog.append(os.path.join(self.folder, adrlog.LOG), {
            "event": "release", "adr": 27, "date": DAY, "digest": adr.digest(text),
            "status": "accepted", "source": SOURCE})
        count = len(adrlog.read(os.path.join(self.folder, adrlog.LOG)))
        self.assertIn("log.jsonl:%d: a release line for ADR 27, and no accept, import or "
                      "reject line of ADR 27 comes before it" % count, adrlog.lint(self.folder))

    def test_r3_a_released_file_that_holds_operations(self):
        text = read(self.folder, name(9))
        adrlog.append(os.path.join(self.folder, adrlog.LOG), {
            "event": "release", "adr": 9, "date": DAY, "digest": adr.digest(text),
            "status": "accepted", "source": SOURCE})
        count = len(adrlog.read(os.path.join(self.folder, adrlog.LOG)))
        self.assertEqual(adrlog.lint(self.folder), [
            "ADR 9: log.jsonl:%d releases it, and its file holds operations" % count])

    def test_r3_the_line_and_its_parse(self):
        event = by_hand(self.folder, 9, text_of(9), "accepted")
        raw = adrlog.line(event)
        self.assertEqual(list(json.loads(raw)), KEYS)
        self.assertEqual(adrlog.read(os.path.join(self.folder, adrlog.LOG))[-1], event)
        for change, said in ((dict(event, status="imported?"), "a release line's status is "
                              "one of accepted, superseded, rejected, imported"),
                             (dict(event, adds=["9.1"]), "a release line carries no adds")):
            with self.assertRaises(adrlog.Unreadable) as caught:
                adrlog._event("log.jsonl", 1, adrlog.line(change))
            self.assertIn(said, str(caught.exception))

    def test_r3_a_later_supersedes_changes_the_carried_status(self):
        self.release_all()
        self.assertEqual(self.state().status(9), "accepted")
        self.put(os.path.join("proposed", name(28)),
                 prose(28, text_of(28), status="proposed", supersedes="9"))
        code, out, err = self.run_verb("accept", "28", "--source", SOURCE)
        self.assertEqual(code, 0, out + err)
        state = self.state()
        self.assertEqual((state.status(9), state.status(28)), ("superseded", "accepted"))
        self.assertEqual(adrlog.lint(self.folder), [])

    def test_r3_a_ledger_with_no_release_line_folds_as_before(self):
        state = self.state()
        self.assertEqual(state.released, {})
        self.assertTrue(state.live)
        self.assertEqual(adrlog.lint(self.folder), [])


class R3Imported(Cli, Full):
    """R3: an imported ADR, a converted one and the four statuses, released by hand on b1's
    fixture."""

    def test_r3_four_kinds_keep_their_status(self):
        folder = self.path("decisions")
        before = adrlog.fold(folder)
        kinds = statuses(before)
        self.assertTrue({"accepted", "superseded", "rejected", "imported"} <=
                        set(kinds.values()), kinds)
        for number, parsed in sorted(before.adrs.items()):
            if parsed.prose is None:
                by_hand(folder, number, text_of(number), before.status(number))
        after = adrlog.fold(folder)
        self.assertEqual(statuses(after), kinds)
        self.assertEqual((after.live, after.removed), ({}, {}))
        self.assertEqual(adrlog.lint(folder), [])
        imported = [n for n, k in kinds.items() if k == "imported"]
        shown = [n for n, _parsed in adrlog.in_prose(after)]
        self.assertTrue(set(imported) <= set(shown))
