# Shared hardware definitions

This directory is the tool-independent contract between the hardware domains and the
firmware. Coordinates are board millimetres: the origin is the centre of the playing area,
X runs right, Y up and Z up from the outside of the case floor. The control strip lies at
-Y; White sits at -X.

- `dimensions/` separates shared measurements by physical object. `board.py` has the
  outline and the squares, `stack.py` the heights, `strip.py` the place, rotation and side
  of every part on the control strip, `screen.py` the touchscreen with its posts and ribbon,
  `raspberry_pi.py` the six supported Pi models, `case.py` and `tile_plate.py` the
  printed parts and `printing.py` the limits of the process. Import them from
  `shared.dimensions`.
- `dimensions/layout_model.py` checks that nothing collides, using the bodies of
  `layout_bodies.py` and the arithmetic of `shapes.py`. `validation.py` checks the other
  fits and runs the model for every Pi. Both run on import. They calculate with the largest
  sizes the makers allow; they do not replace KiCad's rule check or a trial assembly.
- `dimensions/track_plan.py` checks the planned tracks of the strip against the parts.
- `dimensions/unverified.py` lists dimensions that still need a check on real parts. The
  release command prints them before the first order and needs an empty list to call the
  board proven.
- `components/<part>.py` owns each approved product: manufacturer, exact MPN, package,
  body, datasheet link, where it was seen on sale and what may replace it (`sourcing.py`).
  The package registry enumerates them. `swapping.py` holds the rule that each one has a
  standard package and a substitute of another maker, or says why not. `kit.py` counts the
  loose parts that one board takes.
- `electronics/` names the pins of the chips, the transistors, the diodes and the connectors.
  `references.py` has the references of the parts that are addressed one by one, and
  `sk9822.py` the figures of the LED chain that the firmware keeps to.
- `squares.py` turns the chess names onto the physical board and owns the order of the LED
  chain. `hall_banks.py` owns bank membership, P-port order, labels and address straps.
- `wiring.py` owns net names, the Raspberry Pi header, the square-to-sensor mapping and
  the names of the links between the LEDs.

The firmware keeps its own pin declarations, bus numbers, Hall-bank table and LED limits.
`tests/test_firmware_*.py` read them and fail when either side moves alone.
`tests/test_image_pins.py`, `tests/test_boot_settings.py`, `tests/test_touch_bus_timing.py` and
`tests/test_spi_clocks.py` compare the boot settings of the image with the header, the supported Pis
and the limits of the chips.

Shared code uses the Python standard library only, because Blender's and KiCad's own
Python import it. It must never import Blender, Schemdraw, Gerbonara, or KiCad. Domain
folders compose these definitions and own only rendering/tool behavior.

Shared Python is linted and format-checked with Ruff and strictly type-checked
with Basedpyright. Both explicit and inferred dynamic types are rejected. Run
`just --justfile hardware/shared/justfile check`; the root
`just precommit` and `just check` recipes compose it with the other packages.
