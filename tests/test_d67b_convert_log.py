"""d67b (design/packets/d67b-convert-log.md): the log's `convert` line, its fold and its
lint, and what holds after a conversion. Fixture L is d65's, imported in each test; draft D2
is d67a's. No verb writes the line in this packet, so `Base.by_hand` converts as d67c's verb
will: the draft's text at the imported file's path, the draft removed, the line appended
through `adrlog.record`, then `render`. Rows r6 and r7 are the packet's."""

import json
import os
from unittest import mock

from decisions import adr, adrlog, format2
from tests.test_d64_migrate_plan import git
from tests.test_d67a_coverage_draft import D2, D2_NAME, OWN, SENTENCE1, SENTENCE2, \
    Base as D67aBase

DATE = "2026-12-09"
SOURCE = "the owner's conversion"
# ADR 9 accepted by hand with a statement it also retires, which I4 refuses
OWN_RETIRED = OWN.replace("from `spoold.conf`.\n", "from `spoold.conf`.\n"
                          "- 9.2 `spoold` MUST log each limit it reads.\n- retires 9.1\n") % ""
# D2's last statement, which a converted file that removes a statement extends
D2_TAIL = "- 2.3 `spoold` MUST drop a job older than a day, as `age_max` sets."
# A later draft, ADR 9, that rewords 2.2 as any statement
REWORDS = OWN.replace("- 9.1 `spoold` MUST read its limits from `spoold.conf`.",
                      "- 9.1 `spoold` MUST give a job at most one printer, as `spoold.conf` "
                      "sets. (rewords 2.2)") % ""
# Draft D4: 4.1 from 4.0's third sentence, two rows to the context, one dropped
D4_SENTENCES = ("The folder moved on 2026-01-05.", "Commit 3f2a9c1 holds the change.",
                "The daemon MUST keep the folder.",
                "It reads `/var/spool/spoold/jobs` at start.")
D4 = ("---\nadr: 4\ntitle: Spool folder\nstatus: proposed\narea: Build\ndate: 2026-01-06\n"
      "source: the owner\n---\n# ADR 4: Spool folder\n\n## Context\n(2026-01-06; the owner)\n\n"
      "%s %s\n\n## Decision\n"
      "- 4.1 `spoold` MUST keep its spool folder at `/var/spool/spoold/jobs`.\n\n"
      "## Consequences\n\n## Coverage\n- context: %s\n- context: %s\n- 4.1: %s\n"
      "- dropped (the path is in 4.1): %s\n" % (D4_SENTENCES[:2] + D4_SENTENCES))
# ADR 3 converted to no statement: all of 3.0 is history
D3 = ("---\nadr: 3\ntitle: Two principles\nstatus: proposed\narea: Build\ndate: 2026-01-04\n"
      "source: the owner\n---\n# ADR 3: Two principles\n\n## Context\n(2026-01-04; the owner)\n"
      "\nTwo principles held once.\n\n## Decision\n\n## Consequences\n\n## Coverage\n"
      "- context: Two principles hold.\n- context: First, a job keeps its order.\n"
      "- context: Second, a failed job is retried once, as RULE7 (2) asks.\n")


class Base(D67aBase):
    """Fixture L imported and committed, and the hand conversion."""

    def name_of(self, number):
        return next(n for n in sorted(os.listdir(self.path("decisions")))
                    if n.startswith("%04d-" % number))

    def by_hand(self, number, draft=None, change=None, render=True):
        """Convert imported ADR `number` by hand from its draft in `proposed/` (or `draft`,
        written there first); the convert line appended, as `adrlog.record` writes it, or as
        `change` makes it from that, then `render` unless `render` is false."""
        name = self.name_of(number)
        place = os.path.join("decisions", "proposed", name)
        if draft is not None:
            os.makedirs(self.path("decisions", "proposed"), exist_ok=True)
            self.write(place, draft)
        text = self.read(place).decode("utf-8")
        text = adr.with_status(text, "accepted" if adr.parse(text).adds else "superseded")
        self.write(os.path.join("decisions", name), text)
        os.remove(self.path(place))
        event = adrlog.record("convert", adr.parse(text), text, DATE, SOURCE)
        if change is not None:
            event = change(event)
        adrlog.append(self.path("decisions", adrlog.LOG), event)
        if render:
            code, out, err = self.run_cli("render")
            self.assertEqual(code, 0, out + err)
        return event

    def converted_2(self):
        self.converted_setup()
        self.write_d2()
        return self.by_hand(2)

    def append(self, event):
        adrlog.append(self.path("decisions", adrlog.LOG), event)

    def set_line(self, index, event):
        """The log's line at `index`, from 0, set to `event`."""
        lines = self.read("decisions", adrlog.LOG).decode("utf-8").splitlines()
        lines[index] = adrlog.line(event)
        with open(self.path("decisions", adrlog.LOG), "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")

    def one_problem(self):
        lines = self.check(1)
        self.assertEqual(len(lines), 1, lines)
        return lines[0]


class Log(Base):
    """R6: the line, the fold, `log` and the lint."""

    def test_r6_the_line(self):
        event = self.converted_2()
        text = self.adr_file(2)
        self.assertEqual(adrlog.line(event), (
            '{"event":"convert","adr":2,"date":"2026-12-09","digest":"%s","adds":["2.1",'
            '"2.2","2.3"],"retires":["2.0"],"source":"the owner\'s conversion"}'
            % adr.digest(text)))
        self.assertEqual(adrlog.read(self.path("decisions", adrlog.LOG))[-1], event)
        self.assertIn("status: accepted\n", text)
        self.assertFalse(os.path.exists(self.path("decisions", "proposed", D2_NAME)))
        self.check(0)

    def test_r6_the_fold_and_resolve(self):
        self.converted_2()
        state = adrlog.fold(self.path("decisions"))
        three = {"2.1", "2.2", "2.3"}
        self.assertEqual(adrlog.resolve("2.0", state), three)
        self.assertEqual(adrlog.resolve(2, state), three)
        self.assertEqual(state.removed["2.0"], ("rewords", None, 2))
        self.assertEqual(state.reworded["2.0"], three)
        self.assertEqual(state.status(2), "accepted")
        self.assertEqual(state.status(3), "imported")

    def test_r6_log_2_and_log_2_0(self):
        self.converted_2()
        convert = "2026-12-09 convert ADR 2 Three limits: adds 2.1, 2.2, 2.3; removes 2.0"
        code, out, err = self.run_cli("log", "2")
        self.assertEqual((code, err), (0, ""))
        lines = out.splitlines()
        self.assertEqual(len(lines), 2, out)
        # s4f1 R2: by date; the fixture's convert line is dated 2026-12-09, its import today
        self.assertEqual(lines, sorted(lines, key=lambda line: line[:10]))
        self.assertTrue(any(line.endswith(" import ADR 2 Three limits: adds 2.0")
                            for line in lines), out)
        self.assertIn(convert, lines)
        code, out, err = self.run_cli("log", "2.0")
        self.assertEqual((code, err), (0, ""))
        lines = out.splitlines()
        self.assertIn(" import ADR 2 Three limits: adds 2.0", lines[0])
        self.assertEqual([line for line in lines if not line.startswith("  ")][1:], [convert])
        code, out, err = self.run_cli("log", "2.1")
        self.assertEqual(out.splitlines()[0], convert)

    def test_r6_the_converted_file_edited(self):
        self.converted_2()
        self.write(os.path.join("decisions", D2_NAME),
                   self.adr_file(2).replace("## Consequences\n", "## Consequences\nMore.\n"))
        self.assertEqual(self.one_problem(),
                         "ADR 2: its file differs from the digest logged at log.jsonl:7")

    def test_r6_a_second_convert_line(self):
        event = self.converted_2()
        self.append(event)
        self.assertEqual(self.one_problem(),
                         "log.jsonl:8: a second convert line for ADR 2, whose first is line 7")

    def test_r6_a_convert_line_with_no_file_change(self):
        self.converted_setup()
        text = self.adr_file(3)
        self.append(adrlog.record("convert", adr.parse(text), text, DATE, SOURCE))
        self.assertEqual(self.one_problem(),
                         "ADR 3: log.jsonl:7 converts it, and its file still adds 3.0")

    def test_r6_a_convert_line_with_no_import_line(self):
        self.converted_setup()
        code, out, err = self.run_cli("propose", "--title", "Limits as set", "--area", "Build")
        self.assertEqual(code, 0, out + err)
        name = os.listdir(self.path("decisions", "proposed"))[0]
        self.write(os.path.join("decisions", "proposed", name), OWN % "")
        code, out, err = self.run_cli("accept", "9", "--source", "the owner")
        self.assertEqual(code, 0, out + err)
        text = self.adr_file(9)
        self.append(adrlog.record("convert", adr.parse(text), text, DATE, SOURCE))
        self.assertEqual(self.one_problem(), "log.jsonl:8: a convert line for ADR 9, and no "
                         "import line of ADR 9 comes before it")

    def test_r6_a_convert_line_that_retires_another_statement(self):
        event = self.converted_2()
        path = self.path("decisions", adrlog.LOG)
        lines = self.read("decisions", adrlog.LOG).decode("utf-8").splitlines()
        self.assertEqual(json.loads(lines[-1]), event)
        lines[-1] = adrlog.line(dict(event, retires=["1.0"]))
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
        self.assertEqual(self.one_problem(), "log.jsonl:7: the convert line of ADR 2 retires "
                         "[1.0], where a convert line retires 2.0 alone")
        state = adrlog.fold(self.path("decisions"))
        self.assertIn("1.0", state.live)

    def test_r6_i4_still_refuses_an_adr_that_retires_its_own_statement(self):
        self.converted_2()
        self.write(os.path.join("decisions", "0009-limits-as-set.md"),
                   adr.with_status(OWN_RETIRED, "accepted"))
        text = self.adr_file(9)
        self.append(adrlog.record("accept", adr.parse(text), text, DATE, SOURCE))
        self.assertEqual(self.one_problem(), "ADR 9: removes its own statement 9.1")

    def test_r6_a_malformed_convert_line_is_one_problem(self):
        self.converted_setup()
        self.append({"event": "convert", "adr": 2, "date": DATE, "adds": []})
        self.assertEqual(self.one_problem(),
                         "log.jsonl:7: a convert line needs a `sha256:` digest")

    def test_r6_a_convert_line_with_no_adds_key(self):
        # r1 B2a: the line's adds are checked as an accept line's: no key lists none
        event = self.converted_2()
        self.set_line(-1, {key: value for key, value in event.items() if key != "adds"})
        self.assertEqual(self.one_problem(), "ADR 2: log.jsonl:7 lists adds none, where its "
                         "file has adds [2.1, 2.2, 2.3]")

    def test_r6_a_converted_file_that_removes_a_statement_is_one_problem(self):
        # r1 B2b: a converted file removes nothing; record's line retires N.0 alone
        self.converted_setup()
        event = self.by_hand(2, D2.replace(D2_TAIL, D2_TAIL + " (rewords 2.0)"), render=False)
        self.assertEqual(event["retires"], ["2.0"])
        self.assertEqual(adrlog.lint(self.path("decisions")),
                         ["ADR 2: log.jsonl:7 converts it, and its file removes 2.0"])
        state = adrlog.fold(self.path("decisions"))
        self.assertEqual(state.removed["2.0"], ("rewords", None, 2))
        self.assertEqual(adrlog.resolve("2.0", state), {"2.1", "2.2", "2.3"})

    def test_r6_a_converted_file_that_replaces_another_adrs_statement(self):
        # r1 B2b: the line retires 2.0 alone, the file replaces 1.0, ADR 1 set superseded
        self.converted_setup()
        self.by_hand(2, D2.replace(D2_TAIL, D2_TAIL + " (replaces 1.0)"),
                     lambda event: dict(event, retires=["2.0"]), render=False)
        name = self.name_of(1)
        self.write(os.path.join("decisions", name),
                   adr.with_status(self.adr_file(1), "superseded"))
        self.assertEqual(adrlog.lint(self.path("decisions")),
                         ["ADR 2: log.jsonl:7 converts it, and its file removes 1.0"])
        self.assertIn("1.0", adrlog.fold(self.path("decisions")).live)

    def test_r6_a_convert_line_that_retires_2_0_twice(self):
        # r1 B2b: the line for a retires that is not ["N.0"] stays, one line
        self.converted_2()
        self.set_line(-1, dict(adrlog.read(self.path("decisions", adrlog.LOG))[-1],
                               retires=["2.0", "2.0"]))
        self.assertEqual(self.one_problem(), "log.jsonl:7: the convert line of ADR 2 retires "
                         "[2.0], where a convert line retires 2.0 alone")

    def test_r6_a_remover_of_2_2_before_the_convert_line(self):
        # r1 B3a: the line that must come before a remover of 2.2 is ADR 2's convert line
        self.converted_2()
        code, out, err = self.run_cli("propose", "--title", "Limits as set", "--area", "Build")
        self.assertEqual(code, 0, out + err)
        name = os.listdir(self.path("decisions", "proposed"))[0]
        self.write(os.path.join("decisions", "proposed", name), REWORDS)
        code, out, err = self.run_cli("accept", "9", "--source", "the owner")
        self.assertEqual(code, 0, out + err)
        events = adrlog.read(self.path("decisions", adrlog.LOG))
        self.assertEqual([e["event"] for e in events[6:]], ["convert", "accept"])
        self.set_line(6, events[7])
        self.set_line(7, events[6])
        self.assertEqual(self.one_problem(), "ADR 9: its line log.jsonl:7 comes before ADR 2's "
                         "convert line log.jsonl:8, yet it removes 2.2")

    def test_r6_a_convert_line_of_adr_6_imported_with_no_statement(self):
        # r1 B3b: only an ADR whose import line adds N.0 alone converts
        self.converted_setup()
        text = self.adr_file(6)
        self.assertEqual(dict(adr.parse(text).adds), {})
        self.append(adrlog.record("convert", adr.parse(text), text, DATE, SOURCE))
        self.assertEqual(self.one_problem(), "log.jsonl:7: a convert line for ADR 6, whose "
                         "import line log.jsonl:6 adds none, not 6.0 alone")
        state = adrlog.fold(self.path("decisions"))
        self.assertEqual((state.converted, state.removed), ({}, {}))
        code, out, err = self.run_cli("log", "6.0")
        self.assertEqual(code, 2, out + err)
        self.assertIn("no ADR in", err)

    def test_r6_a_converted_adrs_import_line_that_adds_more_or_none(self):
        # r1 B3b: one line names the convert line and its import line; no removal of 2.0
        self.converted_2()
        imported = adrlog.read(self.path("decisions", adrlog.LOG))[2]
        self.assertEqual((imported["event"], imported["adr"]), ("import", 2))
        for adds, said in ((["2.0", "7.7"], "[2.0, 7.7]"), ([], "none")):
            self.set_line(2, dict(imported, adds=adds))
            self.assertEqual(self.one_problem(), "log.jsonl:7: a convert line for ADR 2, whose "
                             "import line log.jsonl:3 adds %s, not 2.0 alone" % said)
            state = adrlog.fold(self.path("decisions"))
            self.assertEqual(state.converted, {})
            self.assertNotIn("2.0", state.removed)
            code, out, err = self.run_cli("log", "2.0")
            self.assertEqual(code, 2, out + err)

    def test_r6_record_refuses_an_unknown_event(self):
        with self.assertRaises(ValueError) as caught:
            adrlog.record("renumber", None, "", DATE)
        self.assertIn("accept, reject, import, convert", str(caught.exception))


class After(Base):
    """R7: what holds after a conversion."""

    def test_r7_show_and_show_full(self):
        self.converted_2()
        code, out, err = self.run_cli("show", "2")
        self.assertEqual((code, err), (0, ""))
        lines = out.splitlines()
        self.assertEqual(lines[0], "ADR 2: Three limits (Build; accepted)")
        self.assertEqual([line.split(" ")[0] for line in lines[1:]], ["2.1", "2.2", "2.3"])
        code, out, err = self.run_cli("show", "2", "--full")
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.startswith("\n".join(lines) + "\n"), out)
        rows = "- 2.1 to 2.3: %s\n- dropped (restates the settings file): %s\n" % (
            SENTENCE1, SENTENCE2)
        self.assertTrue(out.endswith("## Consequences\n\n\n## Coverage\n" + rows), out)
        code, out, err = self.run_cli("show", "3", "--full")
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("## Coverage", out)

    def test_r7_the_live_view_the_block_and_the_count(self):
        self.converted_2()
        view = self.read("DECISIONS.md").decode("utf-8")
        build = view.split("### Build\n")[1]
        self.assertTrue(build.startswith("- 2.1 `spoold` MUST queue at most ten jobs"), build)
        self.assertNotIn("- 2.0", view)
        block = self.read("CLAUDE.md").decode("utf-8")
        self.assertIn("- 2 Three limits (Build)\n", block)
        self.assertNotIn("2.0", block)
        code, out, err = self.run_cli("render", "--lint")
        self.assertEqual(code, 0, out + err)
        self.assertIn("render: 3 imported ADRs are not converted: 1, 3, 4\n", out)

    def test_r7_a_later_draft_rewords_2_2(self):
        self.converted_2()
        code, out, err = self.run_cli("propose", "--title", "Limits as set", "--area", "Build")
        self.assertEqual(code, 0, out + err)
        name = os.listdir(self.path("decisions", "proposed"))[0]
        self.write(os.path.join("decisions", "proposed", name), REWORDS)
        code, out, err = self.run_cli("accept", "9", "--source", "the owner")
        self.assertEqual(code, 0, out + err)
        self.check(0)
        state = adrlog.fold(self.path("decisions"))
        self.assertEqual(adrlog.resolve("2.0", state), {"2.1", "9.1", "2.3"})
        self.assertEqual(adrlog.resolve(2, state), {"2.1", "9.1", "2.3"})

    def test_r7_convert_2_draft_again(self):
        self.converted_2()
        said = self.refused("convert", "2", "--draft")
        self.assertIn("ADR 2 is accepted, and only an imported ADR converts", said)

    def test_r7_d4_and_an_adr_converted_to_no_statement(self):
        self.converted_setup()
        event = self.by_hand(4, D4)
        self.assertEqual((event["adds"], event["retires"]), (["4.1"], ["4.0"]))
        event = self.by_hand(3, D3)
        self.assertEqual((event["adds"], event["retires"]), ([], ["3.0"]))
        self.check(0)
        state = adrlog.fold(self.path("decisions"))
        self.assertIn("4.1", state.live)
        self.assertEqual(adrlog.resolve("4.0", state), {"4.1"})
        self.assertEqual((state.status(3), state.status(4)), ("superseded", "accepted"))
        self.assertIn("status: superseded\n", self.adr_file(3))
        self.assertEqual(adrlog.resolve("3.0", state), set())
        self.assertNotIn("- 3.", self.read("DECISIONS.md").decode("utf-8"))
        self.assertNotIn("- 3 Two principles", self.read("CLAUDE.md").decode("utf-8"))
        code, out, err = self.run_cli("render", "--lint")
        self.assertIn("render: 2 imported ADRs are not converted: 1, 2\n", out)

    def test_r7_show_full_prints_no_coverage_of_an_adr_not_converted(self):
        # r1 B1: a draft or a rejected ADR that holds the section prints as at the pin
        self.converted_setup()
        code, out, err = self.run_cli("propose", "--title", "Limits as set", "--area", "Build")
        self.assertEqual(code, 0, out + err)
        name = os.listdir(self.path("decisions", "proposed"))[0]
        self.write(os.path.join("decisions", "proposed", name),
                   OWN % "\n## Coverage\n- 9.1: The limits move to a file.\n")
        tail = "\n## Context\nThe limits move to a file.\n\n## Consequences\n\n"
        for status in ("proposed",):
            code, out, err = self.run_cli("show", "9", "--full")
            self.assertEqual((code, err), (0, ""))
            self.assertTrue(out.startswith("ADR 9: Limits as set (Build; %s)\n" % status), out)
            self.assertTrue(out.endswith(tail), out)
        # s4f2 R7: `reject` refuses the draft as `accept` does
        code, out, err = self.run_cli("reject", "9", "--reason", "not wanted")
        self.assertEqual(code, 2, out + err)
        self.assertIn("holds a `## Coverage` section", " ".join((out + err).split()))
        # s4f2 review r1 N4: an ADR rejected before R7, the section in it, prints no coverage
        with mock.patch.object(format2, "_holds_coverage", return_value=False):
            code, out, err = self.run_cli("reject", "9", "--reason", "not wanted")
        self.assertEqual(code, 0, out + err)
        self.assertIn("## Coverage", self.adr_file(9))
        code, out, err = self.run_cli("show", "9", "--full")
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.startswith("ADR 9: Limits as set (Build; rejected)\n"), out)
        self.assertTrue(out.endswith(tail), out)
        self.assertNotIn("Coverage", out)

    def test_r7_a_milestone_opened_before_the_conversion_owes_nothing(self):
        self.converted_setup()
        os.makedirs(self.path("features"))
        self.write("features/limits.feature", "@milestone-1 @milestone-2\nFeature: Limits\n\n"
                   "  Scenario: A job waits\n    Then the job waits\n")
        git(self.repo, "add", "features")
        git(self.repo, "commit", "-q", "-m", "features")
        for argv in (("open", "1", "--title", "First"),
                     ("accept", "1", "--source", SOURCE, "--no-results"),
                     ("open", "2", "--title", "Second")):
            code, out, err = self.run_cli("milestone", *argv)
            self.assertEqual(code, 0, (argv, out, err))
        git(self.repo, "add", "decisions")
        git(self.repo, "commit", "-q", "-m", "milestones")
        self.write_d2()
        self.by_hand(2)
        self.assertEqual(adrlog.fold(self.path("decisions")).removed["2.0"][0], "rewords")
        # `milestone accept` has no --preview at the pin: the view of milestone 2 lists
        # what it owes, and the acceptance refuses an owed reversal with no reversing test
        code, out, err = self.run_cli("milestone", "open", "2")
        self.assertEqual((code, err), (0, ""), out)
        self.assertNotIn("removed since", out)
        self.assertNotIn("2.0", out)
        code, out, err = self.run_cli("milestone", "open", "2", "--skeleton")
        self.assertEqual((code, err), (0, ""), out)
        self.assertNotIn("2.0", out)
        code, out, err = self.run_cli("milestone", "accept", "2", "--source", SOURCE,
                                      "--no-results")
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("2.0", out + err)
