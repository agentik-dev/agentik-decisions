"""b2-release (design/packets/b2-release.md): `agentik decisions release FILE`, which puts each
ADR with operations in prose and appends one release line per ADR, so that the ledger's
statements leave it. Rows r1 to r6 are the packet's rulings: r1 the input, r2 the write, r3
the fold and the lint, r4 the ceiling, r5 the refusals after the release, r6 `trace` and
`milestone`; `line2` and `line3` are the packet's acceptance lines 2 and 3. The project is
the made-up print daemon `spoold`; every folder is made under a temp dir."""

import io
import json
import os
import shutil
import tempfile
from unittest import mock

import decisions
from decisions import adr, adrlog, release, render
from tests.test_a2_prose_views import Mixed
from tests.test_b1_statements_export import Full, tree
from tests.test_d46_adr_log import make, name, prose
from tests.test_d64_migrate_plan import git
from tests.hermetic import OWN, REPO, Hermetic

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
        # s4f7 R1: the release asks agentik-spec's store first; a stub holds the ledger's
        from tests.test_s4f7_release_guard import matching_store
        matching_store(self, ledger or self.ledger)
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


class R1Input(Base):
    """R1: FILE's form, the texts it gives, and each refusal, which writes nothing."""

    def refused(self, *argv):
        before = tree(self.tmp)
        code, out, err = self.release(*argv)
        self.assertEqual((code, out), (2, ""), err)
        self.assertEqual(tree(self.tmp), before)
        return " ".join(self.short(err).split())

    def short(self, said):
        """`said` with FILE's path as its base name."""
        return said.replace(os.path.join(self.tmp, "release.json"), "release.json")

    def test_r1_the_preview_names_each_adr_its_status_and_its_text(self):
        state = self.state()
        code, out, err = self.release(self.file(self.all_texts()), "--preview")
        self.assertEqual((code, err), (0, ""), out)
        out = self.short(out)
        for number in self.operations():
            self.assertIn("release: ADR %d, %s, its text from release.json\n"
                          % (number, state.status(number)), out)

    def test_r1_refuses_a_format1_ledger(self):
        with open(self.ledger, "w", encoding="utf-8") as handle:
            handle.write("# Decisions\n\n## In force\n")
        err = self.refused(self.file(self.all_texts()))
        self.assertIn("release writes a format-2 ledger; this one is format 1", err)

    def test_r1_refuses_a_lint_problem(self):
        self.put(name(27), prose(27, text_of(27)))
        err = self.refused(self.file(self.all_texts()))
        self.assertIn("release: ADR 27: its file has no line in log.jsonl", err)
        self.assertIn("render --check", err)

    def test_r1_refuses_a_file_that_is_no_json_object_or_has_another_schema(self):
        where = os.path.join(self.tmp, "release.json")
        for raw, said in (("[1]", "is not a JSON object"), ("{", "is not a JSON object"),
                          (json.dumps({"schema": "x/1", "source": SOURCE, "prose": {}}),
                           'has the schema "x/1", and release reads ' + SCHEMA),
                          (json.dumps({"schema": SCHEMA, "prose": {}}), "names no source"),
                          (json.dumps({"schema": SCHEMA, "source": SOURCE, "prose": {"x": "t"}}),
                           "is an object of ADR numbers and texts")):
            with open(where, "w", encoding="utf-8") as handle:
                handle.write(raw)
            self.assertIn(said, self.refused(where))
        self.assertIn("cannot read", self.refused(os.path.join(self.tmp, "none.json")))

    def test_r1_refuses_a_number_that_is_no_adr_or_is_prose_already(self):
        texts = dict(self.all_texts(), **{"40": text_of(40), "20": text_of(20)})
        err = self.refused(self.file(texts))
        self.assertIn("release.json names ADR 20, whose decision is in prose already.", err)
        self.assertIn("release.json names ADR 40, which no ADR file of the folder holds.", err)
        self.assertTrue(err.endswith("Nothing written."), err)

    def test_r1_refuses_an_adr_left_with_no_text(self):
        texts = self.all_texts()
        del texts[9]
        err = self.refused(self.file(texts))
        self.assertIn("ADR 9 holds operations, and release.json gives no text for it.", err)

    def test_r1_refuses_a_text_accept_refuses(self):
        for text, said in (("", "ADR 9's text is empty."),
                           (" \n", "ADR 9's text is empty."),
                           ("A line.\n## Limits", "holds the line `## Limits`, which starts `#`"),
                           ("- 9.1 `spoold` MUST log.", "holds the line `- 9.1 `spoold` MUST "
                            "log.`, which is in the form of an operation"),
                           ("- retires 3.1", "in the form of an operation")):
            err = self.refused(self.file(dict(self.all_texts(), **{"9": text})))
            self.assertIn(said, err)

    def test_r1_refuses_a_ledger_released_already(self):
        state = self.state()
        for number in self.operations():
            by_hand(self.folder, number, text_of(number), state.status(number))
        first = adrlog.fold(self.folder).released[3][0]
        err = self.refused(self.file({}))
        self.assertIn("release: log.jsonl:%d releases ADR 3 already, and a ledger is "
                      "released once; nothing written" % first, err)


class R1Archive(Cli, Full):
    """R1: an imported ADR's text is its archive entry's body where FILE omits it."""

    def test_r1_an_imported_adr_takes_its_archive_entry(self):
        folder = self.path("decisions")
        state = adrlog.fold(folder)
        imported = {event["adr"] for _l, event in adrlog.adr_events(state.events)
                    if event["event"] == "import"}
        texts = {n: text_of(n) for n, p in state.adrs.items()
                 if p.prose is None and n not in imported}
        items = release.plan(folder, state, texts, self.file(texts))
        origins = {number: origin for number, _s, _t, origin, _new in items}
        self.assertEqual(sorted(origins), sorted(n for n, p in state.adrs.items()
                                                 if p.prose is None))
        n0 = [n for n in imported if "%d.0" % n in state.adrs[n].adds]
        self.assertTrue(n0)
        for number, _status, text, origin, _new in items:
            if number in n0:
                self.assertEqual((origin, text), ("archive", state.adrs[number].adds[
                    "%d.0" % number]))
        code, out, err = self.release(self.file(texts), "--preview")
        self.assertEqual((code, err), (0, ""), out)
        self.assertIn("its text from its entry in archive/DECISIONS.md\n", out)


class Rendered(Base):
    """`Base` with a block file beside the ledger, and both rendered."""

    def setUp(self):
        super().setUp()
        self.block = os.path.join(self.tmp, render.TARGET)
        with open(self.block, "w", encoding="utf-8") as handle:
            handle.write("# spoold\n\n%s\n%s\n" % (render.BEGIN, render.END))
        code, out, err = self.run_verb("render")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.lint()[0], 0)


class R2Write(Rendered):
    """R2: the write, all or none, and the preview, which writes nothing."""

    def test_r2_each_adr_in_prose_and_one_release_line_each(self):
        numbers, before = self.operations(), self.state()
        old = {n: read(self.folder, name(n)) for n in numbers}
        lines = len(before.events)
        code, out, err = self.release(self.file(self.all_texts()))
        self.assertEqual((code, err), (0, ""), out)
        self.assertIn("Released: %s; %d statements left the live view.\n"
                      % (", ".join("ADR %d" % n for n in numbers), len(before.live)), out)
        events = adrlog.read(os.path.join(self.folder, adrlog.LOG))
        self.assertEqual(events[:lines], before.events)
        self.assertEqual([e["adr"] for e in events[lines:]], numbers)
        for number, event in zip(numbers, events[lines:]):
            new = read(self.folder, name(number))
            self.assertEqual(list(event), KEYS)
            self.assertEqual((event["event"], event["status"], event["source"],
                              event["digest"]),
                             ("release", before.status(number), SOURCE, adr.digest(new)))
            self.assertEqual(adr.parse(new).prose, text_of(number))
            head, rest = old[number].split("\n## Decision\n", 1)
            self.assertEqual(new, "%s\n## Decision\n%s\n\n%s" % (
                head, text_of(number), rest[rest.index("## Consequences\n"):]))
        after = self.state()
        self.assertEqual(statuses(after), statuses(before))
        self.assertEqual(after.live, {})
        code, said, err = self.lint()
        self.assertEqual((code, err), (0, ""), said)

    def test_r2_the_preview_prints_each_block_and_writes_nothing(self):
        before = tree(self.tmp)
        code, out, err = self.release(self.file(self.all_texts()), "--preview")
        after = tree(self.tmp)
        del after["release.json"]
        self.assertEqual((code, err, after), (0, "", before), out)
        lines = out.splitlines()
        self.assertEqual(lines[-1], "release: --preview wrote nothing")
        sized = [line for line in lines if " loads " in line]
        self.assertEqual(len(sized), 2, out)
        self.assertRegex(sized[0], r"^release: \S*%s loads [0-9,]+ B now and [0-9,]+ B after "
                         r"the release; the ceiling for an hq's file is 4,096 B$" % render.TARGET)
        self.assertRegex(sized[1], r"loads [0-9,]+ B now and [0-9,]+ B after the release; "
                         r"the ceiling for a tree's file is 2,048 B$")


class R2Tree(Cli, Full):
    """R2: in the main working tree on the ledger's branch alone; a coverage section leaves."""

    def test_r2_refuses_another_branch(self):
        git(self.repo, "checkout", "-q", "-b", "other")
        before = tree(self.repo)
        code, out, err = self.release(self.file(released_texts(self)))
        self.assertEqual((code, out, tree(self.repo)), (2, "", before), err)
        self.assertIn("release runs only in the main working tree on branch main", err)

    def test_r2_the_coverage_section_leaves(self):
        self.assertIn("\n## Coverage\n", self.adr_file(2))
        code, out, err = self.release(self.file(released_texts(self)))
        self.assertEqual((code, err), (0, ""), out)
        new = self.adr_file(2)
        self.assertNotIn("## Coverage", new)
        self.assertTrue(new.endswith("## Consequences\n"), new)  # s4f4 R2: one newline
        self.assertFalse(new.endswith("\n\n"), new)
        self.assertEqual(self.lint()[0], 0)


def released_texts(case):
    """{N: text} of every ADR of `case`'s folder with operations that was not imported."""
    state = adrlog.fold(case.path("decisions"))
    imported = {event["adr"] for _l, event in adrlog.adr_events(state.events)
                if event["event"] == "import"}
    return {n: text_of(n) for n, p in state.adrs.items() if p.prose is None
            and n not in imported}


def long_text(words):
    return "`spoold` keeps " + "each job and " * words + "its log."


class R4Ceiling(Rendered):
    """R4: a block or the tree's file the release would take past its ceiling refuses the
    release, which names the file, its bytes and its ceiling."""

    def refused(self, texts):
        where = self.file(texts)
        before = tree(self.tmp)
        code, out, err = self.release(where)
        self.assertEqual((code, out, tree(self.tmp)), (2, "", before), err)
        return " ".join(err.split())

    def test_r4_a_block_past_its_ceiling(self):
        err = self.refused(dict(self.all_texts(), **{"6": long_text(400)}))
        self.assertRegex(err, r"release: \S*%s would load [0-9,]+ B after the release, past "
                         r"the ceiling of 4,096 B for an hq's file; nothing written"
                         % render.TARGET)

    def test_r4_the_trees_file_past_its_ceiling(self):
        err = self.refused(dict(self.all_texts(), **{"15": long_text(200)}))
        self.assertRegex(err, r"would load [0-9,]+ B after the release, past the ceiling of "
                         r"2,048 B for a tree's file; nothing written")
        self.assertNotIn("4,096", err)

    def test_r4_the_preview_says_by_how_much(self):
        code, out, err = self.release(self.file(dict(self.all_texts(),
                                                     **{"6": long_text(400)})), "--preview")
        self.assertEqual((code, err), (0, ""), out)
        self.assertRegex(out, r"the ceiling for an hq's file is 4,096 B; over by [0-9,]+ B\n")


class Line2(Cli, Full):
    """Line 2: b1's fixture exported, then released: the export's ADRs and `show N` agree
    on number, title, area and status; no statement is in force; the superseded ADR stays
    superseded; `render --check` exits 0."""

    def test_line2_export_then_release(self):
        target = os.path.join(self.tmp, "export.json")
        code, out, err = self.run_verb("statements", "--export", target)
        self.assertEqual((code, err), (0, ""), out)
        exported = json.loads(read(target))["adrs"]
        code, out, err = self.release(self.file(released_texts(self)))
        self.assertEqual((code, err), (0, ""), out)
        state = adrlog.fold(self.path("decisions"))
        self.assertEqual(state.live, {})
        self.assertEqual(state.status(self.a), "superseded")
        for each in exported:
            code, out, err = self.run_verb("show", str(each["adr"]))
            self.assertEqual((code, err), (0, ""), out)
            status = each["status"] if each["superseded_by"] is None else \
                "superseded by ADR %d" % each["superseded_by"]
            self.assertEqual(out.splitlines()[0], "ADR %d: %s (%s; %s)" % (
                each["adr"], each["title"], each["area"], status))
            self.assertEqual(state.status(each["adr"]), each["status"])
        code, out, err = self.lint()
        self.assertEqual((code, err), (0, ""), out)


class Line3(Cli, Hermetic):
    """Line 3: a copy of this repo's `decisions/`, its live view and its block at 0.49.5, released
    with a text for each ADR."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="b2-own-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        shutil.copytree(os.path.join(OWN, "decisions"), os.path.join(self.tmp, "decisions"))
        for each in ("DECISIONS.md", render.TARGET):
            shutil.copyfile(os.path.join(OWN, each), os.path.join(self.tmp, each))
        self.ledger = os.path.join(self.tmp, "DECISIONS.md")
        self.block = os.path.join(self.tmp, render.TARGET)
        super().setUp()

    def listed(self):
        """The lines of the block's list of ADRs in force, and its bytes."""
        text = read(self.block)
        inside = text.split(render.BEGIN, 1)[1].split(render.END, 1)[0]
        return [line for line in inside.splitlines() if line.startswith("- ")], \
            len(text.encode("utf-8"))

    def test_line3_this_repos_ledger_released(self):
        self.assertEqual(self.lint()[0], 0)
        lines, size = self.listed()
        self.assertTrue(lines)
        state = adrlog.fold(os.path.join(self.tmp, "decisions"))
        code, out, err = self.release(self.file({n: text_of(n) for n in state.adrs}))
        self.assertEqual((code, err), (0, ""), out)
        after = adrlog.fold(os.path.join(self.tmp, "decisions"))
        self.assertEqual(statuses(after), statuses(state))
        self.assertEqual(after.live, {})
        code, out, err = self.lint()
        self.assertEqual((code, err), (0, ""), out)
        new_lines, new_size = self.listed()
        self.assertEqual(new_lines, lines)
        self.assertLessEqual(new_size, 3072)
        self.assertRegex(out, r"the ceiling for a repo's file is 3,072 B\n")


class Released(Rendered):
    """`Rendered`, released by the verb."""

    def setUp(self):
        super().setUp()
        code, out, err = self.release(self.file(self.all_texts()))
        self.assertEqual((code, err), (0, ""), out)
        self.at = min(at for at, _e in self.state().released.values())

    def refused(self, *argv):
        before = tree(self.tmp)
        code, out, err = self.run_verb(*argv)
        self.assertEqual((code, out, tree(self.tmp)), (2, "", before), err)
        return " ".join(err.split())


class R5Statements(Released):
    """R5: in a released ledger, a draft with operations and `new --statement` are refused,
    and the refusal names `agentik spec propose`."""

    def test_r5_accept_refuses_a_draft_with_operations(self):
        self.put(os.path.join("proposed", name(28)),
                 make(28, ["- 28.1 `spoold` MUST log each refused job."], status="proposed"))
        err = self.refused("accept", "28", "--source", SOURCE)
        self.assertIn("ADR 28 holds operations, and this ledger was released at "
                      "log.jsonl:%d, so it holds no statement; write the statement with "
                      "`agentik spec propose`. Nothing written." % self.at, err)

    def test_r5_new_statement_and_retires_refuse(self):
        argv = ["new", "--title", "Refused jobs", "--stands", "Jobs are refused.",
                "--choice", "Log them?", "--option", "Log: each is logged",
                "--option", "Skip: none is", "--recommend", "Log", "--area", "Queue"]
        for more in (["--statement", "`spoold` MUST log each refused job."],
                     ["--retires", "9.1"]):
            err = self.refused(*(argv + more))
            self.assertIn("new: --statement and --retires draft an ADR with operations, and "
                          "this ledger was released at log.jsonl:%d, so it holds no "
                          "statement; write the statement with `agentik spec propose`; "
                          "nothing written" % self.at, err)

    def test_r5_propose_takes_no_statement(self):
        err = self.refused("propose", "--title", "Refused jobs", "--area", "Queue",
                           "--statement", "`spoold` MUST log each refused job.")
        self.assertIn("unrecognized arguments: --statement", err)


class R6Spec(Released):
    """R6: in a released ledger `trace` and `milestone` refuse and name agentik-spec's
    command; neither runs the other tool."""

    def test_r6_trace_and_milestone_refuse(self):
        for argv, command in ((["trace"], "agentik spec trace"),
                              (["trace", "--milestone", "0"], "agentik spec trace"),
                              (["milestone", "open", "1", "--title", "First"],
                               "agentik spec milestone"),
                              (["milestone", "open", "1"], "agentik spec milestone")):
            with mock.patch("subprocess.run", side_effect=AssertionError("a tool ran")):
                err = self.refused(*argv)
            self.assertIn("%s: this ledger was released at log.jsonl:%d, so it holds no "
                          "statement; `%s` reads its statements and milestones; nothing "
                          "written" % (argv[0], self.at, command), err)


class R6Before(Cli, Full):
    """R6: a ledger with no release line runs `trace` and `milestone` as before."""

    def test_r6_trace_and_milestone_run_before_the_release(self):
        for argv in (["trace"], ["milestone", "open", "1", "--title", "First"]):
            code, out, err = self.run_verb(*argv)
            self.assertEqual((code, err), (0, ""), out)


class R1Page(Hermetic):
    """R1: FILE's keys and the release line's keys are on the page."""

    def test_r1_the_page_names_every_key(self):
        page = read(REPO, "design", "release.md")
        self.assertIn("`%s`" % release.SCHEMA, page)
        for key in ["schema", "source", "prose"] + KEYS:
            self.assertIn("| `%s` |" % key, page)
