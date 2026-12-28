# Making and ordering the hardware

This page takes you from the source to an order: the circuit board with its parts, the three
printed parts, and the parts you buy yourself. No command in this repository orders,
uploads or publishes anything. You do that, by hand, after the checks below.

Every value in the output is calculated or simulated. Nothing has been measured on a real
part or board.

## The order of things

1. Buy the loose parts and do the seven checks that need no board. They are the first group
   in [bring-up](bring-up.md#checks-before-the-boards-are-ordered). The prototype stage below
   reminds you of them, and of the dimensions that are still assumed. It cannot stop you:
   only the proven stage asks for the records.
2. Generate the board, then the printed parts, and run `just pcb-release prototype`. Close
   every gate it lists.
3. Order a small batch: five boards, two of them assembled, and one set of printed parts.
   Get the total price first and have it approved by whoever pays.
4. [Assemble](assembly.md) one board and do the five checks that need it.
5. Run `just pcb-release proven`. Order more only when it is met.

## Generate and check

Run these inside the development container.

| Command | What it does |
|---|---|
| `just pcb` | Checks the board's source, then writes the board, its order files and its pictures to `hardware/pcb/generated/` |
| `just cad` | Checks the enclosure, then writes the print files and pictures to `hardware/cad/generated/` |
| `just pcb-release prototype` | Says what is still open before the first small order |
| `just pcb-release proven` | Says what is still open before you rely on the design |

Commit the source together with its output. The release command refuses output that was made
from other sources, was changed by hand, or is not committed.

## The two release stages

The command prints `met` or `OPEN` for each gate, what is missing, and how to close it. When
all gates of a stage are met it writes a local record to `hardware/pcb/release/records/`,
which Git ignores.

**Prototype: the files are in order.** This says nothing about whether the board works.

| Gate | Question |
|---|---|
| Committed output | Were the files made from this source, unchanged since, and committed? |
| KiCad rule check | No broken rule, no open connection, and the board equals its schematic? |
| KiCad electrical check | Does every finding have a written reason? |
| Board checks | Did every circuit test pass, and is the result in the output? |
| Declared work | Is the board's list of open work empty? |
| Sourcing | Is every part marked as active or accepted by the owner, in stock, and seen on a shop page that was read recently? |
| Order files | Are they complete, and do they all describe the same board? Does their copper, read back from the Gerber and drill files, join exactly the pins that the circuit joins? Does the print show every dot at pin 1 and every plus sign? |
| Printed parts | Were the print files made from this source and around this board, and are they unchanged since? |

**Proven: real parts were measured.** It asks the prototype questions again, and then for:

- one record for each of the twelve [bench checks](bring-up.md#the-twelve-bench-checks);
- an empty list of assumed dimensions in
  [`unverified.py`](../hardware/shared/dimensions/unverified.py). Each entry says what to
  measure.

Two gates need more than a new generation:

- **Declared work** names the review of the
  [engineering assumptions](pcb-assumptions.md). When it is done, remove the entry from
  `fabrication_pending` in [`board.py`](../hardware/pcb/board/board.py).
- **Sourcing** needs a shop or the maker to say that a part is still made. For some parts, such as
  the LED, no page says so. Ask the shop, choose another part, or let the owner
  [accept the risk](#parts-that-no-page-calls-active).

### Parts that no page calls active

Only the owner can accept such a part, and nobody else writes an entry in their name. It goes
into `ACCEPTED_PARTS` in [`accepted_parts.py`](../hardware/pcb/release/accepted_parts.py), with
their reason and the date of the decision. The list stays empty until they decide.

- The gate prints every accepted part with its reason, also when it is met.
- Stock, the substitute and the age of the shop pages still count for an accepted part.
- When the part is no longer needed, or a page calls it active, the gate asks you to remove the
  entry.

An entry changes the source, so run `just pcb` and `just cad` again.

### The shop pages

Read them again:

- when the Sourcing gate is open. The age and the stock it accepts are at the top of
  [`sourcing.py`](../hardware/pcb/release/sourcing.py);
- on the day you order, whatever the gate says;
- before you take a substitute. The part's file states the check that a substitute needs.

Write what you read, with the date, into the part's file in `hardware/shared/components/`, then
run `just pcb` and `just cad` again. The lists are made from those files, and the release command
wants both outputs from the same source.

For a part on the board, one more page counts: the drawing in JLCPCB's library. JLCPCB places
that drawing, so the part's file says how far it is turned (`LibraryTurn`), and the position file
corrects for it. [`sourcing.py`](../hardware/shared/sourcing.py) says where to read it. Write two of its pads into
[`library_drawing_test.py`](../hardware/pcb/components/library_drawing_test.py) as well, or the
tests fail for the new order code.

Read the capability page of the board maker again too, and compare it with this table. It is
JLCPCB's page for multilayer boards with 1 oz copper outside, as read on 2026-12-27:

| Feature | Finest on this board | Shop's limit |
|---|---|---|
| Track | 0.15 mm, only at the display connector | 0.09 mm |
| Gap between two nets | 0.165 mm at the eFuse, 0.175 mm at the display connector; the rule is 0.15 mm | 0.09 mm |
| Via hole / via | 0.3 / 0.5 mm, only at the display connector | 0.15 / 0.25 mm |
| Via hole to other copper | rule 0.25 mm | 0.20 mm |
| Ring around the hole of a part | 0.20 mm, legs of the USB-C shell | 0.15 mm, 0.20 mm advised |
| Hole of a part to other copper | over 0.30 mm | 0.28 mm to a track, 0.30 mm inside |
| Hole of a part to the next one | over 0.45 mm | 0.45 mm |
| Plated slot, unplated hole | 0.6 mm, 0.6 mm | 0.35 mm, 0.50 mm |
| Copper to a routed edge | 0.5 mm | 0.2 mm |
| Print: height, line | 1.0 mm, 0.15 mm | 1.0 mm, 0.15 mm |
| Print to a mask opening | over 0.15 mm | 0.15 mm |
| Solder mask between two openings | 0.10 mm, contacts of J5 and J6 | "Pad spacing" 0.10 mm in green, 0.13 mm in black or white |
| Board of six layers | 320 × 400 mm | 586 × 656 mm |

## The order files

All of them are in `hardware/pcb/generated/`.

| File | Who gets it | Content |
|---|---|---|
| `chess-board-fabrication.zip` | Board maker | Gerber and drill files, and `order-note.txt` with the settings |
| `assembly-bom.csv` | Assembler | The parts on the board, one row per product, with its LCSC code |
| `positions.csv` | Assembler | Place, side and rotation of every part, as JLCPCB counts them |
| `assembly.md` | You | How the assembler's files count, and what to look at in the placement preview |
| `shopping-list.md` | You | Every part that is not soldered to the board, with shops and substitutes |

`bom.csv`, the reports and the pictures are for review. Nobody needs them to build the board.

## Order the circuit board

The board is drawn for JLCPCB: the parts were looked up in its stock and the layer stack is one
of its own.

Upload `chess-board-fabrication.zip`. Then open `order-note.txt` from the archive and set the form
to it. The names on the form can differ. If a value here differs from the note, the note is
right.

| Setting | Value | Why it matters |
|---|---|---|
| Size | 320 x 400 mm | Shows that the outline was read correctly |
| Layers | 6 | The form must list them in the order of the note |
| Layer stack | `JLC06161H-7628`, chosen by name | The current and signal calculations assume its copper and spacing. The default stack can be another one |
| Thickness | 1.6 mm | The case, the screws and the Pi spacers fit this height |
| Copper | 1 oz outside, 0.5 oz inside | Carries the 5 V current |
| Surface finish | ENIG | Flat pads for the fine contacts, and bare test pads that do not tarnish |
| Solder mask | Green | Only 0.10 mm of mask stands between the contacts of J5 and between those of J6. JLCPCB promises that in green, but not in black or white |
| Edge rails | On the two 400 mm sides, removed after assembly | The front edge must stay free, because the USB-C socket stands over it. A board with rails does not go into the case |
| Overhang | J6 reaches 0.3 mm past the lower side | It is intended. Say so, or the maker may move the socket or cut it |
| Assembly | Both sides, Standard service | Six parts sit on the underside |

Also tell the assembler:

- **Remove the edge rails** before shipping. JLCPCB leaves them on unless it is asked.
- **Paste and stencil.** The paste layer opens every pad in full. Two parts need less, with a
  stencil of 0.1 mm:

  | Part | What its maker asks for |
  |---|---|
  | J5, display connector | Openings of 0.25 x 0.65 mm under the 18 contacts |
  | U74, eFuse | The openings of the stencil drawing in TI SLVSFC9C, page 74: the two long pads in two halves with 82 % of the area, the four corner pads with 93 % |

- **Moisture.** The LEDs (SK9822-A) are moisture level 5a: 24 hours from opening the bag to
  soldering, or they must be baked first.

If the note ends with "Do not order yet", do not order. The lines below it are the work that the
Declared work gate asks for.

### Check the placement preview

The position file is written for JLCPCB's own drawings of the parts, so in its preview no part
should lie turned or beside its pads. Look at both sides before you pay, and compare them with
`board-top.png` and `board-bottom.png`. Two things can still go wrong:

- **All parts of one kind lie turned**, for example the 64 Hall sensors. JLCPCB has changed its
  drawing since it was compared, or you chose a substitute on the form that is drawn another
  way. Read the drawing as [above](#the-shop-pages), correct the part's file and generate again. For the
  substitutes that are drawn another way, the part's file already names the turn (`library turn 270`).
- **All underside parts lie turned or mirrored.** JLCPCB does not document from which side it
  reads their rotation. The file follows the tool that its KiCad guide recommends. Ask JLCPCB
  before you change anything.

Compare the printed marks and not only the pads: every chip, every LED, D1, J7 and the two
large capacitors still fit their pads after half a turn.

The underside parts:

| Part | Right when |
|---|---|
| J1, Pi socket | Its 40 legs lie on the 40 holes beside the text `PIN 1`, and its body stays inside the printed outline |
| J5, display connector | The cable goes in from the side of the screen opening, and contact 1 is at the end marked `VCC` |
| J6, USB-C socket | Its mouth faces the front edge and stands slightly over it. Look here first: a published table of corrections turns this socket by 180 degrees, and JLCPCB's drawing does not ask for it |
| J7, rocker header | Its two pins are in the holes and its outline equals the printed one |
| C1 and C140, large capacitors | The plus leg is at the printed plus sign. A reversed one can burst |

On the top side a printed dot marks pin 1 of every chip and LED. Every second row of LEDs is
turned by half a turn, so check at least one LED in each of the eight rows. The dot beside the
surge clamp D1 is its cathode, the end with the band. Turned around, D1 shorts the USB-C input.

### Who fits what

- **The assembler** fits everything in `assembly-bom.csv`. That includes the connectors on the
  underside and the two large capacitors.
- **Nobody** fits the test pads and the three holes marked `PI CONSOLE 3.3 V`. They are bare on
  purpose.
- **You** buy everything in
  [`shopping-list.md`](../hardware/pcb/generated/shopping-list.md) and fit it as
  [assembly](assembly.md) describes. It counts for one board, so multiply it. Buy a few spare
  magnets and shims and one spare screen.

## Order the printed parts

The three parts are in `hardware/cad/generated/`. Case and plate are far larger than the bed
of a common desktop printer. Order them together from one service, so that their size errors match.

| What to ask for | Value |
|---|---|
| Files | `board-case.stl`, `tile-plate.stl` and `hatch-cover.stl`, one of each per board. Tell the service that the unit is millimetres |
| Outer size | Case 346 x 426 x 30 mm, plate 339.6 x 419.6 x 3 mm, hatch cover 34 x 44 x 2 mm |
| Process and material | FDM, dark ASA |
| Position | As the files lie: every part on its flat side, not turned, not cut into pieces |
| Tolerance | ±0.2 % of a length or better. With ±0.4 % the board or the plate may not go in |
| Flatness | 1 mm over the full length of case and plate, confirmed in writing |
| Colours of the plate | Dark first, then light for the top layers. `manifest.json` gives the height of the change above the bed under `colour_changes`. The layers must meet that height, as 0.2 mm layers do |

PCBWay's FDM service was used as the reference for these values. It has not confirmed them for
these parts.

If the service cannot change the filament at a height, there are two other ways:

- Send `tile-plate-dark.stl` and `tile-plate-light.stl` instead of `tile-plate.stl`. They are the
  same plate, split where the colour changes.
- Order the plate in dark and paint the raised areas light. The dark squares are lower, so the
  border is easy to follow.

**Before you print the whole parts**, print samples: one insert hole, one corner of the
plate with both colours, and the front wall with the openings for the switch and the plug. Cut
them out of the print files in the slicer. The check is
[`printed-samples`](bring-up.md#printed-samples).

**Before you order a second set**, measure the first one and assemble it. The check is
[`printed-fit`](bring-up.md#printed-fit).

## Before you pay

- [ ] `just pcb-release prototype` says that all gates are met.
- [ ] The seven checks that need no board are done.
- [ ] The shop pages were read today.
- [ ] The form equals the order note.
- [ ] Both sides of the placement preview were compared with the board pictures.
- [ ] Rails, overhang, paste and moisture are in the remark to the assembler.
- [ ] The total price is approved.
