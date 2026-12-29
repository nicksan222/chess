# The case

The enclosure is three printed parts: a **case**, a **plate** that closes it, and a **cover** for
the memory card hatch. This page explains how they are designed and why. How the package builds
and checks them is in the [CAD README](../hardware/cad/README.md).

**Nothing has been printed yet.** Every statement here comes from the 3D models and their checks.

## Known limits

- **The memory card clears the Pi with 0.5 mm to spare.** The wall behind it cannot get thinner.
  Take the card out by hand, slowly, and never with the board half in the case.
- **Case and plate are too large for common desktop printers.** They come from a print service.
  See [fabrication](fabrication.md).
- **The checks treat every part as rigid and exact.** A large print shrinks and bends. The checks
  cannot see that.
- No check shows how the light spreads or whether a screwdriver reaches a screw. Whether a sensor
  sees its magnet is calculated, not measured. The
  [bench checks](bring-up.md#the-twelve-bench-checks) `printed-samples`, `printed-fit`,
  `sensor-magnet` and `all-squares` settle these points.

## The three parts

| Part | Size | Job |
|---|---|---|
| Case | 346 x 426 x 30 mm | Floor and walls in one piece. Carries the circuit board, the screen and the power switch |
| Plate | 339.6 x 419.6 x 3 mm | Playing surface and frame of the screen. Lies flush in the case |
| Hatch cover | 34 x 44 x 2 mm | Closes the opening under the memory card |

The numbers live in [`hardware/shared/dimensions`](../hardware/shared/dimensions). This prints a
summary and checks them:

```sh
PYTHONPATH=hardware python3 -m shared.dimensions
```

Change a size there and nowhere else. The case, the circuit board and the tests all read it from
there.

## Coordinates

Everything is in millimetres. The origin is the middle of the playing area, at the underside of
the case floor. Seen from above, with the strip at the front:

| Axis | Points to |
|---|---|
| X | The right, from White to Black |
| Y | The rear, away from the strip |
| Z | Up |

**Nobody sits at the front.** The strip with the screen, the power switch and the Pi lies there,
so the case reaches further to the front than to the rear.

## What lies above what

Heights from the outside of the case floor, from
[`stack.py`](../hardware/shared/dimensions/stack.py):

| From | To | What |
|---|---|---|
| 0 | 3.0 mm | Case floor |
| 3.0 | 21.45 mm | Space for the Pi, the screen, the plug and the wires |
| 21.45 | 23.0 mm | Circuit board |
| 23.0 | 27.0 mm | Gap for the LEDs and the screw heads |
| 27.0 | 30.0 mm | Plate. Its top is level with the rim of the case |

The glass of the screen lies 0.1 mm below the top of the plate.

## The case

- **Circuit board:** its edge lies on a ledge, and 20 posts under it take its screws. A board of
  this size would bend without them.
- **Screen:** stands on four posts. Thin rings under it set its height, and screws from below hold
  it. Its cable hangs down in a loop.
- **Pi:** hangs under the circuit board, not in the case. All five supported models fit.
- **Power switch:** clips into the front wall. The wall is only 1.6 mm thick there, as the clips
  need.
- **USB-C:** an opening in the front wall, wide enough for the body of the plug.
- **Air:** slots in the floor under the Pi and in the front wall. There is no fan.
- **Feet:** fourteen rubber feet, also under the squares and the screen, where people press.

### Memory card hatch

The card leaves the Pi to the right, into a pocket in the side wall, and then falls down through
the hatch. The pocket is as deep as a side wall of 2.0 mm allows. That leaves the 0.5 mm.

**Take the card out before you lift the circuit board.** It reaches into the wall and would break.

## The plate

- **Squares:** 40 mm each. The body is dark and its last 0.4 mm are light. The dark squares are
  cut through that light skin, so they lie 0.4 mm lower.
- **Printing:** flat side down, with one change of colour 2.6 mm above the bed. The file
  `manifest.json` beside the print files states the height.
- **Light:** each square has a window of 4.6 x 4.6 mm above its LED. Below it is a pocket of 6.2 x
  6.2 x 1.0 mm for a piece of diffuser film.
- **Screws:** twelve, all on the rim of the case. Their holes are slots that point to the middle,
  so the plate can grow with warmth without bending.
- **Removal:** two finger notches in the front of the case.
- **Thinnest places:** 1.3 mm under the screw heads, and 1.6 mm under the groove of a dark square.

## Pieces

40 mm squares suit pieces whose king has a base of 32 mm or less. That is smaller than the 50 to
60 mm squares that the [FIDE equipment rules][fide] recommend, and the board does not claim to
follow them.

Each square has a square groove. A matching ring under the piece locates it. The piece lifts out
freely, nothing holds it.

| | Outside | Inside | Depth or height |
|---|---|---|---|
| Groove in the plate | 18.0 mm | 14.0 mm | 1.0 mm deep |
| Ring under the piece | 17.5 mm | 14.5 mm | 0.6 mm high |

A thin disc magnet sits in the foot, inside the ring:

- **Height:** level with the underside of the foot is best. At most 0.2 mm of plastic may lie below
  it, and no felt. Higher up, a weak magnet over a plate that bulges is no longer seen.
- **Place:** at most 0.5 mm off the middle of the foot along each side.
- **Size:** only the one in [`piece_magnet.py`](../hardware/shared/components/piece_magnet.py). A
  larger magnet also reaches the squares around it, and a piece that is lifted there would still
  count as present.
- **Pole:** the sensor accepts either. The same one down in all pieces is
  [better](assembly.md#pieces).

A [calculation](../hardware/pcb/board/piece_field.py) stands behind these limits. It counts with
pieces that sit in their groove. Beside it a piece stands 0.6 mm higher and can be missed.

The repository has no model of a piece. Try one piece before you make 32.

[fide]: https://handbook.fide.com/chapter/ChessEquipmentWithoutElectronicComponenets032026

## What the checks cover

| Check | Question | It cannot see |
|---|---|---|
| Dimensions | Do heights, walls and gaps add up? Has every part its least distance? | Whether an assumed size is true |
| Clearance | Do the parts on the exported circuit board clear the case, the plate, the screen and every supported Pi? | Parts whose maker states a wrong size |
| Seated fit | Does any body overlap another, with the exact printed shapes? | Prints that differ from the model |
| Seats and screws | Does every part rest on something, and has every screw enough thread? | Torque, and how well an insert holds |
| Way to the seat | Can every part move to its place, in steps of half a millimetre? | Bending, tilting, and your hand |
| Print files | Is each file closed, in one piece and of the right size? | Warping, and the quality of the print |

**An overlap is always an error**, unless two parts belong into each other, such as a plug and its
socket. Those pairs are listed.

A few sizes still need a real part. They are listed with their reason in
[`unverified.py`](../hardware/shared/dimensions/unverified.py). `just pcb-release proven` stays
open until each is measured.

## When you change something

1. Change the size in `hardware/shared/dimensions` and run the [summary](#the-three-parts). It names
   every rule that breaks.
2. Run `just --justfile hardware/cad/justfile test-native`. It tests the real shapes on a stand-in
   circuit board.
3. Run `just cad`, and look at the pictures. A check does not notice what looks wrong.

`just cad` replaces [`hardware/cad/generated`](../hardware/cad/generated) only when every check has
passed. Never edit that folder by hand. All commands are in the
[CAD README](../hardware/cad/README.md#commands).
