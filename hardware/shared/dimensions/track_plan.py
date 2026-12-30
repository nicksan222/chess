"""The hand-planned tracks of the control strip, checked against everything around them.

Role: reads the track plan that is committed as a CSV file next to the data sheet and
compares every track and via with the parts on its side of the board, the header pins, the
openings, the screws and the antenna areas. The PCB code draws the same tracks, so a part
that is moved onto one is found here, before any routing. Track against track, and pads
other than the header's, are left to KiCad's rule check.
"""

from __future__ import annotations

import csv
from collections.abc import Iterator
from dataclasses import dataclass
from math import hypot

from shared.components.pi_spacer import PI_SPACER_OUTER_DIAMETER_MM
from shared.components.pi_spacer_screw import PI_SPACER_SCREW_HEAD_DIAMETER_MM
from shared.electronics.raspberry_pi_header import RaspberryPiHeaderPin
from shared.electronics.references import ComponentReference
from shared.wiring import (
    HEADER_NETS,
    SIGNALS_WITH_CABLE_RESISTOR,
    SIGNALS_WITH_SERIES_RESISTOR,
    HostSignal,
    behind_cable_resistor,
    behind_series_resistor,
)

from .board import PCB_COPPER_EDGE_CLEARANCE_MM
from .case import PCB_SCREW_COPPER_KEEPOUT_RADIUS_MM
from .layout_bodies import CONTRACT, Body, BodyKind, Layout, fixed_bodies
from .layout_model import Check
from .raspberry_pi import PI_SPACER_POSITIONS_MM, pi_header_pin_xy
from .shapes import Circle, Point, Rect, Shape
from .stack import PCB_TOP_Z_MM, PCB_UNDERSIDE_Z_MM
from .strip import ANTENNA_KEEPOUTS_MM

COPPER_TO_PART_MM = 0.2
PI_HEADER_PAD_DIAMETER_MM = 1.7

_LAYERS = {"F.Cu": (False,), "B.Cu": (True,), "F.Cu-B.Cu": (False, True)}


@dataclass(frozen=True, slots=True)
class Copper:
    """One straight track, or one via, which is a track of no length on both sides."""

    net: str
    start: Point
    end: Point
    width_mm: float
    # Sides of the board it is on: False for the top, True for the underside.
    sides: tuple[bool, ...]

    @property
    def name(self) -> str:
        kind = "via" if len(self.sides) == 2 else "track"
        return f"{self.net} {kind} at ({self.start[0]:g}, {self.start[1]:g})"


def read_track_plan(text: str) -> tuple[Copper, ...]:
    """Parse the committed CSV file, one track or via per row."""
    return tuple(_copper(row) for row in csv.DictReader(text.splitlines()))


def _copper(row: dict[str, str]) -> Copper:
    kind, layer = row["kind"], row["layer"]
    if layer not in _LAYERS or (kind == "via") != (layer == "F.Cu-B.Cu"):
        raise ValueError(f"The track plan has a {kind!r} on {layer!r}")
    start = (float(row["x0_mm"]), float(row["y0_mm"]))
    end = start if kind == "via" else (float(row["x1_mm"]), float(row["y1_mm"]))
    return Copper(
        _net(row["net"]), start, end, float(row["width_or_via_mm"]), _LAYERS[layer]
    )


def _net(label: str) -> str:
    """Net of a row. The file names the sides of the resistors in a line in words."""
    signal_name, _, side = label.partition(" ")
    signal = HostSignal(signal_name)
    in_series = signal in SIGNALS_WITH_SERIES_RESISTOR
    at_the_ribbon = signal in SIGNALS_WITH_CABLE_RESISTOR
    if not in_series and not at_the_ribbon:
        if side:
            raise ValueError(f"{signal} has only one side, not {side}")
        return signal.value
    if side == "(Pi side)":
        return signal.value
    if side == "(cable side)" and at_the_ribbon:
        return behind_cable_resistor(signal)
    if side == "(between its resistors)" and in_series and at_the_ribbon:
        return behind_series_resistor(signal)
    if side in ("(buffer side)", "(pad side)") and in_series and not at_the_ribbon:
        return behind_series_resistor(signal)
    raise ValueError(f"The track plan does not say which side of {signal} it means")


def _before_cable_resistor(signal: HostSignal) -> str:
    """Net that reaches the resistor at the ribbon from the Pi."""
    if signal in SIGNALS_WITH_SERIES_RESISTOR:
        return behind_series_resistor(signal)
    return signal.value


def track_violations(
    plan: tuple[Copper, ...], layout: Layout = CONTRACT
) -> tuple[str, ...]:
    """Every place where a planned track or via comes too close, worst first."""
    failed = [check for check in track_checks(plan, layout) if not check.passes]
    failed.sort(key=lambda check: check.distance_mm - check.required_mm)
    return tuple(
        f"{check.subject}: {check.distance_mm:.2f} mm, needs {check.required_mm:g} mm"
        for check in failed
    )


def track_checks(
    plan: tuple[Copper, ...], layout: Layout = CONTRACT
) -> Iterator[Check]:
    """Every distance between the plan and its surroundings."""
    parts = {
        bottom: tuple(
            body for body in fixed_bodies(layout) if _stands_on(body, bottom=bottom)
        )
        for bottom in (False, True)
    }
    for copper in plan:
        for bottom in copper.sides:
            yield from _to_parts(copper, parts[bottom])
            yield from _to_screws(copper, layout, bottom=bottom)
        yield from _to_header_pins(copper)
        yield from _to_edges(copper, layout)


def _stands_on(body: Body, *, bottom: bool) -> bool:
    """Whether a part is soldered to one side of the board."""
    if body.kind not in (BodyKind.BOARD_PART, BodyKind.SENSOR_CELL):
        return False
    return (
        body.z_mm[1] == PCB_UNDERSIDE_Z_MM if bottom else body.z_mm[0] == PCB_TOP_Z_MM
    )


_Ref = ComponentReference
_BOTH_SIDES_OF_RESISTOR = {
    _Ref.DISPLAY_CLOCK_SERIES: HostSignal.LCD_SCLK,
    _Ref.DISPLAY_DATA_SERIES: HostSignal.LCD_MOSI,
    _Ref.LED_CLOCK_HOST_SERIES: HostSignal.LED_CLK,
    _Ref.LED_DATA_HOST_SERIES: HostSignal.LED_DATA,
    _Ref.CONSOLE_RECEIVE_SERIES: HostSignal.UART_RX,
}
_BOTH_SIDES_OF_CABLE_RESISTOR = {
    _Ref.DISPLAY_CLOCK_CABLE_SERIES: HostSignal.LCD_SCLK,
    _Ref.DISPLAY_DATA_CABLE_SERIES: HostSignal.LCD_MOSI,
    _Ref.DISPLAY_SELECT_SERIES: HostSignal.LCD_CS_N,
    _Ref.DISPLAY_COMMAND_SERIES: HostSignal.LCD_DC,
    _Ref.DISPLAY_RESET_SERIES: HostSignal.LCD_RST_N,
    _Ref.DISPLAY_ANSWER_SERIES: HostSignal.LCD_MISO,
    _Ref.BACKLIGHT_SERIES: HostSignal.LCD_BL_PWM,
    _Ref.TOUCH_SCL_SERIES: HostSignal.TOUCH_SCL,
    _Ref.TOUCH_SDA_SERIES: HostSignal.TOUCH_SDA,
    _Ref.TOUCH_RESET_SERIES: HostSignal.TOUCH_RST_N,
    _Ref.TOUCH_INTERRUPT_SERIES: HostSignal.TOUCH_INT_N,
}
# Nets that end on a body and may therefore run up to it, by the start of its name. The
# console pads are, from left to right, ground, the Pi's output and the Pi's input.
_OWN_NETS = {
    **{
        f"{reference.value} ": (signal.value, behind_series_resistor(signal))
        for reference, signal in _BOTH_SIDES_OF_RESISTOR.items()
    },
    **{
        f"{reference.value} ": (
            _before_cable_resistor(signal),
            behind_cable_resistor(signal),
        )
        for reference, signal in _BOTH_SIDES_OF_CABLE_RESISTOR.items()
    },
    "UART pad 2 ": (HostSignal.UART_TX.value,),
    "UART pad 3 ": (behind_series_resistor(HostSignal.UART_RX),),
}
# Tracks run between the pins of these connectors, under or beside the plastic body.
_BODIES_WITH_TRACKS_BELOW = (
    f"{_Ref.HOST_GPIO_HEADER.value} ",
    f"{_Ref.DISPLAY_CONNECTOR.value} ",
)


def _to_parts(copper: Copper, parts: tuple[Body, ...]) -> Iterator[Check]:
    for body in parts:
        if body.name.startswith(_BODIES_WITH_TRACKS_BELOW) or any(
            body.name.startswith(name) and copper.net in nets
            for name, nets in _OWN_NETS.items()
        ):
            continue
        yield Check(
            f"{copper.name} to {body.name}",
            _copper_gap(copper, body.shape),
            COPPER_TO_PART_MM,
        )


def _to_screws(copper: Copper, layout: Layout, *, bottom: bool) -> Iterator[Check]:
    """Steel washers and heads lie on the top, brass spacers on the underside."""
    if not bottom:
        for x, y in layout.board_screws:
            yield Check(
                f"{copper.name} to the board screw ({x:g}, {y:g})",
                _copper_gap(copper, Circle(x, y, PCB_SCREW_COPPER_KEEPOUT_RADIUS_MM)),
                0.0,
            )
    diameter = (
        PI_SPACER_OUTER_DIAMETER_MM if bottom else PI_SPACER_SCREW_HEAD_DIAMETER_MM
    )
    for x, y in PI_SPACER_POSITIONS_MM:
        yield Check(
            f"{copper.name} to the Pi spacer ({x:g}, {y:g})",
            _copper_gap(copper, Circle(x, y, diameter / 2.0)),
            COPPER_TO_PART_MM,
        )


def _to_header_pins(copper: Copper) -> Iterator[Check]:
    for pin in RaspberryPiHeaderPin:
        if HEADER_NETS[pin] == copper.net:
            continue
        x, y = pi_header_pin_xy(int(pin.value))
        yield Check(
            f"{copper.name} to header pin {pin.value}",
            _copper_gap(copper, Circle(x, y, PI_HEADER_PAD_DIAMETER_MM / 2.0)),
            COPPER_TO_PART_MM,
        )


def _to_edges(copper: Copper, layout: Layout) -> Iterator[Check]:
    half_width = copper.width_mm / 2.0
    to_edge = min(
        distance
        for x, y in (copper.start, copper.end)
        for distance in (
            x - layout.board.x0,
            layout.board.x1 - x,
            y - layout.board.y0,
            layout.board.y1 - y,
        )
    )
    yield Check(
        f"{copper.name} to the board edge",
        to_edge - half_width,
        PCB_COPPER_EDGE_CLEARANCE_MM,
    )
    for name, opening in (
        ("the screen opening", layout.screen_opening),
        ("the Pi opening", layout.pi_opening),
    ):
        distance = _copper_gap(copper, opening)
        yield Check(f"{copper.name} to {name}", distance, PCB_COPPER_EDGE_CLEARANCE_MM)
    for area in ANTENNA_KEEPOUTS_MM:
        yield Check(
            f"{copper.name} to the antenna area {area.centre_mm}",
            _copper_gap(copper, area),
            0.0,
        )


def _copper_gap(copper: Copper, shape: Shape) -> float:
    """Distance from the edge of a track to a shape; not positive when they overlap."""
    half_width = copper.width_mm / 2.0
    if isinstance(shape, Circle):
        centre = (shape.x, shape.y)
        distance = _point_to_segment(centre, copper.start, copper.end) - shape.radius
    else:
        distance = distance_to_rect(copper.start, copper.end, shape)
    return distance - half_width


def _point_to_segment(point: Point, start: Point, end: Point) -> float:
    dx, dy = end[0] - start[0], end[1] - start[1]
    length_squared = dx * dx + dy * dy
    along = (
        ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / length_squared
        if length_squared
        else 0.0
    )
    along = min(max(along, 0.0), 1.0)
    return hypot(start[0] + along * dx - point[0], start[1] + along * dy - point[1])


def distance_to_rect(start: Point, end: Point, rect: Rect) -> float:
    """Zero when the segment enters the rectangle, else the shortest distance to it."""
    if _crosses(start, end, rect):
        return 0.0
    corners = (
        (rect.x0, rect.y0),
        (rect.x0, rect.y1),
        (rect.x1, rect.y0),
        (rect.x1, rect.y1),
    )
    from_corners = (_point_to_segment(corner, start, end) for corner in corners)
    from_ends = (
        hypot(
            max(rect.x0 - x, 0.0, x - rect.x1),
            max(rect.y0 - y, 0.0, y - rect.y1),
        )
        for x, y in (start, end)
    )
    return min(*from_corners, *from_ends)


def _crosses(start: Point, end: Point, rect: Rect) -> bool:
    """Whether any point of the segment lies in the rectangle (clipping by each side)."""
    enter, leave = 0.0, 1.0
    for origin, delta, low, high in (
        (start[0], end[0] - start[0], rect.x0, rect.x1),
        (start[1], end[1] - start[1], rect.y0, rect.y1),
    ):
        if delta == 0.0:
            if not low <= origin <= high:
                return False
            continue
        first, second = sorted(((low - origin) / delta, (high - origin) / delta))
        enter, leave = max(enter, first), min(leave, second)
    return enter <= leave
