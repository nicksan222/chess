"""The power rocker in the front wall, and the space its lead needs behind it."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components import solids
from cad.harness.base.component import Component
from shared import dimensions as d
from shared.components.power_switch import (
    ROCKER_BODY_MM,
    ROCKER_FACE_MM,
    ROCKER_TERMINAL_LENGTH_MM,
    ROCKER_TERMINAL_PITCH_MM,
    ROCKER_TERMINAL_THICKNESS_MM,
    ROCKER_TERMINAL_WIDTH_MM,
)
from shared.dimensions.shapes import Point, Span

from . import references
from .appearance import BLACK_PLASTIC, SOCKET_METAL, dress, keep_clear

if TYPE_CHECKING:
    import bpy

_X_MM, _Z_MM = d.CASE_ROCKER_APERTURE_CENTER_X_MM, d.CASE_ROCKER_APERTURE_CENTER_Z_MM
_WALL_Y_MM = d.CASE_OUTLINE_MM.y0
_BODY_END_Y_MM = _WALL_Y_MM + ROCKER_BODY_MM[2]
_TERMINAL_END_Y_MM = _BODY_END_Y_MM + ROCKER_TERMINAL_LENGTH_MM
# How the 6 mm in front of the wall divide into frame and paddle; only pictures use it.
_BEZEL_MM = 2.0
_PADDLE_INSET_MM = 2.5


class PanelPowerSwitch(Component):
    fit_check = True

    def __init__(self) -> None:
        super().__init__(references.POWER_SWITCH)

    @property
    def object_names(self) -> tuple[str, ...]:
        return tuple(
            f"{self.reference}_{name}"
            for name in (
                "Body",
                "Bezel",
                "Paddle",
                "Terminal_1",
                "Terminal_2",
                "Lead_Reserve",
            )
        )

    def build(
        self,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
        palette: dict[str, bpy.types.Material],
    ) -> tuple[bpy.types.Object, ...]:
        names = iter(self.object_names)
        width, height, _ = ROCKER_BODY_MM
        face_width, _, face_height = ROCKER_FACE_MM
        body = _block(
            next(names), (width, height), (_WALL_Y_MM, _BODY_END_Y_MM), collection
        )
        bezel = _block(
            next(names),
            (face_width, face_height),
            (_WALL_Y_MM - _BEZEL_MM, _WALL_Y_MM),
            collection,
        )
        half = face_width / 2.0 - _PADDLE_INSET_MM
        paddle = solids.prism(
            next(names),
            _paddle_side(),
            (_X_MM - half, _X_MM + half),
            collection,
            axis="x",
        )
        terminals = [
            _block(
                next(names),
                (ROCKER_TERMINAL_THICKNESS_MM, ROCKER_TERMINAL_WIDTH_MM),
                (_BODY_END_Y_MM, _TERMINAL_END_Y_MM),
                collection,
                x=_X_MM + side * ROCKER_TERMINAL_PITCH_MM / 2.0,
            )
            for side in (-1.0, 1.0)
        ]
        reserve = _block(
            next(names),
            (width, d.CASE_ROCKER_APERTURE_MM[1]),
            (_TERMINAL_END_Y_MM, _WALL_Y_MM + d.CASE_ROCKER_BAY_DEPTH_MM),
            collection,
        )
        return (
            *(
                dress(part, self.reference, BLACK_PLASTIC)
                for part in (body, bezel, paddle)
            ),
            *(dress(part, self.reference, SOCKET_METAL) for part in terminals),
            keep_clear(reserve, self.reference),
        )


def _block(
    name: str,
    size: Point,
    y_mm: Span,
    collection: bpy.types.Collection,
    *,
    x: float = _X_MM,
) -> bpy.types.Object:
    """A box of (width, height) on the axis of the switch."""
    half_width, half_height = size[0] / 2.0, size[1] / 2.0
    return solids.box(
        name,
        d.Rect(x - half_width, x + half_width, *y_mm),
        (_Z_MM - half_height, _Z_MM + half_height),
        collection,
    )


def _paddle_side() -> tuple[Point, ...]:
    """The rocker seen from its side: one half pressed in, the other standing out."""
    base = _WALL_Y_MM - _BEZEL_MM
    front = _WALL_Y_MM - ROCKER_FACE_MM[1]
    half = ROCKER_FACE_MM[2] / 2.0 - _PADDLE_INSET_MM
    return (
        (base, _Z_MM - half),
        (base, _Z_MM + half),
        (front, _Z_MM + half),
        ((base + front) / 2.0, _Z_MM),
        (base - 0.6, _Z_MM - half),
    )
