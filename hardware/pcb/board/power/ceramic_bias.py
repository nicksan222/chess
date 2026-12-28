"""What the large ceramic capacitors lose while a voltage lies across them.

Samsung publishes one typical curve for each part, at 25 C, on its product page: chart "DC
Bias" of product.samsungsem.com/mlcc/CL21A475KAQNNN.do and CL21A106KAYNNN.do. The catalogue
has none. The formula below is fitted to these curves up to 25 V.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BiasCurve:
    """The share of the capacitance that is left at a voltage."""

    # What a very high voltage leaves, and the voltage at which half of the rest is gone.
    floor_share: float
    half_volts: float

    def share_left(self, volts: float) -> float:
        lost_with = (volts / self.half_volts) ** 2
        return self.floor_share + (1 - self.floor_share) / (1 + lost_with)

    def charge(self, farads: float, volts: str) -> str:
        """The charge at a voltage; both are ngspice expressions.

        It is the integral of the capacitance over the voltage. ngspice solves a capacitor
        that is given by its charge reliably, unlike one whose value changes.
        """
        curved = (1 - self.floor_share) * self.half_volts
        return (
            f"{farads}*({self.floor_share}*{volts}"
            f"+{curved}*atan({volts}/{self.half_volts}))"
        )


INPUT_4U7 = BiasCurve(floor_share=0.03, half_volts=7.4)
RAIL_10U = BiasCurve(floor_share=0.05, half_volts=4.8)
