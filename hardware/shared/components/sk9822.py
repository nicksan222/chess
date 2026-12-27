"""Approved product: SK9822-A 5050 RGB LED (one per square, daisy-chained).

Opsco SPC/SK9822-A Rev 01 p3 section 4, +-0.1 mm: 5.4 mm over the leads, 5.0 mm body,
1.6 mm high.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

SK9822 = part(
    "SK9822",
    "Clocked 5050 RGB LED",
    "PLCC-6 5050",
    "Opsco Optoelectronics",
    "SK9822-A",
    (5.4, 5.0, 1.6),
    lcsc_datasheet("67720c5cc6abfd58bd021a2b86352a05", "C5378730"),
    envelope_mm=(5.5, 5.1, 1.7),
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (
            Source(
                Distributor.LCSC, "C5378730", 21_235, LibraryTurn(0, date(2026, 12, 27))
            ),
        ),
        ("APA102C-5050 (SparkFun COM-24838), only after its pinout is checked",),
    ),
)
