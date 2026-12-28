"""The committed order files carry the circuit that is declared today.

The generator compares its files before it publishes them. This test asks again for the
files that Git holds, because those are what somebody orders. Files that were made from
another source cannot answer. Then the test says so in a warning, and the release command
keeps its first gate open until they are made again.
"""

import unittest
from warnings import warn

from pcb.board.generate import GENERATED, NAME, circuit_findings
from pcb.harness.base.pcbnew.model_export import source_digest
from pcb.harness.base.pcbnew.render.fabrication import DO_NOT_ORDER
from pcb.release.order_files import order_file_findings
from pcb.release.outputs import freshness_findings
from pcb.release.reading import read_object


class CommittedFilesTest(unittest.TestCase):
    def test_committed_files_carry_the_declared_circuit(self) -> None:
        source = source_digest()
        made_from = str(read_object(GENERATED / "3d-models.json")["source_digest"])
        if made_from != source:
            reason = (
                f"not compared with the circuit: hardware/pcb/generated was made from "
                f"source {made_from[:12]}, and the source is now {source[:12]}. "
                "Run `just pcb`, then `just cad`."
            )
            # A skipped test alone shows only as a letter in the output of the suite.
            warn(reason, stacklevel=1)
            self.skipTest(reason)
        self.assertEqual(tuple(freshness_findings(GENERATED, source)), ())
        # Work that is still declared open forbids the order, but the files are right.
        disagreements = [
            finding
            for finding in order_file_findings(GENERATED, NAME)
            if DO_NOT_ORDER not in finding
        ]
        self.assertEqual(disagreements, [])
        self.assertEqual(circuit_findings(GENERATED), ())


if __name__ == "__main__":
    unittest.main()
