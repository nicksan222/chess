"""The pulse in the damping resistor of the USB input when a live cable is plugged in.

    supply --- cable ---+--- small capacitor --- GND
                        |
                        +--- large capacitor --- damping resistor --- GND

The model is harder on the resistor than the board is:

- The cable has inductance but no resistance, so all of the loss is in the resistor.
- The surge clamp and the loss of capacitance of the ceramics under voltage are left out.
  Both keep energy away from the resistor.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import pairwise

from pcb.harness.base.spice.render.program import SpiceProgram, run_program

from .usb_input import UsbInput

# The most that USB allows on VBUS of a supply that was not asked for more than 5 V.
USB_VOLTS_MAX = 5.5
# Vishay 20043 (2021-09-08), p5, curves CRCW1206-HP, read a little below the line: pulse
# length in seconds and the power that a rectangular pulse may have, in watt. "Single
# Pulse" holds for fewer than 1000 pulses in the life of the resistor, "Continuous Pulse"
# for any number.
SINGLE_PULSE_WATTS = ((1e-6, 840.0), (10e-6, 330.0), (100e-6, 100.0))
CONTINUOUS_PULSE_WATTS = ((1e-6, 440.0), (10e-6, 215.0), (100e-6, 78.0))


@dataclass(frozen=True)
class Pulse:
    """One pulse of power: its peak in watt and its energy in joule."""

    peak_watts: float
    joules: float

    def share_of(self, curve: tuple[tuple[float, float], ...]) -> float:
        """Peak power over the allowed power of a rectangle with the same energy.

        The real pulse falls off from its peak and so heats the film less than that.
        """
        return self.peak_watts / allowed_watts(curve, self.joules / self.peak_watts)


def allowed_watts(curve: tuple[tuple[float, float], ...], seconds: float) -> float:
    """Read a pulse curve, on which both scales are logarithmic, between its points."""
    first, last = curve[0], curve[-1]
    if seconds <= first[0]:
        return first[1]
    if seconds > last[0]:
        raise ValueError(f"the curve ends before {seconds} s")
    (start, high), (end, low) = next(
        pair for pair in pairwise(curve) if seconds <= pair[1][0]
    )
    share = math.log(seconds / start) / math.log(end / start)
    return high * math.pow(low / high, share)


def live_plug_pulse(usb: UsbInput, supply_volts: float, cable_henry: float) -> Pulse:
    """Touch a live cable to the socket; everything is discharged before that."""
    ohms = usb.damping.minimum
    farads, bypass = usb.large_farads.maximum, usb.bypass_farads.maximum
    # Charging a capacitor from a constant voltage turns as much into heat as it stores.
    stored = (farads + bypass) * supply_volts**2 / 2
    program = SpiceProgram(
        "Pulse in the damping resistor",
        rows=[
            f"Vsupply supply 0 PWL(0 0 100n 0 101n {supply_volts})",
            f"Lcable supply vbus {cable_henry}",
            f"Cbypass vbus 0 {bypass}",
            f"Cinput vbus damping {farads}",
            f"Rdamping damping 0 {ohms}",
            ".tran 2n 100u 0 2n",
        ],
        controls=[
            f"let power = v(damping) * v(damping) / {ohms}",
            "meas tran result_watts max power",
            "meas tran result_joules integ power",
        ],
    )
    results = run_program(
        program.expect("watts", 0, 2 * supply_volts**2 / ohms).expect(
            "joules", 0.98 * stored, 1.02 * stored
        )
    )
    return Pulse(results["result_watts"], results["result_joules"])
