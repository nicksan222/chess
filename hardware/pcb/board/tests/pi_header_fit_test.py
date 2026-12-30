"""A Raspberry Pi on its own screws plugs into the socket in one way only, pin for pin.

The Pi comes from its maker's drawings, the board from the file that KiCad saved: drilled
holes, contacts and nets. Both are flat, so how deep the pins reach is not checked here.

Places are complex numbers in millimetres, X real and Y imaginary: a turn is a product.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace
from itertools import permutations
from pathlib import Path

import pcbnew
import pytest

from shared.dimensions import PI_MODELS

# The mechanical drawings all show the component side with the header at the top. Two holes
# lie 58 mm apart on the middle line of the header, 29 mm to either side of its middle. The
# other two lie this far below, so the board has a third pair for the Zero 2 W.
OTHER_HOLES_MM = {
    "Raspberry Pi 3 Model B": 49.0,  # RP-008335
    "Raspberry Pi 3 Model B+": 49.0,  # RP-008337
    "Raspberry Pi 4 Model B": 49.0,  # RP-008343
    "Raspberry Pi 3 Model A+": 49.0,  # RP-008330: 52.5 less 3.5.
    "Raspberry Pi Zero 2 W": 23.0,  # RP-008358
    "Raspberry Pi 5": 49.0,  # raspberry-pi-5-mechanical-drawing.pdf
}
HOLES_ALONG_MM = 58.0
HEADER_PITCH_MM = 2.54
# Raspberry Pi Zero 2 W reduced schematics, connector J8. Every model has the same header.
SUPPLY_PINS = {
    **dict.fromkeys((1, 17), "+3V3"),
    **dict.fromkeys((2, 4), "+5V"),
    **dict.fromkeys((6, 9, 14, 20, 25, 30, 34, 39), "GND"),
}
SUPPLIES = set(SUPPLY_PINS.values())
PINS = range(1, 41)
# Of all holes, only those for the spacers of the Pi are this small and unplated.
SPACER_HOLE_MM = 2.7
# Chosen: the drawings and the board name the same places, so this allows for rounding only.
# The next contact is 2.54 mm away.
FIT_MM = 0.1


@dataclass(frozen=True)
class PiDrawing:
    """The holes and header pins of one model, seen from its component side."""

    holes: tuple[complex, ...]
    pins: dict[int, complex]

    @classmethod
    def of(cls, model: str) -> PiDrawing:
        """Pin 1 is at the lower left of the header and pin 40 at the upper right.

        So says "GPIO on Raspberry Pi", section "Pin layout", and the drawing of the
        Zero 2 W shows the square pad of pin 1 there. The origin is the upper left hole.
        """
        below = complex(0, -OTHER_HOLES_MM[model])
        middle = HOLES_ALONG_MM / 2
        return cls(
            (0, HOLES_ALONG_MM, below, HOLES_ALONG_MM + below),
            {
                pin: middle
                + HEADER_PITCH_MM * complex((pin - 1) // 2 - 9.5, (pin - 1) % 2 - 0.5)
                for pin in PINS
            },
        )

    def mirrored(self) -> PiDrawing:
        """The same Pi, seen from its solder side by mistake."""
        return PiDrawing(
            tuple(hole.conjugate() for hole in self.holes),
            {pin: place.conjugate() for pin, place in self.pins.items()},
        )


@dataclass(frozen=True)
class SavedBoard:
    """What KiCad saved under the Pi, seen from above the board."""

    spacer_holes: tuple[complex, ...]
    contacts: dict[int, complex]
    nets: dict[int, str]


def _place(pad: pcbnew.PAD) -> complex:
    at = pad.GetPosition()
    return complex(pcbnew.ToMM(at.x), -pcbnew.ToMM(at.y))


@pytest.fixture(scope="module")
def saved(routed_file: Path) -> SavedBoard:
    footprints = tuple(pcbnew.LoadBoard(str(routed_file)).GetFootprints())
    (socket,) = (part for part in footprints if part.GetReference() == "J1")
    contacts = {int(pad.GetNumber()): pad for pad in socket.Pads()}
    return SavedBoard(
        tuple(
            _place(pad)
            for part in footprints
            for pad in part.Pads()
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
            and pcbnew.ToMM(pad.GetDrillSize().x) == SPACER_HOLE_MM
        ),
        {number: _place(pad) for number, pad in contacts.items()},
        {number: pad.GetNetname() for number, pad in contacts.items()},
    )


@dataclass(frozen=True)
class Motion:
    """A turn and a shift in the plane, which never mirror.

    The Pi hangs under the board with its component side up, so from above it looks as in
    its own drawing.
    """

    turn: complex
    shift: complex

    def __call__(self, place: complex) -> complex:
        return self.turn * place + self.shift


def ways_to_screw_on(pi: PiDrawing, saved: SavedBoard) -> Iterator[Motion]:
    """Every motion that puts the four holes of the Pi over four holes of the board."""
    first, second, *_ = pi.holes
    for place, other in permutations(saved.spacer_holes, 2):
        turn = (other - place) / (second - first)
        motion = Motion(turn, place - turn * first)
        if all(
            min(abs(motion(hole) - drilled) for drilled in saved.spacer_holes) < FIT_MM
            for hole in pi.holes
        ):
            yield motion


def contacts_met(pi: PiDrawing, saved: SavedBoard, motion: Motion) -> dict[int, int]:
    """The contact that each pin of the Pi enters. A pin beside the socket is left out."""
    return {
        pin: contact
        for pin, place in pi.pins.items()
        for contact, hole in saved.contacts.items()
        if abs(motion(place) - hole) < FIT_MM
    }


def misfits(pi: PiDrawing, saved: SavedBoard) -> Iterator[str]:
    """Whatever keeps a Pi from plugging in, or puts it on wrong contacts or supplies."""
    ways = [contacts_met(pi, saved, motion) for motion in ways_to_screw_on(pi, saved)]
    plugged = [met for met in ways if met]
    # Half a turn round, the screws fit as well, but the header is far from the socket.
    if (len(ways), len(plugged)) != (2, 1):
        yield f"{len(ways)} ways to screw it on, {len(plugged)} of them meet the socket"
        return
    for pin in PINS:
        contact = plugged[0].get(pin)
        if contact != pin:
            yield f"pin {pin} enters contact {contact}"
            continue
        net = saved.nets[pin]
        if (net if net in SUPPLIES else None) != SUPPLY_PINS.get(pin):
            yield f"pin {pin} is {SUPPLY_PINS.get(pin, 'a signal')} and gets {net}"


def test_every_supported_model_has_its_drawing_here() -> None:
    assert OTHER_HOLES_MM.keys() == {model.name for model in PI_MODELS}


@pytest.mark.parametrize("model", OTHER_HOLES_MM)
def test_every_pin_enters_its_own_contact(saved: SavedBoard, model: str) -> None:
    assert not list(misfits(PiDrawing.of(model), saved))


@pytest.mark.parametrize("model", OTHER_HOLES_MM)
def test_a_pi_seen_from_its_solder_side_does_not_fit(
    saved: SavedBoard, model: str
) -> None:
    assert list(misfits(PiDrawing.of(model).mirrored(), saved))


def other_row(pin: int) -> int:
    return pin + 1 if pin % 2 else pin - 1


@pytest.mark.parametrize("model", OTHER_HOLES_MM)
def test_a_wrong_socket_is_found(saved: SavedBoard, model: str) -> None:
    own = saved.contacts
    wrong_sockets = {
        "one pair of contacts too far along": {
            pin: own[pin] + HEADER_PITCH_MM for pin in PINS
        },
        "one row too far out": {pin: own[pin] + HEADER_PITCH_MM * 1j for pin in PINS},
        "half a turn round": {pin: own[41 - pin] for pin in PINS},
        "rows exchanged": {pin: own[other_row(pin)] for pin in PINS},
        "counted from the other end": {pin: own[41 - other_row(pin)] for pin in PINS},
    }
    for fault, contacts in wrong_sockets.items():
        wrong = replace(saved, contacts=contacts)
        assert list(misfits(PiDrawing.of(model), wrong)), fault


def test_a_supply_on_a_wrong_pin_is_found(saved: SavedBoard) -> None:
    wrong = replace(saved, nets=saved.nets | {3: "+5V", 17: "I2C_SDA"})
    pi = PiDrawing.of("Raspberry Pi 3 Model B")
    assert list(misfits(pi, wrong)) == [
        "pin 3 is a signal and gets +5V",
        "pin 17 is +3V3 and gets I2C_SDA",
    ]
