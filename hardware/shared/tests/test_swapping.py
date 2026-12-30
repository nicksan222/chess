"""Every approved part says what replaces it, and a part that does not is found."""

import unittest
from dataclasses import replace

from shared.components import (
    AHCT125,
    APPROVED_COMPONENTS,
    COMPONENTS,
    PCB_SCREW,
    RASPBERRY_PI,
    SK9822,
    ComponentSpec,
    HardToSwap,
)
from shared.swapping import swap_findings

NO_OTHER_MAKER = (
    "AHCT125: it names no part of another maker, and `hard_to_swap` does not say why"
)
ANSWER = HardToSwap("one maker builds it", "take its other type")


def _findings(spec: ComponentSpec) -> tuple[str, ...]:
    return tuple(swap_findings((spec,)))


def _with_substitutes(*texts: str) -> ComponentSpec:
    return replace(AHCT125, sourcing=replace(AHCT125.sourcing, substitutes=texts))


class ApprovedPartsTest(unittest.TestCase):
    def test_every_approved_part_is_easy_to_replace_or_says_why_not(self) -> None:
        self.assertEqual(tuple(swap_findings(APPROVED_COMPONENTS)), ())

    def test_every_answer_is_needed(self) -> None:
        """Without its answer the part is found, so no answer covers a part that has none."""
        for spec in APPROVED_COMPONENTS:
            if spec.hard_to_swap is not None:
                with self.subTest(part=spec.key):
                    self.assertTrue(_findings(replace(spec, hard_to_swap=None)))


class SwapRuleTest(unittest.TestCase):
    def test_a_part_without_a_substitute_is_found(self) -> None:
        self.assertEqual(_findings(_with_substitutes()), (NO_OTHER_MAKER,))

    def test_a_text_that_offers_no_other_maker_does_not_count(self) -> None:
        for text in (
            "never a 74HCT125",
            "TI SN74AHCT125DBR",
            "Texas Instruments SN74AHCT125DBR (C1): the same maker",
            "the same part on another reel",
            # Whose part it is stays open.
            "SN74AHCT125DBR (C1)",
            "SN74AHCT125DBR on tape 7 (C1)",
            # Excuses, with and without a number.
            "none known",
            "no other maker found",
            "nobody else builds it",
            "Nobody sells a 74AHCT125 at LCSC",
            "not available anywhere else",
            "unknown yet",
            "TODO find one",
            "only the same part",
            "same part on tape",
            "another reel of the SN74AHCT125DR",
            "only after a test",
            # A maker or a description without a number does not say what to buy.
            "Diodes",
            "Diodes, on 2 reels",
            "Diodes sells one",
            "any",
            "any buffer that fits",
            # Nobody knows whether the board works with it.
            "Diodes 74AHCT125S14-13, only after a sample",
        ):
            with self.subTest(text=text):
                self.assertEqual(_findings(_with_substitutes(text)), (NO_OTHER_MAKER,))

    def test_one_part_of_another_maker_is_enough(self) -> None:
        for text in (
            "Diodes 74AHCT125S14-13 (C842299): the same pins",
            "Diodes 74AHCT125S14-13, only after a start-up test",
            "any 74AHCT125 in SOIC-14",
            "3M 1234",
            "first4magnets F306",
        ):
            with self.subTest(text=text):
                self.assertEqual(_findings(_with_substitutes("never a HCT", text)), ())

    def test_the_initials_of_a_maker_are_its_name_too(self) -> None:
        text = "AOS AO4486"
        for manufacturer, expected in (
            ("Alpha & Omega Semiconductor", (NO_OTHER_MAKER,)),
            ("Texas Instruments", ()),
        ):
            with self.subTest(manufacturer=manufacturer):
                spec = replace(_with_substitutes(text), manufacturer=manufacturer)
                self.assertEqual(_findings(spec), expected)

    def test_a_package_of_one_maker_is_found(self) -> None:
        for package in (
            "VQFN-HR-10 RPW 2x2 mm",
            "SOT-23F",  # Its feet are flat, and it is not the outline of SOT-23.
            "SOT-235",
            "HSOIC-8",
            "FPC 18P 0.5 mm",
            "0402 (1005 metric)",
            "display module",
            "M3 x 8",  # Without its standard the shape of the head is open.
        ):
            with self.subTest(package=package):
                (finding,) = _findings(replace(AHCT125, package=package))
                self.assertIn(f"{package!r} is not among the standard", finding)

    def test_the_usual_packages_are_known(self) -> None:
        for package in (
            "SO-8 1.27 mm",
            "SOT-23",
            "SOT-23-6",
            "SOD-123",
            "1x14 P2.54 pin header, right angle",
            "M3 x 8 ISO 7380-1",
        ):
            with self.subTest(package=package):
                self.assertEqual(_findings(replace(AHCT125, package=package)), ())

    def test_standard_hardware_needs_no_name(self) -> None:
        self.assertEqual(PCB_SCREW.sourcing.substitutes, ())
        self.assertEqual(_findings(PCB_SCREW), ())

    def test_an_answer_closes_the_question_and_must_not_outlive_it(self) -> None:
        alone = _with_substitutes()
        self.assertEqual(_findings(replace(alone, hard_to_swap=ANSWER)), ())
        self.assertEqual(
            _findings(replace(AHCT125, hard_to_swap=ANSWER)),
            ("AHCT125: remove `hard_to_swap`, because its substitutes answer it",),
        )

    def test_half_an_answer_is_refused(self) -> None:
        for why, instead in (("", "take another"), ("one maker builds it", " ")):
            with (
                self.subTest(why=why, instead=instead),
                self.assertRaisesRegex(ValueError, "say why"),
            ):
                HardToSwap(why, instead)

    def test_the_led_waits_for_a_sample(self) -> None:
        """Its one rival has no input levels in its sheet, so the owner has to know."""
        (finding,) = _findings(replace(SK9822, hard_to_swap=None))
        self.assertIn("no part of another maker", finding)
        assert SK9822.hard_to_swap is not None
        self.assertIn("300 of one lot", SK9822.hard_to_swap.instead)

    def test_the_computer_is_the_example_of_an_answer(self) -> None:
        """Its substitutes all come from its own maker."""
        self.assertIs(COMPONENTS["RASPBERRY_PI"], RASPBERRY_PI)
        (finding,) = _findings(replace(RASPBERRY_PI, hard_to_swap=None))
        self.assertIn("no part of another maker", finding)


if __name__ == "__main__":
    unittest.main()
