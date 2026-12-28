"""The eFuse and the LED switch stay cool enough at the most current that each one passes.

The calculation takes the thermal resistance of the makers' own test boards, so the first
board has to confirm it. It covers a switch that is fully on. One that holds back a short
gets hotter, and only its own thermal shutdown ends that.
"""

from dataclasses import dataclass, replace

from pcb.board.power.contract import resistance
from pcb.board.power.efuse import current_limit_amps
from pcb.board.power.led_supply import led_limit_amps
from pcb.board.power.spread import Spread
from shared.electronics.references import ComponentReference as Ref

# Assumed for the air in the closed case. `docs/pcb-assumptions.md` has the same value for
# the copper.
AMBIENT_C = 60.0


@dataclass(frozen=True)
class Switch:
    """A switch that is fully on: its resistance and the way out for its heat."""

    amps: float
    ohms: float
    kelvin_per_watt: float
    junction_c_max: float = 125.0

    @property
    def junction_c(self) -> float:
        return AMBIENT_C + self.amps**2 * self.ohms * self.kelvin_per_watt

    @property
    def stays_cool(self) -> bool:
        return self.junction_c < self.junction_c_max


# TI SLVSFC9C, sections 6.3 to 6.5 (pages 8 and 9): RON up to 125 C, and the board of four
# layers without vias under the part.
EFUSE = Switch(
    current_limit_amps(resistance(Ref.EFUSE_CURRENT_LIMIT)).maximum, 0.045, 74.5
)
# TI SLVS841G, sections 6.3 to 6.5 (pages 5 and 6), in SOT-23.
LED_SWITCH = Switch(
    led_limit_amps(resistance(Ref.LED_SWITCH_LIMIT)).maximum, 0.135, 182.6
)


def test_the_efuse_stays_cool_at_its_highest_current_limit() -> None:
    assert round(EFUSE.junction_c - AMBIENT_C) == 27
    assert EFUSE.stays_cool


def test_the_led_switch_stays_cool_at_its_highest_current_limit() -> None:
    assert round(LED_SWITCH.junction_c - AMBIENT_C) == 11
    assert LED_SWITCH.stays_cool


def test_a_switch_of_higher_resistance_gets_too_hot() -> None:
    assert not replace(EFUSE, ohms=0.13).stays_cool


def test_a_limit_resistor_of_half_the_value_lets_the_efuse_get_too_hot() -> None:
    limit = current_limit_amps(Spread.within(650, 0.01))
    assert not replace(EFUSE, amps=limit.maximum).stays_cool


def test_the_smallest_resistor_that_the_maker_allows_heats_the_led_switch_too_much() -> (
    None
):
    limit = led_limit_amps(Spread.exactly(15e3))
    assert not replace(LED_SWITCH, amps=limit.maximum).stays_cool
