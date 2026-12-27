"""A part's purchasing identity must come from the shared record, turned as it is drawn."""

import unittest
from dataclasses import replace

from pcb.components.approved_product import approved_product
from shared.components import RES_1K, TCA9554


class ApprovedProductTest(unittest.TestCase):
    def test_every_fact_is_the_shared_one(self) -> None:
        product = approved_product(RES_1K)
        self.assertEqual(
            (product.key, product.manufacturer, product.part_number, product.package),
            ("RES_1K", "UNI-ROYAL", "0603WAF1001T5E", "0603 (1608 metric)"),
        )
        self.assertEqual(product.body_mm, (1.6, 0.8, 0.45))
        self.assertEqual(product.datasheet, RES_1K.datasheet)

    def test_a_package_drawn_upright_keeps_its_length_along_y(self) -> None:
        """TSSOP-16 is 5.0 mm long and 4.4 mm wide, with its pin rows left and right."""
        self.assertEqual(
            approved_product(TCA9554, length_along_y=True).body_mm, (4.4, 5.0, 1.2)
        )

    def test_a_product_without_a_body_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "RES_1K has no body"):
            approved_product(replace(RES_1K, body_mm=None))
