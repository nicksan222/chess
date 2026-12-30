"""Simulation of the LED switch while it charges the capacitors of LED_5V.

The capacitors are far too large for the switch's own soft start, so it charges them at
its current limit. The model is a constant current up to that limit, and the resistance of
the switch once the limit no longer binds. A switch that gives less into an empty capacitor
is modelled with a limit that rises evenly with the output voltage.

The model does not know:

- The temperature of the switch. It turns up to 3.4 W into heat for some milliseconds,
  and pauses if it reaches 135 C (SLVS841G 8.3.6). The sheet gives no thermal impedance
  for so short a pulse, so whether it pauses is a measurement on the first board.
- The inductance of the supply cable, and the regulation of the supply itself.
"""

from __future__ import annotations

from dataclasses import dataclass

from pcb.harness.base.spice.render.program import SpiceProgram
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import SUPPLY_MIN_VOLTS

from .contract import capacitance, resistance
from .led_supply import (
    LED_COUNT,
    ON_RESISTANCE_OHMS_MAX,
    TURN_ON_SECONDS_MAX,
    led_frame_amps,
    led_limit_amps,
)
from .spread import Spread, total
from .supply import DISPLAY_AMPS, PI_BRANCH_OHMS, SENSOR_AMPS, SupplyCase

# Impedance of the Rubycon 16ZLH470M at 100 kHz and 20 C.
BULK_SERIES_OHMS = 0.056
SIMULATED_SECONDS = 0.06
# Makers state the limit of such a switch at this output voltage.
FULL_LIMIT_VOLTS = 4.5


@dataclass(frozen=True)
class LedRail:
    """What decides how fast the LED supply comes up."""

    limit_amps: Spread
    bulk_farads: Spread
    ceramic_farads: Spread
    # Bulk capacitor in front of the switch, on +5V.
    source_bulk_farads: Spread
    turn_on_seconds: float = TURN_ON_SECONDS_MAX
    # What the switch gives into a short, if that is less than its limit.
    shorted_amps: float | None = None

    @classmethod
    def approved(cls) -> LedRail:
        """The parts that the shared contract places, one 100 nF at each LED included."""
        bypass = capacitance(Ref.LED_LEVEL_SHIFTER_BYPASS)
        return cls(
            limit_amps=led_limit_amps(resistance(Ref.LED_SWITCH_LIMIT)),
            bulk_farads=capacitance(Ref.LED_BULK),
            ceramic_farads=total(
                capacitance(Ref.LED_SWITCH_OUTPUT), *[bypass] * (LED_COUNT + 1)
            ),
            source_bulk_farads=capacitance(Ref.FIVE_VOLT_BULK),
        )


def slowest_start(rail: LedRail, case: SupplyCase, pi_amps: float) -> SpiceProgram:
    """The lowest limit into the largest capacitors, after the longest turn-on delay."""
    return _program(
        rail,
        case,
        pi_amps,
        limit=rail.limit_amps.minimum,
        source_bulk=rail.source_bulk_farads.typical,
    )


def hardest_start(rail: LedRail, case: SupplyCase, pi_amps: float) -> SpiceProgram:
    """The highest limit out of the smallest bulk capacitor on +5V."""
    return _program(
        rail,
        case,
        pi_amps,
        limit=rail.limit_amps.maximum,
        source_bulk=rail.source_bulk_farads.minimum,
    )


def _program(
    rail: LedRail,
    case: SupplyCase,
    pi_amps: float,
    *,
    limit: float,
    source_bulk: float,
) -> SpiceProgram:
    """Results, in seconds from the moment at which the Pi raises LED_EN, and in volts.

    ``usable``: LED_5V reaches the LEDs' minimum supply. ``limit_end``: the switch leaves
    its current limit. ``pi_lowest``: the lowest supply at the Pi on the way.
    """
    ohms = ON_RESISTANCE_OHMS_MAX
    dark_amps = led_frame_amps(0)
    shorted = limit if rail.shorted_amps is None else rail.shorted_amps
    given = f"({shorted}+{limit - shorted}*min(1, v(led)/{FULL_LIMIT_VOLTS}))"
    on = rail.turn_on_seconds
    return SpiceProgram(
        "LED switch charging the capacitors of the LED supply",
        rows=[
            f"Vsupply supply 0 {case.volts}",
            f"Rpath supply five {case.ohms_to_five_volts}",
            f"Rfivebulk five fivebulk {BULK_SERIES_OHMS}",
            f"Cfivebulk fivebulk 0 {source_bulk}",
            f"Rpi five pi {PI_BRANCH_OHMS}",
            f"Ipi pi 0 {pi_amps + DISPLAY_AMPS + SENSOR_AMPS}",
            f"Vgate gate 0 PWL(0 0 {on} 0 {on + 1e-6} 1)",
            "Vsense five switch 0",
            f"Bswitch switch led I=v(gate)*min({given}, (v(switch)-v(led))/{ohms})",
            f"Rledbulk led ledbulk {BULK_SERIES_OHMS}",
            f"Cledbulk ledbulk 0 {rail.bulk_farads.maximum}",
            f"Cledceramic led 0 {rail.ceramic_farads.maximum}",
            # The LED chips draw their static current from the first volt on.
            f"Bleds led 0 I={dark_amps}*min(1, max(0, v(led)))",
            f".tran 5u {SIMULATED_SECONDS} 0 5u",
        ],
        controls=[
            f"meas tran result_usable when v(led)={SUPPLY_MIN_VOLTS} rise=1",
            f"meas tran result_limit_end when i(vsense)={limit * 0.98} fall=last",
            "meas tran result_pi_lowest min v(pi)",
        ],
    )
