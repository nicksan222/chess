"""Chip package sizes and the datasheet links shared by several part files.

Role: every 0603 and 1206 part file takes its body and largest envelope from here,
so a size is written once. Resistors: Yageo RC_L sheet V.12 (2022-08-02), p4 Table 1
(0603 1.60 +-0.10 x 0.80 +-0.10 x 0.45 +-0.10; 1206 3.10 +-0.10 x 1.60 +-0.10 x 0.55
+-0.10). The Yageo RT 0603 resistors are the same size and tolerance. 0603 capacitors:
Yageo X7R sheet V.26 (2024-11-19), p5 Table 3, 1.6 +-0.10 x 0.8 +-0.10 x 0.8 +-0.10 for
all three values.

Two envelopes are larger, to fit a named substitute too: a UNI-ROYAL 1206 resistor may be
3.25 mm long, and the Walsin capacitor may exceed each of its sizes by 0.15 mm.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ChipSize:
    """One chip case: its label, nominal body and largest envelope (X along the part)."""

    package: str
    body_mm: tuple[float, float, float]
    envelope_mm: tuple[float, float, float]


RESISTOR_0603 = ChipSize("0603 (1608 metric)", (1.6, 0.8, 0.45), (1.7, 0.9, 0.55))
RESISTOR_1206 = ChipSize("1206 (3216 metric)", (3.1, 1.6, 0.55), (3.25, 1.7, 0.65))
CAPACITOR_0603 = ChipSize("0603 (1608 metric)", (1.6, 0.8, 0.8), (1.75, 0.95, 0.95))

# LCSC's document number of the Yageo RC_L chip resistor sheet, one for every value.
YAGEO_RC_RESISTORS = "b426be3ce22c6de3e0c3a2248e49159e"
# The same for the Yageo X7R capacitor sheet.
YAGEO_X7R_CAPACITORS = "23ccee80ee542e7cf156a772bb589942"


def lcsc_datasheet(document: str, order_code: str) -> str:
    """Link to the maker's sheet that LCSC serves for one order code."""
    return (
        f"https://datasheet.lcsc.com/datasheet/pdf/{document}.pdf"
        f"?productCode={order_code}"
    )
