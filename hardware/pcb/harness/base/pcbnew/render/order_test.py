"""Check deterministic ordering of serialized KiCad board items."""

import unittest

from pcb.harness.base.pcbnew.render.order import order_board_items


class OrderBoardItemsTest(unittest.TestCase):
    def test_sorts_only_top_level_footprints_by_reference(self) -> None:
        """Object insertion order must not change the reviewed board file."""
        first = '(footprint "" (property "Reference" "R1") (at 1 2))'
        second = '(footprint "" (property "Reference" "R2") (at 3 4))'
        source = f'(kicad_pcb\n\t(net 1 "MID")\n\t{second}\n\t{first}\n\t(segment (net 1))\n)'
        expected = f'(kicad_pcb\n\t(net 1 "MID")\n\t{first}\n\t{second}\n\t(segment (net 1))\n)'
        self.assertEqual(order_board_items(source), expected)

    def test_parentheses_and_escaped_quotes_inside_strings_do_not_end_block(
        self,
    ) -> None:
        """A footprint value containing syntax characters stays intact."""
        first = '(footprint "(special)" (property "Reference" "R1") (property "Value" "a \\" b (c)"))'
        second = '(footprint "" (property "Reference" "R2"))'
        source = f"(kicad_pcb\n\t{second}\n\t{first}\n)"
        self.assertEqual(
            order_board_items(source), f"(kicad_pcb\n\t{first}\n\t{second}\n)"
        )

    def test_duplicate_reference_is_rejected(self) -> None:
        """An ambiguous component identity cannot produce a canonical file."""
        source = '(kicad_pcb (footprint "" (property "Reference" "R1")) (footprint "" (property "Reference" "R1")))'
        with self.assertRaisesRegex(ValueError, "duplicate footprint reference"):
            order_board_items(source)

    def test_missing_reference_is_rejected(self) -> None:
        """Every serialized footprint needs a stable sorting identity."""
        with self.assertRaisesRegex(ValueError, "missing Reference"):
            order_board_items('(kicad_pcb (footprint ""))')

    def test_unbalanced_board_is_rejected(self) -> None:
        """Malformed serialization must never be silently rewritten."""
        with self.assertRaisesRegex(ValueError, "unbalanced"):
            order_board_items('(kicad_pcb (footprint "" (property "Reference" "R1"))')

    def test_items_kicad_cannot_tell_apart_are_sorted_by_identifier(self) -> None:
        """KiCad lists equal neighbours in the order of their former random IDs."""

        def track(net: int, layer: str, identifier: str) -> str:
            return f'(segment (layer "{layer}") (net {net}) (uuid "{identifier}"))'

        def area(layer: str, identifier: str) -> str:
            return f'(zone (net 0) (layer "{layer}") (uuid "{identifier}"))'

        shuffled = (
            track(1, "F.Cu", "b"),
            track(1, "F.Cu", "a"),
            track(1, "B.Cu", "0"),
            track(2, "F.Cu", "0"),
            area("F.Cu", "d"),
            area("F.Cu", "c"),
            area("In1.Cu", "a"),
        )
        first, second, bottom, other_net, last, middle, inner = shuffled
        ordered = (second, first, bottom, other_net, middle, last, inner)

        def board(items: tuple[str, ...]) -> str:
            return "(kicad_pcb\n\t" + "\n\t".join(items) + "\n)"

        self.assertEqual(order_board_items(board(shuffled)), board(ordered))
