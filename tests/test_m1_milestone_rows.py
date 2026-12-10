"""m1 (design/packets/m1-milestone-rows.md): a milestone's view across a conversion, and the
S4 rows of `milestone`. R1 uses fixture L, d65's, imported, and draft D2, d67a's, converted
by hand as d67b's `Base.by_hand` does; R2 to R5 use d63's fixture D. The project is the
made-up print daemon `spoold`. Classes R1 to R5 are the packet's rulings."""

import os

from decisions import adrlog
from tests.test_d45_format_guard import snapshot
from tests.test_d63_milestone_accept import DIAG, EXTRA, Base as D63Base
from tests.test_d64_migrate_plan import git
from tests.test_d67a_coverage_draft import SENTENCE2
from tests.test_d67b_convert_log import D2, D3, Base as D67bBase

SOURCE = "the owner"
# D2 with a statement that rewrites no sentence of 2.0
S24 = "`spoold` MUST log each job it drops."
D2_NEW = D2.replace("as `age_max` sets.\n\n", "as `age_max` sets.\n- 2.4 %s\n\n" % S24, 1)
LIMITS = ("@milestone-1 @milestone-2 @milestone-3\nFeature: Limits\n\n"
          "  Scenario: A job waits\n    Then the job waits\n")
REVERSAL = ("\n  @reverses-adr-2.0\n  Scenario: The settings file is not restated\n"
            "    Then nothing restates it\n")
ADDED = "2.4   uncited"
DROPPED = "2.0   dropped by ADR 2's conversion; no reversing test"


class R1(D67bBase):
    """R1 (n261): before N's convert line a milestone's view holds N.0, rebuilt from the
    coverage rows."""

    def milestone(self, *argv, code=0):
        said = self.run_cli("milestone", *argv)
        self.assertEqual(said[0], code, (argv,) + said)
        return said

    def log_of(self, number):
        code, out, err = self.run_cli("log", "--milestone", str(number))
        self.assertEqual((code, err), (0, ""), out)
        return out

    def commit(self, *rels):
        git(self.repo, "add", *rels)
        git(self.repo, "commit", "-q", "-m", "fixture")

    def first(self):
        """Fixture L imported, milestone 1 opened and accepted on `features/limits.feature`."""
        self.converted_setup()
        os.makedirs(self.path("features"))
        self.write("features/limits.feature", LIMITS)
        self.commit("features")
        self.milestone("open", "1", "--title", "First")
        self.milestone("accept", "1", "--source", SOURCE, "--no-results")
        self.commit("decisions")

    def convert(self):
        """ADR 2 converted to 2.1 to 2.4, 2.4 from no sentence of 2.0; ADR 3 to none."""
        self.by_hand(2, D2_NEW)
        self.by_hand(3, D3)
        self.commit("decisions", "DECISIONS.md", "CLAUDE.md")

    def test_r1_log_milestone_is_the_same_after_a_conversion(self):
        self.first()
        before = self.log_of(1)
        for ident in ("1.0", "2.0", "3.0", "4.0"):
            self.assertIn("%s   in force\n" % ident, before)
        self.convert()
        self.assertEqual(self.log_of(1), before)

    def test_r1_the_first_milestone_opened_after_owes_new_and_dropped(self):
        self.first()
        self.convert()
        out = self.milestone("open", "2", "--title", "Second")[1]
        lines = out.splitlines()
        self.assertEqual(lines[1:5], ["added since milestone 1's acceptance:", ADDED,
                                      "removed since milestone 1's acceptance:", DROPPED])
        for ident in ("2.1", "2.2", "2.3", "3.0"):
            self.assertNotIn(ident, out)
        self.assertEqual(self.milestone("open", "2")[1], "\n".join(lines[:5]) + "\n"
                         + "".join(line + "\n" for line in lines[5:]
                                   if not line.startswith("gate")))
        skeleton = self.milestone("open", "2", "--skeleton")[1].splitlines()
        self.assertEqual(skeleton[2:], ["", "  @adr-2.4", "  Rule: 2.4 " + S24, "",
                                        "  @reverses-adr-2.0",
                                        "  Rule: 2.0 no longer holds: " + SENTENCE2])
        self.commit("decisions")
        said = self.milestone("accept", "2", "--source", SOURCE, "--no-results", code=2)
        self.assertIn("milestone accept: 2.0 dropped by ADR 2's conversion; no reversing test "
                      "passed\n", said[2])
        self.write("features/limits.feature", LIMITS + REVERSAL)
        self.commit("features")
        out = self.milestone("open", "2")[1]
        self.assertIn("2.0   dropped by ADR 2's conversion; reversed by "
                      "features/limits.feature:8\n", out)
        self.milestone("accept", "2", "--source", SOURCE, "--no-results")

    def test_r1_a_milestone_opened_before_owes_nothing_and_the_next_owes_it(self):
        self.first()
        self.milestone("open", "2", "--title", "Second")
        self.commit("decisions")
        self.convert()
        out = self.milestone("open", "2")[1]
        self.assertNotIn("since", out)
        self.milestone("accept", "2", "--source", SOURCE, "--no-results")
        self.milestone("open", "3", "--title", "Third")
        out = self.milestone("open", "3")[1].splitlines()
        self.assertEqual(out[1:5], ["added since milestone 2's acceptance:", ADDED,
                                    "removed since milestone 2's acceptance:", DROPPED])
        log = self.log_of(2)
        self.assertIn("2.4   in force\n", log)
        self.assertNotIn("2.0", log)


    def test_r1_n2_a_milestone_accepted_after_the_conversion_delivers_it(self):
        """r1 N2: milestone 1, opened before the conversion and accepted after it, owes and
        delivers the converted statements; milestone 2 owes none of them."""
        self.converted_setup()
        os.makedirs(self.path("features"))
        self.write("features/limits.feature", LIMITS)
        self.commit("features")
        self.milestone("open", "1", "--title", "First")
        self.commit("decisions")
        self.convert()
        out = self.milestone("open", "1")[1]
        self.assertIn("added since the log's start:\n", out)
        for ident in ("2.1", "2.2", "2.3", "2.4"):
            self.assertIn(ident, out)
        self.milestone("accept", "1", "--source", SOURCE, "--no-results")
        self.assertIn("2.4   in force\n", self.log_of(1))
        out = self.milestone("open", "2", "--title", "Second")[1]
        self.assertNotIn("since", out)
        self.assertNotIn("2.0", out)
        self.assertNotIn("2.4", out)
        self.commit("decisions")
        self.milestone("accept", "2", "--source", SOURCE, "--no-results")

class R2(D63Base):
    """R2 (n243): `--manual` counts a `@manual` test that no report shows failed;
    `--no-results` alone counts none."""

    def test_r2_manual_counts_no_failed_manual_test(self):
        self.build_d()
        self.edit(DIAG, "  @adr-9.1\n", "  @adr-9.1 @manual\n")
        self.assertEqual(self.reasons("--results", self.report((15,), (7,)), "--manual",
                                      "an operator"),
                         ["features/diag.feature:7 did not pass"])

    def test_r2_no_results_alone_counts_no_manual_test(self):
        self.build_d()
        self.edit(DIAG, "  @adr-9.1\n", "  @adr-9.1 @manual\n")
        self.assertEqual(self.reasons("--no-results"),
                         ["features/diag.feature:7 is @manual, and --manual names who "
                          "checked it"])

    def test_r2_no_results_with_manual_counts_it(self):
        self.build_d()
        self.edit(DIAG, "  @adr-9.1\n", "  @adr-9.1 @manual\n")
        event = self.accepted("--no-results", "--manual", "an operator")
        self.assertEqual(event["manual"], "an operator")


class R3(D63Base):
    """R3 (n244): `log --milestone M` on a log that accepts M twice."""

    def test_r3_a_milestone_accepted_twice(self):
        self.build_d()
        event = self.accepted("--no-results")
        adrlog.append(self.log, dict(event, date="2027-04-01"))
        code, out, err = self.run_cli("render", "--check")
        said = [line for line in (out + err).splitlines() if "accepted again" in line]
        self.assertEqual(len(said), 1, out + err)
        line = said[0][said[0].index(adrlog.LOG):]
        self.assertEqual(self.run_cli("log", "--milestone", "2"), (1, "", "log: %s\n" % line))
        self.assertEqual(self.run_cli("log", "--milestone", "1")[0], 0)


class R4(D63Base):
    """R4 (n245): the refusals before the lock end with `nothing written`; row 7's test reads
    what the module calls."""

    def refusal(self, *argv):
        before = snapshot(self.tmp)
        code, out, err = self.accepting(*argv)
        self.assertEqual((code, out), (2, ""), err)
        self.assertEqual(snapshot(self.tmp), before)
        said = err.strip().splitlines()[-1].strip()
        self.assertTrue(said.startswith("milestone accept: "), err)
        self.assertTrue(said.endswith("; nothing written"), err)
        self.assertEqual(said.count("nothing written"), 1, err)
        return said

    def test_r4_settings(self):
        self.build_d()
        self.front("features: features, features")
        self.assertIn("names features twice", self.refusal("--no-results"))

    def test_r4_read_tests(self):
        self.build_d()
        self.front("features: nowhere")
        self.assertIn("which is not a folder", self.refusal("--no-results"))

    def test_r4_cucumber_read(self):
        self.build_d()
        bad = os.path.join(self.tmp, "bad.json")
        with open(bad, "w", encoding="utf-8") as handle:
            handle.write("{")
        self.assertIn("not JSON", self.refusal("--results", bad))

    def test_r4_row_7_reads_what_the_module_calls(self):
        from decisions import milestone
        from tests.test_d63_milestone_accept import process_reaches
        with open(milestone.__file__, encoding="utf-8") as handle:
            source = handle.read()
        self.assertEqual(process_reaches(source), [])
        for call in ("common.subprocess.run(['true'])", "os.system('true')",
                     "common.os.posix_spawn('true', ['true'], {})", "os.execv('x', ['x'])",
                     "common.subprocess.TimeoutExpired.run()", "subprocess.Popen(['x'])"):
            self.assertEqual(len(process_reaches(source + "\n\ndef _x():\n    %s\n" % call)),
                             1, call)
        self.assertEqual(process_reaches(source + "\nimport subprocess\n"), ["subprocess"])


    def test_r4_n5_row_7_counts_a_relative_import(self):
        """r1 N5: a relative import of a module that starts a process is counted, with no
        error."""
        from tests.test_d63_milestone_accept import process_reaches
        self.assertEqual(process_reaches("from . import subprocess\n"), [".subprocess"])
        self.assertEqual(process_reaches("from .. import pty, common\n"), ["..pty"])
        self.assertEqual(process_reaches("from .common import subprocess\n"),
                         [".common.subprocess"])
        self.assertEqual(process_reaches("from . import common\n"), [])

class R5(D63Base):
    """R5 (n246): a `.feature` file below a submodule, asked of the submodule's own repo."""

    def submodule(self, *files):
        lib = os.path.join(self.tmp, "lib")
        os.makedirs(lib)
        for name, text in (("sub.feature", EXTRA),) + files:
            with open(os.path.join(lib, name), "w", encoding="utf-8") as handle:
                handle.write(text)
        git(lib, "init", "-q", "-b", "main")
        git(lib, "add", ".")
        git(lib, "-c", "user.name=t", "-c", "user.email=t", "commit", "-q", "-m", "lib")
        git(self.repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", lib,
            "features/lib")
        self.committed()
        return os.path.join(self.repo, "features", "lib")

    def test_r5_a_submodule_changed_in_another_file(self):
        self.build_d()
        lib = self.submodule(("notes.txt", "notes\n"))
        with open(os.path.join(lib, "notes.txt"), "a", encoding="utf-8") as handle:
            handle.write("more\n")
        self.accepted("--no-results")

    def test_r5_a_submodule_whose_last_feature_is_deleted(self):
        for how in ("working tree", "git rm"):
            with self.subTest(how=how):
                self.build_d()
                lib = self.submodule()
                if how == "git rm":
                    git(lib, "rm", "-q", "sub.feature")
                else:
                    os.remove(os.path.join(lib, "sub.feature"))
                self.assertEqual(self.reasons("--no-results"),
                                 ["features/lib/sub.feature is deleted"])

    def test_r5_a_submodule_at_another_commit(self):
        self.build_d()
        lib = self.submodule()
        with open(os.path.join(lib, "sub.feature"), "a", encoding="utf-8") as handle:
            handle.write("    And one more step\n")
        git(lib, "-c", "user.name=t", "-c", "user.email=t", "commit", "-q", "-a", "-m", "more")
        self.assertEqual(self.reasons("--no-results"), ["features/lib/sub.feature is modified"])

    def commit_in(self, lib, message):
        git(lib, "-c", "user.name=t", "-c", "user.email=t", "commit", "-q", "-a", "-m", message)

    def test_r5_b1_a_submodule_moved_by_another_file(self):
        """r1 B1: a submodule moved to a commit that changes `notes.txt` alone reads no
        `.feature` file below it modified."""
        self.build_d()
        lib = self.submodule(("notes.txt", "notes\n"))
        with open(os.path.join(lib, "notes.txt"), "a", encoding="utf-8") as handle:
            handle.write("more\n")
        self.commit_in(lib, "notes")
        self.assertEqual(git(lib, "status", "--porcelain") or "", "")
        self.accepted("--no-results")

    def test_r5_b1_a_moved_submodule_adds_or_deletes_a_feature(self):
        """r1 B1: a file that differs between the recorded commit and the submodule's
        working tree is read: one the new commit adds is modified, one it deletes is
        deleted."""
        for how in ("adds", "deletes"):
            with self.subTest(how=how):
                self.build_d()
                lib = self.submodule(("notes.txt", "notes\n"))
                if how == "adds":
                    with open(os.path.join(lib, "new.feature"), "w",
                              encoding="utf-8") as handle:
                        handle.write(EXTRA.replace("Feature: ", "Feature: New ", 1))
                    git(lib, "add", "new.feature")
                    want = ["features/lib/new.feature is modified"]
                else:
                    git(lib, "rm", "-q", "sub.feature")
                    want = ["features/lib/sub.feature is deleted"]
                self.commit_in(lib, how)
                self.assertEqual(self.reasons("--no-results"), want)
