"""The parts between the USB-C socket and the eFuse, at the corner that a question needs.

socket --+--------------+-----------------+---------------+------- eFuse
         |              |                 |               |
    surge clamp   large capacitor   small capacitor   divider and filter
                        |                             of the over-voltage pin
                damping resistor
"""

from __future__ import annotations

from dataclasses import dataclass

from shared.electronics.references import ComponentReference as Ref

from .ceramic_bias import INPUT_4U7
from .contract import capacitance, resistance
from .efuse import (
    FALLING_THRESHOLD_VOLTS,
    PIN_LEAKAGE_AMPS,
    RISING_THRESHOLD_VOLTS,
)
from .spread import Spread, total

# MDD SMBJ20A, Rev 2025A7 page 2: the clamp starts to conduct at 22.2 to 24.5 V and reaches at
# most 32.4 V at 18.6 A. Between the two its voltage is taken to rise evenly.
CLAMP_VOLTS_MAX = 24.5
CLAMP_OHMS = (32.4 - CLAMP_VOLTS_MAX) / 18.6
# An X7R capacitor may drift by so much over its temperatures, on top of its tolerance (Yageo
# X7R sheet, V.26, table 12). It counts for the filter, which decides when the eFuse opens.
X7R_DRIFT = 0.15


@dataclass(frozen=True)
class InputCorner:
    """One value for each part, and the current that leaks out of the over-voltage pin."""

    large_farads: float
    damping_ohms: float
    bypass_farads: float
    clamp_volts: float
    top_ohms: float
    bottom_ohms: float
    filter_farads: float
    pin_leakage_amps: float
    # The eFuse trips and starts again at these voltages of the pin.
    trip_volts: float
    restart_volts: float

    def rows(self) -> list[str]:
        """The parts between ``vbus`` and ground, with the pin at the node ``ovlo``."""
        across = "v(vbus,damping)"
        return [
            f"Cinput vbus damping Q='{INPUT_4U7.charge(self.large_farads, across)}'",
            f"Rdamping damping 0 {self.damping_ohms}",
            f"Cbypass vbus 0 {self.bypass_farads}",
            f"Bclamp vbus 0 I=max(0, (v(vbus)-{self.clamp_volts})/{CLAMP_OHMS})",
            f"Rtop vbus ovlo {self.top_ohms}",
            f"Rbottom ovlo 0 {self.bottom_ohms}",
            f"Cfilter ovlo 0 {self.filter_farads}",
            f"Ileakage ovlo 0 {self.pin_leakage_amps}",
        ]


@dataclass(frozen=True)
class UsbInput:
    """The limits of the parts that see VBUS before the eFuse is on."""

    large_farads: Spread
    damping: Spread
    bypass_farads: Spread
    overvoltage_top: Spread
    overvoltage_bottom: Spread
    overvoltage_filter: Spread

    @classmethod
    def approved(cls) -> UsbInput:
        """The parts that the shared contract places."""
        return cls(
            large_farads=capacitance(Ref.INPUT_CAPACITOR),
            damping=resistance(Ref.INPUT_DAMPING),
            bypass_farads=capacitance(Ref.INPUT_BYPASS),
            overvoltage_top=resistance(Ref.EFUSE_OVERVOLTAGE_TOP),
            overvoltage_bottom=resistance(Ref.EFUSE_OVERVOLTAGE_BOTTOM),
            overvoltage_filter=capacitance(Ref.EFUSE_OVERVOLTAGE_FILTER),
        )

    @property
    def farads(self) -> Spread:
        """What a supply has to charge when the cable is plugged in."""
        return total(self.large_farads, self.bypass_farads)

    def quickest_trip(self) -> InputCorner:
        """The highest and fastest over-voltage pin, and the least to hold a spike."""
        return InputCorner(
            large_farads=self.large_farads.minimum,
            damping_ohms=self.damping.minimum,
            bypass_farads=self.bypass_farads.minimum,
            clamp_volts=CLAMP_VOLTS_MAX,
            top_ohms=self.overvoltage_top.minimum,
            bottom_ohms=self.overvoltage_bottom.maximum,
            filter_farads=(1 - X7R_DRIFT) * self.overvoltage_filter.minimum,
            pin_leakage_amps=PIN_LEAKAGE_AMPS.minimum,
            trip_volts=RISING_THRESHOLD_VOLTS.minimum,
            restart_volts=FALLING_THRESHOLD_VOLTS.minimum,
        )

    def latest_trip(self) -> InputCorner:
        """The lowest and slowest over-voltage pin."""
        return InputCorner(
            large_farads=self.large_farads.minimum,
            damping_ohms=self.damping.minimum,
            bypass_farads=self.bypass_farads.minimum,
            clamp_volts=CLAMP_VOLTS_MAX,
            top_ohms=self.overvoltage_top.maximum,
            bottom_ohms=self.overvoltage_bottom.minimum,
            filter_farads=(1 + X7R_DRIFT) * self.overvoltage_filter.maximum,
            pin_leakage_amps=PIN_LEAKAGE_AMPS.maximum,
            trip_volts=RISING_THRESHOLD_VOLTS.maximum,
            restart_volts=FALLING_THRESHOLD_VOLTS.maximum,
        )
