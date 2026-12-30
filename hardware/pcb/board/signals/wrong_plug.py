"""What flows when the ribbon of the screen sits the wrong way round or one pin off.

The ribbon has no key, so all three mistakes can happen, and nobody sees them before the
supply is on. The steady currents come from ngspice: J5 with its fuse and resistors on one
side, the circuit of the module (schematic MSP3526, 2023-03-27) on the other, and between them
the wires in their wrong places.

The model errs towards more current. Every protection inside a chip conducts from about 0.4 V
on and has 1 ohm, the Pi drives as strongly as the strongest model, the fuse has the least
resistance of all that may be fitted, and nothing on the module takes any current of its own.
"""

from __future__ import annotations

from collections.abc import Collection, Iterator, Mapping
from dataclasses import dataclass
from enum import Enum

from pcb.board.power.contract import resistance
from pcb.board.power.supply import HIGHEST_AT_PLUG
from pcb.harness.base.spice.render.program import SpiceProgram, run_program
from shared.components.screen_fuse import (
    SCREEN_FUSE_OHMS,
    SCREEN_FUSE_TRIPPED_WATTS,
)
from shared.electronics.display_connector import DisplayConnectorPin as Pin
from shared.electronics.references import ComponentReference as Ref

from .levels.attached import MODULE_PULL_UP
from .ribbon import DRIVER_OHMS

# Once the fuse has tripped, the module keeps so little voltage that nearly all of it lies across
# the fuse.
TRIPPED_FUSE_OHMS = HIGHEST_AT_PLUG.volts**2 / SCREEN_FUSE_TRIPPED_WATTS
# Nexperia 74LVC245A, Rev. 13, page 4: what the protection of one input stands.
BUFFER_CLAMP_AMPS = 50e-3
# FT6336U V1.1, table 3-1: the most that the supply of the touch controller may reach. The other
# chips on the module bear more.
CHIP_SUPPLY_VOLTS = 3.6
# Table 3-2 of the same sheet: what it takes while it waits for a finger, typical.
TOUCH_CHIP_AMPS = 0.22e-3
# Assumed for 200 mm of AWG 22 with its two contacts, the least of any ribbon.
_WIRE_OHMS = 0.02

# The lines that a Pi drives, with every resistor in them.
OUTPUTS: Mapping[Pin, tuple[Ref, ...]] = {
    Pin.DISPLAY_SELECT_N: (Ref.DISPLAY_SELECT_SERIES,),
    Pin.DISPLAY_RESET_N: (Ref.DISPLAY_RESET_SERIES,),
    Pin.DATA_OR_COMMAND: (Ref.DISPLAY_COMMAND_SERIES,),
    Pin.DATA_TO_DISPLAY: (Ref.DISPLAY_DATA_SERIES, Ref.DISPLAY_DATA_CABLE_SERIES),
    Pin.CLOCK: (Ref.DISPLAY_CLOCK_SERIES, Ref.DISPLAY_CLOCK_CABLE_SERIES),
    Pin.BACKLIGHT: (Ref.BACKLIGHT_SERIES,),
    Pin.TOUCH_RESET_N: (Ref.TOUCH_RESET_SERIES,),
}
# The touch bus is only ever pulled low. Its MOSFET is taken for a wire then, and for an open
# switch otherwise.
BUS: Mapping[Pin, tuple[Ref, ...]] = {
    Pin.TOUCH_CLOCK: (Ref.TOUCH_SCL_SERIES,),
    Pin.TOUCH_DATA: (Ref.TOUCH_SDA_SERIES,),
}
INPUTS: Mapping[Pin, tuple[Ref, ...]] = {
    Pin.DATA_FROM_DISPLAY: (Ref.DISPLAY_ANSWER_SERIES,),
    Pin.TOUCH_INTERRUPT_N: (Ref.TOUCH_INTERRUPT_SERIES,),
}
LINES = {**OUTPUTS, **BUS, **INPUTS}

# --- The module --------------------------------------------------------------
# The names of its parts are those in its schematic. This board uses some of them for other parts.

_SUPPLY, _GROUND = "m1", "m2"
_LOGIC = "logic"  # The 3.3 V that the module makes for itself.
# Inputs of U2 of the module (74LVC245A), protected against ground alone, because they stand 5 V.
_BUFFER_INPUTS = (
    Pin.DISPLAY_SELECT_N,
    Pin.DISPLAY_RESET_N,
    Pin.DATA_OR_COMMAND,
    Pin.DATA_TO_DISPLAY,
    Pin.CLOCK,
    Pin.TOUCH_RESET_N,
    Pin.CARD_SELECT_N,
)
# Pins of the display and of the touch controller. Assumed: protected against both supplies.
_CHIP_PINS = (Pin.DATA_FROM_DISPLAY, Pin.TOUCH_INTERRUPT_N)
# R7, R8, R4 and R6 of the module.
_PULL_UPS = {
    Pin.BACKLIGHT: _LOGIC,
    Pin.CARD_SELECT_N: _LOGIC,
    Pin.TOUCH_DATA: _SUPPLY,
    Pin.TOUCH_CLOCK: _SUPPLY,
}
# From the plus end to the minus end of each diode, by the pin of the module at its end.
_DIODES = {
    # The two pins of the touch bus have Q2 and Q3 of the module before the protection of the
    # controller.
    **{
        f"ground{pin}": (_GROUND, f"m{pin}")
        for pin in (*_BUFFER_INPUTS, *_CHIP_PINS, *BUS)
    },
    **{f"supply{pin}": (f"m{pin}", _LOGIC) for pin in _CHIP_PINS},
    "logic": (_GROUND, _LOGIC),
    # Inside U1 of the module, its regulator, from its output to its input.
    "regulator": (_LOGIC, _SUPPLY),
}


class Plug(Enum):
    """The right way and the three wrong ones, by what becomes of the 5 V of J5."""

    RIGHT = "as it should be"
    TURNED = "turned round"
    FIVE_VOLTS_FREE = "one pin off, 5 V beside the plug"
    FIVE_VOLTS_ON_GROUND = "one pin off, 5 V on the ground of the module"

    def reaches(self, pin: Pin) -> Pin | None:
        """The pin of the module that a pin of J5 meets."""
        number = {
            Plug.RIGHT: int(pin),
            Plug.TURNED: len(Pin) + 1 - int(pin),
            Plug.FIVE_VOLTS_FREE: int(pin) - 1,
            Plug.FIVE_VOLTS_ON_GROUND: int(pin) + 1,
        }[self]
        return Pin(str(number)) if 1 <= number <= len(Pin) else None


@dataclass(frozen=True)
class Situation:
    """What the Pi does, the state of the fuse, and what has burned on the module already.

    ``high`` are the lines that the Pi drives high; it holds all others low. A Pi without its
    3.3 V is the same as one that holds every line low.
    """

    high: Collection[Pin] = ()
    pi_volts: float = 3.3
    fuse_ohms: float = SCREEN_FUSE_OHMS[0]
    burned: Collection[str] = ()
    # What the chips on the module take from its 3.3 V, if anything.
    chip_amps: float = 0.0


@dataclass(frozen=True)
class Currents:
    """In ampere, and the voltages on the module against its own ground."""

    pi: Mapping[Pin, float]
    fuse: float
    module: Mapping[str, float]
    input_volts: Mapping[Pin, float]
    chip_supply_volts: float

    @property
    def pi_together(self) -> float:
        """What all pins of the Pi take or what all of them give, whichever is more."""
        taken = sum(max(amps, 0.0) for amps in self.pi.values())
        given = sum(max(-amps, 0.0) for amps in self.pi.values())
        return max(taken, given)


def currents(plug: Plug, now: Situation) -> Currents:
    """Switch the board on with this plug, and wait until nothing changes any more."""
    program = SpiceProgram(
        f"Ribbon {plug.value}", [*_board(now), *_wires(plug), *_module(now), ".op"]
    )
    diodes = [name for name in _DIODES if name not in now.burned]
    wanted = {
        "fuse": "-i(vfive)",
        **{f"pi{pin}": f"i(vpi{pin})" for pin in LINES},
        **{name: f"i(v{name})" for name in diodes},
        **{f"in{pin}": f"v(m{pin})-v({_GROUND})" for pin in _BUFFER_INPUTS},
        "chips": f"v({_LOGIC})-v({_GROUND})",
    }
    for name, expression in wanted.items():
        program.controls.append(f"let result_{name} = {expression}")
        program.expect(name, -100.0, 100.0)
    found = run_program(program)
    return Currents(
        pi={pin: found[f"result_pi{pin}"] for pin in LINES},
        fuse=found["result_fuse"],
        module={name: found[f"result_{name}"] for name in diodes},
        input_volts={pin: found[f"result_in{pin}"] for pin in _BUFFER_INPUTS},
        chip_supply_volts=found["result_chips"],
    )


def _board(now: Situation) -> Iterator[str]:
    """Every pin of J5, from the supply or the Pi through its fuse or resistor.

    The source ``vpi`` of a line measures what flows into the pin of the Pi.
    """
    yield f"vfive five 0 {HIGHEST_AT_PLUG.volts}"
    yield f"rfuse five b{Pin.FIVE_VOLTS} {now.fuse_ohms}"
    yield f"rground b{Pin.GROUND} 0 1m"
    yield f"vrail rail 0 {now.pi_volts}"
    for pin, resistors in LINES.items():
        ohms = sum(resistance(each).minimum for each in resistors)
        yield f"r{pin} b{pin} p{pin} {ohms}"
        if pin in INPUTS:
            yield f"vpi{pin} p{pin} q{pin} 0"
            yield f"dup{pin} q{pin} rail clamp"
            yield f"ddown{pin} 0 q{pin} clamp"
            continue
        released = pin in BUS and pin in now.high
        yield f"rpi{pin} p{pin} q{pin} {1e9 if released else DRIVER_OHMS[0]}"
        yield f"vpi{pin} q{pin} 0 {now.pi_volts if pin in now.high else 0}"


def _wires(plug: Plug) -> Iterator[str]:
    for pin in Pin:
        if other := plug.reaches(pin):
            yield f"rwire{pin} b{pin} m{other} {_WIRE_OHMS}"


def _module(now: Situation) -> Iterator[str]:
    yield ".model clamp D(IS=1e-9 RS=1)"
    for pin, rail in _PULL_UPS.items():
        yield f"rpull{pin} m{pin} {rail} {MODULE_PULL_UP.typical}"
    if now.chip_amps:
        yield f"rchips {_LOGIC} {_GROUND} {CHIP_SUPPLY_VOLTS / now.chip_amps}"
    for name, (plus, minus) in _DIODES.items():
        if name not in now.burned:
            # A node of its own, which no pin and no rail of the module shares.
            yield f"v{name} {plus} anode_{name} 0"
            yield f"d{name} anode_{name} {minus} clamp"
    # The regulator passes current one way only, until its output is 3.3 V above its ground.
    yield (
        f"bregulator {_SUPPLY} {_LOGIC} "
        f"I=max(0, min(v({_SUPPLY}), v({_GROUND}) + 3.3) - v({_LOGIC}))"
    )
    # A node that nothing holds has no voltage in the calculation.
    for node in (_LOGIC, *(f"m{pin}" for pin in Pin), *(f"b{pin}" for pin in Pin)):
        yield f"rfloat{node} {node} 0 1g"
