"""d67b (design/packets/d67b-convert-log.md): the log's `convert` line, its fold and its
lint, and what holds after a conversion. Fixture L is d65's, imported in each test; draft D2
is d67a's. No verb writes the line in this packet, so `Base.by_hand` converts as d67c's verb
will: the draft's text at the imported file's path, the draft removed, the line appended
through `adrlog.record`, then `render`. Rows r6 and r7 are the packet's."""

import json
import os

from decisions import adr, adrlog
from tests.test_d67a_coverage_draft import D2_NAME, OWN, Base as D67aBase

DATE = "2026-12-09"
SOURCE = "the owner's conversion"
# ADR 9 accepted by hand with a statement it also retires, which I4 refuses
OWN_RETIRED = OWN.replace("from `spoold.conf`.\n", "from `spoold.conf`.\n"
                          "- 9.2 `spoold` MUST log each limit it reads.\n- retires 9.1\n") % ""


class Base(D67aBase):
    """Fixture L imported and committed, and the hand conversion."""

    def name_of(self, number):
        return next(n for n in sorted(os.listdir(self.path("decisions")))
                    if n.startswith("%04d-" % number))

    def by_hand(self, number, draft=None):
        """Convert imported ADR `number` by hand from its draft in `proposed/` (or `draft`,
        written there first); the convert line appended, as `adrlog.record` writes it."""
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
        adrlog.append(self.path("decisions", adrlog.LOG), event)
        code, out, err = self.run_cli("render")
        self.assertEqual(code, 0, out + err)
        return event

    def converted_2(self):
        self.converted_setup()
        self.write_d2()
        return self.by_hand(2)

    def append(self, event):
        adrlog.append(self.path("decisions", adrlog.LOG), event)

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
        self.assertTrue(lines[0].endswith(" import ADR 2 Three limits: adds 2.0"), out)
        self.assertEqual(lines[1], convert)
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

    def test_r6_record_refuses_an_unknown_event(self):
        with self.assertRaises(ValueError) as caught:
            adrlog.record("renumber", None, "", DATE)
        self.assertIn("accept, reject, import, convert", str(caught.exception))
