"""Check that a declared layer stack is complete and agrees with the board."""

import unittest
from dataclasses import replace

from pcb.harness.base.pcbnew.stackup import (
    BoardIdentity,
    StackKind,
    StackLayer,
    Stackup,
)


def six_layers() -> Stackup:
    """A usual stack of a board house: outer copper 1 oz, inner copper 0.5 oz."""
    prepreg = StackLayer("Prepreg 7628", StackKind.PREPREG, 0.2104, "7628", 4.4)
    middle = replace(prepreg, name="Prepreg 7628 x1", thickness_mm=0.2028)
    core = StackLayer("Core", StackKind.CORE, 0.4, "FR4", 4.6)
    mask = StackLayer("Mask", StackKind.SOLDER_MASK, 0.01)
    return Stackup(
        (
            mask,
            StackLayer("F.Cu", StackKind.COPPER, 0.035),
            prepreg,
            StackLayer("In1.Cu", StackKind.COPPER, 0.0152),
            core,
            StackLayer("In2.Cu", StackKind.COPPER, 0.0152),
            middle,
            StackLayer("In3.Cu", StackKind.COPPER, 0.0152),
            core,
            StackLayer("In4.Cu", StackKind.COPPER, 0.0152),
            prepreg,
            StackLayer("B.Cu", StackKind.COPPER, 0.035),
            mask,
        ),
        "ENIG",
    )


class StackupTest(unittest.TestCase):
    def test_thickness_is_the_sum_of_every_layer(self) -> None:
        self.assertAlmostEqual(six_layers().thickness_mm(), 1.5744)
        self.assertEqual(six_layers().copper_count(), 6)

    def test_matching_board_is_accepted(self) -> None:
        """A 1.6 mm board is sold by its rounded thickness, not the exact sum."""
        six_layers().require(copper_layers=6, thickness_mm=1.6)

    def test_other_layer_count_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "6 copper layers.*declares 8"):
            six_layers().require(copper_layers=8, thickness_mm=1.6)

    def test_stack_a_fifth_of_a_millimetre_too_thick_is_rejected(self) -> None:
        stack = six_layers()
        core = stack.layers[4]
        thick = replace(core, thickness_mm=core.thickness_mm + 0.2)
        wrong = replace(stack, layers=(*stack.layers[:4], thick, *stack.layers[5:]))
        with self.assertRaisesRegex(ValueError, r"1\.774 mm.*declares 1\.600 mm"):
            wrong.require(copper_layers=6, thickness_mm=1.6)

    def test_copper_must_alternate_with_insulation(self) -> None:
        layers = six_layers().layers
        for name, broken in (
            ("two copper layers touch", (*layers[:2], *layers[3:])),
            ("ends in insulation", layers[:-2]),
            ("mask inside", (*layers[:2], layers[0], *layers[2:])),
            ("mask as insulation", (*layers[:2], layers[0], *layers[3:])),
            ("only mask", (layers[0],)),
            ("nothing", ()),
        ):
            with (
                self.subTest(name),
                self.assertRaisesRegex(ValueError, "alternate"),
            ):
                Stackup(broken, "ENIG")

    def test_copper_layers_carry_their_kicad_names_in_order(self) -> None:
        layers = six_layers().layers
        swapped = (*layers[:3], layers[5], layers[4], layers[3], *layers[6:])
        with self.assertRaisesRegex(ValueError, r"F\.Cu, In1\.Cu"):
            Stackup(swapped, "ENIG")

    def test_finish_must_be_named(self) -> None:
        with self.assertRaisesRegex(ValueError, "finish"):
            replace(six_layers(), finish=" ")

    def test_insulation_needs_its_material_and_permittivity(self) -> None:
        for material, epsilon_r in (
            ("", 4.4),
            ("7628", None),
            ("7628", 0.9),
            ("7628", float("nan")),
            ("7628", float("inf")),
        ):
            with (
                self.subTest(material=material, epsilon_r=epsilon_r),
                self.assertRaisesRegex(ValueError, "material and permittivity"),
            ):
                StackLayer("P", StackKind.PREPREG, 0.2, material, epsilon_r)

    def test_fact_that_kicad_would_drop_is_rejected(self) -> None:
        """KiCad keeps neither value on copper, and on a mask only both together."""
        for name, kind, material, epsilon_r, message in (
            ("foil", StackKind.COPPER, "Foil", None, "copper has no"),
            ("copper permittivity", StackKind.COPPER, "", 1.0, "copper has no"),
            ("mask material", StackKind.SOLDER_MASK, "LPI", None, "declare its"),
            ("mask permittivity", StackKind.SOLDER_MASK, "", 3.8, "declare its"),
        ):
            with self.subTest(name), self.assertRaisesRegex(ValueError, message):
                StackLayer("L", kind, 0.01, material, epsilon_r)

    def test_layer_needs_a_positive_thickness(self) -> None:
        for thickness in (0, -0.1, float("nan")):
            with (
                self.subTest(thickness=thickness),
                self.assertRaisesRegex(ValueError, "thickness"),
            ):
                StackLayer("F.Cu", StackKind.COPPER, thickness)


class BoardIdentityTest(unittest.TestCase):
    def test_legend_names_the_board_its_revision_and_date(self) -> None:
        identity = BoardIdentity("CHESS BOARD", "A", "2026-12-24")
        self.assertEqual(identity.legend(), "CHESS BOARD REV A 2026-12-24")

    def test_every_field_is_required(self) -> None:
        for fields in (("", "A", "2026-12-24"), ("CHESS", " ", "2026-12-24")):
            with (
                self.subTest(fields=fields),
                self.assertRaisesRegex(ValueError, "name and revision"),
            ):
                BoardIdentity(*fields)

    def test_date_must_be_a_calendar_date(self) -> None:
        for date in ("24.12.2026", "20261224", "2026-13-01", ""):
            with self.subTest(date=date), self.assertRaisesRegex(ValueError, "date"):
                BoardIdentity("CHESS", "A", date)
