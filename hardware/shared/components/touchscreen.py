"""Approved product: 3.5 inch touchscreen module MSP3526 (320 x 480), as many shops sell it.

ST7796 display and FT6336U touch controller behind one row of 14 pins, 2.54 mm apart. The maker
names the display chip in two ways: ST7796U in the drawing and in the specification V1.0 (page 5),
ST7796S in the user manual and the example program. Both names mean this module. Only the sheet of
the ST7796S is public, so all limits come from that one. Elecrow sells it as DLS30035B, and its
specification calls that one DLS30035B1.

The module takes 5 V and makes its own 3.3 V. The sizes are those of the maker's drawing
"MSP3526" V1.0 (2023-04-15), +-0.2 mm, and of its STEP file where the drawing gives none.
They stand in the module's own frame, as seen from the glass with the pins at the left end:
X along the long side from that end, Y up from the lower long side, and heights measured from
the back of the circuit board, positive away from the glass.
"""

from dataclasses import dataclass
from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import HardToSwap, part

TOUCHSCREEN = part(
    "TOUCHSCREEN",
    "3.5 in 320x480 IPS capacitive touch module, ST7796S or ST7796U + FT6336U, 14 pins, 5 V",
    "display module",
    "LCDWIKI",
    "MSP3526",
    (98.0, 55.5, 14.28),
    "http://www.lcdwiki.com/3.5inch_IPS_SPI_Module_ST7796",
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.NOT_STATED,
        (
            Source(Distributor.PROTOSUPPLIES, "DSP-22", 31),
            Source(Distributor.ELECROW, "DLS30035B", None),
        ),
        (
            "any MSP3526 with an ST7796S or ST7796U display and the FT6336U touch controller, only after a sample was measured",
            "never MSP3525 or DLS30035B2: they have no touch panel",
        ),
    ),
    hard_to_swap=HardToSwap(
        why="its outline, its connector and its drivers belong to one design",
        instead="buy it in another of its shops",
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
# From front to back: glass 0.8, tape 0.5, panel 2.5, tape 0.5 and circuit board 1.6.
TOUCHSCREEN_GLASS_FRONT_Z_MM = -5.9
TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM = -1.6
TOUCHSCREEN_GLASS = ModuleBox(
    "glass", (6.50, 91.46), (0.0, 55.5), (TOUCHSCREEN_GLASS_FRONT_Z_MM, -5.1)
)
TOUCHSCREEN_PANEL = ModuleBox(
    "panel", (6.50, 91.46), (0.0, 55.5), (-5.1, TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM)
)
TOUCHSCREEN_CIRCUIT_BOARD = ModuleBox(
    "circuit board",
    (0.0, 98.0),
    (0.0, 55.5),
    (TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM, 0.0),
)
# The lit area, which ends 9.65 mm from the end without pins. The clear window in the glass is
# 0.6 mm larger. The sheet of the panel (QD3525 A, 2023-01-05, page 4) puts the lit area at the
# same place, 3.11 mm from the edge of the panel. Its middle is not that of the circuit board.
TOUCHSCREEN_PICTURE_SIZE_MM = (73.44, 48.96)
TOUCHSCREEN_PICTURE_CENTRE_MM = (51.63, 27.75)

# The pins stand on the back and their joints on the front. Pin 1 is the upper one.
TOUCHSCREEN_PIN_COUNT = 14
TOUCHSCREEN_PIN_PITCH_MM = 2.54
TOUCHSCREEN_FIRST_PIN_MM = (2.0, 44.26)
TOUCHSCREEN_HEADER = ModuleBox("pin header", (0.73, 3.27), (9.97, 45.53), (0.0, 2.54))
# 1.19 mm above the circuit board in the drawing, 2.58 mm in the STEP file.
TOUCHSCREEN_HEADER_JOINTS = ModuleBox(
    "header joints",
    (0.9, 3.1),
    (10.15, 45.35),
    (-4.18, TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM),
)
# The flat cable of the touch panel bends round the edge of the glass here (STEP file).
TOUCHSCREEN_TOUCH_FLEX = ModuleBox(
    "touch cable",
    (5.02, 6.50),
    (10.58, 14.42),
    (-4.60, TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM),
)
# So do the cable of the LCD panel and the narrow one of its backlight. Page 4 of the panel's
# sheet allows the first to stand out 0.80 mm and draws the second at 1.0 mm. Both leave the
# panel 0.33 mm below its front. Width and height are read off that drawing.
TOUCHSCREEN_PANEL_CABLES = (
    ModuleBox(
        "panel cable",
        (5.70, 6.50),
        (13.0, 41.0),
        (-4.27, TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM),
    ),
    ModuleBox(
        "backlight cable",
        (5.50, 6.50),
        (6.8, 9.8),
        (-4.27, TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM),
    ),
)
TOUCHSCREEN_REAR_PARTS = (
    ModuleBox("SD card socket", (43.9, 58.6), (38.1, 53.1), (0.0, 1.85)),
    ModuleBox("flat cable socket", (85.9, 91.2), (22.1, 33.3), (0.0, 2.0)),
    ModuleBox("touch cable socket", (39.0, 45.0), (10.1, 17.3), (0.0, 2.2)),
    ModuleBox("small parts", (10.0, 40.0), (7.5, 53.1), (0.0, 2.2)),
)
TOUCHSCREEN_HOLES_MM = ((3.0, 3.0), (3.0, 52.5), (95.0, 3.0), (95.0, 52.5))
TOUCHSCREEN_HOLE_DIAMETER_MM = 3.2
