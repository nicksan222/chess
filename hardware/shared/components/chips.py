"""Chip package sizes and the datasheet links shared by several part files.

Role: every 0603, 0805 and 1206 part file takes its body and largest envelope from here,
so a size is written once. Sizes: UNI-ROYAL chip resistor sheet, dimension table (0603
1.60 +-0.10 x 0.80 +-0.10 x 0.45 +-0.10; 0805 2.00 +-0.15 x 1.25 +0.15 x 0.55 +-0.10;
1206 3.10 +-0.15 x 1.55 +0.15 x 0.55 +-0.10). The Yageo RC and RT 0603 resistors are
the same size and tolerance. 0603 capacitors: Yageo X7R sheet, Table 1, 1.6 +-0.15 x
0.8 +-0.15 x 0.8 +-0.15, the largest of the three makers used.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ChipSize:
    """One chip case: its label, nominal body and largest envelope (X along the part)."""

    package: str
    body_mm: tuple[float, float, float]
    envelope_mm: tuple[float, float, float]


RESISTOR_0603 = ChipSize("0603 (1608 metric)", (1.6, 0.8, 0.45), (1.7, 0.9, 0.55))
RESISTOR_0805 = ChipSize("0805 (2012 metric)", (2.0, 1.25, 0.55), (2.15, 1.4, 0.65))
RESISTOR_1206 = ChipSize("1206 (3216 metric)", (3.1, 1.55, 0.55), (3.25, 1.7, 0.65))
CAPACITOR_0603 = ChipSize("0603 (1608 metric)", (1.6, 0.8, 0.8), (1.75, 0.95, 0.95))

# LCSC's document number of the UNI-ROYAL chip resistor sheet, one for every value.
UNIROYAL_RESISTORS = "0a975aaa49b7c97f38a963127be4a823"


def lcsc_datasheet(document: str, order_code: str) -> str:
    """Link to the maker's sheet that LCSC serves for one order code."""
    return (
        f"https://datasheet.lcsc.com/datasheet/pdf/{document}.pdf"
        f"?productCode={order_code}"
    )
