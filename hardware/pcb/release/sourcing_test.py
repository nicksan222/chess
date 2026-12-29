"""The sourcing rule accepts a part that can be bought and rejects each way it cannot."""

import unittest
from dataclasses import replace
from datetime import date, timedelta

from pcb.release.sourcing import (
    Demand,
    board_demands,
    kit_demands,
    sourcing_findings,
)
from shared.components import (
    HALL_SENSOR,
    POWER_SUPPLY,
    POWER_SUPPLY_27W,
    ROCKER_LEAD,
    ComponentSpec,
)
from shared.kit import OFF_BOARD_QUANTITIES
from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

READ_ON = date(2026, 12, 24)
LCSC = Source(Distributor.LCSC, "C140921", 320)
DIGIKEY = Source(Distributor.DIGIKEY, "296-47765-1-ND", 320)
GOOD = Sourcing(READ_ON, Lifecycle.ACTIVE, (LCSC, DIGIKEY))


def _findings(
    sourcing: Sourcing,
    *,
    today: date = READ_ON,
    spec: ComponentSpec = HALL_SENSOR,
    accepted: tuple[str, ...] = (),
) -> tuple[str, ...]:
    """Judge a part of which one board takes 64."""
    demand = Demand(replace(spec, sourcing=sourcing), 64)
    return tuple(sourcing_findings((demand,), today, accepted))


class SourcingRuleTest(unittest.TestCase):
    def test_active_part_with_two_shops_and_enough_stock_is_accepted(self) -> None:
        self.assertEqual(_findings(GOOD), ())

    def test_part_of_unknown_future_is_rejected(self) -> None:
        unknown = replace(GOOD, lifecycle=Lifecycle.NOT_STATED)
        self.assertEqual(
            _findings(unknown), ("HALL_SENSOR: no page says that the part is active",)
        )
        self.assertEqual(_findings(unknown, accepted=("HALL_SENSOR",)), ())

    def test_acceptance_answers_no_other_question(self) -> None:
        empty = replace(LCSC, stock=0)
        findings = _findings(
            Sourcing(READ_ON, Lifecycle.NOT_STATED, (empty,)),
            today=READ_ON + timedelta(days=31),
            accepted=("HALL_SENSOR",),
        )
        for finding, problem in zip(
            findings, ("no shop shows", "no substitute", "31 days ago"), strict=True
        ):
            with self.subTest(problem):
                self.assertIn(problem, finding)

    def test_single_shop_without_a_substitute_is_rejected(self) -> None:
        alone = replace(GOOD, sources=(LCSC,))
        self.assertEqual(
            _findings(alone),
            ("HALL_SENSOR: only LCSC shows enough, and no substitute is named",),
        )

    def test_single_shop_with_a_named_substitute_is_accepted(self) -> None:
        """The data sheet's rule for the LED, which one shop sells."""
        named = replace(GOOD, sources=(LCSC,), substitutes=("Toshiba TCS40DPR",))
        self.assertEqual(_findings(named), ())

    def test_warning_is_not_a_substitute(self) -> None:
        """The contract lists traps beside the substitutes: 'never an "A" version'."""
        warned = replace(GOOD, sources=(LCSC,), substitutes=('never an "A" version',))
        self.assertIn("no substitute is named", _findings(warned)[0])

    def test_stock_below_five_boards_is_rejected(self) -> None:
        short = tuple(replace(source, stock=319) for source in GOOD.sources)
        self.assertEqual(
            _findings(replace(GOOD, sources=short)),
            (
                "HALL_SENSOR: no shop shows the 320 pieces that 5 boards take",
                "HALL_SENSOR: no substitute is named",
            ),
        )

    def test_shop_with_an_empty_shelf_does_not_count(self) -> None:
        for shop, other in ((LCSC, DIGIKEY), (DIGIKEY, LCSC)):
            for stock in (0, 319):
                sources = (shop, replace(other, stock=stock))
                with self.subTest(shop=shop.distributor, other=stock):
                    (finding,) = _findings(replace(GOOD, sources=sources))
                    self.assertIn(f"only {shop.distributor} shows enough", finding)

    def test_one_shop_with_the_whole_quantity_is_enough_with_a_substitute(self) -> None:
        """PCBWay buys from several shops, but the stocks of two are not added up."""
        elsewhere = (replace(LCSC, stock=0), DIGIKEY)
        named = replace(GOOD, sources=elsewhere, substitutes=("Toshiba TCS40DPR",))
        self.assertEqual(_findings(named), ())

    def test_pages_are_good_for_thirty_days(self) -> None:
        self.assertEqual(_findings(GOOD, today=READ_ON + timedelta(days=30)), ())
        self.assertEqual(
            _findings(GOOD, today=READ_ON + timedelta(days=31)),
            ("HALL_SENSOR: its pages were read 31 days ago, on 2026-12-24",),
        )

    def test_date_in_the_future_is_rejected(self) -> None:
        self.assertEqual(
            _findings(GOOD, today=READ_ON - timedelta(days=1)),
            ("HALL_SENSOR: its pages were read on 2026-12-24, which is to come",),
        )

    def test_standard_hardware_needs_no_shop(self) -> None:
        """A screw to a public standard is sold everywhere, so no page was read."""
        standard = Sourcing(date(2020, 1, 1), Lifecycle.STANDARD, ())
        self.assertEqual(_findings(standard), ())


class UnnumberedStockTest(unittest.TestCase):
    """Some pages say "in stock" without a number."""

    IN_STOCK = Sourcing(
        READ_ON,
        Lifecycle.ACTIVE,
        (Source(Distributor.ADAFRUIT, "3835", None),),
        ("two wires",),
    )

    def _judge(self, purchase_unit: str) -> tuple[str, ...]:
        spec = replace(ROCKER_LEAD, purchase_unit=purchase_unit, sourcing=self.IN_STOCK)
        return tuple(sourcing_findings((Demand(spec, 1),), READ_ON))

    def test_one_pack_that_serves_five_boards_is_enough(self) -> None:
        self.assertEqual(self._judge("bag of 5 pairs"), ())

    def test_single_pieces_without_a_number_are_not(self) -> None:
        for unit in ("each", "bag of 4 pairs"):
            with self.subTest(unit=unit):
                self.assertIn("no shop shows the 5 pieces", self._judge(unit)[0])


class DemandTest(unittest.TestCase):
    def test_kit_lists_every_loose_part_once_with_its_quantity(self) -> None:
        demands = {demand.spec.key: demand for demand in kit_demands()}
        for key, quantity in OFF_BOARD_QUANTITIES.items():
            with self.subTest(part=key):
                self.assertEqual(demands[key].pieces, quantity)

    def test_alternative_is_judged_for_the_part_it_replaces(self) -> None:
        demands = {demand.spec.key: demand.pieces for demand in kit_demands()}
        self.assertEqual(
            demands[POWER_SUPPLY_27W.key], OFF_BOARD_QUANTITIES[POWER_SUPPLY.key]
        )

    def test_board_parts_are_counted_per_product(self) -> None:
        demands = board_demands(("HALL_SENSOR", "SK9822", "HALL_SENSOR"))
        self.assertEqual(
            {demand.spec.key: demand.pieces for demand in demands},
            {"HALL_SENSOR": 2, "SK9822": 1},
        )

    def test_product_outside_the_approved_list_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "BUTTON.*approved"):
            board_demands(("HALL_SENSOR", "BUTTON"))


if __name__ == "__main__":
    unittest.main()
