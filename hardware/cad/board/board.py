"""The finished product, composed from named components.

Three parts are printed, the circuit board comes with its mounted parts from KiCad's
export, and everything else is bought. The assembly pictures, the fit check and the
exported files all start from this one list.
"""

from pathlib import Path

from cad.components.electronics.off_board import off_board_parts
from cad.components.electronics.pcb_assembly import PcbAssembly
from cad.components.printable.board_case import BoardCase
from cad.components.printable.hatch_cover import HatchCover
from cad.components.printable.tile_plate import TilePlate
from cad.harness.base.pcb import PcbSnapshot
from cad.harness.base.registry import ModelRegistry
from shared.dimensions import PI_REFERENCE_MODEL, PiModel

PCB_MODEL = Path(__file__).resolve().parents[2] / "pcb/generated/chess-board.glb"


class Board(ModelRegistry):
    """One chess board with the Pi of the kit, or with another supported one."""

    def __init__(
        self,
        pcb: PcbSnapshot | None = None,
        source: Path = PCB_MODEL,
        model: PiModel = PI_REFERENCE_MODEL,
    ) -> None:
        super().__init__()
        self.pcb_definition = pcb or PcbSnapshot.read(
            source.with_name("pcb-components.json")
        )
        self.case = self.add(BoardCase())
        self.plate = self.add(TilePlate())
        self.hatch_cover = self.add(HatchCover())
        self.pcb = self.add(PcbAssembly(source, self.pcb_definition))
        self.off_board = tuple(self.add(part) for part in off_board_parts(model))
        self.pcb_parts = {part.reference: part for part in self.pcb_definition.parts}
        self.sensors = {
            square: self.pcb_parts[reference]
            for square, reference in self.pcb_definition.sensors.items()
        }
        self.leds = {
            square: self.pcb_parts[reference]
            for square, reference in self.pcb_definition.leds.items()
        }
        self.validate()
