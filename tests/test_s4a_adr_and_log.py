"""s4a (design/packets/s4a-adr-and-log.md): the S4 rows of the ADR parser, `precise` and
the log's lint, rulings R1 to R10. Fixture L is d65's, imported in each test that needs a
log; draft D2 is d67a's; `Base.by_hand` and `Base.set_line` are d67b's. The daemon is the
made-up `spoold`."""

import os
import shutil
import tempfile
import unittest

from decisions import adr, adrlog
from tests import test_d56_preferences_hierarchy as d56
from tests.test_d67a_coverage_draft import D2, OWN
from tests.test_d67b_convert_log import DATE, SOURCE, Base

DOC = OWN % ""
TEN = "0009-limits-as-set.md"


def fronted(text, *lines):
    """`text` with `lines` added last in its front matter."""
    return text.replace("\n---\n# ADR", "\n%s\n---\n# ADR" % "\n".join(lines), 1)


def refused(sentence):
    return adr.precise(sentence)[0]


class R1(unittest.TestCase):
    """R1: a byte-order mark is `Malformed` at line 1, naming the mark."""

    def test_r1_a_byte_order_mark(self):
        with self.assertRaises(adr.Malformed) as caught:
            adr.parse("﻿" + DOC)
        self.assertEqual(caught.exception.line, 1)
        self.assertIn("byte-order mark", caught.exception.message)

    def test_r1_retires_n0_still_parses(self):
        parsed = adr.parse(DOC.replace("from `spoold.conf`.\n",
                                       "from `spoold.conf`.\n- retires 2.0\n"))
        self.assertEqual(parsed.removes, {"2.0": ("retires", None)})

if __name__ == "__main__":
    unittest.main()
