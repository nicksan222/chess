"""Approved product: Waveshare 3.5 inch capacitive touchscreen (320 x 480, SKU 29318).

ST7796S display and FT6336U touch controller behind one 18-pin slot. The geometry below
is read from the maker's STEP file, in the module's own frame: origin at the lower left
corner of its circuit board seen from the back, X along the long side, and heights
measured from the back of that circuit board, positive away from the glass.
"""

from dataclasses import dataclass
from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

TOUCHSCREEN = part(
    "TOUCHSCREEN",
    "3.5 in 320x480 IPS capacitive touch module, ST7796S + FT6336U, 18-pin FPC",
    "display module",
    "Waveshare",
    "29318",
    (92.45, 61.01, 10.55),
    "https://www.waveshare.com/3.5inch-capacitive-touch-lcd.htm",
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (
            Source(Distributor.PISHOP_US, "1850-1", 40),
            Source(Distributor.WAVESHARE, "29318", None),
            # At its supplier, 3 to 16 working days.
            Source(Distributor.LITTLE_BIRD, "WS-29318", 24),
        ),
        (
            "never DFRobot DFR0669 (DigiKey 1738-DFR0669-ND) before this project supports it: marked active, 34 in stock. It needs the 120 mm cable, a printed adapter frame and ring, and its own display and touch drivers, and only the cable exists",
        ),
    ),
)


@dataclass(frozen=True, slots=True)
class ModuleBox:
    """One rectangular feature of the module, in the module's own frame (mm)."""

    name: str
    x_mm: tuple[float, float]
    y_mm: tuple[float, float]
    # Lower and upper height; the glass side is negative.
    z_mm: tuple[float, float]


TOUCHSCREEN_WIDTH_PIXELS = 320
TOUCHSCREEN_HEIGHT_PIXELS = 480
TOUCHSCREEN_GLASS_FRONT_Z_MM = -6.3
TOUCHSCREEN_GLASS_CORNER_RADIUS_MM = 6.0
TOUCHSCREEN_GLASS = ModuleBox(
    "glass", (-1.81, 90.64), (-2.93, 58.08), (TOUCHSCREEN_GLASS_FRONT_Z_MM, -4.25)
)
TOUCHSCREEN_BODY = ModuleBox(
    "circuit board and LCD", (0.0, 83.44), (0.0, 55.16), (-4.25, 0.0)
)
# The slot that takes the display cable; its mouth faces the high-X end of the module.
TOUCHSCREEN_CABLE_SLOT = ModuleBox(
    "18-pin slot", (71.34, 76.59), (20.98, 34.18), (0.0, 2.30)
)
TOUCHSCREEN_REAR_PARTS = (
    TOUCHSCREEN_CABLE_SLOT,
    ModuleBox("GH1.25 connector", (5.22, 10.33), (16.74, 38.44), (0.0, 4.25)),
    ModuleBox("SD card socket", (49.45, 63.91), (0.52, 14.34), (0.0, 2.10)),
    ModuleBox("30-pin connector", (33.24, 38.50), (27.98, 47.18), (0.0, 2.19)),
    ModuleBox("touch connector", (39.17, 44.23), (11.50, 17.93), (0.0, 2.09)),
)
# Threaded standoffs on the back: centres, outside diameter, height.
TOUCHSCREEN_STANDOFFS_MM = ((4.8, 4.8), (4.8, 50.36), (78.64, 4.8), (78.64, 50.36))
TOUCHSCREEN_STANDOFF_DIAMETER_MM = 5.5
TOUCHSCREEN_STANDOFF_HEIGHT_MM = 4.0
