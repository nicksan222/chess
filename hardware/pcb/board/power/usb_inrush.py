"""Simulations of plugging the USB cable in, and of the eFuse starting the +5V rail.

The model does not know:

- The real cable. Its inductance is an assumption, about 0.7 uH per metre of wire pair,
  and it has no loss at high frequency, so the real ringing dies down sooner.
- The loss of capacitance of the ceramics under voltage, and their series resistance.
- The surge clamp, which only conducts above 20 V.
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

CABLE_HENRY = 1e-6


@dataclass(frozen=True)
class UsbInput:
    """The parts that see VBUS before the eFuse is on."""

    input_farads: Spread
    overvoltage_top: Spread
    overvoltage_bottom: Spread
    overvoltage_filter: Spread

    @classmethod
    def approved(cls) -> UsbInput:
        """The parts that the shared contract places."""
        return cls(
            input_farads=total(
                capacitance(Ref.INPUT_CAPACITOR), capacitance(Ref.INPUT_BYPASS)
            ),
            overvoltage_top=resistance(Ref.EFUSE_OVERVOLTAGE_TOP),
            overvoltage_bottom=resistance(Ref.EFUSE_OVERVOLTAGE_BOTTOM),
            overvoltage_filter=capacitance(Ref.EFUSE_OVERVOLTAGE_FILTER),
        )


def plug_program(usb: UsbInput, supply_volts: float) -> SpiceProgram:
    """Touch a live cable to the socket: the hardest case, a USB-A to C cable or adapter.

    A USB-C supply waits for the board's 5.1 kohm resistors and raises VBUS slowly.
    Results in volts: the peaks ``vbus`` and ``overvoltage_pin``.
    """
    return SpiceProgram(
        "Hot plug of the USB cable",
        rows=[
            f"Vsupply supply 0 PWL(0 0 1u 0 1.01u {supply_volts})",
            f"Rcable supply wire {CABLE_15W_OHMS + SOCKET_OHMS}",
            f"Lcable wire vbus {CABLE_HENRY}",
            f"Cinput vbus 0 {usb.input_farads.typical}",
            f"Rtop vbus ovlo {usb.overvoltage_top.typical}",
            f"Rbottom ovlo 0 {usb.overvoltage_bottom.typical}",
            f"Cfilter ovlo 0 {usb.overvoltage_filter.typical}",
            ".tran 20n 1m 0 20n",
        ],
        controls=[
            "meas tran result_vbus max v(vbus)",
            "meas tran result_overvoltage_pin max v(ovlo)",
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
            f"Cinput in 0 {capacitance(Ref.INPUT_CAPACITOR).typical}",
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
