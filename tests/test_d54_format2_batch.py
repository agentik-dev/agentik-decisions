"""d54 (design/packets/d54-format2-batch.md): `ask` on a format-2 ledger, its acceptance
part, `accept --except`, and the three skills. The fixture is d48's and d53's: a temp git
repo made by `git init` and `init --format 2`, the design's ADRs as drafts, ADRs 3 and 5
accepted where 9 and 11 remove their statements, and one open question written by `new`.
The project is the made-up print daemon `spoold`. Rows r1 to r6 are the packet's."""

import hashlib
import json
import os
import shutil
import subprocess
from unittest import mock

from decisions import adr, adrlog, common, format2_ask, questions, selector
from tests.test_d45_format_guard import snapshot
from tests.test_d46_adr_log import make
from tests.test_d48_format2_writes import ADR3, ADR5, ADR9, ADR10, PROSE_ADR3, S101, S102, Base
from tests.test_d53_format2_questions import DRAFTED, new_argv

DESIGN = {3: ADR3, 5: ADR5, 9: ADR9, 10: ADR10}
RETIRES_7 = make(13, ["- 13.1 `spoold` MUST log each refusal to `refused.log`.",
                      "- retires 7.1"], status="proposed", title="Refusals logged")


def many(number, count, first=1):
    return make(number, ["- %d.%d `spoold` MUST serve `job%d`." % (number, k, k)
                         for k in range(first, first + count)],
                status="proposed", area="Queue", title="Jobs %d" % number)


class Ask(Base):

    def made(self, drafts=DESIGN, accept=(3, 5), question=True):
        repo = self.repo(drafts=drafts)
        for number in accept:
            self.ok("accept", str(number), "--source", "s")
        self.ledger = os.path.join(repo, "DECISIONS.md")
        self.asked = os.path.join(repo, "OPEN-QUESTIONS.md")
        if question:
            self.ok(*new_argv())
        return repo

    def ask(self, *argv):
        code, out, err = self.run_cli("ask", *argv)
        self.assertEqual(code, 0, out + err)
        calls = json.loads(out)
        return [q for call in calls for q in call["questions"]], err

    def block(self, number):
        return next(b for b in questions.parse(self.read(self.asked)).blocks
                    if b.number == number)


class R1(Ask):

    def test_r1_format1_ask_is_format1s(self):
        repo = os.path.join(self.tmp, "one")
        os.makedirs(repo)
        subprocess.run(["git", "-C", repo, "init", "-q", "-b", "main"], check=True)
        os.chdir(repo)
        self.ok("init")
        self.ok(*new_argv())
        self.asked = os.path.join(repo, "OPEN-QUESTIONS.md")
        with mock.patch.object(format2_ask, "ready", side_effect=AssertionError("format 2")):
            asked, err = self.ask()
        self.assertEqual(asked, [selector.question_of(self.block(1))])
        self.assertNotIn("draft", err)

    def test_r1_asks_the_open_question_and_writes_no_ledger(self):
        self.made(drafts={}, accept=())
        before = self.read(self.ledger)
        asked, _err = self.ask()
        self.assertEqual(asked, [selector.question_of(self.block(1))])
        self.assertEqual(self.read(self.ledger), before)

    def test_r1_typed_block_is_skipped_with_format1_warning(self):
        self.made(drafts={}, accept=())
        text = self.read(self.asked)
        label = "**%s**" % questions.LABELS[1]
        self.write(self.asked, text.replace(label, "An owner's line.\n\n" + label, 1))
        before = snapshot(os.path.dirname(self.ledger))
        asked, err = self.ask()
        self.assertEqual(asked, [])
        self.assertIn("ask: question 1 holds lines typed since it was written; run agentik "
                      "decisions answer 1 --other for it first; not asked", err)
        self.assertEqual(snapshot(os.path.dirname(self.ledger)), before)

    def test_r1_render_and_base_line_go_to_the_question_file_alone(self):
        self.made(drafts={}, accept=())
        ledger = self.read(self.ledger)
        old = self.block(1)
        reworded = old.text.replace("to any peer", "to every peer")
        self.assertNotEqual(reworded, old.text)
        with mock.patch.object(selector, "render", return_value=(reworded + "\n", None)):
            asked, _err = self.ask()
        now = self.block(1)
        self.assertIn("to every peer", now.text)
        tag = selector.render_tag(os.path.dirname(self.asked),  # s4e R1, r1 N4: its mark
                                  selector.renderer_version(selector.renderer()))
        self.assertTrue(questions.is_rendered(now, tag))
        self.assertEqual(asked, [selector.question_of(now)])
        self.assertEqual(self.read(self.ledger), ledger)

    def test_r1_rendered_write_fails_exits_2(self):
        repo = self.made(drafts={}, accept=())
        old = self.block(1)
        reworded = old.text.replace("to any peer", "to every peer")
        before = snapshot(repo)

        def failing(src, dst):
            raise OSError(28, "No space left on device")
        with mock.patch.object(selector, "render", return_value=(reworded + "\n", None)), \
                mock.patch.object(common.os, "replace", failing):
            code, out, err = self.run_cli("ask")
        self.assertEqual(code, 2, out + err)
        self.assertIn("OPEN-QUESTIONS.md: unwritable:", " ".join((out + err).split()))
        self.assertEqual(snapshot(repo), before)


class R2(Ask):
    # c2 R1: the prose tests, on the prose form of the shared fixture
    PROSE = ("test_r2_no_draft_ready_no_question",)

    def preview_head(self, *numbers):
        out = self.ok("accept", *map(str, numbers), "--preview")
        lines = out.splitlines(keepends=True)
        stop = next(i for i, line in enumerate(lines) if line.startswith("--- "))
        return "".join(lines[:stop])

    def test_r2_acceptance_question_is_last(self):
        self.made()
        asked, _err = self.ask()
        self.assertEqual(len(asked), 2)
        self.assertEqual(asked[0]["header"], "Decision 11")
        last = asked[-1]
        self.assertEqual(last["header"], "Accept")
        self.assertEqual([o["label"] for o in last["options"]],
                         ["Accept all (Recommended)", "Accept all but", "Discuss first"])
        self.assertEqual(last["options"][1]["description"],
                         "Name the statements to leave out. Each stays in a draft, and the "
                         "rest are recorded.")
        self.assertEqual(last["question"], self.preview_head(9, 10) + "Record these as worded?")
        self.assertFalse(last["multiSelect"])

    def test_r2_agy_form(self):
        self.made()
        asked, _err = self.ask("--format", "agy")
        last = asked[-1]
        self.assertEqual(last["question"],
                         "[Accept] " + self.preview_head(9, 10) + "Record these as worded?")
        self.assertEqual(last["options"][0],
                         "(Recommended) Accept all: Records each statement above as worded.")
        self.assertEqual(last["options"][2],
                         "Discuss first: Records nothing. The drafts stay as they are.")
        self.assertFalse(last["is_multi_select"])

    def test_r2_no_draft_ready_no_question(self):
        self.made(drafts={3: PROSE_ADR3}, accept=(3,))
        asked, err = self.ask()
        self.assertEqual([q["header"] for q in asked], ["Decision 4"])
        self.assertNotIn("draft", err)

    def test_r2_ready_left_out_with_one_line_each(self):
        self.made(drafts={**DESIGN, 13: RETIRES_7})
        self.ok("propose", "--title", "Placeholder", "--area", "CLI")      # draft 15
        self.ok(*new_argv(title="Diagnostics socket two", extra=DRAFTED[:2] + [
            "--statement", "`spoold` MUST serve `Diag.Dump` on `admin.sock`."]))   # 16
        asked, err = self.ask()
        self.assertEqual([q["header"] for q in asked], ["Decision 14", "Decision 16", "Accept"])
        lines = err.splitlines()
        self.assertEqual(len([l for l in lines if l.startswith("ask: draft ADR 13 ")]), 1)
        self.assertEqual(len([l for l in lines if l.startswith("ask: draft ADR 15 ")]), 1)
        self.assertIn("removes 7.1, which is not in force", err)
        self.assertNotIn("ADR 16", err)
        self.assertIn("Accept: 2 ADRs, 3 statements.", asked[-1]["question"])

    def test_r2_ready_part_stops_at_30_statements(self):
        self.made(drafts={20: many(20, 16), 21: many(21, 15)}, accept=(), question=False)
        asked, err = self.ask()
        self.assertEqual(len(asked), 1)
        self.assertTrue(asked[0]["question"].startswith("Accept: 1 ADR, 16 statements.\n"))
        self.assertIn("ADR 20 Jobs 20 (Queue)", asked[0]["question"])
        self.assertNotIn("ADR 21", asked[0]["question"])
        self.assertEqual(err, "ask: draft ADR 21 is not asked: its 15 statements would take "
                              "the acceptance part past 30; it enters the next batch\n")

    def test_r2_ready_first_draft_whatever_its_size(self):
        self.made(drafts={20: many(20, 31)}, accept=(), question=False)
        asked, err = self.ask()
        self.assertEqual(len(asked), 1)
        self.assertTrue(asked[0]["question"].startswith("Accept: 1 ADR, 31 statements.\n"))
        self.assertEqual(err, "")

    def test_r2_ready_large_first_then_one(self):
        self.made(drafts={20: many(20, 31), 21: many(21, 1)}, accept=(), question=False)
        asked, err = self.ask()
        self.assertTrue(asked[0]["question"].startswith("Accept: 1 ADR, 31 statements.\n"))
        self.assertNotIn("ADR 21", asked[0]["question"])
        self.assertEqual(err, "ask: draft ADR 21 is not asked: its 1 statement would take "
                              "the acceptance part past 30; it enters the next batch\n")
        asked, err = self.ask("20")
        self.assertEqual(len(asked), 1)
        self.assertTrue(asked[0]["question"].startswith("Accept: 1 ADR, 31 statements.\n"))
        self.assertEqual(err, "")

    def test_r2_ready_ask_n_takes_a_draft_number(self):
        self.made()
        asked, _err = self.ask("9")
        self.assertEqual(len(asked), 1)
        self.assertEqual(asked[0]["question"], self.preview_head(9) + "Record these as worded?")
        asked, _err = self.ask("11", "10")
        self.assertEqual([q["header"] for q in asked], ["Decision 11", "Accept"])
        self.assertIn("Accept: 1 ADR, 2 statements.", asked[-1]["question"])
        repo = os.path.dirname(self.ledger)
        said = self.refused(repo, "ask", "99")
        self.assertIn("99 is no open question", said)


S111 = "`spoold` MUST hold no more than `max_jobs` queued jobs."
ADR14 = make(14, ["- 14.1 `spoold` MUST refuse a job past `max_jobs`.",
                  "- 14.2 %s (rewords 5.1)" % S111], status="proposed", area="Queue",
             title="Queue bound kept")


class R3(Ask):

    def drafts(self):
        place = os.path.join(self.decisions, "proposed")
        return {n: self.read(os.path.join(place, n)) for n in sorted(os.listdir(place))}

    def test_r3_accept_except(self):
        repo = self.made()
        out = self.ok("accept", "9", "10", "--except", "10.2", "--source", "s")
        ten = self.read(self.placed(10))
        self.assertIn("- 10.1 " + S101, ten)
        self.assertNotIn("10.2", ten)
        self.assertEqual(adrlog.lint(self.decisions), [])
        twelve = self.drafts()["0012-a-full-queue-has-its-own-exit-status.md"]
        self.assertIn("- 12.1 %s\n" % S102, twelve)
        self.assertIn("Statement 10.2 was left out of ADR 10 at its acceptance on %s."
                      % format2_ask.ask.today(), twelve)
        self.assertEqual(adr.parse(twelve).area, "CLI")
        view = self.read(self.ledger)
        self.assertIn("9.1", view)
        self.assertIn(S101, view)
        self.assertNotIn(S102, view)
        self.assertIn("Recorded: ADR 9, ADR 10.\n", out)
        self.assertIn("Left in draft ADR 12: 12.1 (was 10.2) %s\n" % S102, out)
        self.ok("render", "--check")
        self.ok("accept", "12", "--source", "s")
        self.assertIn(S102, self.read(self.ledger))
        self.assertTrue(repo)

    def test_r3_edges_only_statement_left_out(self):
        self.made(accept=(3,), question=False)
        five = os.path.join(self.decisions, "proposed", "0005-draft.md")
        before = self.read(five)
        out = self.ok("accept", "5", "9", "--except", "5.1", "--source", "s")
        self.assertEqual(self.read(five), before)
        self.assertIn("Recorded: ADR 9.\n", out)
        self.assertIn("Not accepted: ADR 5, every statement it adds left out; its draft stays "
                      "as it is.\n", out)
        self.assertNotIn("Left in draft", out)
        self.assertEqual(sorted(self.drafts()), ["0005-draft.md", "0010-draft.md"])

    def test_r3_edges_removals_alone_not_accepted(self):
        repo = self.made(question=False)
        nine = os.path.join(self.decisions, "proposed", "0009-draft.md")
        before = self.read(nine)
        out = self.ok("accept", "9", "10", "--except", "9.1", "--source", "s")
        self.assertEqual(self.read(nine), before)
        self.assertIn("Recorded: ADR 10.\n", out)
        self.assertNotIn("removed", out)
        self.assertNotIn("Left in draft", out)
        self.assertIn("Not accepted: ADR 9, every statement it adds left out; its draft stays "
                      "as it is.\n", out)
        self.assertEqual(sorted(self.drafts()), ["0009-draft.md"])
        said = self.refused(repo, "accept", "9", "--except", "9.1", "--source", "s")
        self.assertIn("every ADR of the batch is left with no added statement", said)

    def test_r3_edges_reviewers_case(self):
        repo = self.made(question=False)
        said = self.refused(repo, "accept", "9", "10", "--except", "9.1", "--except", "10.1",
                            "--except", "10.2", "--source", "s")
        self.assertIn("every ADR of the batch is left with no added statement", said)

    def test_r3_edges_except_names_no_draft(self):
        repo = self.made()
        for argv in (["--except", "12.1", "--source", "s"],
                     ["--except", "10.2", "--except", "9.7", "--source", "s"],
                     ["--except", "ten", "--source", "s"], ["--except", "11.1", "--preview"]):
            said = self.refused(repo, "accept", "9", "10", *argv)
            self.assertIn("--except", said)
        self.assertIn("--except 12.1 names no statement that a draft of the batch adds",
                      self.refused(repo, "accept", "9", "10", "--except", "12.1",
                                   "--source", "s"))

    def test_r3_edges_rewords_kept(self):
        self.made(drafts={3: ADR3, 5: ADR5, 14: ADR14}, accept=(5,), question=False)
        out = self.ok("accept", "14", "--except", "14.2", "--source", "s")
        made = self.drafts()["0015-queue-bound-kept.md"]
        self.assertIn("- 15.1 %s (rewords 5.1)\n" % S111, made)
        self.assertIn("Left in draft ADR 15: 15.1 (was 14.2) %s\n" % S111, out)
        self.ok("accept", "15", "--source", "s")
        self.assertIn(S111, self.read(self.ledger))

    def test_r3_edges_preview(self):
        repo = self.made()
        before = snapshot(repo)
        out = self.ok("accept", "9", "10", "--except", "10.2", "--preview")
        self.assertEqual(snapshot(repo), before)
        self.assertTrue(out.startswith("Accept: 2 ADRs, 2 statements.\n"), out)
        self.assertIn("\nleft in a draft: 10.2 %s\n--- DECISIONS.md" % S102, out)

    def test_r3_edges_all_or_none(self):
        steps = 0
        while True:
            steps += 1
            repo = self.made() if steps == 1 else self.again()
            before = snapshot(repo)
            real, calls = os.replace, []

            def failing(src, dst, _real=real, _calls=calls, _at=steps):
                _calls.append(dst)
                if len(_calls) == _at:
                    raise OSError(28, "No space left on device")
                return _real(src, dst)
            with mock.patch.object(common.os, "replace", failing):
                code, out, err = self.run_cli("accept", "9", "10", "--except", "10.2",
                                              "--source", "s")
            if code == 0:
                break
            self.assertEqual(code, 2, out + err)
            self.assertEqual(snapshot(repo), before, steps)
        self.assertGreater(steps, 5)
        self.assertTrue(any("0012-" in d for d in calls))

    def again(self):
        os.chdir(self.tmp)
        shutil.rmtree(os.path.join(self.tmp, "spoold"))
        return self.made()


SKILLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plugin",
                      "skills")
# The sha256 of each skill's front matter at the pin, its first 16 hex digits: R4 to R6
# leave it byte-identical.
FRONT = {"ask": "f398be4236f8bc22", "decisions": "93e5ef521c1f47b3",
         "instruct": "3f9736263d35cdc3"}


def skill(name):
    with open(os.path.join(SKILLS, name, "SKILL.md"), encoding="utf-8", newline="") as handle:
        return handle.read()


class Skills(Base):

    def flat(self, name):
        return " ".join(skill(name).split())

    def test_r4_ask_skill(self):
        text = self.flat("ask")
        for needed in ("opens with `format: 2`",
                       "`agentik-decisions answer N (--pick LABEL | --other TEXT) --source S "
                       "[--area A | --no-entry]`",
                       "`agentik-decisions accept N... --source S`", "`--except N.K`",
                       "so the commit holds that file alone",
                       "an answer to a question with no draft N, `--other` included, names "
                       "`--area A` or `--no-entry`",
                       "the `Recorded:` lines", "`Accept all but`", "`Discuss first` records "
                       "nothing", "is not asked again in this one"):
            self.assertIn(needed, text, needed)

    def test_r5_decisions_skill(self):
        text = self.flat("decisions")
        for needed in ("is a live view: `agentik-decisions render` generates `DECISIONS.md`",
                       "`agentik-decisions propose --title T --area A`", "`agentik-decisions "
                       "log N.K`", "`show N --full`", "cited as `N.K`",
                       "`agentik-decisions accept N... --source S`"):
            self.assertIn(needed, text, needed)

    def test_r6_instruct_skill(self):
        text = self.flat("instruct")
        for needed in ("Classify the owner's word, on a format-2 ledger",
                       "A precise standing rule becomes a draft ADR",
                       "is a soft remark. Read the preferences once",
                       "`agentik decisions accept N --preview`",
                       "`agentik decisions accept N --source S`"):
            self.assertIn(needed, text, needed)
        self.assertLess(text.index("0. **Classify"), text.index("1. **One session"))

    def test_r6_front_matter_unchanged(self):
        for name, digest in FRONT.items():
            text = skill(name)
            front = text[:text.index("\n---\n", 4) + 5]
            with self.subTest(skill=name):
                self.assertEqual(hashlib.sha256(front.encode()).hexdigest()[:16], digest)
