"""b1-statements-export (design/packets/b1-statements-export.md): `agentik decisions
statements --export FILE`, the one JSON file that hands a ledger's statements to another
tool. Rows r1 to r3 are the packet's rulings: r1 the verb and its refusals, r2 the content,
r3 the schema page; `Own` exports a copy of this repo's `decisions/`. The project is the
made-up print daemon `spoold`; every folder is made under a temp dir."""

import io
import json
import os
import re
import shutil
import subprocess
import tempfile

import decisions
from decisions import adr, adrlog, common, format2
from tests.test_a2_prose_views import Ledger
from tests.test_d46_adr_log import SOUND, make, name, prose
from tests.test_d64_migrate_plan import git
from tests.test_d67b_convert_log import Base as D67bBase
from tests.hermetic import OWN, REPO, Hermetic

KEYS = ["schema", "tags", "next", "adrs", "log", "milestones", "in_force", "removed"]
ADR_KEYS = ["adr", "title", "area", "date", "source", "status", "digest", "proof",
            "supersedes", "superseded_by", "prose", "statements", "retires", "coverage"]
TAGS = {"tag-adr": "adr", "tag-reverses": "reverses-adr", "tag-milestone": "milestone",
        "tag-pending": "pending", "tag-manual": "by-hand"}
SOURCE = "the owner"
FEATURE = "@milestone-0\nFeature: Limits\n\n  Scenario: A job waits\n    Then the job waits\n"
LIVE = re.compile(r"^- ([0-9]+\.[0-9]+) (.*)$")
# c1 R4: the digest the pin's `milestone accept` wrote over FEATURE
MILESTONE_DIGEST = "sha256:5eb61bd430212ed4f8e4a0126f5ae87148af61905d97a106675a70863b7a6325"

FORMAT1 = "# Decisions\n\n## In force\n"


def tree(top):
    """{relative path: bytes} of every file under `top`."""
    found = {}
    for here, _dirs, files in os.walk(top):
        for each in files:
            path = os.path.join(here, each)
            with open(path, "rb") as handle:
                found[os.path.relpath(path, top)] = handle.read()
    return found


class Runs:
    """`statements` as the CLI runs it, its exit code, stdout and stderr."""

    def statements(self, *argv, ledger=None):
        out, err = io.StringIO(), io.StringIO()
        code = decisions.main(["--no-input", "statements", "--ledger", ledger or self.ledger]
                              + list(argv), out=out, err=err)
        return code, out.getvalue(), err.getvalue()


class R1Verb(Runs, Ledger):
    """R1: the verb writes FILE and nothing else, or refuses and writes nothing. d46's sound
    folder, whose lint is clean."""

    ENTRIES = SOUND

    def target(self):
        return os.path.join(self.tmp, "out", "export.json")

    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.tmp, "out"))
        # stage B fix 1 (B1): the export refuses a stale live view, so the view is rendered
        with open(self.ledger, encoding="utf-8") as handle:
            text = handle.read()
        with open(self.ledger, "w", encoding="utf-8") as handle:
            handle.write(format2.live_view(text, adrlog.fold(self.folder)))

    def refused(self, *argv, ledger=None):
        before = tree(self.tmp)
        code, out, err = self.statements(*argv, ledger=ledger)
        self.assertEqual((code, out), (2, ""), err)
        self.assertEqual(tree(self.tmp), before)
        return err

    def test_r1_writes_the_file_and_one_line(self):
        before = tree(self.tmp)
        code, out, err = self.statements("--export", self.target())
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(out, "statements: wrote %s: 5 ADRs, 2 statements in force, "
                         "0 milestones\n" % self.target())
        after = tree(self.tmp)
        self.assertIn(os.path.join("out", "export.json"), after)
        del after[os.path.join("out", "export.json")]
        self.assertEqual(after, before)

    def test_r1_export_is_required(self):
        err = self.refused()
        self.assertIn("--export", err)

    def test_r1_refuses_a_format1_ledger(self):
        with open(self.ledger, "w", encoding="utf-8") as handle:
            handle.write(FORMAT1)
        err = self.refused("--export", self.target())
        self.assertIn("statements reads a format-2 ledger; this one is format 1", err)

    def test_r1_refuses_a_lint_problem_and_names_the_first(self):
        self.put(name(30), make(30, ["- 30.1 `spoold` MUST log each job."]))
        err = self.refused("--export", self.target())
        self.assertIn("the ledger's lint reports 1 problem; the first: ADR 30:", err)
        self.assertIn("render --check", err)

    def test_r1_refuses_a_file_that_exists(self):
        with open(self.target(), "w", encoding="utf-8") as handle:
            handle.write("kept\n")
        err = self.refused("--export", self.target())
        self.assertIn("exists", err)
        with open(self.target(), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "kept\n")

    def test_r1_refuses_a_file_inside_the_adr_folder(self):
        for place in (os.path.join(self.folder, "export.json"),
                      os.path.join(self.folder, "archive", "export.json"),
                      os.path.join(self.tmp, "out", "..", "decisions", "export.json")):
            err = self.refused("--export", place)
            self.assertIn("inside the ADR folder", err)

    def test_r1_refuses_a_folder_that_does_not_exist(self):
        err = self.refused("--export", os.path.join(self.tmp, "none", "export.json"))
        self.assertIn("cannot write", err)


def dated(text, number, day):
    """`make`'s text of ADR `number` with the date 2027-02-`day`."""
    return text.replace("date: 2027-01-%02d\n" % number, "date: 2027-02-%02d\n" % day, 1)


def in_force_of(text):
    """{N.K: sentence} of the statement lines of a live view's `text`."""
    return dict(m.groups() for m in map(LIVE.match, text.split("\n")) if m)


class Full(Runs, D67bBase):
    """R2's fixture: fixture L imported, `tag-manual` renamed, milestone 0 opened and
    accepted, ADR 2 converted with its coverage section, then ADR A accepted, B rewording
    A.1 and replacing A.2 with `proof: none`, C retiring B.2, D in prose, E rejected."""

    VIEW = "DECISIONS.md"

    def milestone_lines(self):
        """c1 R4: milestone 0's open and accept lines, appended to the log."""
        log = os.path.join(self.path("decisions"), adrlog.LOG)
        day = common.today().isoformat()
        commit = subprocess.run(["git", "-C", self.repo, "rev-parse", "HEAD"], check=True,
                                capture_output=True, text=True).stdout.strip()
        adrlog.append(log, {"event": "milestone-open", "milestone": 0, "date": day,
                            "title": "First"})
        adrlog.append(log, {"event": "milestone-accept", "milestone": 0, "date": day,
                            "digest": MILESTONE_DIGEST, "source": SOURCE,
                            "commits": {"features": commit}, "log": len(adrlog.read(log)),
                            "proven": []})

    def setUp(self):
        super().setUp()
        self.converted_setup()
        self.ledger = self.path(self.VIEW)
        text = self.read(self.VIEW).decode("utf-8")
        self.write(self.VIEW, text.replace("format: 2\n", "format: 2\ntag-manual: by-hand\n", 1))
        os.makedirs(self.path("features"))
        self.write("features/limits.feature", FEATURE)
        git(self.repo, "add", self.VIEW, "features")
        git(self.repo, "commit", "-q", "-m", "features")
        # c1 R4: no verb writes a milestone line; the two lines the pin's `milestone open`
        # and `milestone accept --no-results` wrote here, the commit read from git
        self.milestone_lines()
        self.write_d2()
        self.by_hand(2)
        a = self.a = format2.next_number(self.ledger)
        b, c, d, e = self.b, self.c, self.d, self.e = a + 1, a + 2, a + 3, a + 4
        self.s = {"%d.1" % a: "`spoold` MUST log each job’s owner.",
                  "%d.2" % a: "`spoold` MUST keep `jobs.log` for 7 days.",
                  "%d.1" % b: "`spoold` MUST log each job’s owner and size.",
                  "%d.2" % b: "`spoold` MUST keep `jobs.log` for 30 days.",
                  "%d.1" % c: "`spoold` MUST refuse a job over `max_size`.",
                  "%d.1" % e: "`spoold` MAY drop `jobs.log`."}
        self.prose = "Each operator reads `jobs.log` once a week."
        for number, text, kind in (
                (a, make(a, ["- %d.1 %s" % (a, self.s["%d.1" % a]),
                             "- %d.2 %s" % (a, self.s["%d.2" % a])],
                         status="superseded", area="Queue", title="Job logs"), "accept"),
                (b, make(b, ["- %d.1 %s (rewords %d.1)" % (b, self.s["%d.1" % b], a),
                             "- %d.2 %s (replaces %d.2)" % (b, self.s["%d.2" % b], a)],
                         area="Queue", title="Job logs grow").replace(
                             "---\n# ADR", "proof: none\n---\n# ADR", 1), "accept"),
                (c, make(c, ["- %d.1 %s" % (c, self.s["%d.1" % c]), "- retires %d.2" % b],
                         area="Queue", title="Size limit"), "accept"),
                (d, prose(d, self.prose, area="Operations", title="Logs are read"), "accept"),
                (e, make(e, ["- %d.1 %s" % (e, self.s["%d.1" % e]), "- retires %d.1" % b],
                         status="rejected", title="Logs are dropped"), "reject")):
            text = dated(text, number, number - a + 1)
            self.write(os.path.join("decisions", "%04d-job-logs.md" % number), text)
            adrlog.append(self.path("decisions", adrlog.LOG),
                          adrlog.record(kind, adr.parse(text), text, "2027-03-0%d"
                                        % (number - a + 1), SOURCE))
        code, out, err = self.run_cli("render")
        self.assertEqual(code, 0, out + err)
        self.out = os.path.join(self.tmp, "export.json")

    def exported(self, target=None):
        code, out, err = self.statements("--export", target or self.out)
        self.assertEqual((code, err), (0, ""), out)
        with open(target or self.out, "rb") as handle:
            return handle.read()

    def data(self):
        raw = self.exported()
        self.assertTrue(raw.endswith(b"}\n") and not raw.endswith(b"\n\n"))
        return json.loads(raw.decode("utf-8"))


class R2Content(Full):
    """R2: the export holds each fact of the ledger, in a fixed key order."""

    def test_r2_keys_schema_tags_and_next(self):
        data = self.data()
        self.assertEqual(list(data), KEYS)
        self.assertEqual(data["schema"], "agentik.decisions.statements-export/1")
        self.assertEqual(data["tags"], TAGS)
        self.assertEqual(list(data["tags"]), list(TAGS))
        self.assertEqual(data["next"], self.e + 1)
        self.assertEqual(data["next"], format2.next_number(self.ledger))

    def test_r2_each_adr(self):
        data = self.data()
        state = adrlog.fold(self.path("decisions"))
        adrs = {each["adr"]: each for each in data["adrs"]}
        self.assertEqual([each["adr"] for each in data["adrs"]], sorted(state.adrs))
        for each in data["adrs"]:
            self.assertEqual(list(each), ADR_KEYS)
            parsed = state.adrs[each["adr"]]
            self.assertEqual((each["title"], each["area"], each["date"]),
                             (parsed.title, parsed.area, parsed.date))
            self.assertEqual(each["status"], state.status(each["adr"]))
            self.assertEqual(each["source"], parsed.keys.get("source"))
            with open(self.path("decisions", next(
                    n for n in os.listdir(self.path("decisions"))
                    if n.startswith("%04d-" % each["adr"]))), "rb") as handle:
                self.assertEqual(each["digest"], adr.digest(handle.read()))
        a, b, c, d, e = (adrs[n] for n in (self.a, self.b, self.c, self.d, self.e))
        self.assertEqual([a["status"], b["status"], c["status"], d["status"], e["status"]],
                         ["superseded", "accepted", "accepted", "accepted", "rejected"])
        self.assertEqual(a["date"], "2027-02-01")
        self.assertEqual(b["statements"], [
            {"id": "%d.1" % self.b, "text": self.s["%d.1" % self.b],
             "rewords": ["%d.1" % self.a], "replaces": []},
            {"id": "%d.2" % self.b, "text": self.s["%d.2" % self.b], "rewords": [],
             "replaces": ["%d.2" % self.a]}])
        self.assertEqual((b["proof"], a["proof"]), ("none", None))
        self.assertEqual(c["retires"], [{"id": "%d.2" % self.b, "unbuilt": False}])
        self.assertEqual((d["prose"], d["statements"], a["prose"]), (True, [], False))
        self.assertEqual((d["supersedes"], d["superseded_by"]), ([], None))
        self.assertTrue(adrs[2]["coverage"])
        self.assertEqual(adrs[2]["coverage"], state.adrs[2].sections["Coverage"])
        self.assertIsNone(a["coverage"])
        self.assertEqual((adrs[2]["status"], adrs[1]["status"]), ("accepted", "imported"))
        self.assertEqual([each["id"] for each in adrs[1]["statements"]], ["1.0"])

    def test_r2_log_lines_in_file_order(self):
        data = self.data()
        lines = self.read("decisions", adrlog.LOG).decode("utf-8").splitlines()
        self.assertEqual([each["line"] for each in data["log"]],
                         list(range(1, len(lines) + 1)))
        for each, line in zip(data["log"], lines):
            self.assertEqual(list(each), ["line", "event"])
            self.assertEqual(each["event"], json.loads(line))
            self.assertEqual(list(each["event"]), list(json.loads(line)))
        kinds = [each["event"]["event"] for each in data["log"]]
        for kind in ("migrate", "import", "milestone-open", "milestone-accept", "convert",
                     "accept", "reject"):
            self.assertIn(kind, kinds)

    def test_r2_milestone_zero_and_its_log_position(self):
        data = self.data()
        opened = next(each for each in data["log"]
                      if each["event"]["event"] == "milestone-open")
        accepted = next(each for each in data["log"]
                        if each["event"]["event"] == "milestone-accept")
        self.assertEqual(data["milestones"], [
            {"milestone": 0, "title": "First", "open": opened["line"],
             "accept": accepted["line"], "log": accepted["event"]["log"]}])

    def test_r2_statements_in_force_equal_the_live_view(self):
        data = self.data()
        view = in_force_of(self.read(self.VIEW).decode("utf-8"))
        # the export orders them by id; the view by area, then id
        ids = [each["id"] for each in data["in_force"]]
        self.assertEqual(ids, sorted(view, key=format2.ident_key))
        self.assertEqual({each["id"]: each["text"] for each in data["in_force"]}, view)
        state = adrlog.fold(self.path("decisions"))
        for each in data["in_force"]:
            self.assertEqual(list(each), ["id", "text", "adr", "area"])
            self.assertEqual((each["adr"], each["area"]), state.live[each["id"]][1:])
        self.assertEqual(view["%d.1" % self.b], self.s["%d.1" % self.b])
        self.assertIn("%d.1" % self.c, view)

    def test_r2_each_removed_statement(self):
        data = self.data()
        removed = {each["id"]: each for each in data["removed"]}
        self.assertEqual(removed["%d.1" % self.a], {"id": "%d.1" % self.a, "how": "rewords",
                                                    "by": self.b, "into": ["%d.1" % self.b]})
        self.assertEqual(removed["%d.2" % self.a]["how"], "replaces")
        self.assertEqual(removed["%d.2" % self.b], {"id": "%d.2" % self.b, "how": "retires",
                                                    "by": self.c, "into": []})
        self.assertEqual(removed["2.0"], {"id": "2.0", "how": "rewords", "by": 2,
                                          "into": ["2.1", "2.2", "2.3"]})
        self.assertNotIn("%d.1" % self.b, removed)
        self.assertEqual(set(removed), set(adrlog.fold(self.path("decisions")).removed))

    def test_r2_two_runs_give_equal_bytes(self):
        first = self.exported()
        self.assertEqual(self.exported(os.path.join(self.tmp, "again.json")), first)
        self.assertIn("’".encode("utf-8"), first)


class Own(Runs, Hermetic):
    """Row 4: a copy of this repo's own `decisions/` and live view at 0.49.5, made before `Hermetic`
    guards the checkout's files, exports; its statements in force are the view's."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="b1-own-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        shutil.copytree(os.path.join(OWN, "decisions"), os.path.join(self.tmp, "decisions"))
        self.ledger = os.path.join(self.tmp, "DECISIONS.md")
        shutil.copyfile(os.path.join(OWN, "DECISIONS.md"), self.ledger)
        super().setUp()

    def test_r2_this_repos_ledger_exports_its_view(self):
        target = os.path.join(self.tmp, "export.json")
        code, out, err = self.statements("--export", target)
        self.assertEqual((code, err), (0, ""), out)
        with open(target, "rb") as handle:
            data = json.loads(handle.read().decode("utf-8"))
        with open(self.ledger, encoding="utf-8") as handle:
            view = in_force_of(handle.read())
        self.assertTrue(view)
        ids = [each["id"] for each in data["in_force"]]
        self.assertEqual(ids, sorted(view, key=format2.ident_key))
        self.assertEqual({each["id"]: each["text"] for each in data["in_force"]}, view)


PAGE = os.path.join(REPO, "design", "statements-export.md")


def keys_of(value):
    """Every key of every object in `value`, the event objects of the log lines aside."""
    found = []
    if isinstance(value, dict):
        for key, inner in value.items():
            found.append(key)
            if key != "event":
                found += keys_of(inner)
    elif isinstance(value, list):
        for inner in value:
            found += keys_of(inner)
    return found


class R3Page(Full):
    """R3: the schema page names every key of an export, its example parses, and it states
    the version rule."""

    def page(self):
        with open(PAGE, encoding="utf-8") as handle:
            return handle.read()

    def test_r3_every_key_is_on_the_page(self):
        data, page = self.data(), self.page()
        for key in KEYS + keys_of(data):
            self.assertIn("`%s`" % key, page, key)

    def test_r3_the_example_parses_with_the_keys_in_order(self):
        block = self.page().split("```json\n", 1)[1].split("```\n", 1)[0]
        example = json.loads(block)
        self.assertEqual(list(example), KEYS)
        self.assertEqual(example["schema"], "agentik.decisions.statements-export/1")

    def test_r3_the_version_rule(self):
        page = self.page()
        self.assertIn("A new key keeps version 1", page)
        self.assertIn("takes version 2", page)
