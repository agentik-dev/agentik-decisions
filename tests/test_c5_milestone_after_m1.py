"""c5 (design/packets/c5-milestone-after-m1.md): m1's review notes N1, N3 and N4 on a
milestone's view across a conversion and on nested repos. R1 and R2 use fixture L, d65's,
imported, and m1's ADR 2 converted to 2.1 to 2.4; R3 uses d63's fixture D. The project is
the made-up print daemon `spoold`. Classes R1 to R3 are the packet's rulings."""

import os

from decisions import adr, adrlog
from tests.test_d63_milestone_accept import EXTRA, Base as D63Base
from tests.test_d64_migrate_plan import git
from tests.test_d67a_coverage_draft import OWN
from tests.test_d67b_convert_log import DATE, Base as D67bBase
from tests import test_m1_milestone_rows as m1
from tests.test_m1_milestone_rows import DROPPED, LIMITS, REVERSAL, SOURCE


def retiring(ident):
    """ADR 9 with its statement 9.1 and `retires ident`."""
    return (OWN % "").replace("from `spoold.conf`.\n",
                              "from `spoold.conf`.\n- retires %s\n" % ident, 1)


def _committed_repo(path, name, text):
    """A new repo at `path` with one committed file `name`."""
    os.makedirs(path)
    with open(os.path.join(path, name), "w", encoding="utf-8") as handle:
        handle.write(text)
    git(path, "init", "-q", "-b", "main")
    git(path, "add", name)
    git(path, "-c", "user.name=t", "-c", "user.email=t", "commit", "-q", "-m", name)


class Fixture(D67bBase):
    """m1's fixture L with milestone 1 accepted, and its conversion of ADR 2."""

    # m1's helpers, without importing m1's class R1, whose tests would run here too
    milestone, log_of, commit, first, convert = (
        m1.R1.milestone, m1.R1.log_of, m1.R1.commit, m1.R1.first, m1.R1.convert)

    def events(self):
        return adrlog.read(self.path("decisions", adrlog.LOG))

    def put(self, events):
        with open(self.path("decisions", adrlog.LOG), "w", encoding="utf-8") as handle:
            handle.write("".join(adrlog.line(event) + "\n" for event in events))

    def clean(self):
        code, out, err = self.run_cli("render", "--check")
        self.assertEqual(code, 0, out + err)


class R1(Fixture):
    """R1 (N1): a hand-edited log, lint clean, with ADR 2's import line after milestone 1's
    acceptance owes what the log `migrate` writes owes, where that import line is first."""

    def moved(self, events):
        """`events` with ADR 2's import line moved after milestone 1's acceptance, and that
        acceptance's `log` one less, so the lint stays clean."""
        events = [dict(event) for event in events]
        at = next(n for n, e in enumerate(events) if e["event"] == "import" and e["adr"] == 2)
        line = events.pop(at)
        accept = next(n for n, e in enumerate(events) if e["event"] == "milestone-accept")
        events[accept]["log"] -= 1
        events.insert(accept + 1, line)
        return events

    def views(self, *numbers):
        """What `log --milestone 1` prints but its accept line, whose `log` the edit
        changes, and what `milestone open M` prints for each M of `numbers`."""
        log = "".join(line for line in self.log_of(1).splitlines(True)
                      if " milestone-accept 1 " not in line)
        return [log] + [self.milestone("open", str(m))[1] for m in numbers]

    def both(self, *numbers):
        """The views of the log in date order, then of the same log hand-edited."""
        ordered = self.events()
        before = self.views(*numbers)
        self.put(self.moved(ordered))
        self.clean()
        after = self.views(*numbers)
        self.put(ordered)
        return before, after

    def test_r1_an_import_after_an_acceptance_owes_as_in_date_order(self):
        self.first()
        self.milestone("open", "2", "--title", "Second")
        before, after = self.both(2)
        self.assertIn("2.0   in force\n", before[0])
        self.assertNotIn("since", before[1])
        self.assertEqual(after, before)

    def test_r1_after_the_conversion_the_next_milestone_owes_as_in_date_order(self):
        self.first()
        self.milestone("open", "2", "--title", "Second")
        self.commit("decisions")
        self.convert()
        self.milestone("open", "3", "--title", "Third")
        before, after = self.both(2, 3)
        self.assertNotIn("since", before[1])
        self.assertEqual(before[2].splitlines()[1:5], [
            "added since milestone 1's acceptance:", "2.4   uncited",
            "removed since milestone 1's acceptance:", DROPPED])
        self.assertEqual(after, before)


class R2(Fixture):
    """R2 (N3): `retires 2.4` after the conversion: 2.4, never delivered, leaves the owed
    set; a statement the conversion took from 2.0 stays owed once retired."""

    def retire(self, ident):
        name = os.path.join("decisions", "0009-limits-as-set.md")
        self.write(name, adr.with_status(retiring(ident), "accepted"))
        text = self.read(name).decode("utf-8")
        adrlog.append(self.path("decisions", adrlog.LOG),
                      adrlog.record("accept", adr.parse(text), text, DATE, SOURCE))
        code, out, err = self.run_cli("render")
        self.assertEqual(code, 0, out + err)
        self.clean()
        self.commit("decisions", "DECISIONS.md", "CLAUDE.md")

    def test_r2_a_retired_statement_never_delivered_is_not_owed(self):
        self.first()
        self.convert()
        self.retire("2.4")
        out = self.milestone("open", "2", "--title", "Second")[1]
        self.assertEqual(out.splitlines()[1:5],
                         ["added since milestone 1's acceptance:", "9.1   uncited",
                          "removed since milestone 1's acceptance:", DROPPED])
        self.assertNotIn("2.4", out)
        skeleton = self.milestone("open", "2", "--skeleton")[1]
        self.assertNotIn("2.4", skeleton)
        self.write("features/limits.feature", LIMITS + REVERSAL)
        self.commit("features", "decisions")
        self.milestone("accept", "2", "--source", SOURCE, "--no-results")

    def test_r2_a_retired_statement_taken_from_2_0_stays_owed(self):
        self.first()
        self.convert()
        self.retire("2.1")
        out = self.milestone("open", "2", "--title", "Second")[1]
        self.assertIn("2.1   retired by ADR 9", out)
        self.assertIn(DROPPED + "\n", out)


class R3(D63Base):
    """R3 (N4): a nested repo below a features folder that no gitlink records, untracked or
    ignored, is asked, so the deletion of its last `.feature` file is seen."""

    def nested(self, ignored):
        lib = os.path.join(self.repo, "features", "lib")
        os.makedirs(lib)
        with open(os.path.join(lib, "sub.feature"), "w", encoding="utf-8") as handle:
            handle.write(EXTRA)
        git(lib, "init", "-q", "-b", "main")
        git(lib, "add", ".")
        git(lib, "-c", "user.name=t", "-c", "user.email=t", "commit", "-q", "-m", "lib")
        if ignored:
            with open(os.path.join(self.repo, ".gitignore"), "a", encoding="utf-8") as handle:
                handle.write("features/lib/\n")
            self.committed()
        return lib

    def test_r3_a_nested_repo_whose_last_feature_is_deleted(self):
        for ignored in (False, True):
            for how in ("working tree", "git rm"):
                with self.subTest(ignored=ignored, how=how):
                    self.build_d()
                    lib = self.nested(ignored)
                    if how == "git rm":
                        git(lib, "rm", "-q", "sub.feature")
                    else:
                        os.remove(os.path.join(lib, "sub.feature"))
                    self.assertEqual(self.reasons("--no-results"),
                                     ["features/lib/sub.feature is deleted"])

    def test_r3_a_gitlink_of_a_nested_repo_holds_an_untracked_file(self):
        """r1 B1: `features/lib`, a nested repo no gitlink records, untracked or ignored,
        holds at `sub` a gitlink with x.feature. No commit the acceptance records holds
        x.feature, so it stays untracked, as at the pin."""
        for ignored in (False, True):
            with self.subTest(ignored=ignored):
                self.build_d()
                lib = os.path.join(self.repo, "features", "lib")
                _committed_repo(lib, "notes.txt", "notes\n")
                _committed_repo(os.path.join(lib, "sub"), "x.feature", EXTRA)
                git(lib, "add", "sub")
                git(lib, "-c", "user.name=t", "-c", "user.email=t", "commit", "-q", "-m", "sub")
                if ignored:
                    with open(os.path.join(self.repo, ".gitignore"), "a",
                              encoding="utf-8") as handle:
                        handle.write("features/lib/\n")
                    self.committed()
                self.assertEqual(self.reasons("--no-results"),
                                 ["features/lib/sub/x.feature is untracked"])

    def test_r3_a_nested_repo_with_the_deletion_committed_adds_no_reason(self):
        self.build_d()
        lib = self.nested(True)
        git(lib, "rm", "-q", "sub.feature")
        git(lib, "-c", "user.name=t", "-c", "user.email=t", "commit", "-q", "-m", "gone")
        self.accepted("--no-results")
