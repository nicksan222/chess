"""Simulations of plugging the USB cable in, and of the eFuse starting the +5V rail.

The model does not know:

- The real cable. Its inductance is an assumption, and it has no loss at high frequency,
  so the real ringing dies down sooner.
- The series resistance of the ceramics, and how their loss under voltage varies between
  parts. The curves of the maker are typical ones.
- The input capacitors of the Pi, which Raspberry Pi does not publish. They add to the
  start-up current in proportion.
"""

from __future__ import annotations

from dataclasses import dataclass

from pcb.harness.base.spice.render.program import SpiceProgram
from shared.electronics.references import ComponentReference as Ref

from .contract import capacitance, resistance
from .efuse import ON_RESISTANCE_OHMS_MAX, current_limit_amps, output_slew
from .led_startup import BULK_SERIES_OHMS
from .spread import Spread, total
from .supply import CABLE_15W_OHMS, INPUT_COPPER_OHMS, SOCKET_OHMS, SupplyCase
from .usb_input import InputCorner

# Assumed: 0.7 uH per metre of wire pair. The longest cable of an approved supply has 1.5 m.
CABLE_HENRY = 1e-6
APPROVED_CABLES_HENRY = (0.2e-6, 0.5e-6, CABLE_HENRY)
# About 3 m. On a cable shorter than about 20 cm a source of 20 V lets VBUS rise and fall
# faster than the eFuse allows.
LONG_CABLE_HENRY = 2e-6
CABLES_HENRY = (*APPROVED_CABLES_HENRY, LONG_CABLE_HENRY)


def plug_program(
    usb: InputCorner, supply_volts: float, cable_henry: float = CABLE_HENRY
) -> SpiceProgram:
    """Touch a live cable to the socket: the hardest case, a USB-A to C cable or adapter.

    A USB-C supply waits for the board's 5.1 kohm resistors and raises VBUS slowly.
    Results in volts: the peaks ``vbus`` and ``overvoltage_pin``. ``rise`` and ``fall`` are
    the steepest changes of VBUS, in volts per microsecond.
    """
    return SpiceProgram(
        "Hot plug of the USB cable",
        rows=[
            f"Vsupply supply 0 PWL(0 0 1u 0 1.01u {supply_volts})",
            f"Rcable supply wire {CABLE_15W_OHMS + SOCKET_OHMS}",
            f"Lcable wire vbus {cable_henry}",
            *usb.rows(),
            ".tran 20n 1m 0 20n",
        ],
        controls=[
            "meas tran result_vbus max v(vbus)",
            "meas tran result_overvoltage_pin max v(ovlo)",
            "let rise = deriv(v(vbus))*1e-6",
            "meas tran result_rise max rise",
            "let fall = -rise",
            "meas tran result_fall max fall",
        ],
    )


@dataclass(frozen=True)
class FiveVoltRail:
    """The capacitors on +5V, and what limits the current into them."""

    slew_volts_per_second: Spread
    limit_amps: Spread
    bulk_farads: Spread
    ceramic_farads: Spread

    @classmethod
    def approved(cls) -> FiveVoltRail:
        """The parts that the shared contract places."""
        return cls(
            slew_volts_per_second=output_slew(capacitance(Ref.EFUSE_SLEW_RATE)),
            limit_amps=current_limit_amps(resistance(Ref.EFUSE_CURRENT_LIMIT)),
            bulk_farads=capacitance(Ref.FIVE_VOLT_BULK),
            ceramic_farads=total(
                capacitance(Ref.EFUSE_OUTPUT_1),
                capacitance(Ref.EFUSE_OUTPUT_2),
                capacitance(Ref.EFUSE_OUTPUT_3),
                capacitance(Ref.LED_SWITCH_INPUT),
            ),
        )


def start_program(rail: FiveVoltRail, case: SupplyCase) -> SpiceProgram:
    """The fastest ramp into the largest capacitors, with the Pi still idle.

    The eFuse output follows the ramp of its dVdt pin through its on-resistance, up to the
    current limit. Results: ``amps``, the peak from the supply, and ``seconds``, the time
    until +5V reaches 95 % of the supply.
    """
    slew, limit = rail.slew_volts_per_second.maximum, rail.limit_amps.maximum
    ohms = ON_RESISTANCE_OHMS_MAX
    ramp_seconds = 1.2 * case.volts / slew
    end = 2 * ramp_seconds + 0.01
    return SpiceProgram(
        "eFuse starting the +5V rail",
        rows=[
            f"Vsupply supply 0 {case.volts}",
            f"Rcable supply in {case.cable_ohms + SOCKET_OHMS + INPUT_COPPER_OHMS}",
            f"Cinput in damping {capacitance(Ref.INPUT_CAPACITOR).typical}",
            f"Rdamping damping 0 {resistance(Ref.INPUT_DAMPING).typical}",
            f"Vramp ramp 0 PWL(0 0 {ramp_seconds} {1.2 * case.volts})",
            f"Befuse in five I=max(0, min({limit}, (min(v(ramp), v(in))-v(five))/{ohms}))",
            f"Rbulk five bulk {BULK_SERIES_OHMS}",
            f"Cbulk bulk 0 {rail.bulk_farads.maximum}",
            f"Cceramic five 0 {rail.ceramic_farads.maximum}",
            f".tran {end / 5000} {end} 0 {end / 5000}",
        ],
        controls=[
            "let input = -i(vsupply)",
            "meas tran result_amps max input",
            f"meas tran result_seconds when v(five)={0.95 * case.volts} rise=1",
        ],
    )
