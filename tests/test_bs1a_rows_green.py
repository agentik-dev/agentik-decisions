"""bs1a (agentik-hq design/35 item 14): `rows` holds a green against the branch's tip and a
clean tree, follows a load flake's rerun, and lets a stamp's commit pass. G1: the newest
build's cell reads its job's `result.json` once. G2: a running cell's load flake is decided
by its rerun, one link only. G3: at exit 0 the job's start dirt, its head against the tip and
the worktree's dirt each hold `ready` back. G4: where main's Makefile has a `stamp:` line, a
stamp's commit passes. Every repo, row, result and worktree is made under the temp folder,
with made-up names."""

import json
import os

from tests.test_d39_backlog_check import git
import tests.test_dc5_rows_ready as dc5
from tests.test_rw2_rows import Rows

NO_STAMP, ROW, STAMP = dc5.NO_STAMP, dc5.ROW, dc5.STAMP
G1 = "20260101-000000-1"
F1, R1, R2 = "20260101-000100-2", "20260101-000200-3", "20260101-000300-4"
# the stamp's paths at the lines a version step changes, and NICE_TO_HAVE.md's rows
SEED = {"plugin/.claude-plugin/plugin.json": "{\n  \"version\": \"0.0.1\"\n}\n",
        "README.md": "# pear\n\nStatus: 0.0.1.\n",
        "design/readme/source.md": "# pear\n\nStatus: 0.0.1.\n",
        "design/readme/rendered.sha256": "aaaa  source\nbbbb  rendered\n",
        "NICE_TO_HAVE.md": "# Nice\n\n| n1 | a row |\n| n2 | a row |\n"}
STAMPED = {"plugin/.claude-plugin/plugin.json": "{\n  \"version\": \"0.0.2\"\n}\n",
           "README.md": "# pear\n\nStatus: 0.0.2.\n",
           "design/readme/source.md": "# pear\n\nStatus: 0.0.2.\n",
           "design/readme/rendered.sha256": "cccc  source\ndddd  rendered\n",
           "NICE_TO_HAVE.md": "# Nice\n\n| n2 | a row |\n"}


class Green(Rows):
    """One row of `pear`, built, reviewed `closed` and given its merge file (dc5's)."""

    # dc5's helpers, not its class, so its tests are not run twice
    reviewed = dc5.Ready.reviewed
    land = dc5.Ready.land
    readied = dc5.Ready.readied
    recorded = dc5.Ready.recorded

    def result(self, job, body):
        """`body` as job's result.json, a dict as JSON; None removes it."""
        path = os.path.join(os.environ["XDG_STATE_HOME"], "agentik-session", "gate", job,
                            "result.json")
        if body is None:
            if os.path.exists(path):
                os.remove(path)
            return
        self.put(path, body if isinstance(body, str) else json.dumps(body))

    def seen(self):
        got = self.view()[ROW]
        self.assertEqual(got["stale"], [], got)
        line = [t for t in self.rows()[1].splitlines() if t.startswith(ROW + " ")][0]
        return got, line

    def ready(self, tip, merge):
        got, _ = self.seen()
        self.assertEqual((got["state"], got["next"]["command"]), ("ready", self.land(tip, merge)),
                         got)
        self.assertEqual(got["record"], "merge.txt")
        return got

    def held(self, text):
        got, _ = self.seen()
        self.assertEqual((got["state"], got["next"]["text"], got["next"]["command"]),
                         ("reviewed", text, None), got)
        self.assertEqual(got["record"], "build-1.md")
        return got

    def built(self, text):
        got, _ = self.seen()
        self.assertEqual((got["state"], got["next"]["text"]), ("built", text), got)
        return got

    def seed(self):
        """Main takes the stamp's paths, before the row is cut."""
        for path, text in SEED.items():
            self.put(os.path.join(self.pear, path), text)
        git(self.pear, "add", *SEED)
        git(self.pear, "commit", "-q", "-m", "seed the stamp's paths")

    def stamp(self, base, changes=None):
        """A stamp's commit on `base`, the branch moved to it; `changes` replaces paths, bytes
        written as they are. The new tip."""
        git(self.pear, "branch", "-f", ROW, base)
        git(self.pear, "checkout", "-q", ROW)
        for path, text in (changes if changes is not None else STAMPED).items():
            full = os.path.join(self.pear, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "wb") as handle:
                handle.write(text if isinstance(text, bytes) else text.encode("utf-8"))
            git(self.pear, "add", path)
        git(self.pear, "commit", "-q", "-m", ROW + ": version 0.0.2")
        git(self.pear, "checkout", "-q", "main")
        return git(self.pear, "rev-parse", ROW)

    def green(self, head, job=G1, **more):
        body = {"id": job, "exit": 0, "head": head, "dirty": {"start": 0, "end": 0}}
        body.update(more)
        self.result(job, body)


class G3(Green):
    """G3: the three holds, in order, after the gate's exit 0."""

    def test_g3_head(self):
        tip, merge = self.reviewed(NO_STAMP)
        parent = git(self.pear, "rev-parse", tip + "^")
        self.green(parent)
        for cell in (G1 + " running", G1 + " exit 0"):
            self.build(ROW, 1, tip, gate=cell)
            got = self.held("check %s ran on %s, the tip is %s" % (G1, parent[:7], tip[:7]))
            self.assertEqual(got["gate"], {"id": G1, "exit": 0})

    def test_g3_passes(self):
        tip, merge = self.reviewed(NO_STAMP)
        self.build(ROW, 1, tip, gate=G1 + " running")
        self.green(tip)
        self.ready(tip, merge)
        landed = self.readied(tip)
        self.ready(landed, merge)
        recorded = self.recorded("2026-01-01-1.md")
        self.ready(recorded, merge)

    def test_g3_stamp(self):
        self.seed()
        head, _ = self.reviewed(STAMP)
        tip = self.stamp(head)
        self.build(ROW, 1, head, gate=G1 + " exit 0")
        self.green(head)
        self.held("check %s ran on %s, the tip is %s" % (G1, head[:7], tip[:7]))

    def test_g3_start_dirt(self):
        tip, _ = self.reviewed(NO_STAMP)
        self.build(ROW, 1, tip, gate=G1 + " running")
        self.green(tip, dirty={"start": 3, "end": 0})
        self.held("check %s started dirty 3" % G1)

    def worktree(self, files=("loose.txt",)):
        tree = os.path.join(self.tmp, "pear-ready")
        if not os.path.isdir(tree):
            git(self.pear, "worktree", "add", "-q", tree, ROW)
        for name in files:
            self.put(os.path.join(tree, name), "loose\n")
        return os.path.realpath(tree)

    def test_g3_worktree(self):
        self.reviewed(NO_STAMP)
        tree = self.worktree()
        got = self.held("worktree %s dirty 1" % tree)
        self.assertEqual((got["worktree"], got["dirty"]), (tree, 1))

    def test_g3_order(self):
        tip, merge = self.reviewed(NO_STAMP)
        parent = git(self.pear, "rev-parse", tip + "^")
        self.build(ROW, 1, tip, gate=G1 + " running")
        tree = self.worktree()
        self.green(parent, dirty={"start": 3, "end": 1})
        self.held("check %s started dirty 3" % G1)
        self.green(parent)
        self.held("check %s ran on %s, the tip is %s" % (G1, parent[:7], tip[:7]))
        self.green(tip)
        self.held("worktree %s dirty 1" % tree)
        os.remove(os.path.join(tree, "loose.txt"))
        self.ready(tip, merge)


class G1None(Green):
    """G1: a result that is absent, unparsed or no object, or holds no head and no dirt,
    asks no hold."""

    def test_g1_none(self):
        tip, merge = self.reviewed(NO_STAMP)
        self.build(ROW, 1, tip, gate=G1 + " exit 0")
        for body in (None, "", "[0]", '{"exit": 0}', '{"exit": 0, "head": 7, "dirty": [3]}'):
            self.result(G1, body)
            got = self.ready(tip, merge)
            self.assertEqual(got["gate"], {"id": G1, "exit": 0}, body)


class G2(Green):
    """G2: a running cell's load flake is decided by its rerun, one link only."""

    def flake(self, tip, flake="load", rerun=R1):
        self.result(F1, {"id": F1, "exit": 2, "head": tip, "dirty": {"start": 0, "end": 0},
                         "flake": flake, "rerun": rerun})

    def test_g2_rerun(self):
        tip, merge = self.reviewed(NO_STAMP)
        self.build(ROW, 1, tip, gate=F1 + " running")
        self.flake(tip)
        got = self.held("check %s still runs" % R1)
        self.assertEqual(got["gate"], {"id": R1, "exit": None})
        self.assertIn("gate %s running" % R1, self.seen()[1])
        self.green(tip, job=R1, rerun_of=F1)
        got = self.ready(tip, merge)
        self.assertEqual(got["gate"], {"id": R1, "exit": 0})
        self.assertIn("gate %s exit 0" % R1, self.seen()[1])
        self.result(R1, {"id": R1, "exit": 2, "head": tip, "rerun_of": F1})
        got = self.held("check %s exit 2, not green" % R1)
        self.assertEqual(got["gate"], {"id": R1, "exit": 2})

    def first_red(self):
        got = self.held("check %s exit 2, not green" % F1)
        self.assertEqual(got["gate"], {"id": F1, "exit": 2})

    def test_g2_not(self):
        tip, _ = self.reviewed(NO_STAMP)
        self.green(tip, job=R1, rerun_of=F1)
        self.build(ROW, 1, tip, gate=F1 + " running")
        self.flake(tip, flake="load, not rerun")
        self.first_red()
        self.flake(tip)
        self.build(ROW, 1, tip, gate=F1 + " exit 2")
        self.first_red()
        self.build(ROW, 1, tip, gate=F1 + " running")
        self.result(R1, {"id": R1, "exit": 2, "head": tip, "flake": "load", "rerun": R2})
        self.green(tip, job=R2, rerun_of=R1)
        self.first_red()
        self.flake(tip, rerun="R1")
        self.first_red()


class G4(Green):
    """G4: a stamp's commit, told by its paths and their line bounds, keeps the word."""

    def test_g4_a(self):
        self.seed()
        head, merge = self.reviewed(STAMP)
        tip = self.stamp(head)
        self.ready(tip, merge)

    def test_g4_b(self):
        self.seed()
        end, merge = self.reviewed(STAMP)
        tip = self.stamp(end)
        self.build(ROW, 1, tip)
        self.ready(tip, merge)
        self.green(tip)
        self.build(ROW, 1, tip, gate=G1 + " running")
        self.ready(tip, merge)

    def test_r1_fix_stall(self):
        """Review 1 R1: a stamp-shaped fix build after a review ruled `fix` is past that
        review's end, so it reads `built` and asks for review 2, as at the pin."""
        self.seed()
        self.put(os.path.join(self.pear, "Makefile"), STAMP)
        git(self.pear, "add", "Makefile")
        git(self.pear, "commit", "-q", "-m", "the stamp's line")
        head = self.on_branch(ROW, "ready-5.txt")
        self.row(ROW)
        self.build(ROW, 1, head)
        self.review(ROW, 1, "%s..%s" % (self.base(ROW)[:7], head[:7]), blocks="F1 README line",
                    ruling="fix")
        got, _ = self.seen()
        self.assertEqual((got["state"], got["next"]["text"]),
                         ("to fix", ROW + ": F1 README line"), got)
        tip = self.stamp(head, {"README.md": "# pear\n\nStatus: fixed.\n"})
        self.build(ROW, 2, tip, stage="fix of review 1")
        self.built("review 2: %s..%s" % (head[:7], tip[:7]))

    def near(self, makefile):
        self.seed()
        head, _ = self.reviewed(makefile)
        return head

    def test_g4_near(self):
        head = self.near(STAMP)
        for extra in ({"plugin/x.py": "x = 1\n"},
                      {"README.md": "# pear\n\nStatus: 0.0.2.\nmore\n"},
                      {"design/readme/rendered.sha256": "cccc  source\ndddd  rendered\nee\n"},
                      {"NICE_TO_HAVE.md": "# Nice\n\n| n1 | a row |\n| n2 | a row |\n| n3 |\n"},
                      {"README.md": b"# pear\n\0\1 0.0.2\n"}):
            tip = self.stamp(head, dict(STAMPED, **extra))
            self.built("review 2: %s..%s" % (head[:7], tip[:7]))
        # review 1 R2: a bound is exact, so a deleted version line (0/1) is no stamp's commit
        tip = self.stamp(head, dict(STAMPED, **{"plugin/.claude-plugin/plugin.json": "{\n}\n"}))
        self.built("review 2: %s..%s" % (head[:7], tip[:7]))
        # and neither is a mode change alone (0/0)
        git(self.pear, "branch", "-f", ROW, head)
        git(self.pear, "checkout", "-q", ROW)
        os.chmod(os.path.join(self.pear, "README.md"), 0o755)
        git(self.pear, "add", "README.md")
        git(self.pear, "commit", "-q", "-m", ROW + ": a mode")
        git(self.pear, "checkout", "-q", "main")
        tip = git(self.pear, "rev-parse", ROW)
        self.built("review 2: %s..%s" % (head[:7], tip[:7]))

    def test_g4_near_no_stamp_line(self):
        head = self.near(NO_STAMP)
        tip = self.stamp(head)
        self.built("review 2: %s..%s" % (head[:7], tip[:7]))
        self.build(ROW, 1, tip)
        self.built("review 2: %s..%s" % (head[:7], tip[:7]))
