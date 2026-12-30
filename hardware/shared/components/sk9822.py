"""Approved product: Opsco SK9822 5050 RGB LED (one per square, daisy-chained).

SK9822-001 Rev B/1 page 4, +-0.1 mm: 5.4 mm over the leads, 5.0 mm body, 1.6 mm high.

Its data and clock pass from LED to LED, so a single one can be replaced by any type with the
same pins and the same order of colours. The SK9822-A of the same maker takes its colours in
another order, and the firmware knows one order for the whole chain.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import HardToSwap, part

SK9822 = part(
    "SK9822",
    "Clocked 5050 RGB LED",
    "PLCC-6 5050",
    "Opsco Optoelectronics",
    "SK9822",
    (5.4, 5.0, 1.6),
    lcsc_datasheet("62dca814d620250f38c9070b4281729f", "C2829089"),
    envelope_mm=(5.5, 5.1, 1.7),
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C2829089", 168_040),),
        (
            "LED COLOR HD107S 5050, only after a sample: same pins and colours, no input levels in its sheet",
            "SK9822-A (C5378730), only for a whole board: FIRMWARE_LED_COLOUR_ORDER is 3 then",
            "never APA102C without a new calculation: a colour takes up to 26.5 mA",
            "never SK9822-EC20 or SK6812: 2 x 2 mm, or one wire instead of two",
        ),
    ),
    hard_to_swap=HardToSwap(
        why="only Opsco shows it in quantity, and nobody has tried the HD107S on this board",
        instead="buy about 300 of one lot with the boards, and try a sample chain of the HD107S",
    ),
)
