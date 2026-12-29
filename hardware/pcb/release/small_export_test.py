"""A small, complete export that every gate of the prototype stage accepts.

It is built with the writers of the generator, so the gates are tested against the real
file formats. Only what KiCad, Blender and the simulator write is made up. Each test
of the gates then breaks one thing.
"""

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from cad.harness.base.provenance import record_provenance
from pcb.harness import Placement
from pcb.harness.base.pcbnew.layout import BoardLayout
from pcb.harness.base.pcbnew.render.assembly import write_assembly
from pcb.harness.base.pcbnew.render.assembly_test import NATIVE
from pcb.harness.base.pcbnew.render.bom import write_bom
from pcb.harness.base.pcbnew.render.bom_test import definition, order_board, place
from pcb.harness.base.pcbnew.render.fabrication import (
    ORDER_NOTE,
    FabricationPackage,
    fabrication_files,
    fabrication_layers,
    order_note,
    package_fabrication,
)
from pcb.harness.base.pcbnew.render.report import (
    OUTPUT_HASHES,
    hash_outputs,
    hash_tests,
)
from pcb.harness.base.pcbnew.stackup import BoardIdentity
from pcb.harness.base.pcbnew.stackup_test import six_layers
from pcb.release.accepted_parts import Acceptance
from pcb.release.gates import ReleaseCase
from pcb.release.order_files import placed_products
from pcb.release.sourcing import board_demands, kit_demands
from shared.components import COMPONENTS, SK9822, TCA9554
from shared.sourcing import Lifecycle

NAME = "sample"
DIGEST = "0123456789abcdef"
LAYERS = 6
PRINT_FILE = "board-case.stl"
# The day on which an approved part was last looked up.
TODAY = max(spec.sourcing.checked for spec in COMPONENTS.values())
OUTLINE = """\
%FSLAX46Y46*%
%MOMM*%
X0Y0D02*
X40000000Y0D01*
X40000000Y-60000000D01*
X0Y-60000000D01*
X0Y0D01*
M02*
"""


def write_json(path: Path, content: object) -> None:
    path.write_text(json.dumps(content))


def seal(generated: Path) -> None:
    """Record the present files as the finished export."""
    write_json(generated / OUTPUT_HASHES, hash_outputs(generated))


def _write_export(generated: Path, tests: Path) -> None:
    circuit = order_board()
    # A chip with a warning to the buyer, and an LED that must be soldered within a day.
    place(circuit, "U1", definition(TCA9554), Placement(-10, -10))
    place(circuit, "U2", definition(SK9822), Placement(10, -10))
    circuit.layout = BoardLayout(
        copper_layers=LAYERS,
        stackup=replace(six_layers(), mask_color="Green"),
        identity=BoardIdentity("SAMPLE", "B", "2026-12-24"),
    )
    write_bom(circuit, generated / "bom.csv")
    (generated / "positions.csv").write_text(
        f"{NATIVE}U1,native,,10.0,-40.0,0.0,top\nU2,native,,30.0,-40.0,0.0,top\n"
    )
    write_assembly(circuit, generated)
    write_json(
        generated / "manifest.json",
        {
            "copper_layers": LAYERS,
            "revision": "B",
            "remaining": [],
            "electrical_checks": {"tests": hash_tests(tests)},
        },
    )
    write_json(generated / "3d-models.json", {"source_digest": DIGEST})
    write_json(
        generated / "drc.json",
        {"violations": [], "unconnected_items": [], "schematic_parity": []},
    )
    first_page = {"path": "/", "violations": list[object]()}
    write_json(generated / "erc.json", {"sheets": [first_page]})
    checks = generated / "electrical-checks"
    checks.mkdir()
    write_json(
        checks / "results.json",
        {
            "complete": True,
            "cases": {
                "hardware.pcb.board.tests.rail_test.test_drop[1.5]": {
                    "status": "passed"
                }
            },
        },
    )
    _write_fabrication(generated, order_note(circuit, _package()))
    seal(generated)


def _package() -> FabricationPackage:
    return FabricationPackage(NAME, (), "6 layers, 1.6 mm, number 1")


def _write_fabrication(generated: Path, note: str) -> None:
    folder = generated / "fabrication"
    folder.mkdir()
    for name in fabrication_files(NAME, LAYERS):
        content = "M48\nM30\n" if name.endswith(".drl") else OUTLINE
        (folder / name).write_text(content)
    (folder / ORDER_NOTE).write_text(note)
    pack(generated)


def pack(generated: Path) -> None:
    """Zip the fabrication folder again after a test changed it."""
    package_fabrication(
        generated / "fabrication",
        NAME,
        fabrication_layers(LAYERS),
        generated / f"{NAME}-fabrication.zip",
    )


def _write_printed_parts(folder: Path) -> None:
    """One print file, tied to the present CAD source as the real ones are."""
    folder.mkdir()
    (folder / PRINT_FILE).write_text("solid case\nendsolid case\n")
    manifest: dict[str, object] = {"checks_passed": True, "outputs": [PRINT_FILE]}
    record_provenance(folder, manifest)
    write_json(folder / "manifest.json", manifest)


def _accept_parts(generated: Path) -> dict[str, Acceptance]:
    """Say yes to every part that no page calls active, as an owner could."""
    soldered = board_demands(placed_products(generated).values())
    return {
        demand.spec.key: Acceptance("Enough spares are bought.", TODAY)
        for demand in (*kit_demands(), *soldered)
        if demand.spec.sourcing.lifecycle is Lifecycle.NOT_STATED
    }


class SmallExportCase(unittest.TestCase):
    """Give each test its own copy of the export and a case that describes it."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.generated = self.root / "generated"
        self.generated.mkdir()
        tests = self.root / "tests"
        tests.mkdir()
        (tests / "rail_test.py").touch()
        _write_export(self.generated, tests)
        printed_parts = self.root / "printed-parts"
        _write_printed_parts(printed_parts)
        self.case = ReleaseCase(
            name=NAME,
            generated=self.generated,
            tests=tests,
            printed_parts=printed_parts,
            evidence=self.root / "evidence",
            today=TODAY,
            source_digest=DIGEST,
            uncommitted=(),
            erc_allowances=(),
            accepted_parts=_accept_parts(self.generated),
            assumptions={},
            # The copper files of this export are empty.
            circuit_findings=lambda _: (),
        )

    def edit(self, name: str, old: str, new: str) -> None:
        """Change a text file of the export, and insist that the change took."""
        path = self.generated / name
        content = path.read_bytes().decode()
        self.assertIn(old, content)
        path.write_bytes(content.replace(old, new).encode())
