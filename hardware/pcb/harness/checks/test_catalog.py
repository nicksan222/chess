"""Concrete catalog completeness against the authoritative purchasing contract."""

import unittest
from dataclasses import replace

from pcb.components.catalog import PCB_DEFINITIONS
from shared.components import BOARD_COMPONENTS, COMPONENTS, PCB_SCREW, RUBBER_FOOT

from .catalog import bought_documents


class CatalogTest(unittest.TestCase):
    def test_every_board_part_has_exactly_one_concrete_definition(self) -> None:
        keys = [definition.product.key for definition in PCB_DEFINITIONS]
        self.assertEqual(len(keys), len(set(keys)))
        bought = {
            definition.product.key
            for definition in PCB_DEFINITIONS
            if not definition.bare_copper
        }
        self.assertEqual(bought, {part.key for part in BOARD_COMPONENTS})

    def test_no_bare_pads_use_the_name_of_an_approved_part(self) -> None:
        """A part marked as bare copper by mistake would never be bought."""
        for definition in PCB_DEFINITIONS:
            if definition.bare_copper:
                self.assertNotIn(definition.product.key, COMPONENTS)


class BoughtDocumentsTest(unittest.TestCase):
    def test_a_part_with_a_maker_may_not_go_without_a_document(self) -> None:
        """The audit reports an empty address as missing, so it must get to see it."""
        undocumented = replace(RUBBER_FOOT, datasheet="")
        self.assertEqual(bought_documents((undocumented,)), ((RUBBER_FOOT.key, ""),))

    def test_only_standard_hardware_is_excused(self) -> None:
        self.assertEqual(bought_documents((PCB_SCREW,)), ())
        documented = replace(PCB_SCREW, datasheet="https://supplier.example/a.pdf")
        self.assertEqual(len(bought_documents((documented,))), 1)
