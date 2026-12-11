"""d46 (design d44 sections 3 and 4): the ADR parser, the decision log, the fold and its
lint, as a library. Every folder is made under a temp dir; the project is the made-up print
daemon `spoold`. Rows: r1 parse, r2 operations, r3 precision, r4 digest, r5 the log's
lines, r6 the fold, r7 citations, r8 the accept refusals, r9 the lint."""

import os
import random
import shutil
import tempfile
from unittest import mock

from decisions import adr, adrlog, vocab
from tests.hermetic import Hermetic

# The design's ADR 9 (d44 section 3), byte for byte.
ADR9 = """---
adr: 9
title: Diagnostics go through the admin socket
status: accepted
area: Transport
date: 2027-02-14
source: the owner's answer to question 9
drawn-from: P1
---
# ADR 9: Diagnostics go through the admin socket

## Context
ADR 3 allowed an unauthenticated TCP listener for job dumps while the daemon had no
operator identity. The admin socket of ADR 7 now gives one. Options considered: keep the
listener behind a token; move dumps to the admin socket (chosen); drop dumps.

## Decision
- 9.1 `spoold` MUST serve `Diag.Dump` only on the Unix socket `admin.sock`, to a peer whose UID is in `admin_uids`, and refuse any other peer with `not_admin`.
- retires 3.1
- retires 3.2 (unbuilt)

## Consequences
An operator on another host needs a shell on the server to read a dump.
"""
S91 = ("`spoold` MUST serve `Diag.Dump` only on the Unix socket `admin.sock`, to a peer whose "
       "UID is in `admin_uids`, and refuse any other peer with `not_admin`.")

# The design's accept line (d44 section 4), byte for byte.
DESIGN_LINE = ('{"event":"accept","adr":9,"date":"2027-02-14","digest":"sha256:5d1c…",'
               '"adds":["9.1"],"retires":["3.1","3.2"],'
               '"source":"the owner\'s answer to question 9"}')


def make(number, decision, status="accepted", area="Transport", title=None, supersedes=None):
    """An ADR file's text; a1 R5: `supersedes`, where given, is the key's value as written,
    on line 7, after `date`."""
    title = title or "Decision %d" % number
    key = "" if supersedes is None else "supersedes: %s\n" % supersedes
    return ("---\nadr: %d\ntitle: %s\nstatus: %s\narea: %s\ndate: 2027-01-%02d\n%s---\n"
            "# ADR %d: %s\n\n## Context\nWhy %d.\n\n## Decision\n%s\n\n"
            "## Consequences\nWhat follows.\n"
            % (number, title, status, area, number, key, number, title, number,
               "\n".join(decision)))


def prose(number, text, **keys):
    """a1 R5: an ADR in prose, its `## Decision` the paragraphs of `text`; `keys` as `make`
    takes them, `supersedes` among them."""
    return make(number, text.split("\n"), **keys)


ADR3 = make(3, ["- 3.1 `spoold` MUST serve `Diag.Dump` on TCP port `7070`.",
                "- 3.2 `spoold` SHOULD log each dump to `dumps.log`."], status="superseded")
ADR5 = make(5, ["- 5.1 `spoold` MUST keep at most `max_jobs` jobs queued."],
            status="superseded", area="Queue")
ADR11 = make(11, ["- 11.1 `spoold` MUST hold no more than `max_jobs` queued jobs. (rewords 5.1)"],
             area="Queue")
ADR12 = make(12, ["- 12.1 `spoold` MAY serve `Diag.Dump` on TCP port `7070`.",
                  "- retires 9.1"], status="rejected")
SOUND = [(3, ADR3, "accept"), (5, ADR5, "accept"), (9, ADR9, "accept"),
         (11, ADR11, "accept"), (12, ADR12, "reject")]
# c2 R3: the operation form under its explicit name; `SOUND` stays its default while a
# statement test reads it
SOUND_OPS = SOUND

# c2 R3: the prose form of each fixture ADR above: its number, title, status and area, its
# sentences in prose, and `supersedes` where its operations removed a statement
P3 = "`spoold` serves `Diag.Dump` on TCP port `7070` and logs each dump to `dumps.log`."
P5 = "`spoold` keeps at most `max_jobs` jobs queued."
P9 = ("`spoold` serves `Diag.Dump` only on the Unix socket `admin.sock`, to a peer whose UID "
      "is in `admin_uids`, and refuses any other peer with `not_admin`.")
P11 = "`spoold` holds no more than `max_jobs` queued jobs."
P12 = "`spoold` may serve `Diag.Dump` on TCP port `7070`."
PROSE3 = prose(3, P3, status="superseded")
PROSE5 = prose(5, P5, status="superseded", area="Queue")
PROSE9 = ADR9.replace("date: 2027-02-14\n", "date: 2027-02-14\nsupersedes: 3\n").replace(
    ADR9[ADR9.index("- 9.1 "):ADR9.index("\n\n## Consequences")], P9)
PROSE11 = prose(11, P11, area="Queue", supersedes="5")
PROSE12 = prose(12, P12, status="rejected", supersedes="9")
SOUND_PROSE = [(3, PROSE3, "accept"), (5, PROSE5, "accept"), (9, PROSE9, "accept"),
               (11, PROSE11, "accept"), (12, PROSE12, "reject")]


def name(number):
    return "%04d-decision.md" % number


def in_prose(case):
    """c2 R1: True when the shared builders give `case` the prose form of their fixture: its
    class's `PROSE` is True, or a tuple that names the test."""
    flag = getattr(case, "PROSE", False)
    return flag is True or case._testMethodName in (flag or ())


class Folder(Hermetic):

    def setUp(self):
        super().setUp()
        self.tmp = tempfile.mkdtemp(prefix="d46-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.folder = os.path.join(self.tmp, "decisions")
        os.makedirs(os.path.join(self.folder, "proposed"))
        os.makedirs(os.path.join(self.folder, "archive"))

    def put(self, rel, text):
        with open(os.path.join(self.folder, rel), "w", encoding="utf-8") as handle:
            handle.write(text)

    def log(self, number, text, event="accept"):
        adrlog.append(os.path.join(self.folder, adrlog.LOG),
                      adrlog.record(event, adr.parse(text), text, "2027-03-01"))

    def build(self, entries=None):
        if in_prose(self):
            return self.build_prose(SOUND_PROSE if entries is None else entries)
        entries = SOUND if entries is None else entries
        for number, text, event in entries:
            self.put(name(number), text)
            self.log(number, text, event)
        self.put("proposed/0014-draft.md",
                 make(14, ["- 14.1 `spoold` MUST drop dumps.", "- retires 9.1"],
                      status="proposed"))
        self.put("archive/0002-old.md", make(2, ["- 2.1 `spoold` MUST log."]))

    def build_prose(self, entries=SOUND_PROSE):
        """c2 R3: `build` in prose: `SOUND_PROSE`, a draft 14 that supersedes 9, and an
        archived ADR 2 in prose."""
        for number, text, event in entries:
            self.put(name(number), text)
            self.log(number, text, event)
        self.put("proposed/0014-draft.md",
                 prose(14, "`spoold` drops dumps.", status="proposed", supersedes="9"))
        self.put("archive/0002-old.md", prose(2, "`spoold` logs."))


class Parse(Hermetic):
    """Rows 1 and 2."""

    def malformed_at(self, text, line):
        with self.assertRaises(adr.Malformed) as caught:
            adr.parse(text)
        self.assertEqual(caught.exception.line, line, str(caught.exception))

    def test_r1_the_design_adr_parses(self):
        record = adr.parse(ADR9)
        self.assertEqual(record.number, 9)
        self.assertEqual(record.title, "Diagnostics go through the admin socket")
        self.assertEqual((record.status, record.area, record.date),
                         ("accepted", "Transport", "2027-02-14"))
        self.assertEqual(record.keys["source"], "the owner's answer to question 9")
        self.assertEqual(record.keys["drawn-from"], "P1")
        self.assertEqual(list(record.sections), ["Context", "Decision", "Consequences"])
        self.assertTrue(record.sections["Context"].startswith("ADR 3 allowed"))
        self.assertEqual([op.kind for op in record.operations],
                         ["adds", "retires", "unbuilt"])
        self.assertEqual(record.adds, {"9.1": S91})
        self.assertEqual(record.removes, {"3.1": ("retires", None), "3.2": ("unbuilt", None)})

    def test_r1_a_missing_key(self):
        self.malformed_at(ADR9.replace("area: Transport\n", ""), 8)

    def test_r1_an_unknown_status(self):
        self.malformed_at(ADR9.replace("status: accepted", "status: draft"), 4)

    def test_r1_a_heading_that_differs(self):
        self.malformed_at(ADR9.replace("# ADR 9: Diagnostics", "# ADR 9: Dumps"), 10)

    def test_r1_a_missing_section(self):
        start, end = ADR9.index("## Context"), ADR9.index("## Decision")
        self.malformed_at(ADR9[:start] + ADR9[end:], 12)

    def test_r1_a_repeated_section(self):
        self.malformed_at(ADR9 + "\n## Context\nAgain.\n", 25)

    def test_r1_a_misplaced_section(self):
        text = ADR9.replace("## Context", "## Swap").replace("## Decision", "## Context")
        self.malformed_at(text.replace("## Swap", "## Decision"), 12)

    def test_r2_the_four_shapes(self):
        record = adr.parse(make(7, [
            "- 7.1 `spoold` MUST start.",
            "- 7.2 `spoold` MUST stop. (rewords 3.1)",
            "- 7.3 `spoold` MUST drain. (replaces 3.2, 5.1)",
            "",
            "- retires 4.1",
            "- retires 4.2 (unbuilt)"]))
        self.assertEqual([op.kind for op in record.operations],
                         ["adds", "rewords", "replaces", "retires", "unbuilt"])
        self.assertEqual(record.adds, {"7.1": "`spoold` MUST start.",
                                       "7.2": "`spoold` MUST stop.",
                                       "7.3": "`spoold` MUST drain."})
        self.assertEqual(record.removes, {"3.1": ("rewords", "7.2"),
                                          "3.2": ("replaces", "7.3"),
                                          "5.1": ("replaces", "7.3"),
                                          "4.1": ("retires", None),
                                          "4.2": ("unbuilt", None)})

    def test_r2_lines_that_are_no_operation(self):
        first = 14  # the first line of make()'s Decision
        # a1 R1: a decision of prose alone parses; prose beside an operation does not
        for lines, line in ((["We chose the socket.", "- 7.1 `a` MUST b."], first + 1),
                            (["- 7.1 `a` MUST b.", "- 8.1 `a` MUST c."], first + 1),
                            (["- 7.1 `a` MUST b.", "- 7.1 `a` MUST c."], first + 1)):
            with self.subTest(lines=lines):
                self.malformed_at(make(7, lines), line)


class Precise(Hermetic):
    """Row 3 (K6)."""

    def test_r3_refusals(self):
        for sentence in ("`spoold` serves dumps.",
                         "`spoold` MUST serve and MAY log.",
                         "`spoold` MUST serve dumps, verified by a probe.",
                         "`spoold` MUST serve dumps (Verified: by hand)."):
            with self.subTest(sentence=sentence):
                self.assertEqual(len(adr.precise(sentence)[0]), 1)

    def test_r3_must_not_alone_passes(self):
        self.assertEqual(adr.precise("`spoold` MUST NOT open `7070`."), ([], []))
        self.assertEqual(adr.precise("`spoold` SHOULD NOT open `7070`."), ([], []))

    def test_r3_set_aside_text_is_not_counted(self):
        self.assertEqual(adr.precise('`spoold` MUST drop `X-MAY-Retry` and the word "SHOULD".'),
                         ([], []))

    def test_r3_a_retired_term(self):
        path = os.path.join(os.environ["HOME"], "vocabulary.yaml")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('retired:\n  - phrase: "window"\n    severity: error\n'
                         '    fix: "name the concrete phase"\n')
        rules = vocab.load_vocabulary(path)
        refusals = adr.precise("`spoold` MUST close the window.", rules)[0]
        self.assertEqual(len(refusals), 1)
        self.assertIn("window", refusals[0])
        self.assertEqual(adr.precise("`spoold` MUST close `window`.", rules), ([], []))

    def test_r3_warnings(self):
        for sentence in ("Dumps MUST stay local.",
                         "`spoold` MUST rotate logs after 2027-03-01.",
                         "`spoold` MUST pass `test_dump_socket`.",
                         "`spoold` MUST pass `TestDumpSocket`.",
                         "`spoold` MUST serve dumps. It logs each one."):
            with self.subTest(sentence=sentence):
                refusals, warnings = adr.precise(sentence)
                self.assertEqual((len(refusals), len(warnings)), (0, 1), warnings)


class Digest(Hermetic):
    """Row 4."""

    def test_r4_the_status_line_is_left_out(self):
        moved = adr.with_status(ADR9, "superseded")
        self.assertEqual(moved, ADR9.replace("status: accepted", "status: superseded"))
        self.assertEqual(adr.digest(moved), adr.digest(ADR9))
        self.assertRegex(adr.digest(ADR9), r"^sha256:[0-9a-f]{64}$")

    def test_r4_any_other_change_shows(self):
        base = adr.digest(ADR9)
        for changed in (ADR9.replace("area: Transport", "area: Queue"),
                        ADR9.replace("unauthenticated", "unauthenticateD"),
                        ADR9.replace("go through the admin", "go via the admin")):
            with self.subTest(changed=changed[:120]):
                self.assertNotEqual(adr.digest(changed), base)


class Log(Folder):
    """Row 5."""
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_r5_append_then_read", "test_r5_unreadable_lines")

    def test_r5_the_design_line(self):
        event = {"source": "the owner's answer to question 9", "retires": ["3.1", "3.2"],
                 "adds": ["9.1"], "digest": "sha256:5d1c…", "date": "2027-02-14",
                 "adr": 9, "event": "accept"}
        self.assertEqual(adrlog.line(event), DESIGN_LINE)
        made = adrlog.record("accept", adr.parse(ADR9), ADR9, "2027-02-14",
                             "the owner's answer to question 9")
        self.assertEqual(adrlog.line(made),
                         DESIGN_LINE.replace("sha256:5d1c…", adr.digest(ADR9)))

    def test_r5_append_then_read(self):
        path = os.path.join(self.folder, adrlog.LOG)
        self.assertEqual(adrlog.read(path), [])
        events = [adrlog.record("accept", adr.parse(PROSE3), PROSE3, "2027-03-01"),
                  adrlog.record("reject", adr.parse(PROSE12), PROSE12, "2027-03-02", "no")]
        for event in events:
            adrlog.append(path, event)
        self.assertEqual(adrlog.read(path), events)

    def test_r5_unreadable_lines(self):
        path = os.path.join(self.folder, adrlog.LOG)
        good = adrlog.line(adrlog.record("accept", adr.parse(PROSE3), PROSE3, "2027-03-01"))
        for bad, line in (("{not json", 2), ('{"event":"import","adr":4}', 2)):
            with self.subTest(bad=bad):
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write(good + "\n" + bad + "\n")
                with self.assertRaises(adrlog.Unreadable) as caught:
                    adrlog.read(path)
                self.assertEqual(caught.exception.line, line)
                self.assertIn(":%d:" % line, str(caught.exception))


class Fold(Folder):
    """Rows 6 and 7."""

    def test_r6_the_live_view_in_any_order(self):
        self.build()
        path = os.path.join(self.folder, adrlog.LOG)
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        real = os.listdir
        rng = random.Random(46)
        for turn in range(50):
            rng.shuffle(lines)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("".join(item + "\n" for item in lines))

            def shuffled(where):
                found = real(where)
                rng.shuffle(found)
                return found
            with self.subTest(turn=turn), mock.patch.object(adrlog.os, "listdir", shuffled):
                state = adrlog.fold(self.folder)
                self.assertEqual(sorted(state.live), ["11.1", "9.1"])
                self.assertEqual(state.live["9.1"], (S91, 9, "Transport"))
                self.assertEqual({n: state.status(n) for n in (3, 5, 9, 11, 12)},
                                 {3: "superseded", 5: "superseded", 9: "accepted",
                                  11: "accepted", 12: "rejected"})
                self.assertEqual(state.removed["3.2"], ("unbuilt", None, 9))
                self.assertEqual(state.removed["5.1"], ("rewords", "11.1", 11))
                self.assertEqual(state.reworded, {"5.1": {"11.1"}})
                self.assertEqual(sorted(state.adrs), [3, 5, 9, 11, 12])

    def test_r7_citations(self):
        self.build()
        state = adrlog.fold(self.folder)
        for cited, want in (("5.1", {"11.1"}), ("5", {"11.1"}), (5, {"11.1"}),
                            ("3.1", set()), ("3", set()), ("9", {"9.1"}),
                            ("9.1", {"9.1"}), ("12", set())):
            with self.subTest(cited=cited):
                self.assertEqual(adrlog.resolve(cited, state), want)

    def test_r7_a_rewording_of_a_rewording(self):
        text = make(13, ["- 13.1 `spoold` MUST queue at most `max_jobs` jobs. (rewords 11.1)"])
        self.build(SOUND + [(13, text, "accept")])
        state = adrlog.fold(self.folder)
        self.assertEqual(adrlog.resolve("5.1", state), {"13.1"})
        self.assertEqual(adrlog.resolve("11", state), {"13.1"})


class Accept(Folder):
    """Row 8 (K2)."""

    def test_r8_the_five_refusals(self):
        self.build(SOUND[:4])
        state = adrlog.fold(self.folder)
        for text, word in (
                (ADR9, "in the log already"),
                (make(14, ["- 14.1 `spoold` MUST drain.", "- retires 14.1"]), "its own"),
                (make(14, ["- retires 3.1"]), "not in force"),
                (make(14, ["- 14.1 `spoold` drains."]), "14.1"),
                (make(14, []), "is empty")):  # a1 R3: an empty decision is prose
            with self.subTest(word=word):
                refusals = adrlog.check_accept(state, adr.parse(text))
                self.assertEqual(len(refusals), 1, refusals)
                self.assertIn(word, refusals[0])

    def test_r8_a_sound_adr(self):
        self.build(SOUND[:4])
        state = adrlog.fold(self.folder)
        text = make(14, ["- 14.1 `spoold` MUST NOT open `7070`. (replaces 9.1)"])
        self.assertEqual(adrlog.check_accept(state, adr.parse(text)), [])


class Lint(Folder):
    """Row 9 (K3)."""
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_r9_a_deleted_adr",
             "test_r9_a_misnamed_file",
             "test_r9_a_sound_folder",
             "test_r9_a_stale_status_line",
             "test_r9_an_edit_covered_by_a_second_line",
             "test_r9_an_edited_adr",
             "test_r9_proposed_outside_proposed",)

    def one(self):
        problems = adrlog.lint(self.folder)
        self.assertEqual(len(problems), 1, problems)
        return problems[0]

    def test_r9_a_sound_folder(self):
        self.build()
        self.assertEqual(adrlog.lint(self.folder), [])

    def test_r9_an_edited_adr(self):
        self.build()
        self.put(name(5), PROSE5.replace("Why 5.", "Why 5!"))
        self.assertTrue(self.one().startswith("ADR 5: "))

    def test_r9_an_edit_covered_by_a_second_line(self):
        self.build()
        edited = PROSE5.replace("Why 5.", "Why 5!")
        self.put(name(5), edited)
        self.log(5, edited)
        self.assertIn("ADR 5", self.one())

    def test_r9_a_deleted_adr(self):
        self.build()
        os.remove(os.path.join(self.folder, name(11)))
        self.assertTrue(self.one().startswith("ADR 11: "))

    def test_r9_an_unlogged_file(self):
        self.build()
        self.put(name(13), make(13, ["- 13.1 `spoold` MUST log."]))
        self.assertTrue(self.one().startswith("ADR 13: "))

    def test_r9_a_misnamed_file(self):
        self.build()
        os.rename(os.path.join(self.folder, name(5)), os.path.join(self.folder, "5-queue.md"))
        self.assertTrue(self.one().startswith("ADR 5: "))

    def test_r9_a_statement_removed_twice(self):
        self.build(SOUND + [(13, make(13, ["- 13.1 `spoold` MUST log.", "- retires 3.1"]),
                             "accept")])
        self.assertTrue(self.one().startswith("ADR 13: "))

    def test_r9_a_removal_logged_before_its_statement(self):
        self.build([SOUND[0], SOUND[3], SOUND[1], SOUND[2], SOUND[4]])
        self.assertTrue(self.one().startswith("ADR 11: "))

    def test_r9_a_number_in_the_folder_and_in_proposed(self):
        self.build()
        self.put("proposed/0009-again.md", make(9, ["- 9.1 `spoold` MUST log."], "proposed"))
        self.assertTrue(self.one().startswith("ADR 9: "))

    def test_r9_a_stale_status_line(self):
        self.build()
        self.put(name(3), adr.with_status(PROSE3, "accepted"))
        self.assertTrue(self.one().startswith("ADR 3: "))

    def test_r9_proposed_outside_proposed(self):
        self.build()
        self.put(name(11), adr.with_status(PROSE11, "proposed"))
        self.assertTrue(self.one().startswith("ADR 11: "))


# Review 1: an ADR whose area and `## Decision` sit inside its status line, behind a
# separator that `str.splitlines` breaks on and `\n` does not.
def hidden(sep, area, decision):
    return ("---\nadr: 9\ntitle: T\ndate: 2027-01-09\nstatus: accepted" + sep + "area: "
            + area + sep + "---" + sep + "# ADR 9: T" + sep + "## Context" + sep + "Why."
            + sep + "## Decision" + sep + sep.join(decision) + sep + "## Consequences" + sep
            + "What follows.\n")


class ReviewOne(Folder):
    """Fix round 1: F1 to F3 and the notes ruled in (N1 to N3, N6, N7, N9, N11)."""
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_f1_a_status_key_given_twice",
             "test_n1_an_undecodable_file",
             "test_n7_a_duplicate_json_key",)

    def malformed_at(self, text, line):
        with self.assertRaises(adr.Malformed) as caught:
            adr.parse(text)
        self.assertEqual(caught.exception.line, line, str(caught.exception))

    def path(self):
        return os.path.join(self.folder, adrlog.LOG)

    def rewrite_log(self, events):
        with open(self.path(), "w", encoding="utf-8") as handle:
            handle.write("".join(adrlog.line(event) + "\n" for event in events))

    def test_f1_a_status_line_hides_nothing(self):
        for index, sep in enumerate((" ", "\x0c", "\x85")):
            text = hidden(sep, "Transport",
                          ["- 9.1 `spoold` MUST serve `Diag.Dump` on `admin.sock`."])
            with self.subTest(sep=repr(sep)):
                self.malformed_at(text, 5)
                folder = os.path.join(self.tmp, "f%d" % index)
                os.makedirs(folder)
                with open(os.path.join(folder, name(9)), "w", encoding="utf-8") as handle:
                    handle.write(text)
                adrlog.append(os.path.join(folder, adrlog.LOG),
                              {"event": "accept", "adr": 9, "date": "2027-03-01",
                               "digest": adr.digest(text), "adds": ["9.1"], "retires": []})
                problems = adrlog.lint(folder)
                self.assertEqual(len(problems), 1, problems)
                self.assertTrue(problems[0].startswith("ADR 9: "), problems)

    def test_f1_a_status_key_given_twice(self):
        self.malformed_at(PROSE9.replace("status: accepted\n",
                                       "status: accepted\nstatus: superseded\n"), 5)
        self.assertEqual(adr.parse(PROSE9.replace("status: accepted", "status:  accepted \t"))
                         .status, "accepted")
        self.malformed_at(PROSE9.replace("status: accepted", "status: accepted\x0b"), 4)

    def test_f3_a_crlf_adr_digests_its_bytes(self):
        crlf = ADR9.replace("\n", "\r\n")
        self.assertEqual(adr.parse(crlf).adds, {"9.1": S91})
        self.assertEqual(adr.parse(crlf).title, "Diagnostics go through the admin socket")
        self.build([SOUND[0], SOUND[1], (9, crlf, "accept"), SOUND[3], SOUND[4]])
        self.assertEqual(adrlog.lint(self.folder), [])
        self.put(name(9), ADR9)
        problems = adrlog.lint(self.folder)
        self.assertEqual(len(problems), 1, problems)
        self.assertTrue(problems[0].startswith("ADR 9: "), problems)

    def test_f3_with_status_on_crlf(self):
        crlf = ADR9.replace("\n", "\r\n")
        moved = adr.with_status(crlf, "superseded")
        self.assertEqual(moved, crlf.replace("status: accepted\r\n", "status: superseded\r\n"))
        self.assertEqual(adr.digest(moved), adr.digest(crlf))

    def test_f2_line_breaks_in_a_string_round_trip(self):
        odd = "a b c\x85d\x0ce\x0bf\ng\th\\n\\\\i\x1e"
        event = adrlog.record("accept", adr.parse(ADR3), ADR3, "2027-03-01", odd)
        text = adrlog.line(event)
        self.assertEqual(text.splitlines(), [text])
        self.assertFalse([c for c in text if ord(c) < 32 or c in "\x85  "])
        for escape in ("\\u2028", "\\u2029", "\\u0085", "\\u000c", "\\u000b", "\\u000a"):
            self.assertIn(escape, text)
        adrlog.append(self.path(), event)
        adrlog.append(self.path(), event)
        self.assertEqual(adrlog.read(self.path()), [event, event])
        design = {"event": "accept", "adr": 9, "date": "2027-02-14",
                  "digest": "sha256:5d1c…", "adds": ["9.1"], "retires": ["3.1", "3.2"],
                  "source": "the owner's answer to question 9"}
        self.assertEqual(adrlog.line(design), DESIGN_LINE)

    def test_n6_a_log_line_lists_what_its_file_does(self):
        for key, value in (("retires", ["3.1"]), ("adds", []), ("adds", ["9.1", "9.2"])):
            with self.subTest(key=key, value=value):
                self.build()
                events = adrlog.read(self.path())
                events[2][key] = value
                self.rewrite_log(events)
                problems = adrlog.lint(self.folder)
                self.assertEqual(len(problems), 1, problems)
                self.assertTrue(problems[0].startswith("ADR 9: "), problems)
                self.assertIn("log.jsonl:3", problems[0])
                os.remove(self.path())

    def test_n3_a_stray_rewords_parenthetical(self):
        for lines in (["- 7.1 (rewords 5.1)"],
                      ["- 7.1 `a` MUST b. (rewords 5.1)."],
                      ["- 7.1 `a` MUST b. (Rewords 5.1)"],
                      ["- 7.1 `a` MUST b. (REPLACES 5.1)"],
                      ["- 7.1 `a` MUST b. (rewords 5.1) (replaces 3.1)"]):
            with self.subTest(lines=lines):
                self.malformed_at(make(7, lines), 14)
        self.assertEqual(adr.parse(make(7, ["- 7.1 `a` MUST b. (see 3.1)"])).adds,
                         {"7.1": "`a` MUST b. (see 3.1)"})

    def test_n7_a_duplicate_json_key(self):
        good = adrlog.line(adrlog.record("accept", adr.parse(PROSE3), PROSE3, "2027-03-01"))
        with open(self.path(), "w", encoding="utf-8") as handle:
            handle.write(good + '\n{"event":"accept","event":"reject","adr":3,'
                         '"digest":"sha256:00"}\n')
        with self.assertRaises(adrlog.Unreadable) as caught:
            adrlog.read(self.path())
        self.assertEqual(caught.exception.line, 2)

    def test_n1_an_undecodable_file(self):
        self.build()
        with open(os.path.join(self.folder, "0007-x.md"), "wb") as handle:
            handle.write(b"---\nadr: 7\ntitle: caf\xe9\n")
        problems = adrlog.lint(self.folder)
        self.assertEqual(len(problems), 1, problems)
        self.assertTrue(problems[0].startswith("ADR 7: "), problems)
        with self.assertRaises(adrlog.Unreadable) as caught:
            adrlog.fold(self.folder)
        self.assertIn("0007-x.md", str(caught.exception))

    def test_n2_a_missing_folder(self):
        missing = os.path.join(self.tmp, "absent")
        self.assertEqual(adrlog.lint(missing), [])
        state = adrlog.fold(missing)
        self.assertEqual((state.adrs, state.live, state.events), ({}, {}, []))

    def test_n9_a_number_a_file_holds(self):
        self.build(SOUND[:4])
        self.put(name(21), make(21, ["- 21.1 `spoold` MUST log."]))
        state = adrlog.fold(self.folder)
        refusals = adrlog.check_accept(state, adr.parse(make(21, ["- 21.1 `spoold` MUST drain."])))
        self.assertEqual(len(refusals), 1, refusals)
        self.assertIn("21", refusals[0])
        with self.assertRaises(KeyError):
            state.status(21)

    def test_n11_resolve_takes_str_or_int(self):
        self.build()
        state = adrlog.fold(self.folder)
        for bad in (5.1, None, b"5.1", True, ["5.1"]):
            with self.subTest(bad=bad), self.assertRaises(TypeError):
                adrlog.resolve(bad, state)
        self.assertEqual(adrlog.resolve(5, state), {"11.1"})
