"""a3-prose-import (design/packets/a3-prose-import.md): `migrate --import` makes each entry
in force an ADR in prose and writes no statement `N.0`. Rows r1 to r3 are the packet's
rulings: r1 the import, r2 the status of an imported ADR, r3 `--plan` and the help. The flow
case imports a ledger of three entries and one Superseded line, then reads it with `render`,
`show` and the lint. The project is the made-up spool daemon `spoold`; every folder is made
under a temp dir."""

from decisions import adrlog
from tests.test_d46_adr_log import Folder, make, name, prose


class R2Folder(Folder):
    """R2 on a hand-built folder: an import with `N.0`, one in prose, one superseded."""

    N0 = make(4, ["- 4.0 `spoold` keeps each job's spool file."], status="imported",
              title="Spool files")
    PROSE = prose(5, "`spoold` names each spool file by its job.", title="Names")
    EMPTY = make(6, [""], status="superseded", area="Superseded", title="Old queue")
    LATER = prose(7, "`spoold` names each spool file by its owner.", title="Owners",
                  supersedes="5")

    def test_r2_each_import_kind(self):
        for number, text in ((4, self.N0), (5, self.PROSE), (6, self.EMPTY)):
            self.put(name(number), text)
            self.log(number, text, "import")
        state = adrlog.fold(self.folder)
        self.assertEqual([state.status(n) for n in (4, 5, 6)],
                         ["imported", "accepted", "superseded"])
        self.assertEqual([n for n, _p in adrlog.in_prose(state)], [5])
        self.put(name(7), self.LATER)
        self.log(7, self.LATER)
        state = adrlog.fold(self.folder)
        self.assertEqual([state.status(n) for n in (4, 5, 6, 7)],
                         ["imported", "superseded", "superseded", "accepted"])
