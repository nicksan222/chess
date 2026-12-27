"""The rocker header must take the plug of the ready-made lead on the underside."""

import unittest

from pcb.harness import Circuit, Net, PadShape, PinRole
from shared.dimensions import STRIP_PLACEMENTS
from shared.electronics.base import ComponentReference
from shared.electronics.small_connectors import RockerHeaderPin as Pin

from .rocker_header_2_pin import ROCKER_HEADER_DEFINITION, RockerHeader2Pin
from .strip_fixture import BOARD, native_lands, strip_placement

J7 = ComponentReference.ROCKER_HEADER


class Nets(Net):
    SUPPLY = "ROCKER_5V"
    ENABLE = "ROCKER_ENABLE"


def board() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BOARD)
    circuit.place(
        RockerHeader2Pin,
        reference=J7,
        placement=strip_placement(J7),
        purpose="power rocker",
        supply=Nets.SUPPLY,
        enable=Nets.ENABLE,
    )
    return circuit


class RockerHeader2PinTest(unittest.TestCase):
    def test_posts_lie_where_the_drawing_puts_them_seen_from_above(self) -> None:
        """On the underside the row is mirrored: contact 1 lies towards +X."""
        lands = native_lands(board(), J7)
        self.assertEqual(
            {number: (land.place, land.net) for number, land in lands.items()},
            {
                "1": ((-129.75, -214.475), "ROCKER_5V"),
                "2": ((-132.25, -214.475), "ROCKER_ENABLE"),
            },
        )

    def test_holes_and_offsets_match_the_jst_catalogue(self) -> None:
        """XH catalogue: page 1 for the hole, page 3 for the posts in the body."""
        lands = native_lands(board(), J7)
        for land in lands.values():
            self.assertEqual(land.hole_mm, (1.0, 1.0))
            self.assertEqual(land.size, (1.8, 1.8))
            # Through the board: the plug is below, the solder joint on top.
            self.assertTrue(land.on_top and land.on_bottom)
        width_mm, depth_mm, _ = ROCKER_HEADER_DEFINITION.product.body_mm
        centre_x_mm, centre_y_mm = STRIP_PLACEMENTS[J7].centre_mm
        self.assertAlmostEqual(lands["1"].x_mm - lands["2"].x_mm, 2.5)
        self.assertAlmostEqual(centre_x_mm + width_mm / 2 - lands["1"].x_mm, 2.45)
        self.assertAlmostEqual(centre_y_mm + depth_mm / 2 - lands["1"].y_mm, 2.35)

    def test_contacts_are_passive_and_contact_1_is_marked(self) -> None:
        definition = ROCKER_HEADER_DEFINITION
        self.assertEqual(definition.pin_roles, dict.fromkeys(Pin, PinRole.PASSIVE))
        pattern, marks = definition.land_pattern, definition.markings
        assert pattern is not None
        assert marks.pin_one is not None and marks.reference_at is not None
        self.assertEqual(
            {pad.pin: pad.shape for pad in pattern.pads},
            {Pin.SUPPLY: PadShape.RECTANGLE, Pin.ENABLE: PadShape.CIRCLE},
        )
        # Outside the body on the side of contact 1.
        self.assertLess(marks.pin_one.x_mm, -definition.product.body_mm[0] / 2)
