# Making and ordering the hardware

This page takes you from the source to finished prototypes from PCBWay. PCBWay makes and solders
the circuit board, buys the parts, prints the case and puts everything together. No command in
this repository orders, uploads or publishes anything. You do that, by hand, after the checks
below.

Every value in the output is calculated or simulated. Nothing has been measured on a real part or
board. **PCBWay checks whether it can make the files, and whether it made them as drawn. It does
not check whether the design works.**

## The order of things

1. Generate the board, then the printed parts, and run `just pcb-release prototype`. Close every
   gate it lists.
2. Send PCBWay the [request](#the-request). A quote costs nothing and binds nobody.
3. Compare the answer with [this list](#read-the-answer). PCBWay has to say yes to the size of the
   board before anything else counts.
4. Pay for a small batch: five circuit boards, two or three of them finished.
5. PCBWay measures the screen before it makes the boards and prints the case and the plate. Then it
   sends photos of the first soldered board. [Compare them](#compare-the-photos) before you let it
   go on.
6. When the first prototype is here, do the [bench checks](bring-up.md#the-twelve-bench-checks),
   then run `just pcb-release proven`. Order more only when it is met.

## Generate and check

Run these inside the development container.

| Command | What it does |
|---|---|
| `just pcb` | Checks the board's source, then writes the board, its order files and its pictures to `hardware/pcb/generated/` |
| `just cad` | Checks the enclosure, then writes the print files and pictures to `hardware/cad/generated/` |
| `just pcb-release prototype` | Says what is still open before the first small order |
| `just pcb-release proven` | Says what is still open before you rely on the design |

Commit the source together with its output. The release command refuses output that was made from
other sources, was changed by hand, or is not committed.

## The two release stages

The command prints `met` or `OPEN` for each gate, what is missing, and how to close it. When all
gates of a stage are met it writes a local record to `hardware/pcb/release/records/`, which Git
ignores.

**Prototype: the files are in order.** This says nothing about whether the board works.

| Gate | Question |
|---|---|
| Committed output | Were the files made from this source, unchanged since, and committed? |
| KiCad rule check | No broken rule, no open connection, and the board equals its schematic? |
| KiCad electrical check | Does every finding have a written reason? |
| Board checks | Did every circuit test pass, and is the result in the output? |
| Declared work | Is the board's list of open work empty? |
| Sourcing | Is every part marked as active or accepted by the owner, and seen on a shop page that was read recently? Did one shop show enough for five boards, and did a second one as well, or is a substitute named? Is the package a standard one and a part of another maker offered, or does the part's file say why not? |
| Order files | Are they complete, and do they all describe the same board? Does their copper, read back from the Gerber and drill files, join exactly the pins that the circuit joins? Has the stencil every opening, and no other? Does the print show every dot at pin 1 and every plus sign? Do the lists say what the part files say, and the order note what the board declares? |
| Printed parts | Were the print files made from this source and around this board, and are they unchanged since? |

**Proven: real parts were measured.** It asks the prototype questions again, and then for:

- one record for each of the twelve [bench checks](bring-up.md#the-twelve-bench-checks);
- an empty list of assumed dimensions in
  [`unverified.py`](../hardware/shared/dimensions/unverified.py). Each entry says what to measure.

Two gates need more than a new generation:

- **Declared work** names what `fabrication_pending` in
  [`board.py`](../hardware/pcb/board/board.py) lists. Finish it, then remove the entry. The
  [engineering assumptions](pcb-assumptions.md) no longer stand there: the owner accepted them for
  two or three prototypes.
- **Sourcing** needs a shop or the maker to say that a part is still made. For some parts, such as
  the LED, no page says so. Ask the shop, choose another part, or let the owner
  [accept the risk](#parts-that-no-page-calls-active).

### Parts that no page calls active

Only the owner can accept such a part, and nobody else writes an entry in their name. It goes into
`ACCEPTED_PARTS` in [`accepted_parts.py`](../hardware/pcb/release/accepted_parts.py), with their
reason and the date of the decision. The seven parts in it are accepted for two or three
prototypes: ask the owner again before a larger order.

- The gate prints every accepted part with its reason, also when it is met.
- Stock, the substitute and the age of the shop pages still count for an accepted part.
- When the part is no longer needed, or a page calls it active, the gate asks you to remove the
  entry.

An entry changes the source, so run `just pcb` and `just cad` again.

### The shop pages

Read them again when the Sourcing gate is open, on the day you order, and before you accept a
substitute. A substitute that the part's file names without a condition may be fitted. One with a
condition needs that check first.

Write what you read, with the date, into the part's file in `hardware/shared/components/`, then
run `just pcb` and `just cad` again. The lists are made from those files, and the release command
wants both outputs from the same source.

A new part goes into a package that several makers build. Its file names a part of another maker
that fits, some only after the test named there. `hard_to_swap` in the file is only for a part where
that cannot be: it says why, and what to do then. The rule and the list of packages are in
[`swapping.py`](../hardware/shared/swapping.py).

## The order files

| File | Folder | Content |
|---|---|---|
| `chess-board-fabrication.zip` | `hardware/pcb/generated` | Gerber and drill files, and `order-note.txt` with the settings |
| `assembly-bom.csv` | same | The parts on the board, in the columns of PCBWay's sample |
| `positions.csv` | same | Place, side and rotation of every part, as KiCad exports them |
| `assembly.md` | same | How these files count, and what to compare |
| `assembly-top.pdf`, `assembly-bottom.pdf` | same | Drawings with the name of every part, one page for each side. Enlarge them on a screen |
| `board-3d-top.png`, `board-3d-bottom.png` | same | What a soldered board looks like |
| `board-top.svg`, `board-bottom.svg` | same | Copper, print and names. A browser can enlarge them |
| `loose-parts.csv` | same | Everything else to buy for one product, in the same columns |
| `board-case.stl`, `tile-plate.stl`, `hatch-cover.stl` | `hardware/cad/generated` | The printed parts |
| `board-assembly-open.png`, `board-assembly-finished.png` | same | The product, pulled apart and finished |

[Assembly](assembly.md) says how the product goes together. Send it along, with steps 1 to 3 of
[bring-up](bring-up.md#step-1-look) as the test plan.

## The request

Send it with the files above through the form of PCBWay's
[OEM service](https://www.pcbway.com/oem.html) or to its service address. The first question
decides everything: PCBWay's pages disagree about the largest board it can solder.

> Hello, I would like a quote for finished prototypes of an electronic chess board.
>
> - 5 circuit boards, 3 of them assembled. If you assemble no fewer than 5, please say so.
> - 3 complete products: you buy all parts, print the case, assemble and test. The computer in
>   each is a Raspberry Pi 4 Model B, with any size of memory.
> - Spares for me: the LEDs that are left over, and one more screen (`TOUCHSCREEN`) with its
>   ribbon (`DISPLAY_RIBBON`).
> - The quantities in `assembly-bom.csv` are for one board, those in `loose-parts.csv` for one
>   complete product, both without spares.
>
> **Please answer these questions first.**
>
> 1. The circuit board is 320 x 400 mm, with parts on both sides. With 5 mm rails on the two
>    400 mm sides it is 330 x 400 mm. One of your pages allows 250 x 500 mm for assembly, another
>    one panels up to 330 x 530 mm. Can you assemble this board?
> 2. Can you use your standard stack for 6 layers, 1.6 mm, number 1: 1 oz on all layers, 2116
>    outside, 7628 in the middle? The exact layers are in `order-note.txt`.
> 3. Can you print the case (346 x 426 x 30 mm) and the plate (340 x 420 x 3 mm) in one piece
>    each, in ASA, flat within 1 mm? The plate changes its colour at one height, see "Printed
>    parts" below.
>
> **Before you make the circuit boards and print the case and the plate**, please buy one of the
> four screens and one ribbon as a sample. Several factories build this screen, so please compare it
> with these values:
>
> - The names beside its 14 pins, in this order: VCC, GND, LCD_CS, LCD_RST, LCD_RS, SDI (MOSI),
>   SCK, LED, SDO (MISO), CTP_SCL, CTP_RST, CTP_SDA, CTP_INT, SD_CS.
> - The four holes: 92.0 x 49.5 mm from middle to middle. The glass: 85.0 x 55.5 mm. From the
>   glass to the back of the circuit board, without the parts on it: 5.9 mm. Each within 0.2 mm.
> - From the middle of the holes to the edge of the glass: 3.5 mm at both short ends, 3.0 mm at both
>   long sides. Each within 0.2 mm.
> - At the end with the pins, on the glass side. Above the circuit board of the screen: solder
>   joints at most 2.6 mm, cable of the touch panel at most 3.0 mm, cables of the display at most
>   2.7 mm. Past the edge of the glass: cable of the touch panel at most 1.9 mm, cables of the
>   display at most 1.0 mm. The cable of the touch panel is bent by hand: up to 2.3 mm is fine
>   too, please go on and just tell me the value.
> - The ribbon: each wire joins the two contacts of the same number, and no others. Each of its two
>   housings is at most 14.5 mm deep, from the opening to the wires. About 14 mm is usual.
>
> Please send me the readings and a photo of both sides. If something is different, please stop
> and tell me.
>
> **Circuit board**
>
> - Settings: `order-note.txt` in the Gerber archive. ENIG, green solder mask.
> - Add rails on the two 400 mm sides and remove them after assembly.
> - The USB-C socket J6 reaches 0.3 mm past the lower edge. This is intended.
> - Please keep the solder mask between the contacts of the parts that `order-note.txt` lists.
> - Stencil 0.1 mm. The paste layers are final: please cut them 1:1.
> - The LEDs (SK9822) are moisture level 5a: solder them within 24 hours after opening the bag,
>   or bake them first.
> - Please buy 64 LEDs for each board that you assemble, and about 100 spares. All of one lot, in
>   the sealed dry bag. The spares go to me, sealed again.
> - Please ask me before you use any substitute, unless the list says that it needs no question.
>   Some substitutes are listed with a condition. For the memory card, any genuine Class 10 card of
>   32 GB or more needs no question.
> - Please send photos of both sides of the first soldered board, and wait for my answer.
>
> **Test of every soldered board**, before the Raspberry Pi is fitted: steps 1 to 3 of the test
> plan. Please send me the readings.
>
> **Printed parts**, all in ASA
>
> - One of each per product, flat side down, not turned, not cut. The unit is millimetres.
> - Case and hatch cover: black or dark grey. Plate: the same dark colour first, then white or
>   off-white from 2.6 mm above the bed. 0.2 mm layers. Any stock colour is fine.
> - Tolerance as on your FDM page: +-0.2 mm below 100 mm, +-0.2 % above.
> - Some places are thinner than 1.5 mm on purpose: the plate under its 12 screw heads and the
>   hatch cover beside its two holes, 1.3 mm each, and the plate beside the left end of the
>   screen, 1.2 mm in one small spot. Please tell me if you cannot print that.
> - Please also print a small ASA block with a few 4.0 mm holes, to try the threaded inserts.
>
> **Final assembly:** see the assembly guide. The ribbon of the screen has no key: please make sure
> that no pin stays visible beside its plugs. The power supply needs the mains plug of the country
> you ship to. Please pack the 32 magnets loose: they go into the chess pieces, which I get
> myself. I send the file for the memory cards before the final test. With it, the screen shows a
> menu that reacts to a finger, without a yellow line under the title Main Menu. If there is one,
> please stop and send me a photo.
>
> Please quote the circuit boards, the soldering, the parts, the printing, the final assembly and
> the shipping separately.

What stays with you:

- **Chess pieces.** Each one takes a magnet in its foot, see [cad.md](cad.md#pieces).
- **The file for the memory cards**, `firmware-rpi.img.xz`, from `just firmware` or from a
  finished run of the Firmware workflow on GitHub.

If PCBWay does not take the final assembly, order the boards soldered and the parts printed, buy
the rest from `loose-parts.csv`, and do the [assembly](assembly.md) yourself.

## Read the answer

| PCBWay says | Do |
|---|---|
| It cannot solder a board of this size | Stop. Another assembler, or a board in two halves: the design has to change |
| Another layer stack | Do not accept it silently. Copper and distances go into [`stackup.py`](../hardware/pcb/board/stackup.py), then generate again and read the result |
| A substitute for a part | Only one that the part's file names. One with a condition needs that check first |
| A question about J6 at the edge | It stays where it is |
| A change of a hole, a pad or a track | Ask which one and why. Change the source, not the files |

[`shop_limits.py`](../hardware/pcb/board/shop_limits.py) holds the limits of PCBWay's pages beside
the sizes of this board. All of them are regular ones, some exactly on the limit, so nothing here
needs PCBWay's advanced process.

## Compare the photos

Hold the photos beside the two drawings, `assembly-top.pdf` and `assembly-bottom.pdf`. Look at the
printed marks and not only at the pads: every chip, every LED, D1, J7 and the two large capacitors
still fit their pads after half a turn. `A1` to `H8` beside the sensors are names of squares, not
of parts.

| Part | Right when |
|---|---|
| Every chip and LED, on top | Pin 1 is at the printed dot. Every second row of LEDs is turned by half a turn, so look at one LED in each of the eight rows |
| D1, surge clamp, on top | The end with the band is at the dot. Turned around, it shorts the USB-C input |
| J1, Pi socket, underside | Its body stays inside the printed outline, beside the text `PIN 1` |
| J5, pins for the ribbon of the screen, underside | The 14 pins point into the screen opening and end inside it |
| J6, USB-C socket, underside | Its mouth faces the front edge and stands slightly over it |
| J7, rocker header, underside | Its outline equals the printed one |
| C1 and C140, large capacitors, underside | The plus leg is at the printed plus sign. A reversed one can burst |

Nobody fits the test pads and the three holes marked `PI CONSOLE 3.3 V`. They are bare on purpose.

## The printed parts

The three parts are in `hardware/cad/generated/`. Case and plate are far larger than the bed of a
common desktop printer. One service has to print them together, so that their size errors match.

| What to ask for | Value |
|---|---|
| Files | `board-case.stl`, `tile-plate.stl` and `hatch-cover.stl`, one of each per board. Tell the service that the unit is millimetres |
| Outer size | Case 346 x 426 x 30 mm, plate 339.6 x 419.6 x 3 mm, hatch cover 34 x 44 x 2 mm |
| Process and material | FDM, ASA. Case and hatch cover black or dark grey |
| Position | As the files lie: every part on its flat side, not turned, not cut into pieces |
| Tolerance | ±0.2 mm below 100 mm and ±0.2 % above, as PCBWay's page says. With ±0.4 % the board or the plate may not go in |
| Thin places | 1.3 mm, in the plate under its 12 screw heads and in the hatch cover beside its two holes. Beside the left end of the screen the plate has 1.2 mm in a spot of 2 x 6 mm. PCBWay's page asks for 1.5 mm |
| Flatness | 1 mm over the full length of case and plate, confirmed in writing |
| Colours of the plate | Dark first, then light for the top layers. `manifest.json` gives the height of the change above the bed under `colour_changes`. The layers must meet that height, as 0.2 mm layers do |

PCBWay's page allows FDM prints of up to 600 x 500 x 500 mm. It has not confirmed the flatness and
the thin places of these parts.

If the service cannot change the filament at a height, there are two other ways:

- Send `tile-plate-dark.stl` and `tile-plate-light.stl` instead of `tile-plate.stl`. They are the
  same plate, split where the colour changes.
- Order the plate in dark and paint the raised areas light. The dark squares are lower, so the
  border is easy to follow.

## Before you pay

- [ ] `just pcb-release prototype` says that all gates are met.
- [ ] PCBWay said yes to the size of the board, the layer stack and the size of the prints.
- [ ] Every substitute is one that the part's file names, and its condition, if it has one, is met.
- [ ] The total price, with shipping and customs, is fine with you.
