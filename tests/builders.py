"""c2 R2: the shared test bases that the files leaving at c3 defined (d67a, d67b, d67c, b1
and b2), so that deleting those files breaks no import. The leaving files import them back
from here; a name two of them defined is renamed here, and each imports it back under its own
name."""

import io
import json
import os
import shutil
import subprocess
import tempfile
from unittest import mock

import decisions
from decisions import adr, adrlog, common, format2, render
from tests.test_a2_prose_views import Mixed
from tests.test_d46_adr_log import make, name, prose
from tests.test_d48_format2_writes import on_day
from tests.test_d64_migrate_plan import git
from tests.test_d65_migrate_import import Base as D65Base


# The conversion fixture of d67a (c2 R2: moved from test_d67a_coverage_draft.py)
# ADR 2's statement 2.0, as d64's fixture writes entry 2, cut by `ledger.sentences`
SENTENCE1 = ("The daemon keeps three limits: (1) at most ten jobs queued; (2) at most one "
             "printer per job; (3) no job older than a day.")
SENTENCE2 = "Each limit is a setting."
TAIL = "(2026-01-03; the owner; amended 2026-02-01, the review; amended 2026-03-01, the owner)"
FRONT = ("---\nadr: 2\ntitle: Three limits\nstatus: proposed\narea: Build\ndate: 2026-01-03\n"
         "source: the owner; amended 2026-02-01, the review; amended 2026-03-01, the owner\n"
         "---\n# ADR 2: Three limits\n\n## Context\n%s\n\n" % TAIL)
D2_NAME = "0002-three-limits.md"
D2 = FRONT + (
    "## Decision\n"
    "- 2.1 `spoold` MUST queue at most ten jobs, as `queue_max` sets.\n"
    "- 2.2 `spoold` MUST give a job at most one printer, as `printers_max` sets.\n"
    "- 2.3 `spoold` MUST drop a job older than a day, as `age_max` sets.\n\n"
    "## Consequences\n\n"
    "## Coverage\n"
    "- 2.1 to 2.3: %s\n"
    "- dropped (restates the settings file): %s\n" % (SENTENCE1, SENTENCE2))
OWN = ("---\nadr: 9\ntitle: Limits as set\nstatus: proposed\narea: Build\ndate: 2026-12-01\n"
       "---\n# ADR 9: Limits as set\n\n## Context\nThe limits move to a file.\n\n"
       "## Decision\n- 9.1 `spoold` MUST read its limits from `spoold.conf`.\n\n"
       "## Consequences\n%s")


class D67aBase(D65Base):
    """Fixture L imported, with a CLAUDE.md block, and committed; D2 and its writer."""

    D2, D2_NAME = D2, D2_NAME

    def converted_setup(self):
        """Fixture L imported and committed, so a linked worktree holds the import."""
        self.build(claude=True)
        self.imported()
        git(self.repo, "add", "DECISIONS.md", "CLAUDE.md", "decisions")
        git(self.repo, "commit", "-q", "-m", "import")

    def write_d2(self, text=None):
        """Draft D2, or `text`, at `decisions/proposed/0002-three-limits.md`."""
        os.makedirs(self.path("decisions", "proposed"), exist_ok=True)
        self.write(os.path.join("decisions", "proposed", D2_NAME), D2 if text is None else text)
        return self.path("decisions", "proposed", D2_NAME)


# The convert log's base of d67b (c2 R2: moved from test_d67b_convert_log.py)
DATE = "2026-12-09"
CONVERT_SOURCE = "the owner's conversion"


class D67bBase(D67aBase):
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
        event = adrlog.record("convert", adr.parse(text), text, DATE, CONVERT_SOURCE)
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


# The coverage rows of d67c (c2 R2: moved from test_d67c_convert.py)
# The coverage rows of D2, as d67a writes them
ROWS = "- 2.1 to 2.3: %s\n- dropped (restates the settings file): %s\n" % (SENTENCE1,
                                                                          SENTENCE2)


def with_rows(rows):
    """D2 with its coverage rows replaced by `rows`."""
    return D2.replace(ROWS, rows)


class D67cBase(D67aBase):
    """Fixture L imported and committed; `convert` and its refusals."""

    def setUp(self):
        on_day(self)               # s4f5 R2: the log's dates are one fixed day
        super().setUp()

    def preview_refused(self, text=None, *names):
        """`convert 2 --preview` on draft `text` (none written when `text` is False): exit
        2, nothing written, each of `names` in the refusal."""
        self.converted_setup()
        if text is not False:
            self.write_d2(text)
        said = self.refused("convert", "2", "--preview")
        for word in names:
            self.assertIn(word, said)
        self.assertIn("nothing written", said)
        return said

    def fresh(self):
        """The repo removed, so that one test builds fixture L again."""
        os.chdir(self.tmp)
        shutil.rmtree(self.repo)


# The export's tree and base of b1 (c2 R2: moved from test_b1_statements_export.py)
EXPORT_SOURCE = "the owner"
FEATURE = "@milestone-0\nFeature: Limits\n\n  Scenario: A job waits\n    Then the job waits\n"
# c1 R4: the digest the pin's `milestone accept` wrote over FEATURE
MILESTONE_DIGEST = "sha256:5eb61bd430212ed4f8e4a0126f5ae87148af61905d97a106675a70863b7a6325"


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


def dated(text, number, day):
    """`make`'s text of ADR `number` with the date 2027-02-`day`."""
    return text.replace("date: 2027-01-%02d\n" % number, "date: 2027-02-%02d\n" % day, 1)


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
                            "digest": MILESTONE_DIGEST, "source": EXPORT_SOURCE,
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
                                        % (number - a + 1), EXPORT_SOURCE))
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


# The release's bases of b2 (c2 R2: moved from test_b2_release.py)
SCHEMA = "agentik.decisions.release/1"
RELEASE_SOURCE = "the owner's batch"
DAY = "2027-04-01"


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
             "status": status, "source": RELEASE_SOURCE}
    adrlog.append(os.path.join(folder, adrlog.LOG), event)
    return event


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
        matching_store(self, ledger or self.ledger)
        return self.run_verb("release", *argv, ledger=ledger)

    def file(self, prose_texts=None, schema=SCHEMA, source=RELEASE_SOURCE, where=None):
        """FILE, written outside the ADR folder, with `prose_texts` {N: text}."""
        where = where or os.path.join(self.tmp, "release.json")
        data = {"schema": schema, "source": source,
                "prose": {str(n): t for n, t in (prose_texts or {}).items()}}
        with open(where, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        return where


class B2Base(Cli, Mixed):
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


class Rendered(B2Base):
    """`Base` with a block file beside the ledger, and both rendered."""

    def setUp(self):
        super().setUp()
        self.block = os.path.join(self.tmp, render.TARGET)
        with open(self.block, "w", encoding="utf-8") as handle:
            handle.write("# spoold\n\n%s\n%s\n" % (render.BEGIN, render.END))
        code, out, err = self.run_verb("render")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.lint()[0], 0)


def released_texts(case):
    """{N: text} of every ADR of `case`'s folder with operations that was not imported."""
    state = adrlog.fold(case.path("decisions"))
    imported = {event["adr"] for _l, event in adrlog.adr_events(state.events)
                if event["event"] == "import"}
    return {n: text_of(n) for n, p in state.adrs.items() if p.prose is None
            and n not in imported}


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


# The release guard's stub of s4f7 (c2 R2: moved from test_s4f7_release_guard.py)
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
