"""d65 (design/packets/d65-migrate-import.md): `migrate --import`, a format-1 ledger made a
format-2 one in one write. Fixture L is d64's ledger with a question file whose block 7 is
whole; fixture M adds a CLAUDE.md block and a front matter `branch: trunk`. The project is
the made-up spool daemon `spoold`. Rows r1 to r8 are the packet's."""

import hashlib
import json
import os
import shutil
from unittest import mock

from decisions import adr, adrlog, migrate, questions, render
from decisions.common import Refusal
from tests.test_d45_format_guard import snapshot
from tests.test_d64_migrate_plan import (E1, E2, E3, E6, BULLET, LEDGER, Base as D64Base,
                                         QUESTIONS as BROKEN, git)

ANSWERED = ("- 8. Queue size: ten (2026-01-07; the owner)",
            "- Printer count: one (2026-01-08; the owner)")
BLOCK7 = "\n".join([
    "## 7. Retry count", "",
    "**Where things stand.** A failed job is retried once.", "",
    "**The choice.** How many times a failed job is retried.", "",
    "**What each answer sets in motion.**", "",
    "- **Once (Recommended).** The daemon retries a job once.",
    "- **Twice.** The daemon retries a job twice.", "",
    "**Recommendation.** Once, since a second retry rarely helps.", "",
    "**Your answer:**", ""])
HEAD = "# Decisions for the owner\n\n"
QUESTIONS = HEAD + BLOCK7 + "\n## Answered\n\n" + "\n".join(ANSWERED) + "\n"
DRAFT = ("---\nadr: 9\ntitle: Limits as set\nstatus: proposed\narea: Build\ndate: 2026-12-01\n"
         "---\n# ADR 9: Limits as set\n\n## Context\nThe limits move to a file.\n\n"
         "## Decision\n%s\n\n## Consequences\n")
REWORDS = "- 9.1 `spoold` MUST read its three limits from `spoold.conf`. (rewords 2.0)"


def sha(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


class Base(D64Base):

    def build(self, text=LEDGER, questions=QUESTIONS, name="spoold"):
        return super().build(text, questions, name)

    def path(self, *parts):
        return os.path.join(self.repo, *parts)

    def read(self, *parts):
        with open(self.path(*parts), "rb") as handle:
            return handle.read()

    def imported(self, *argv):
        code, out, err = self.run_cli("migrate", "--import", *argv)
        self.assertEqual(code, 0, out + err)
        return out

    def adr_file(self, number):
        folder = self.path("decisions")
        name = next(n for n in sorted(os.listdir(folder)) if n.startswith("%04d-" % number))
        return self.read("decisions", name).decode("utf-8")

    def log(self):
        return [json.loads(line) for line in self.read("decisions", "log.jsonl").splitlines()]

    def check(self, code=0):
        found, out, err = self.run_cli("render", "--check")
        self.assertEqual(found, code, out + err)
        return out.splitlines()


class Statements(Base):
    """R3: statement N.0."""

    def test_r3_n0_adds_nothing_else(self):
        head = "---\nadr: 4\ntitle: T\nstatus: imported\narea: A\ndate: 2026-01-01\n---\n" \
               "# ADR 4: T\n\n## Context\n\n## Decision\n%s\n\n## Consequences\n"
        for lines in (("- 4.0 One.", "- 4.1 `x` MUST hold."), ("- 4.0 One.", "- retires 2.0")):
            with self.assertRaises(adr.Malformed) as caught:
                adr.parse(head % "\n".join(lines))
            self.assertIn("4.0 adds no other statement", str(caught.exception))
        parsed = adr.parse(head % "- 4.0 One (rewords 2.1) and (replaces 3.1)")
        self.assertEqual((parsed.adds, parsed.removes),
                         ({"4.0": "One (rewords 2.1) and (replaces 3.1)"}, {}))
