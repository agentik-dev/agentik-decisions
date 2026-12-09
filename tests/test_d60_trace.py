"""d60 (design/packets/d60-trace.md): `trace`, the view of which statements a `.feature`
test cites. The fixture is a temp git repo made by `init --format 2`, with accepted ADRs 3
(3.1, 3.2), 4 (4.1, `proof: none`) and the design's 9 (9.1; retires 3.1; retires 3.2
unbuilt), the design's `features/diag.feature` and a `features/dumps.feature` whose
scenario at line 4 cites 3.1. The project is the made-up print daemon `spoold`. Rows r1 to
r6 are the packet's."""

import ast
import io
import os
import subprocess
import tempfile
import unittest

import decisions
from decisions import adr, adrlog, gherkin, trace
from decisions.common import Refusal
from tests.hermetic import Hermetic
from tests.test_d45_format_guard import snapshot
from tests.test_d46_adr_log import S91, make

ADR3 = make(3, ["- 3.1 `spoold` MUST serve `Diag.Dump` on TCP port `7070`.",
                "- 3.2 `spoold` SHOULD log each dump to `dumps.log`."], title="Dumps over TCP")
ADR4 = make(4, ["- 4.1 Only the owner MAY push a release tag of `spoold`."], area="Release",
            title="Who tags a release").replace("\ndate:", "\nproof: none\ndate:", 1)
ADR9 = make(9, ["- 9.1 " + S91, "- retires 3.1", "- retires 3.2 (unbuilt)"],
            title="Diagnostics go through the admin socket")
ADR5 = make(5, ["- 5.1 `spoold` MUST keep at most `max_jobs` jobs queued."], area="Queue")
ADR11 = make(11, ["- 11.1 `spoold` MUST hold no more than `max_jobs` queued jobs. "
                  "(rewords 5.1)"], area="Queue")
DIAG = """@milestone-2
Feature: Diagnostics for operators

  @adr-9.1
  Rule: Only an administrator's UID reads a job dump

    Scenario: A UID outside the list is refused
      Given spoold runs with admin_uids holding 501
      When UID 502 requests Diag.Dump on admin.sock
      Then the reply is the error "not_admin"

  @adr-9 @reverses-adr-3.1
  Rule: No TCP listener serves diagnostics

    Scenario: A configuration that names the old listener
      When spoold loads a configuration holding debug_listen
      Then it exits 2 and names the key
"""
DUMPS = """Feature: Job dumps

  @adr-3.1
  Scenario: A dump over TCP
    When a client connects to port 7070
    Then it reads the dump
"""
# R3: an outline whose two tables cite 4.1 from the feature and 9.1 from the outline
OUTLINE = """@adr-4
Feature: Release tags

  @adr-9.1
  Scenario Outline: A tag pushed by <who>
    When <who> pushes a tag
    Then the push is <result>

    Examples: owners
      | who   | result   |
      | owner | accepted |

    Examples: others
      | who   | result   |
      | guest | refused  |
"""
# R5: one test per problem of a tag
BAD = """Feature: Faults

  @adr-x
  Scenario: A malformed citation
    Then nothing

  @adr-12
  Scenario: An ADR never accepted
    Then nothing

  @reverses-adr-9.1
  Scenario: A reversal of a statement in force
    Then nothing

  @adr-9.4 @milestone-x
  Scenario: A statement never added
    Then nothing

  @reverses-adr-9
  Scenario: A reversal of an ADR in force
    Then nothing
"""
# ADR 9's digest computed with adr.py at f1322e8
PIN_DIGEST_9 = "sha256:6073890f9aee9c410e6ad8da245297f19eb4408290273e9ffa091649314326cb"
OUTPUT = ("9.1   cited   features/diag.feature:7, :15\n"
          "no proof expected:\n"
          "4.1   uncited\n"
          "3.1   retired by ADR 9; reversed by features/diag.feature:15\n"
          "stale: features/dumps.feature:4 cites 3.1\n")


def opened(repo, *numbers):
    """d62 R7: the open line of each milestone of `numbers` appended to the fixture's log,
    so that `trace --lint` reads a tag of it as naming a milestone the log opens."""
    for number in numbers:
        adrlog.append(os.path.join(repo, "decisions", adrlog.LOG),
                      {"event": "milestone-open", "milestone": number, "date": "2027-03-01",
                       "title": "Milestone %d" % number})


class Base(Hermetic):

    def setUp(self):
        super().setUp()
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="decisions-d60-"))
        self.addCleanup(subprocess.run, ["rm", "-rf", self.tmp])
        self.addCleanup(os.chdir, os.getcwd())

    def write(self, rel, text):
        path = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)

    def read(self, rel):
        with open(os.path.join(self.repo, rel), encoding="utf-8", newline="") as handle:
            return handle.read()

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        code = decisions.main(["--no-input"] + list(argv), out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def ok(self, *argv):
        code, out, err = self.run_cli(*argv)
        self.assertEqual(code, 0, out + err)
        return out

    def refused(self, *argv):
        before = snapshot(self.repo)
        code, out, err = self.run_cli(*argv)
        self.assertEqual(code, 2, out + err)
        self.assertEqual(snapshot(self.repo), before)
        return " ".join((out + err).split())

    def fixture(self, adrs=((3, ADR3), (4, ADR4), (9, ADR9)), features=True):
        self.repo = os.path.join(self.tmp, "spoold")
        os.makedirs(self.repo)
        subprocess.run(["git", "-C", self.repo, "init", "-q", "-b", "main"], check=True)
        os.chdir(self.repo)
        self.ok("init", "--format", "2")
        for number, text in adrs:
            self.accept(number, text)
        if features:
            self.write("features/diag.feature", DIAG)
            self.write("features/dumps.feature", DUMPS)

    def accept(self, number, text):
        self.write("decisions/%04d-decision.md" % number, text)
        adrlog.append(os.path.join(self.repo, "decisions", adrlog.LOG),
                      adrlog.record("accept", adr.parse(text), text, "2027-03-01"))

    def front(self, *lines):
        """The ledger's front matter with `lines` after `format: 2`."""
        text = self.read("DECISIONS.md")
        self.write("DECISIONS.md", text.replace("format: 2\n", "format: 2\n%s\n"
                                                % "\n".join(lines), 1))


class Settings(Base):
    """Row 1."""

    def base(self):
        self.fixture(features=False)
        return self.repo

    def test_r1_defaults(self):
        base = self.base()
        found = trace.settings(self.read("DECISIONS.md"), base)
        self.assertEqual(found.folders, ((os.path.join(base, "features"), False),))
        self.assertEqual(found.tags, {"adr": "adr", "reverses": "reverses-adr",
                                      "milestone": "milestone", "pending": "pending",
                                      "manual": "manual"})

    def test_r1_two_folders(self):
        base = self.base()
        self.front("features: tests/features, more")
        found = trace.settings(self.read("DECISIONS.md"), base)
        self.assertEqual(found.folders, ((os.path.join(base, "tests/features"), True),
                                         (os.path.join(base, "more"), True)))

    def test_r1_refusals_name_the_key(self):
        cases = (("tag-adr: Adr", "tag-adr"), ("features:", "features"),
                 ("features: a,b", "features"), ("features: /abs", "features"),
                 ("features: features, features", "features"),
                 ("features: a/b, more, ./a//b/", "features"),
                 ("tag-pending: hold\ntag-manual: hold", "tag-pending and tag-manual"),
                 ("tag-milestone: adr", "tag-adr and tag-milestone"),
                 ("tag-pending: adr-3", "tag-adr and tag-pending"),
                 ("tag-manual: milestone-x", "tag-milestone and tag-manual"),
                 ("tag-adr: d\ntag-manual: d-gone-1", "tag-adr and tag-manual"),
                 ("tag-pending: reverses-adr", "tag-reverses and tag-pending"))
        for line, key in cases:
            with self.subTest(line=line):
                self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="decisions-d60-"))
                self.addCleanup(subprocess.run, ["rm", "-rf", self.tmp])
                self.base()
                self.front(line)
                with self.assertRaises(Refusal) as caught:
                    trace.settings(self.read("DECISIONS.md"), self.repo)
                self.assertIn("the key%s %s " % ("s" if " and " in key else "", key),
                              str(caught.exception))
                self.assertIn(key, self.refused("trace"))

    def test_r1_a_named_folder_that_is_absent_is_refused(self):
        self.base()
        self.front("features: tests/features")
        self.assertIn("the key features names tests/features, which is not a folder",
                      self.refused("trace"))

    def test_r1_an_absent_default_folder_prints_nothing(self):
        self.base()
        self.assertFalse(os.path.exists(os.path.join(self.repo, "features")))
        self.assertEqual(self.run_cli("trace"), (0, (
            "9.1   uncited\n"
            "no proof expected:\n"
            "4.1   uncited\n"
            "3.1   retired by ADR 9; no reversing test\n"), ""))


class Statements(Base):
    """Rows 1 and 2, through the verb."""

    def test_r3_the_fixture(self):
        self.fixture()
        code, out, err = self.run_cli("trace")
        self.assertEqual((code, out, err), (0, OUTPUT, ""))

    def test_r1_defaults_read_features_alone(self):
        self.fixture()
        self.write("tests/other.feature", DUMPS.replace("@adr-3.1", "@adr-4.1"))
        self.assertEqual(self.ok("trace"), OUTPUT)

    def test_r1_two_folders_are_read(self):
        self.fixture(features=False)
        self.front("features: tests/features, more")
        self.write("tests/features/diag.feature", DIAG)
        self.write("more/dumps.feature", DUMPS)
        self.assertEqual(self.ok("trace"), OUTPUT.replace(
            "features/diag", "tests/features/diag").replace("features/dumps", "more/dumps"))

    def test_r1_a_renamed_citing_tag(self):
        self.fixture()
        self.front("tag-adr: decision")
        self.write("features/diag.feature", DIAG.replace("@adr-9.1", "@decision-9.1"))
        self.assertEqual(self.ok("trace"), (
            "9.1   cited   features/diag.feature:7\n"
            "no proof expected:\n"
            "4.1   uncited\n"
            "3.1   retired by ADR 9; reversed by features/diag.feature:15\n"))

    def test_r3_all_pending_reads_pending(self):
        self.fixture()
        self.write("features/diag.feature", DIAG.replace("@milestone-2", "@milestone-2 @pending"))
        self.assertEqual(self.ok("trace").splitlines()[0],
                         "9.1   pending   features/diag.feature:7, :15")
        self.write("features/diag.feature", DIAG.replace("@adr-9.1", "@adr-9.1 @pending"))
        self.assertEqual(self.ok("trace").splitlines()[0],
                         "9.1   cited   features/diag.feature:7, :15")

    def test_r3_a_table_cites_with_its_outline_and_feature(self):
        self.fixture()
        self.write("features/release.feature", OUTLINE)
        self.assertEqual(self.ok("trace").splitlines()[:2], [
            "4.1   cited   features/release.feature:9, :13",
            "9.1   cited   features/diag.feature:7, :15, features/release.feature:9, :13"])

    def test_r3_a_reworded_statement(self):
        self.fixture(adrs=((3, ADR3), (4, ADR4), (5, ADR5), (9, ADR9), (11, ADR11)))
        self.write("features/queue.feature", "Feature: Queue\n\n  @adr-5.1\n"
                   "  Scenario: A full queue\n    Then it refuses\n")
        self.assertEqual(self.ok("trace"), (
            "9.1   cited   features/diag.feature:7, :15\n"
            "11.1   cited   features/queue.feature:4\n"
            "no proof expected:\n"
            "4.1   uncited\n"
            "3.1   retired by ADR 9; reversed by features/diag.feature:15\n"
            "stale: features/dumps.feature:4 cites 3.1\n"))
        self.assertNotIn("reworded", self.ok("trace"))

    def test_r3_a_reversal_of_a_reworded_statement(self):
        """r1 N1: a rewording owes no reversal; reversing it is no reversal, and --lint says
        its meaning is still in force."""
        self.fixture(adrs=((3, ADR3), (4, ADR4), (5, ADR5), (9, ADR9), (11, ADR11)))
        opened(self.repo, 2)
        self.write("features/queue.feature", "Feature: Queue\n\n  @reverses-adr-5.1\n"
                   "  Scenario: A full queue\n    Then it refuses\n\n  @reverses-adr-5\n"
                   "  Scenario: The old bound\n    Then it refuses\n")
        self.assertNotIn("5.1", self.ok("trace"))
        state = adrlog.fold(os.path.join(self.repo, "decisions"))
        tests, _ = gherkin.read_folder(os.path.join(self.repo, "features"))
        for test in tests:
            if test.path.endswith("queue.feature"):
                self.assertEqual(trace.link(test, Tags.NAMES, state,
                                            trace.accepted(state)).reversed, frozenset())
        code, out, err = self.run_cli("trace", "--lint")
        self.assertEqual((code, out), (1, (
            "features/queue.feature:4: The tag `@reverses-adr-5.1` names 5.1, whose meaning "
            "is still in force as 11.1.\n"
            "features/queue.feature:8: The tag `@reverses-adr-5` names ADR 5, whose "
            "statements are all still in force.\n")), err)

    def test_r3_a_replaced_statement_owes_a_reversal(self):
        adr12 = make(12, ["- 12.1 Only a maintainer MAY push a release tag of `spoold`. "
                          "(replaces 4.1)"], area="Release")
        self.fixture(adrs=((3, ADR3), (4, ADR4), (9, ADR9), (12, adr12)))
        self.assertIn("4.1   replaced by ADR 12; no reversing test\n", self.ok("trace"))

    def test_r3_a_non_english_file_is_one_line(self):
        self.fixture()
        self.write("features/fr.feature", "# language: fr\nFonctionnalit\u00e9: Files\n")
        code, out, err = self.run_cli("trace")
        self.assertEqual((code, out), (0, OUTPUT))
        self.assertEqual(err.splitlines(), [
            "features/fr.feature:1: The `# language: fr` header names a dialect other than "
            "en, the only one this reader knows."])


class Milestone(Base):
    """Row 3."""

    def test_r4_milestone_2(self):
        self.fixture()
        # r1 N5: a test outside milestone 2 cites 4.1, which milestone 2 does not deliver
        self.write("features/release.feature", "@milestone-3\nFeature: Release\n\n"
                   "  @adr-4.1\n  Scenario: A tag pushed by a guest\n    Then it is refused\n")
        self.assertIn("4.1   cited   features/release.feature:5\n", self.ok("trace"))
        self.assertEqual(self.ok("trace", "--milestone", "2"), (
            "features/diag.feature:7 A UID outside the list is refused\n"
            "features/diag.feature:15 A configuration that names the old listener\n"
            "9.1   cited   features/diag.feature:7, :15\n"))

    def test_r4_no_test_tagged(self):
        self.fixture()
        self.assertEqual(self.run_cli("trace", "--milestone", "7"),
                         (0, "trace: no test is tagged @milestone-7\n", ""))

    def test_r4_milestone_0(self):
        """r1 N2: an existing product starts at milestone 0."""
        self.fixture()
        opened(self.repo, 0, 2)
        self.write("features/old.feature", "@milestone-0\nFeature: Old\n\n  @adr-4.1\n"
                   "  Scenario: A tag pushed by the owner\n    Then it is kept\n")
        self.assertEqual(self.ok("trace", "--milestone", "0"), (
            "features/old.feature:5 A tag pushed by the owner\n"
            "4.1   cited   features/old.feature:5\n"))
        self.assertEqual(self.run_cli("trace", "--lint")[:2], (0, ""))

    def test_r4_a_milestone_that_is_no_integer_from_0_is_usage(self):
        self.fixture()
        for value in ("-1", "x", "1.5", ""):
            with self.subTest(value=value):
                self.assertEqual(self.run_cli("trace", "--milestone", value)[0], 2)

    def test_r4_a_renamed_milestone_tag(self):
        self.fixture()
        self.front("tag-milestone: m")
        self.assertEqual(self.ok("trace", "--milestone", "2"),
                         "trace: no test is tagged @m-2\n")


class Lint(Base):
    """Row 4."""

    STALE = ("features/dumps.feature:4: warning: the test is stale: it cites 3.1, which "
             "resolves to no statement in force\n")

    def test_r5_each_problem(self):
        self.fixture()
        opened(self.repo, 2)
        self.write("features/bad.feature", BAD)
        self.write("features/fr.feature", "# language: fr\nFonctionnalit\u00e9: Files\n")
        code, out, err = self.run_cli("trace", "--lint")
        self.assertEqual(code, 1, out + err)
        self.assertEqual(out.splitlines(), [
            "features/fr.feature:1: The `# language: fr` header names a dialect other than "
            "en, the only one this reader knows.",
            "features/bad.feature:4: The tag `@adr-x` names no ADR N or statement N.K.",
            "features/bad.feature:8: The tag `@adr-12` names no accepted ADR.",
            "features/bad.feature:12: The tag `@reverses-adr-9.1` names 9.1, which is still "
            "in force.",
            "features/bad.feature:16: The tag `@milestone-x` holds no milestone number, an "
            "integer from 0 of at most 9 digits.",
            "features/bad.feature:16: The tag `@adr-9.4` names no statement ADR 9 added.",
            "features/bad.feature:20: The tag `@reverses-adr-9` names ADR 9, whose statements "
            "are all still in force."])
        self.assertEqual(err, self.STALE)

    def test_r5_a_tag_is_named_once_per_file(self):
        self.fixture()
        self.write("features/bad.feature", "@adr-12\n" + BAD)
        code, out, _err = self.run_cli("trace", "--lint")
        self.assertEqual(code, 1)
        self.assertEqual(out.count("`@adr-12`"), 1, out)
        self.assertIn("features/bad.feature:5: The tag `@adr-12` names no accepted ADR.", out)

    def test_r5_a_stale_test_alone_is_a_warning(self):
        self.fixture()
        opened(self.repo, 2)
        self.assertEqual(self.run_cli("trace", "--lint"), (0, "", self.STALE))

    def test_r5_clean_is_silent_and_path_replaces_features(self):
        self.fixture()
        opened(self.repo, 2)
        self.write("features/bad.feature", BAD)
        self.write("clean/diag.feature", DIAG)
        self.assertEqual(self.run_cli("trace", "--lint", "clean"), (0, "", ""))
        self.assertEqual(self.run_cli("trace", "--lint", os.path.join(self.repo, "clean")),
                         (0, "", ""))

    def test_r5_path_is_read_in_place_of_features(self):
        self.fixture()
        self.write("features/bad.feature", BAD)
        self.write("other/bad.feature", "Feature: Other\n\n  @adr-12\n"
                   "  Scenario: An ADR never accepted\n    Then nothing\n")
        self.assertEqual(self.run_cli("trace", "--lint", "other"), (
            1, "other/bad.feature:4: The tag `@adr-12` names no accepted ADR.\n", ""))

    def test_r5_an_absent_path_is_a_problem(self):
        self.fixture()
        code, out, _err = self.run_cli("trace", "--lint", "nowhere")
        self.assertEqual((code, out), (1, "nowhere:1: The folder does not exist.\n"))


class LongNumbers(Base):
    """r1 B2: a number of more than 9 digits is a malformed tail, never a traceback."""

    def test_r5_a_long_number_is_a_malformed_tail(self):
        self.fixture()
        opened(self.repo, 2)
        long = "9" * 4301
        self.write("features/long.feature", "Feature: Long\n\n  @adr-%s @reverses-adr-%s.1\n"
                   "  @milestone-%s @adr-9.%s @milestone-1234567890\n"
                   "  Scenario: Long numbers\n    Then nothing\n" % (long, long, long, long))
        self.assertEqual(self.run_cli("trace"), (0, OUTPUT, ""))
        self.assertEqual(self.run_cli("trace", "--milestone", "2")[0], 0)
        code, out, _err = self.run_cli("trace", "--lint")
        self.assertEqual(code, 1, out)
        lines = out.splitlines()
        self.assertEqual(len(lines), 5, out)
        for line in lines:
            self.assertTrue(line.startswith("features/long.feature:5: The tag `@"), line)
        self.assertEqual(sum("names no ADR N or statement N.K" in line for line in lines), 3)
        self.assertEqual(sum("no milestone number" in line for line in lines), 2)


class Unchanged(Base):
    """Row 6."""

    FORMS = (("trace",), ("trace", "--milestone", "2"), ("trace", "--lint"))

    def outputs(self):
        found = []
        for form in self.FORMS:
            before = snapshot(self.repo)
            found.append(self.run_cli(*form))
            self.assertEqual(snapshot(self.repo), before, form)
        return found

    def test_unchanged_steps_and_cells_change_no_byte(self):
        self.fixture()
        opened(self.repo, 2)
        self.write("features/release.feature", OUTLINE)
        first = self.outputs()
        self.write("features/diag.feature", DIAG.replace("names the key", "names debug_listen"))
        self.write("features/release.feature", OUTLINE.replace("guest", "visitor"))
        self.assertEqual(self.outputs(), first)
        self.assertEqual([code for code, _, _ in first], [0, 0, 0])

    def test_unchanged_trace_starts_no_process(self):
        with open(trace.__file__, encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import)
                    for alias in node.names}
        imported |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                     and node.module}
        self.assertNotIn("subprocess", imported)
        self.assertFalse({"system", "popen", "spawnv", "execv"} & {
            node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)})

    def test_unchanged_a_format_1_ledger_exits_2(self):
        self.repo = os.path.join(self.tmp, "spoold")
        os.makedirs(self.repo)
        subprocess.run(["git", "-C", self.repo, "init", "-q", "-b", "main"], check=True)
        os.chdir(self.repo)
        self.ok("init")
        self.write("features/diag.feature", DIAG)
        for form in self.FORMS:
            with self.subTest(form=form):
                self.assertIn("trace reads a format-2 ledger; this one is format 1",
                              self.refused(*form))


class Tags(Base):
    """R2, read through `read_tags` and `link`."""

    NAMES = {"adr": "adr", "reverses": "reverses-adr", "milestone": "milestone",
             "pending": "pending", "manual": "manual"}

    def test_r2_read_tags(self):
        found = trace.read_tags(("@adr-9", "@adr-9.1", "@adr-x", "@adrian-1", "@manual",
                                 "@milestone-0", "@milestone-2", "@pending", "@pending-1",
                                 "@reverses-adr-3.1", "@wip"), self.NAMES)
        self.assertEqual((found.cites, found.reverses, found.milestones, found.pending,
                          found.manual), (("9", "9.1"), ("3.1",), (0, 2), True, True))
        self.assertEqual([tag for tag, _ in found.bad], ["@adr-x"])

    def test_r2_the_longest_name_wins(self):
        names = dict(self.NAMES, adr="d", reverses="d-gone")
        found = trace.read_tags(("@d-gone-3.1", "@d-9.1"), names)
        self.assertEqual((found.cites, found.reverses), (("9.1",), ("3.1",)))

    def test_r2_link_states(self):
        self.fixture()
        state = adrlog.fold(os.path.join(self.repo, "decisions"))
        tests, problems = gherkin.read_folder(os.path.join(self.repo, "features"))
        self.assertEqual(problems, [])
        found = {(os.path.basename(t.path), t.line): trace.link(
            t, self.NAMES, state, trace.accepted(state)) for t in tests}
        first, second = found[("diag.feature", 7)], found[("diag.feature", 15)]
        stale = found[("dumps.feature", 4)]
        self.assertEqual((first.state, first.cited), ("anchored", {"9.1"}))
        self.assertEqual((second.state, second.cited, second.reversed),
                         ("anchored", {"9.1"}, {"3.1"}))
        self.assertEqual((stale.state, stale.stale), ("stale", ("3.1",)))


class Readme(unittest.TestCase):
    """r1 N6: the README part names what `trace` reads, ADR 4.2's list."""

    def test_r7_the_readme_names_what_trace_reads(self):
        source = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                              "design", "readme", "source.md")
        with open(source, encoding="utf-8") as handle:
            text = handle.read()
        part = text[text.index("### Acceptance tests"):]
        part = part[:part.index("```")]
        self.assertIn("reads only the keywords, names, `@` names and line numbers of a "
                      "`.feature` file", part)
        # d62 r1 B1: R8's four milestone sentences sit before the fence, since d61's test
        # caps the part after it
        self.assertLessEqual(part.count(". "), 12)


class Proof(Hermetic):
    """Row 5."""

    def test_r6_none_parses(self):
        self.assertEqual(adr.parse(ADR4).proof, "none")
        self.assertIsNone(adr.parse(ADR9).proof)

    def test_r6_another_value_is_malformed_at_its_line(self):
        for value in ("some", "", "None"):
            with self.subTest(value=value):
                text = ADR4.replace("proof: none", ("proof: " + value).rstrip())
                with self.assertRaises(adr.Malformed) as caught:
                    adr.parse(text)
                self.assertEqual(caught.exception.line, 6)
                self.assertIn("proof", caught.exception.message)

    def test_r6_digest_as_at_the_pin(self):
        # ADR 9's digest at f1322e8, before `proof` was read
        self.assertEqual(adr.digest(ADR9), PIN_DIGEST_9)
        self.assertEqual(adr.digest(ADR4), adr.digest(ADR4.encode("utf-8")))
