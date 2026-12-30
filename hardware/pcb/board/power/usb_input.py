"""The parts between the USB-C socket and the input switch.

socket --+---------------+------- input switch
         |               |
    surge clamp   input capacitor
                         |
                  damping resistor
"""

from __future__ import annotations

from dataclasses import dataclass

from shared.electronics.references import ComponentReference as Ref

from .ceramic_bias import INPUT_4U7
from .contract import capacitance, resistance
from .spread import Spread

# MDD SMBJ20A, Rev 2025A7 page 2: the clamp starts to conduct at 22.2 to 24.5 V and reaches at
# most 32.4 V at 18.6 A. Between the two its voltage is taken to rise evenly.
CLAMP_VOLTS_MAX = 24.5
CLAMP_OHMS = (32.4 - CLAMP_VOLTS_MAX) / 18.6


@dataclass(frozen=True)
class InputCorner:
    """One value for each part."""

    farads: float
    damping_ohms: float
    clamp_volts: float = CLAMP_VOLTS_MAX

    def rows(self) -> list[str]:
        """The parts between ``vbus`` and ground."""
        across = "v(vbus,damping)"
        return [
            f"Cinput vbus damping Q='{INPUT_4U7.charge(self.farads, across)}'",
            f"Rdamping damping 0 {self.damping_ohms}",
            f"Bclamp vbus 0 I=max(0, (v(vbus)-{self.clamp_volts})/{CLAMP_OHMS})",
        ]


@dataclass(frozen=True)
class UsbInput:
    """The limits of the parts that stand at the socket."""

    farads: Spread
    damping: Spread

    @classmethod
    def approved(cls) -> UsbInput:
        """The parts that the shared contract places."""
        return cls(
            farads=capacitance(Ref.INPUT_CAPACITOR),
            damping=resistance(Ref.INPUT_DAMPING),
        )

    def hardest_ringing(self) -> InputCorner:
        """The least to hold a spike, and the least to damp it."""
        return InputCorner(self.farads.minimum, self.damping.minimum)
