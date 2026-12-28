"""Every part of the finished board rests on, or in, a part that is held itself.

The fit check finds parts that share space. A part that stands beside its seat shares
none, so a gap is looked for here: from the case a chain of touching parts must lead to
every other part.
"""

from __future__ import annotations

import sys
import unittest
from collections.abc import Iterable, Iterator
from typing import TYPE_CHECKING

from cad.board.assembly_order import CIRCUIT_BOARD, bundle_of
from cad.components.electronics.references import POWER_PLUG
from cad.components.printable.board_case import BoardCase
from cad.harness.base.path import Offset

if TYPE_CHECKING:
    import bpy

    from cad.harness.base.blender.contact import Solid

# Parts closer than this touch. Mesh coordinates are exact to a small share of it.
_HAIR_MM = 0.02


def hanging(objects: Iterable[bpy.types.Object]) -> set[str]:
    """Parts without a chain of touching parts to the case, which would fall.

    The circuit board counts as one body, because a drawn part may stand a little off its
    pads. The plug is left out: only its socket holds it, and the shape of that comes with
    the export of the board.
    """
    from cad.harness.base.blender.contact import Solid
    from cad.harness.base.blender.fit import fit_bodies

    case: list[Solid] = []
    board: list[Solid] = []
    waiting = [board]
    for part in fit_bodies(objects):
        if part.name.startswith(POWER_PLUG):
            continue
        if part.name == BoardCase().reference:
            case.append(Solid.of(part))
        elif bundle_of(part.name) == CIRCUIT_BOARD.name:
            board.append(Solid.of(part))
        else:
            waiting.append([Solid.of(part)])
    reached = case
    while reached:
        carrier = reached.pop()
        held = [any(_touch(carrier, solid) for solid in body) for body in waiting]
        reached += [
            s for body, on in zip(waiting, held, strict=True) if on for s in body
        ]
        waiting = [body for body, on in zip(waiting, held, strict=True) if not on]
    return {solid.name for body in waiting for solid in body}


def _touch(first: Solid, second: Solid) -> bool:
    """Whether two parts meet as soon as one of them moves by a hair."""
    small, large = sorted((first, second), key=lambda solid: len(solid.corners))
    if any(
        low > other_high + _HAIR_MM or other_low > high + _HAIR_MM
        for low, high, other_low, other_high in zip(
            small.low, small.high, large.low, large.high, strict=True
        )
    ):
        return False
    return any(small.moved(by).meets(large) for by in _hairs())


def _hairs() -> Iterator[Offset]:
    """Every way along an axis, and a trace aside so that no two faces share a plane."""
    for along in (-_HAIR_MM, _HAIR_MM):
        yield (along, 0.00013, 0.00017)
        yield (0.00011, along, 0.00017)
        yield (0.00011, 0.00013, along)


@unittest.skipUnless("bpy" in sys.modules, "Executed by the Blender generation worker")
class SeatTest(unittest.TestCase):
    def test_every_part_is_held(self) -> None:
        from cad.board.worker import assembled_objects

        self.assertEqual(hanging(assembled_objects()), set())

    def test_a_part_beside_its_seat_is_noticed(self) -> None:
        """Also a group that holds together and touches nothing else."""
        import bpy

        from cad.board.worker import assembled_objects

        parts = assembled_objects()
        for begins, by in (
            ("Rubber_Foot_7", (0.0, 0.0, -0.1)),
            ("LED_Diffuser_E4", (0.0, 0.0, -0.1)),
            ("POWER_SWITCH", (0.0, -0.1, 0.0)),
        ):
            loose = [part for part in parts if part.name.startswith(begins)]
            with self.subTest(loose=begins):
                self.assertGreater(len(loose), 0)
                try:
                    for part in loose:
                        part.delta_location = by
                    bpy.context.view_layer.update()
                    self.assertEqual(hanging(parts), {part.name for part in loose})
                finally:
                    for part in loose:
                        part.delta_location = (0.0, 0.0, 0.0)
                    bpy.context.view_layer.update()


if __name__ == "__main__":
    unittest.main()
