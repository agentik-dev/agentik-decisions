"""d61 (design/packets/d61-cucumber-results.md): `trace --results`, the Cucumber JSON report
read into `proven` and `contradicted`. The fixture is d60's (a temp git repo made by
`init --format 2`, ADRs 3, 4 and 9, `features/diag.feature` and `features/dumps.feature`),
with `features/notes.feature`, which holds a Background, and `features/tags.feature`, an
outline of two Examples tables. The three report shapes are written by hand as each
runner's documentation and source give them; no runner is installed or run. Rows r1 to r4
are the packet's."""

import json
import os
from unittest import mock

from decisions import cucumber
from decisions.common import Refusal
from decisions.cucumber import Result
from tests.test_d60_trace import Base

NOTES = """@adr-4.1
Feature: Release notes

  Background:
    Given a release of spoold

  Scenario: The notes name the tag
    When the owner pushes a tag
    Then the notes name it
"""
TAGS = """@adr-4.1
Feature: Release tags

  Scenario Outline: A tag pushed by <who>
    When <who> pushes a tag
    Then the push is <result>

    Examples: owners
      | who   | result   |
      | owner | accepted |
      | admin | accepted |

    Examples: others
      | who   | result  |
      | guest | refused |
"""
# the three forms' bytes, captured from trace.py at the pin (ebbe3fb) for the fixture
PIN = {
    ("trace",): (0, "4.1   cited   features/notes.feature:7, features/tags.feature:8, :13\n"
                    "9.1   cited   features/diag.feature:7, :15\n"
                    "3.1   retired by ADR 9; reversed by features/diag.feature:15\n"
                    "stale: features/dumps.feature:4 cites 3.1\n", ""),
    ("trace", "--milestone", "2"): (
        0, "features/diag.feature:7 A UID outside the list is refused\n"
           "features/diag.feature:15 A configuration that names the old listener\n"
           "9.1   cited   features/diag.feature:7, :15\n", ""),
    ("trace", "--lint"): (
        0, "", "features/dumps.feature:4: warning: the test is stale: it cites 3.1, which "
               "resolves to no statement in force\n"),
}
PASSED = {"status": "passed", "duration": 1250000}


def status(statuses, line):
    """The `result` of the last step of the test at `line`: passed unless `statuses`
    names another status, or None for no `result`."""
    value = statuses.get(line, "passed")
    return {"status": value, "duration": 0} if value else None


def step(keyword, name, line, result):
    found = {"keyword": keyword, "name": name, "line": line,
             "match": {"location": "steps_test.go:%d" % line}}
    if result is not None:
        found["result"] = result
    return found


def godog(statuses=None, uri="features/"):
    """`godog --godog.format=cucumber`: each outline row an element at the row's line,
    the background's steps inside each scenario's `steps`."""
    statuses = statuses or {}

    def scenario(line, name, steps, keyword="Scenario"):
        return {"id": name.lower().replace(" ", "-"), "keyword": keyword, "name": name,
                "description": "", "line": line, "type": "scenario", "steps": steps}

    return [
        {"uri": uri + "diag.feature", "id": "diagnostics-for-operators",
         "keyword": "Feature", "name": "Diagnostics for operators", "description": "",
         "line": 2, "tags": [{"name": "@milestone-2", "line": 1}],
         "elements": [
             scenario(7, "A UID outside the list is refused", [
                 step("Given ", "spoold runs with admin_uids holding 501", 8, PASSED),
                 step("When ", "UID 502 requests Diag.Dump on admin.sock", 9, PASSED),
                 step("Then ", 'the reply is the error "not_admin"', 10,
                      status(statuses, 7))]),
             scenario(15, "A configuration that names the old listener", [
                 step("When ", "spoold loads a configuration holding debug_listen", 16,
                      PASSED),
                 step("Then ", "it exits 2 and names the key", 17, status(statuses, 15))])]},
        {"uri": uri + "notes.feature", "id": "release-notes", "keyword": "Feature",
         "name": "Release notes", "description": "", "line": 2,
         "elements": [scenario(7, "The notes name the tag", [
             step("Given ", "a release of spoold", 5, status(statuses, 5)),
             step("When ", "the owner pushes a tag", 8, PASSED),
             step("Then ", "the notes name it", 9, status(statuses, 7))])]},
        {"uri": uri + "tags.feature", "id": "release-tags", "keyword": "Feature",
         "name": "Release tags", "description": "", "line": 2,
         "elements": [scenario(row, "A tag pushed by " + who, [
             step("When ", who + " pushes a tag", 5, PASSED),
             step("Then ", "the push is " + result, 6,
                  status(statuses, ("tags", row)))],
             keyword="Scenario Outline")
             for row, who, result in ((10, "owner", "accepted"), (11, "admin", "accepted"),
                                      (15, "guest", "refused"))]},
    ]


def cucumber_js(statuses=None, before="passed"):
    """Cucumber.js `--format json`: each outline row at the row's line, each hook a step
    with `hidden: true`, the background's steps inside each scenario's `steps`."""
    statuses = statuses or {}

    def hook(keyword, value):
        return {"keyword": keyword, "hidden": True,
                "match": {"location": "features/support/hooks.ts:4"},
                "result": {"status": value, "duration": 0}}

    def scenario(line, name, steps):
        return {"description": "", "id": "release-tags;" + name.lower().replace(" ", "-"),
                "keyword": "Scenario Outline" if line != 7 else "Scenario", "line": line,
                "name": name, "tags": [{"name": "@adr-4.1", "line": 1}], "type": "scenario",
                "steps": [hook("Before", before)] + steps + [hook("After", "passed")]}

    return [
        {"description": "", "elements": [scenario(7, "The notes name the tag", [
            dict(step("Given ", "a release of spoold", 5, status(statuses, 5)),
                 arguments=[]),
            dict(step("Then ", "the notes name it", 9, status(statuses, 7)),
                 arguments=[])])],
         "id": "release-notes", "line": 2, "keyword": "Feature", "name": "Release notes",
         "tags": [], "uri": "features/notes.feature"},
        {"description": "", "elements": [scenario(row, "A tag pushed by " + who, [
            dict(step("When ", who + " pushes a tag", 5, status(statuses, row)),
                 arguments=[])]) for row, who in ((10, "owner"), (11, "admin"),
                                                  (15, "guest"))],
         "id": "release-tags", "line": 2, "keyword": "Feature", "name": "Release tags",
         "tags": [], "uri": "features/tags.feature"},
    ]


def pytest_bdd(statuses=None):
    """`pytest-bdd --cucumberjson`: each outline row an element at the outline's line,
    the feature's `uri` relative to the rootdir."""
    statuses = statuses or {}

    def scenario(line, name, steps):
        return {"keyword": "Scenario", "id": "test_" + name.lower().replace(" ", "_"),
                "name": name, "line": line, "description": "", "tags": [],
                "type": "scenario", "steps": steps}

    def row(index):
        value = statuses.get((4, index), "passed")
        result = {"status": value, "duration": 812}
        if value == "failed":
            result["error_message"] = "AssertionError"
        return scenario(4, "A tag pushed by <who>", [
            {"keyword": "When", "name": "<who> pushes a tag", "line": 5,
             "match": {"location": ""}, "result": PASSED},
            {"keyword": "Then", "name": "the push is <result>", "line": 6,
             "match": {"location": ""}, "result": result}])

    return [
        {"keyword": "Feature", "uri": "features/notes.feature", "name": "Release notes",
         "id": "features/notes.feature", "line": 2, "description": "", "tags": [],
         "elements": [scenario(7, "The notes name the tag", [
             {"keyword": "Given", "name": "a release of spoold", "line": 5,
              "match": {"location": ""}, "result": PASSED},
             {"keyword": "Then", "name": "the notes name it", "line": 9,
              "match": {"location": ""}, "result": {"status": statuses.get(7, "passed"),
                                                    "duration": 512}}])]},
        {"keyword": "Feature", "uri": "features/tags.feature", "name": "Release tags",
         "id": "features/tags.feature", "line": 2, "description": "", "tags": [],
         "elements": [row(index) for index in range(3)]},
    ]


class Fixture(Base):
    """d60's fixture with the notes and tags features, and a folder for result files
    outside the repo."""

    def setUp(self):
        super().setUp()
        self.runs = os.path.join(self.tmp, "runs")
        os.makedirs(self.runs)

    def fixture(self, *args, **kwargs):
        Base.fixture(self, *args, **kwargs)
        if kwargs.get("features", True):
            self.write("features/notes.feature", NOTES)
            self.write("features/tags.feature", TAGS)

    def report(self, name, value):
        """The path, relative to the repo, of the result file `name` holding `value`, a
        JSON value, or bytes written as they are."""
        path = os.path.join(self.runs, name)
        with open(path, "wb") as handle:
            handle.write(value if isinstance(value, bytes) else json.dumps(value).encode())
        return os.path.join("..", "runs", name)


class Reader(Fixture):
    """Row 1: `cucumber.read`."""

    def read(self, value):
        return cucumber.read(os.path.join(self.tmp, self.report("r.json", value)[3:]))

    def element(self, **extra):
        found = {"line": 7, "type": "scenario",
                 "steps": [step("Then ", "it holds", 8, PASSED)]}
        found.update(extra)
        return found

    def test_r1_each_shape_reads_to_its_results(self):
        self.fixture()
        rows = [Result("features/tags.feature", line, True) for line in (10, 11, 15)]
        self.assertEqual(self.read(godog()), [
            Result("features/diag.feature", 7, True), Result("features/diag.feature", 15, True),
            Result("features/notes.feature", 7, True)] + rows)
        self.assertEqual(self.read(cucumber_js()),
                         [Result("features/notes.feature", 7, True)] + rows)
        self.assertEqual(self.read(pytest_bdd()), [Result("features/notes.feature", 7, True)]
                         + [Result("features/tags.feature", 4, True)] * 3)
        failed = self.read(godog({15: "failed", 5: "skipped"}))
        self.assertEqual([found.passed for found in failed], [True, False, False, True, True,
                                                              True])
        self.assertEqual(self.read(cucumber_js(before="failed"))[0].passed, False)
        self.assertEqual([found.passed for found in self.read(pytest_bdd({(4, 1): "failed"}))],
                         [True, True, False, True])

    def test_r1_every_status_but_passed_fails(self):
        self.fixture()
        for value in ("failed", "skipped", "undefined", "pending", "ambiguous", None):
            with self.subTest(status=value):
                found = self.read([{"uri": "features/notes.feature", "elements": [
                    self.element(steps=[step("Then ", "it holds", 8, PASSED),
                                        step("Then ", "it holds", 9, status({7: value}, 7))])]}])
                self.assertEqual(found, [Result("features/notes.feature", 7, False)])

    def test_r1_hooks_backgrounds_and_empty_tests(self):
        self.fixture()
        failed = {"result": {"status": "failed"}}
        background = {"line": 4, "type": "background", "keyword": "Background",
                      "steps": [step("Given ", "a release", 5, {"status": "failed"})]}
        cases = (("a failed before entry", [self.element(before=[failed])], False),
                 ("a failed after entry", [self.element(after=[failed])], False),
                 ("passed hooks", [self.element(before=[{"result": PASSED}],
                                                after=[{"result": PASSED}])], True),
                 ("a failed step of a background", [background, self.element()], False),
                 ("a passed background", [dict(background, steps=[
                     step("Given ", "a release", 5, PASSED)]), self.element()], True),
                 ("no step", [self.element(steps=[])], False),
                 ("no steps key", [{"line": 7}], False),
                 ("background steps alone", [dict(background, steps=[
                     step("Given ", "a release", 5, PASSED)]), self.element(steps=[])], True))
        for name, elements, passed in cases:
            with self.subTest(name):
                self.assertEqual(self.read([{"uri": "x.feature", "elements": elements}]),
                                 [Result("x.feature", 7, passed)])
        # a background counts with the next element alone, and only within its feature
        self.assertEqual(self.read([
            {"uri": "x.feature", "elements": [background, self.element(),
                                              self.element(line=12), background]},
            {"uri": "y.feature", "elements": [self.element()]}]),
            [Result("x.feature", 7, False), Result("x.feature", 12, True),
             Result("y.feature", 7, True)])

    CASES = (("invalid JSON", b"[{]", "not JSON"),
                 ("100,000 nested [", b"[" * 100000, "nested too deep"),
                 ("a non-UTF-8 byte", b'[{"uri": "\xff", "elements": []}]', "not UTF-8"),
                 ("a top-level object", {"uri": "x"}, "the top level is no array"),
                 ("a feature that is no object", [[]], "feature 1 is no object"),
                 ("a feature without uri", [{"elements": []}], "holds no string uri"),
                 ("a feature without elements", [{"uri": "x"}], "holds no list elements"),
                 ("an element that is no object", [{"uri": "x", "elements": [7]}],
                  "element 1 is no object"),
                 ("a line of true", [{"uri": "x", "elements": [{"line": True}]}], "no integer"),
                 ("a line of 1.5", [{"uri": "x", "elements": [{"line": 1.5}]}], "no integer"),
                 ("a line of 0", [{"uri": "x", "elements": [{"line": 0}]}], "no integer"),
                 ("no line", [{"uri": "x", "elements": [{}]}], "no integer"),
                 ("a line of 5,000 digits",
                  b'[{"uri": "x", "elements": [{"line": ' + b"9" * 5000 + b"}]}]",
                  "no integer"),
                 ("steps that is a string",
                  [{"uri": "x", "elements": [{"line": 3, "steps": "passed"}]}],
                  "holds steps that is no list"),
                 ("before that is an object",
                  [{"uri": "x", "elements": [{"line": 3, "before": {}}]}],
                  "holds before that is no list"))

    def test_r1_each_refused_input_names_the_file(self):
        self.fixture()
        for name, value, why in self.CASES:
            with self.subTest(name):
                given = self.report("bad.json", value)
                with self.assertRaises(Refusal) as caught:
                    cucumber.read(given)
                self.assertIn(given, str(caught.exception))
                self.assertIn(why, str(caught.exception))

    def test_r1_a_file_over_the_cap_and_an_absent_file(self):
        self.fixture()
        given = self.report("big.json", godog())
        self.assertEqual(len(cucumber.read(given)), 6)
        with mock.patch.object(cucumber, "MAX_BYTES", 64):
            with self.assertRaises(Refusal) as caught:
                cucumber.read(given)
        self.assertIn("%s: larger than 64 bytes" % given, str(caught.exception))
        with self.assertRaises(Refusal) as caught:
            cucumber.read(os.path.join("..", "runs", "absent.json"))
        self.assertIn("../runs/absent.json: unreadable", str(caught.exception))

    def test_r1_a_long_number_in_another_key_is_ignored(self):
        self.fixture()
        raw = (b'[{"uri": "x", "line": ' + b"1" * 5000 + b', "elements": [{"line": 7, '
               b'"steps": [{"result": {"status": "passed", "duration": ' + b"2" * 5000
               + b"}}]}]}]")
        self.assertEqual(self.read(raw), [Result("x", 7, True)])
