# Final hardware design

Status: **written in code, not built.** The board, the case and the firmware of this design
exist as source. Nothing has been ordered or tested on real parts. This design does not
authorise an order, a flash or a fabrication release.

Exact numbers are in the [data sheet](2026-12-24-final-hardware-data.md):
parts, coordinates, pins, voltages, boot settings and evidence.

![The finished board from above](2026-12-24-final-hardware-top-view.svg)

## What this is for

One final version of the board, case and wiring that can be sent out to be made:
the PCB assembled by a board house, the case and cover plate printed by a print
service. It has a touchscreen for the menus, uses parts that are easy to buy,
and lives in code that is easy to read and properly tested.

The owner decided:

- a touchscreen handles the menus;
- **no buttons at all**;
- easily available components only;
- the board may change as much as needed;
- the Raspberry Pi model may change.

## Goals

- A complete, consistent set of files: board, assembly data, printable case,
  parts list and firmware pins that all agree.
- Every part active, in stock, and with a second source or a named substitute.
- No crimp tools, no wire spools, no special sockets.
- A shortage of one Raspberry Pi model cannot stop a build.
- Every rule that matters is checked by a test that is known to fail when the
  rule is broken.

## Not included

- **Playing chess.** The firmware has no game logic yet: starting a game,
  following moves, clocks and promotion are placeholders today. This design
  gives that work a finished board to run on. It is a separate project.
- **Wi-Fi setup from a phone, pairing, and installing updates.** Their menu items are
  placeholders today and stay so. A new system can be put on the card through the hatch.
- Battery, sound, a hard power-off button, Raspberry Pi 5 or compute modules.
- Any claim that the board is safe or works before a real one is measured.

## What would make this a failure

- A board that is ordered from stale files, or with a part nobody can buy.
- Tests loosened to get a pass.
- A screen or socket that fits in the drawing but cannot be assembled.

## Approaches considered

| | What it is | For | Against |
|---|---|---|---|
| **A. Side strip, 3.5" screen (chosen)** | Strip beside the players grows from 60 to 80 mm. The Pi moves into it. | Works with five Pi models. Everything stays in a 30 mm case. Cables leave on a side where nobody sits. | Needs two openings in the PCB. A full screen redraw takes about 0.17 s. |
| B. 5" Raspberry Pi display | Strip of about 100 mm. | Better, faster picture and very good stock. | Hole of about 145 × 93 mm in the PCB, an extra flat cable, and it rules out the Zero 2. |
| C. Smallest change | Keep the 60 mm strip and swap the old display. | Fewest edits. | The 61 mm wide glass does not fit. Only the Zero 2 fits under the board, and it is the hard one to buy. |

The owner handed over how to build it, so A is my pick. The screen position beside
the players was announced earlier and not objected to, but it was never
confirmed. It is the first thing to check when approving.

## The design

### Shape

- The case is 346 × 426 × 30 mm and the PCB is 320 × 400 × 1.6 mm. Squares stay 40 mm.
- White and Black now sit at the two ends **without** the strip. The strip is on
  White's right. This turns the chessboard by 90 degrees on the same copper:
  only square names, square colours and the LED rotation rule change.
- The cover has no step between the squares and the strip. Only the dark squares sit 0.4 mm
  lower. The screen glass sits 0.1 mm below the cover.
- The USB-C socket and the on/off switch are in the strip's outer wall. The two walls
  facing the players stay plain.
- The picture faces White. A menu item turns it to face Black.

![The strip with its cover off, and a cut through it](2026-12-24-final-hardware-strip.svg)

### Raspberry Pi

- First choice is the **Pi 3 Model B** ($35, in stock at eight shops when checked).
- The 4B, 3B+, 3A+ and Zero 2 WH fit the same socket, screws, case and software image.
- The maker promises the 3B until January 2028 and the 4B until January 2034, so the 4B is the
  long-term answer.
- It plugs into the underside of the PCB in the strip. Its USB and network
  sockets are 16 mm tall and pass through an opening in the PCB. The cover plate
  is 1 mm thinner above them.
- The microSD card goes in and out through a small screwed hatch in the case floor. Take it out
  before the board is lowered into the case or lifted out, because it can snap. The case is
  also cut away there as a second safeguard.
- The Zero 2's antenna sits elsewhere than on the big boards, so the PCB leaves out copper in two places.

### Screen and touch

- Waveshare 3.5" capacitive touchscreen (SKU 29318), 320 × 480, on a short
  ready-made flat cable. It runs from 3.3 V only.
- The substitute is DFRobot DFR0669. It uses the same connector and the same signals
  except touch reset, which it leaves unconnected. It needs a printed adapter frame, a
  printed ring to fill the larger gap around its glass, a longer cable and its own driver, and its
  fit has not been checked by script.
- The screen stands on four posts from the case floor, so finger pressure never
  reaches the PCB. It comes out after removing the cover plate and four screws.
- Used upright, it shows a status bar and six rows, each about 10 mm tall.
- Touch has its own bus. A stuck touch chip cannot block the piece sensors.

### Without buttons

The screen is the only control besides the power switch, so failures are
handled like this:

| Problem | What happens |
|---|---|
| Touch chip stops answering | Firmware resets it and carries on. On the substitute screen only the power switch can do this |
| Display resets or shows rubbish | Firmware notices, sets it up again and redraws |
| Firmware hangs or crashes | A watchdog restarts it, then the whole Pi if needed |
| Panel is frozen but looks healthy | Turn the power switch off and on. It cuts power to everything, including the screen |
| Screen is dead | Swap the plug-in module. No soldering |

The power switch can therefore be used at any moment, so **a sudden power cut must
not damage the system or the saved data**. That is a requirement on the image.

### Power

- USB-C with the Raspberry Pi 15 W supply (5.1 V, 3 A). The 27 W version is also
  approved and gives slightly more margin. Other chargers are not promised to work.
- An input protection chip guards against over-voltage and overload. The old fuse,
  barrel jack, wire harness and rear wiring go.
- A current-limited switch feeds the LEDs, so an LED fault cannot take
  down the Pi. It replaces three parts.
- With a supply at its low limit and a Pi at full load, the voltage falls below the
  Pi's 4.63 V warning level. Two limits prevent that:
  - firmware works out each LED frame's current and keeps it at or below **0.398 A**;
  - the Pi is held to about **0.75 A** by a lower processor speed.
- Inside both limits, the calculated voltages are at least 4.633 V at the Pi and 4.604 V at the
  LEDs. If a further 2 % is lost on top, they are 4.531 V and
  4.502 V: the LEDs still work, but the Pi may log a low-voltage warning.
- The Pi must never be powered through its own USB port while fitted.

### Sensing and LEDs

- All 64 sensors change to a sister part of the current one, with the same footprint
  and sensitivity. The current one has no stock at the assembler.
- The sensor expander chips change to a smaller package with better stock.
- The 64 LEDs stay. Their colour order becomes a setting, because the maker's own
  datasheets disagree.

### PCB

- **Six layers instead of eight.** Removing the buttons freed the two inner signal
  layers. The routed board meets all four conditions that the data sheet sets for six
  layers: no rule error or open connection, the `+5V` drop, the I²C rise time, and ground
  beside the clocks.
- Built and assembled by JLCPCB (Standard service, parts on both sides), because
  the stock figures were checked there.
- The tracks of the strip, the power input, the sensors and the turns of the LED chain are
  declared in the board code as explicit paths. The signals of the strip follow the
  [track plan](2026-12-24-final-hardware-strip-tracks.csv).
- Added for manufacturing: alignment marks, visible part names, pin-1 and polarity
  marks, board name with revision and date, declared layer stack and finish,
  bare-copper test pads, and a copper-free area at the Pi's antenna.

### Case

- One-piece case and one-piece cover plate, printed in dark ASA by PCBWay's FDM
  service. Both come from the same order, so their size errors match.
- **Square colours:** the cover's top 0.4 mm is printed in a light colour, by changing the material
  once near the end. The dark squares are cut 0.4 mm deep, so the dark body shows. If the
  service won't change colour, the same part is printed dark and its light areas are painted.
  The shape is the same either way, and it is how the case code already works.
- Prints this large can warp. The order asks for a flatness of 1 mm over the full length, and one case
  and cover are measured before any more are made.
- Clearances suit a print this large. Parts over 300 mm need wider gaps than small ones.
- Faults fixed on the way: a leftover lip around the rim, no support under the
  middle of the plate, vents blocked because there are no feet, no way out for warm air,
  nothing to lift the cover by, thin skins, and no printable STL files at all.
- Standard M3 screws and press-in inserts, plus four M2.5 screws for the screen.
- Pieces need a 10 × 2 mm magnet each. The chess set itself is not part of this design.

### Software this hardware needs

- Drivers for the display, touch and LEDs. No button code.
- Menu rows that react to a tap, and three menu items: *Shut down*, *Turn screen* and
  *Brightness*.
- One system image for all five Pi models.
- The image names the drivers for Wi-Fi, the screen and the LEDs. Only the contents of a
  built image prove that they are in it.
- If the firmware crashes, its pins are released and the LEDs switch off. Nobody has seen
  this on a board yet.

## Code quality

- `board.py` only puts the board together. Each subject has its own file: nets, Pi, power,
  LEDs, sensing, display, layout, markings.
- The 64 sensor nets and 126 LED link nets come from the square layout. Nobody types them.
- `hardware/shared` is the only source of dimensions, pins and parts. Every chosen part
  records its lifecycle, second source and date checked.

## Proof

Each check below must also be shown to **fail** on a deliberately broken input.

| Area | What the checks prove |
|---|---|
| Agreement | Firmware pins, header map and boot settings match |
| Electrical | Voltages at every supply limit, over-voltage window, start-up current, LED switch and LED start-up, copper current, bus and clock timing |
| Layout | No collisions between parts, openings, case and any of the five Pi models. No copper on top within 5.5 mm of a screw, none in the two antenna areas, and a ground via within 2 mm of every layer change on the two clocks. KiCad rule, connection and electrical-role checks are clean |
| Case | STL files exist, are closed and have the right size. The parts can be assembled, not only fit in place |
| Parts | Every part is active, has two sources or a named substitute, and at least ten boards' worth of stock on a recent date |
| Freshness | Committed board files match the source. The release command lists this as open while they do not |

The release command, `just pcb-release`, lists every unmet item and has two levels:
`prototype`, ready to order a first small batch, and `proven`, physically proven. No test
can create the measurement records the second level needs.

## Order of work

The [implementation plan](../plans/2026-12-24-final-hardware.md) has the steps and what each
of them must prove.

## Before and after ordering

**Bench checks before ordering boards**, with a few cheap parts (one screen, one Pi 3B, one
supply, a few loose LEDs and sensors, magnets). They need a multimeter, an adjustable bench
supply and a 1.9 A load (a 2.7 Ω, 25 W resistor). [Bring-up](../../bring-up.md) describes the steps:

1. LEDs stay dark at power-up with no data.
2. Screen: which end is pin 1, which side the cable contacts face, screw thread, current at 3.3 V.
3. Pi: card position and socket heights.
4. Supply voltage at the plug with no load and at 1.9 A.
5. One sensor with a real magnet and the steel screw beside it.
6. Printed samples: one insert, one plate corner with both colours, the switch and USB-C wall.
7. Wi-Fi with a copper sheet held 11 mm above the Pi, with and without a cut-out at the antenna.

**The first order is a small prototype batch:** five bare boards, two of them assembled, and one
case. The owner approves the total quote first; there is no assembly price yet. Heat, Wi-Fi range, processor limits, all 64
squares with real pieces, and the printed fit can only be proven on it. A larger
order comes after that.

## Left to the builder

- Final values inside the stated limits, reference text positions and test-pad positions.
- How declared tracks and openings are expressed in the generator.
- Screen drawing details, as long as only changed rows are redrawn.
- How the image survives power cuts (for example a read-only system and a journaled data area).

## Calls I made for you

Please check these while reading:

1. The strip sits on White's right, and the screen faces White until turned in the menu.
2. The Pi 3B and the 15 W supply are first choices, although both are promised only until
   January 2028. The 4B and the 27 W supply last longer.
3. Six layers.
4. JLCPCB for the board and PCBWay for the print.
5. Only the Raspberry Pi 15 W and 27 W supplies are promised to work.
6. The Pi runs slower than its maximum to protect the voltage.
7. With a dead screen the only control is the power switch, until the screen is swapped.
   A hidden shutdown using chess pieces was suggested in review. I left it out.
8. Light cover with dark squares set 0.4 mm lower, coloured during printing or by paint.
9. Game logic, phone Wi-Fi setup, pairing and update installs are separate projects after this one.
10. A first batch of five boards, two assembled, and one case.
