"""What the files must drill and draw, from the declared board and the placed parts."""

from collections.abc import Iterator
from dataclasses import dataclass

from pcb.harness.base.circuit import Circuit
from pcb.harness.base.geometry import Side
from pcb.harness.base.net import Net
from pcb.harness.base.pcbnew.layout import Fiducial
from pcb.harness.base.pcbnew.point import Point
from pcb.harness.base.pcbnew.route import CopperLayer

from .excellon import Hole
from .holes import WantedHole
from .lands import Land, file_place, lands
from .order_files import PlacedPart
from .prints import Print
from .shapes import Place, Shape, words


@dataclass(frozen=True)
class WantedVia:
    """A via with the diameter of its pad, which is the same on every layer."""

    hole: Hole
    diameter_mm: float

    @property
    def name(self) -> str:
        return f"the via at {words(self.hole.centre)}"


@dataclass(frozen=True)
class WantedBoard:
    """Every pad, hole, track and mark, in the coordinates of the files.

    ``tracks`` holds those of every layer, from top to bottom.
    """

    pads: tuple[Land, ...]
    screws: tuple[WantedHole, ...]
    vias: tuple[WantedVia, ...]
    tracks: tuple[tuple[Shape, ...], ...]
    marks: tuple[tuple[Fiducial, Place], ...]

    @classmethod
    def of[BoardNet: Net](
        cls, circuit: Circuit[BoardNet], parts: tuple[PlacedPart, ...]
    ) -> "WantedBoard":
        outline, layout = circuit.outline, circuit.layout
        if outline is None:
            raise ValueError("order files need a board outline")

        def place(point: Point) -> Place:
            return file_place(outline, point)

        layers = (
            CopperLayer.TOP,
            *(CopperLayer(f"inner_{n}") for n in range(1, layout.copper_layers - 1)),
            CopperLayer.BOTTOM,
        )
        return cls(
            pads=lands(circuit, outline, parts),
            screws=tuple(
                WantedHole(
                    screw.reference, Hole.round(at, screw.diameter_mm, plated=False)
                )
                for screw in layout.holes
                for at in (place(screw.center),)
            ),
            vias=tuple(
                WantedVia(
                    Hole.round(place(via.center), via.drill_mm, plated=True),
                    via.diameter_mm,
                )
                for via in circuit.vias()
            ),
            tracks=tuple(
                tuple(
                    Shape.line((place(track.start), place(track.end)), track.width_mm)
                    for track in circuit.traces()
                    if track.layer is layer
                )
                for layer in layers
            ),
            marks=tuple((mark, place(mark.center)) for mark in layout.fiducials),
        )

    @property
    def holes(self) -> tuple[WantedHole, ...]:
        return (
            *(
                WantedHole(pad.name, pad.hole, pad.reference)
                for pad in self.pads
                if pad.hole
            ),
            *self.screws,
            *(WantedHole(via.name, via.hole) for via in self.vias),
        )

    def copper(self, face: Side | None) -> Iterator[Print]:
        """The pads on a face. An inner layer has only those around legs and vias."""
        for pad in self.pads:
            if pad.pad.plated and (pad.hole is not None or pad.side is face):
                yield Print(pad.name, pad.at, pad.shapes)
        for via in self.vias:
            yield Print.disc(via.name, via.hole.centre, via.diameter_mm)
        for mark, at in self.marks:
            if mark.side is face:
                yield Print.disc(mark.reference, at, mark.copper_mm)

    def mask(self, face: Side) -> Iterator[Print]:
        """The openings: as large as the pad, or larger by the margin that it declares."""
        for pad in self.pads:
            if pad.hole is not None or pad.side is face:
                margin_mm = pad.pad.solder_mask_margin_mm or 0.0
                opening = tuple(shape.grown(margin_mm) for shape in pad.shapes)
                yield Print(pad.name, pad.at, opening)
        for screw in self.screws:
            yield Print.disc(screw.name, screw.hole.centre, screw.hole.diameter_mm)
        for mark, at in self.marks:
            if mark.side is face:
                yield Print.disc(mark.reference, at, mark.mask_mm)

    def paste(self, face: Side) -> Iterator[Print]:
        """The openings that a pad declares, or else the whole of it."""
        for pad in self.pads:
            if pad.side is face:
                for at, shapes in pad.paste:
                    yield Print(pad.name, at, shapes)
