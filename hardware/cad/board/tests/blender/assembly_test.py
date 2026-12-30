"""The board can be put together, and taken apart, in the order of the data sheet.

Every part moves along its way in small steps through the parts that are already there. The
real meshes meet, so this also covers what the shared collision model draws as boxes. Parts
are rigid and never tilt; this is no proof that hands and tools reach them.
"""

from __future__ import annotations

import sys
import unittest
from collections import defaultdict
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import patch

from cad.board.assembly_order import (
    CARD,
    CIRCUIT_BOARD,
    RIBBON_FREE_MM,
    SCREEN,
    Move,
    assembly_steps,
    bundle_of,
    moves,
)
from cad.components import solids
from cad.components.electronics import references as names
from cad.components.electronics.host_board import HostBoard
from cad.components.electronics.pi_mounting import PiMounting
from cad.components.printable.board_case import BoardCase
from cad.harness.base.path import Offset
from shared import dimensions as d
from shared.components.touchscreen import TOUCHSCREEN_PIN_PITCH_MM

if TYPE_CHECKING:
    import bpy

    from cad.harness.base.blender.motion import Contact

    Bundles = dict[str, list[bpy.types.Object]]

NEEDS_BLENDER = unittest.skipUnless(
    "bpy" in sys.modules, "Executed by the Blender generation worker"
)
PI_BUNDLES = frozenset(
    {"Pi", "Pi spacers", "upper Pi screws", "lower Pi screws", CARD.name}
)


def seated() -> Bundles:
    """Every part of the open assembly, by the bundle it moves with."""
    from cad.board.worker import assembled_objects

    return by_bundle(assembled_objects())


def by_bundle(objects: Iterable[bpy.types.Object]) -> Bundles:
    bundles: Bundles = defaultdict(list)
    for part in objects:
        bundles[bundle_of(part.name)].append(part)
    return bundles


@contextmanager
def temporary_parts() -> Generator[bpy.types.Collection]:
    """A place for parts that are gone again afterwards."""
    import bpy

    from cad.harness.base.blender import modeling

    collection = modeling.new_collection("Assembly under test")
    try:
        yield collection
    finally:
        for part in list(collection.objects):
            bpy.data.objects.remove(part, do_unlink=True)
        bpy.data.collections.remove(collection)


def obstacles(move: Move, parts: Bundles) -> tuple[Contact, ...]:
    """What the bundles of one step meet on their way."""
    import bpy

    from cad.harness.base.blender.motion import contacts

    bpy.context.view_layer.update()
    return contacts(
        [part for bundle in move.moving for part in parts[bundle]],
        [part for bundle in move.standing for part in parts[bundle]],
        move.step.way,
    )


def met(move: Move, parts: Bundles) -> set[tuple[str, str]]:
    """The names of the parts that meet, without the numbers of doubled ones."""
    return {
        (contact.moving.split(".")[0], contact.fixed.split(".")[0])
        for contact in obstacles(move, parts)
    }


def starts_apart(move: Move, parts: Bundles) -> bool:
    """Whether a way begins in the open, beside everything that stands there already."""
    from cad.harness.base.blender.contact import Solid
    from cad.harness.base.blender.fit import fit_bodies

    moving, standing = (
        [Solid.of(part) for name in names for part in fit_bodies(parts[name])]
        for names in (move.moving, move.standing)
    )
    return any(
        min(s.low[axis] for s in moving) + start > max(s.high[axis] for s in standing)
        or max(s.high[axis] for s in moving) + start
        < min(s.low[axis] for s in standing)
        for axis, start in enumerate(move.step.way[0])
    )


@contextmanager
def shifted(part: bpy.types.Object, by: Offset) -> Generator[None]:
    """One part beside its place, for as long as the test looks at it."""
    try:
        part.delta_location = by
        yield
    finally:
        part.delta_location = (0.0, 0.0, 0.0)


def step(name: str) -> Move:
    return next(m for m in moves(assembly_steps()) if m.step.bundle.name == name)


@NEEDS_BLENDER
class AssemblyTest(unittest.TestCase):
    def test_every_part_reaches_its_seat(self) -> None:
        parts = seated()
        for move in moves(assembly_steps()):
            with self.subTest(step=move.step.bundle.name):
                self.assertEqual(obstacles(move, parts), ())

    def test_every_way_begins_outside(self) -> None:
        """A way that begins half inside would not show what is met before."""
        parts = seated()
        for move in moves(assembly_steps()):
            with self.subTest(step=move.step.bundle.name):
                self.assertTrue(starts_apart(move, parts))
        rocker = step("rocker")
        short = replace(rocker.step, way=((0.0, -2.0, 0.0),))
        self.assertFalse(starts_apart(replace(rocker, step=short), parts))

    def test_the_card_leaves_a_closed_board_first(self) -> None:
        """For service: everything else is still in place, only the cover is off."""
        move = step(CARD.name)
        everything = {"case", *(s.bundle.name for s in assembly_steps())}
        cover = {"hatch cover", "hatch screws"}
        out = Move(move.step, move.moving, frozenset(everything - cover - move.moving))
        self.assertEqual(obstacles(out, seated()), ())
        closed = Move(move.step, move.moving, frozenset(everything - move.moving))
        self.assertIn(
            ("Proxy_Host_Board_card", "Printable_Hatch_Cover"), met(closed, seated())
        )

    def test_the_ribbon_leaves_through_the_opening_of_the_seated_board(self) -> None:
        """For service: only plate and screen are off, and the wires bend out of the way."""
        from cad.harness.base.blender.motion import contacts

        parts = seated()
        plug = next(p for p in parts["ribbon"] if p.name == names.RIBBON_PLUG_AT_BOARD)
        off = {"plate", "plate screws", "diffusers", SCREEN.name, "screen screws"}
        standing = [
            part
            for bundle, group in parts.items()
            if bundle not in off | {"ribbon"}
            for part in group
        ]
        aside = (-RIBBON_FREE_MM, 0.0, 0.0)
        self.assertEqual(
            contacts([plug], standing, ((-RIBBON_FREE_MM, 0.0, 45.0), aside)), ()
        )
        straight_up = contacts([plug], standing, ((0.0, 0.0, 45.0),))
        self.assertIn("PCB_Substrate", [hit.fixed for hit in straight_up])

    def test_other_pi_models_go_in_the_same_way(self) -> None:
        for model in d.PI_MODELS:
            if model is d.PI_REFERENCE_MODEL:
                continue
            with self.subTest(model=model.name), temporary_parts() as collection:
                parts = seated()
                built = [
                    drawn
                    for component in (HostBoard(model), PiMounting(model))
                    for drawn in component.build(collection, collection)
                ]
                parts.update(by_bundle(built))
                for move in moves(assembly_steps(model)):
                    # The other steps are the same whichever Pi is fitted.
                    if PI_BUNDLES & (move.moving | move.standing):
                        self.assertEqual(obstacles(move, parts), ())


@NEEDS_BLENDER
class BrokenAssemblyTest(unittest.TestCase):
    """The same steps with something wrong, which they must report."""

    def test_a_card_left_in_is_stopped_by_an_uncut_ledge(self) -> None:
        """The case of the contract leaves room for a forgotten card on purpose."""
        parts, move = seated(), step(CIRCUIT_BOARD.name)
        forgotten = Move(move.step, move.moving | {CARD.name}, move.standing)
        self.assertEqual(met(forgotten, parts), set())
        with temporary_parts() as collection:
            ledge = solids.box(
                "Printable_Board_Case_Uncut_Ledge",
                d.CASE_CARD_LEDGE_CUT_MM,
                d.CASE_CARD_LEDGE_CUT_Z_MM,
                collection,
            )
            ledge["physical_reference"] = ledge.name
            parts["case"].append(ledge)
            self.assertEqual(
                met(forgotten, parts), {("Proxy_Host_Board_card", ledge.name)}
            )
            self.assertEqual(met(move, parts), set())

    def assert_stopped(
        self, posts: tuple[tuple[float, float], ...], name: str, pair: tuple[str, str]
    ) -> None:
        """With the screen posts elsewhere, one step reports one pair."""
        parts = seated()
        with (
            patch.object(d, "SCREEN_POST_POSITIONS_MM", posts),
            temporary_parts() as collection,
        ):
            (case,) = BoardCase().build(collection, collection)
            case["physical_reference"] = case.name
            parts["case"] = [case]
            self.assertIn(pair, met(step(name), parts))

    def test_a_ribbon_plugged_one_pin_off_stops_the_screen_or_the_board(self) -> None:
        """Then 5 V would meet a wrong pin. The feet of the posts stand in the way."""
        parts = seated()
        plugs = {part.name: part for part in (*parts["ribbon"], *parts[SCREEN.name])}
        for plug, bundle in (
            (names.RIBBON_PLUG_AT_SCREEN, SCREEN),
            (names.RIBBON_PLUG_AT_BOARD, CIRCUIT_BOARD),
        ):
            for pins_off in (-1, 1):
                by = (0.0, pins_off * TOUCHSCREEN_PIN_PITCH_MM, 0.0)
                with self.subTest(plug=plug, by=by), shifted(plugs[plug], by):
                    self.assertEqual(
                        met(step(bundle.name), parts), {(plug, "Printable_Board_Case")}
                    )

    def test_a_post_moved_under_the_ribbon_stops_the_circuit_board(self) -> None:
        reserve = d.SCREEN_CABLE_RESERVE_MM.centre_mm
        self.assert_stopped(
            (*d.SCREEN_POST_POSITIONS_MM[:-1], reserve),
            CIRCUIT_BOARD.name,
            (names.DISPLAY_RIBBON, "Printable_Board_Case"),
        )

    def test_a_post_moved_a_little_stops_the_screw_of_the_screen(self) -> None:
        (x, y), *others = d.SCREEN_POST_POSITIONS_MM
        self.assert_stopped(
            ((x + 1.0, y), *others),
            "screen screws",
            ("Screen_Screw_1", "Printable_Board_Case"),
        )


if __name__ == "__main__":
    unittest.main()
