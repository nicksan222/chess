# Mechanical design

The enclosure of the board: three printed parts, the circuit board from KiCad and the
bought parts around it. Sizes and places live in `hardware/shared/dimensions`; this package
turns them into closed solids, checks them and publishes models, print files and pictures.
Coordinates are millimetres. The origin is the middle of the playing area at the underside
of the case.

```
components/printable/    one owner per printed part, with its cuts by subject
components/electronics/  the bought parts, drawn as the largest box their maker allows
board/                   the composed board, its assembly order, pictures and tests
harness/                 Blender geometry, fit and print-file checks, publication
generated/               published output; never edit it by hand
```

## The three printed parts

| Part | Source | What it does |
| --- | --- | --- |
| `board-case` | `board_case.py`, `case_*.py` | Floor and walls in one piece. Bosses carry the circuit board, four posts carry the screen. Openings for the rocker, the USB-C plug, the vents and the card hatch |
| `tile-plate` | `tile_plate.py`, `plate_features/` | Closes the case flush with its rim: 64 squares with a ring groove for the pieces, a light window per square, and the frame of the screen |
| `hatch-cover` | `hatch_cover.py` | Closes the hatch under the memory card |

The plate shows two colours with one change of filament. It is printed lying on its flat
underside, dark at first; the dark squares are cut down to the height of the change. Case and
plate are too large for common desktop printers and are meant for a print service. The build
volume that is checked is a reference and no promise of a certain service.

`board/board.py` puts everything into one list. Parts under a square are found by its name:
`board.sensors["A1"]`, `board.leds["H8"]`. `Board(model=...)` fits another supported Pi.

The circuit board is imported from `hardware/pcb/generated/chess-board.glb` and never rebuilt
here. Its parts keep their references as `PCB_<reference>`. Bought parts are named in
`components/electronics/references.py`. Joints on purpose, such as a plug in its socket, are
declared there as mates; every other overlap is an error. A space that must stay empty, such
as the bay of the rocker's lead, is a body for the checks and invisible in pictures.

## Commands

```sh
just --justfile hardware/cad/justfile check-fast   # lint, types, tests without Blender
just --justfile hardware/cad/justfile test-native  # tests in Blender on a stand-in board
just --justfile hardware/cad/justfile test-native assembly hatch  # only some of them
just --justfile hardware/cad/justfile generate     # everything that is published
just --justfile hardware/cad/justfile check        # check-fast, then generate
```

`test-native` needs no export of the circuit board. `board/tests/stand_in_board.py` makes one
from the shared contract: outline, openings, holes and every part whose place the contract
knows. The stand-in never reaches `generated/`. The assembly is built once, then each test
file runs in its own Blender, a few at a time.

Run everything inside the development container, or set `BLENDER_BIN`. Blender brings its own
Python 3.11, so all sources here must parse with it.

## What is checked

- **Clearance** (`harness/checks/clearance.py`): the places that the exported circuit board
  really has, against case, plate, screen, cable, rocker and every supported Pi. It uses the
  collision model of `hardware/shared`, which also states the least distances.
- **Seated fit** (`harness/base/blender/fit.py`): every body of the assembly against every
  other one, with the exact meshes that are printed.
- **Seats and screws** (`board/tests/blender/seat_test.py`, `off_board_test.py`): from the case
  a chain of touching parts leads to every other part, so none hangs beside its seat. Every
  screw bears on what it holds and has at least its own diameter of thread.
- **Way to the seat** (`harness/base/blender/motion.py`): `board/assembly_order.py` lists the
  steps of assembly. Each part moves to its seat in steps of half a millimetre and must meet
  nothing. Backwards this is the order for service, with the memory card out first. Parts are
  rigid and never tilt.
- **Print files** (`harness/base/stl.py`): every STL file is read back without Blender. It
  must be closed, in one piece, have volume and the size of the contract, and the plate must
  keep its thinnest skin over the whole playing area. The tests compare each file with the
  seated part.
- **Shapes** (`board/tests/blender`): sections through the real meshes, compared with the
  contract. The tests are also shown damaged parts, which they must refuse.

### Known limits

- **The memory card clears the Pi with 0.5 mm to spare.** The check of the clearances holds
  that value; the side wall leaves no room for more.
- **Every part is rigid and exact in these checks.** A large print shrinks and bends, and a
  hand tilts what it holds. The checks see neither.
- They do not show that a screwdriver reaches a screw, how light spreads, or whether a sensor
  sees its magnet.

These points need a calibrated print and a measurement. [Bring-up](../../docs/bring-up.md) has
the steps, and [the case](../../docs/cad.md) explains the design.

## What is published

`board/generate.py` starts Blender once and replaces `generated/` only when every check,
native test and picture has succeeded. A stale export of the circuit board is made again
first.

| Files | Content |
| --- | --- |
| `board-case.stl`, `tile-plate.stl`, `hatch-cover.stl` | Print files in millimetres, lying on the bed at height 0 |
| `tile-plate-dark.stl`, `tile-plate-light.stl` | The same plate split at its change of colour, for a service that wants one file per colour |
| `board-case.blend`, `tile-plate.blend`, `hatch-cover.blend` | The models behind the print files |
| `board-assembly.blend` | All parts seated, opens with the finished view |
| `board-assembly-*.png` and one or two pictures per printed part | The views listed in `board/views.py` |
| `chess-board.glb`, `pcb-components.json`, `3d-models.json` | The circuit board that was assembled |
| `manifest.json` | Sizes, volumes, height of the colour change, fit results, tool versions and a hash of every file |

STL files carry no unit; tell the print service millimetres.

## Adding or changing a part

1. Put its sizes and place into `hardware/shared` first.
2. Give it one module below `components/`. `build` returns closed solids at their places, and
   `object_names` lists them.
3. Add bought parts to `components/electronics/off_board.py`, and every new part to a step in
   `board/assembly_order.py`. A part without a step fails the tests.

Two traps in Blender's booleans: cutters of one batch must not overlap each other, and a
cutter must reach past the face it opens. `harness/base/blender/modeling.py` refuses the
first; the overlap lengths of the contract take care of the second.
