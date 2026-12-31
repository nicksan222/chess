# Putting the board together

This page builds one chess board from finished parts: the assembled circuit board, the three
printed parts and the loose parts of the
[parts list](../hardware/pcb/generated/loose-parts.csv). Nothing has to be soldered. The
soldering iron in the list of tools only melts the threaded inserts into the plastic.

**Is this the first board of a batch? Do [bring-up](bring-up.md) first.** It starts with the bare
circuit board and ends with everything working on the bench. Come back here with a board
that works.

![The parts, pulled apart along the way they go together](../hardware/cad/generated/board-assembly-open.png)

The order below is checked with rigid 3D models: every part can reach its seat. Nobody has built
one yet.

## Five mistakes that destroy something

| Mistake | What happens |
|---|---|
| The memory card is in the Pi while the circuit board goes into the case or comes out | The card stands out past the Pi, under the edge of the case. The card or its socket breaks |
| You are charged when you touch the circuit board | A spark that you do not feel can damage a chip. Touch grounded metal first, and hold the board by its edges |
| The ribbon of the screen is plugged one pin off or the wrong way round | It has no key and fits both ways. 5 V meet a wrong pin of the screen, which can destroy it, and the Pi too if the board stays on |
| A screw is longer than listed | It meets the bottom of its hole and pushes the insert out |
| The Pi gets power through its own USB port while it is on the board | The current goes past the board's protection |

## Words used here

- **Front** is the edge with the USB-C socket and the power switch. Left and right are as you see
  them from above, with the front towards you.
- **Board** is the circuit board. **Plate** is the printed cover with the squares.

## Tools

| Tool | For |
|---|---|
| Soldering iron with a tip for M3 inserts | Threaded inserts |
| Hex key 2.0 mm | Plate, hatch and screen screws |
| Hex key 2.5 mm | Board screws |
| Cross-head screwdriver, size 1, and a 5 mm spanner | Pi spacers |
| Calipers, straight edge | Checks |
| Multimeter, a pen | Pin 1 of the ribbon |
| Tweezers | Diffusers |
| Flat file | Opening of the power switch, if it is too tight |
| Soft cloth | Under the board when it lies upside down |
| Computer with a card reader | Memory card, if it is still empty |

## Screws

| Where | Screw | Pieces |
|---|---|---|
| Pi spacers, from above and from below | M2.5 x 6 pan head | 8 |
| Board to case | M3 x 8 socket head, each with a 9 mm washer | 20 |
| Screen, from above | M3 x 8 button head | 4 |
| Plate | M3 x 8 button head | 12 |
| Hatch cover | M3 x 8 button head | 2 |

The quantities come from [`kit.py`](../hardware/shared/kit.py). Use stainless steel (A2) as listed:
ordinary steel is magnetic, and some screws sit close to the sensors.

Turn every screw in by hand first and stop when its head sits. The threads are held by plastic,
and no torque has been tested.

## Before you start

- [ ] The edge rails are off the board and its edges are smooth.
- [ ] The microSD card is **not** in the Pi.
- [ ] Lay the board into the empty case. It drops in by its own weight, and all 20 holes stand over
      their posts.
- [ ] Take the board out and lay the plate on. It lies flat in its frame with a gap all round.

If the board or the plate does not go in, stop here. The print is out of tolerance, and it
cannot go back to the shop once the inserts are in.

The microSD card needs the software of the board before step 6. This is the file
`firmware-rpi.img.xz`, written to the card with Raspberry Pi Imager. If you build the board for
somebody else, they send you this file. If it is your own board,
[bring-up](bring-up.md#step-8-screen-and-touch), step 8.1, says where the file comes from.

## Step 1: case and plate

1. **Inserts.** *Before the first one:* try the iron's temperature on a spare piece of the same
   plastic, with a hole of 4.0 mm. An insert cannot be taken out without damage.
   Melt 38 threaded inserts into the case: 20 into the posts of the board, 4 into the posts of the
   screen, 12 into the frame under the plate, and 2 into the floor beside the hatch, from outside.
   An insert must end level with the plastic or slightly below it, and stand straight.
2. **Power switch.** *Before you push:* check that its frame faces the way you want to read it. The
   clips are not made to be opened often.
   Push it into the front wall from outside until both clips hold. If the opening is too tight,
   widen it a little with the file.
3. **Rubber feet.** Stick 14 feet into the shallow round marks under the case. Clean the plastic
   first.
4. **Diffusers.** Turn the plate over and stick one 6 x 6 mm square of white film into each of
   the 64 pockets, flat against the roof, over the small window.

## Step 2: circuit board and Pi

1. **Ribbon into the board.** Mark one edge of the ribbon at both ends with the pen. The wire at
   this edge has number 1. Turn the board over. The 14 pins marked `SCREEN` stand at the large
   opening and point into it. Hold the marked edge at the pin `VCC 5V` and push the plug on until
   it stops.
   *Then look from both ends:* **no pin may stay visible beside the plug.** A free pin means that
   the plug sits one pin off. Later the board covers the pins.
2. **Spacers.** Screw four 11 mm spacers to the underside, with four M2.5 x 6 screws from above. The
   board has six holes for them:

   | Pi | Holes |
   |---|---|
   | 4B, 3B, 3B+, 3A+, 5 | The outer four |
   | Zero 2 WH | The front pair and the middle pair |

3. **Pi, without its card.** A Zero 2 must be the WH version, with its pins fitted. The parts of
   the Pi face the board, and the end with the card socket points to the right edge. On the large
   models the USB and network sockets stand in the smaller opening. Push the 40 pins into the
   socket all the way.
4. **Four screws from below.** Fit all four.
   *If one does not find its spacer, stop:* the Pi sits one row or one column off. Power would then
   destroy it.

## Step 3: board into the case

1. **Look at the Pi once more: the card must be out.**
2. Push the two flat sockets of the switch lead onto the tabs of the power switch. It does not
   matter which goes where.
3. Hold the board over the case with its front low, and plug the lead into the connector marked
   `ROCKER SWITCH`. The plug fits one way only.
4. Lower the board straight down. The lead goes into the free space behind the switch, and the
   loose end of the ribbon comes up through the large opening. The board lies flat on its posts by
   its own weight. *If it stands up beside the large opening, stop:* the plug of the ribbon sits
   one pin off and stands on a post of the screen. The screws would press the board onto it.
5. Look through the opening in the front wall: the USB-C socket stands in its middle.
6. Put a washer and an M3 x 8 screw into each of the 20 holes. Start all of them, then tighten
   from the middle outwards.

## Step 4: screen

Several factories build this screen. **Measure one from the same order first**, and compare it with
the sizes and limits in the [request](fabrication.md#the-request) to PCBWay. If it is your own
board, the bench check [`screen`](bring-up.md#screen) also says how to measure them. The posts and
the plate are made for the sizes in the maker's drawing, and nothing here can be adjusted.

1. Turn the screen so that its 14 pins are at the left end, on White's side. The glass faces up.
2. **Plug the ribbon onto the pins**, from below. It runs straight under the screen, without a
   twist, and wire 1 meets the pin marked `VCC`. This is the pin nearest to the squares. *Look
   from both ends again:* **no pin may stay visible beside the plug.**
3. **Measure before you go on.** Set the meter to resistance. TP9 (printed `GND`) and TP10 (printed
   `+5V`) are the second and third bare pad from the left at the front edge. You see the solder
   joints of the screen's pins beside the glass, the first one nearest to the squares. The one of
   `GND`, the second, reads below 1 Ω to TP9. The one of `VCC`, the first, reads 0.3 to 3.5 Ω
   to TP10. **With any other reading, stop and do not switch on.** A plug sits wrong, or a wire is
   broken.
4. Lower the screen onto its four posts. The slack of the ribbon folds under it. The screen lies
   flat on all four posts by its own weight. *If it stands up at the left end, stop:* the plug
   sits one pin off and stands on a post.
5. Fit the four M3 x 8 screws from above. Start all four by hand, then tighten them. If one screw
   does not start, do not force it. Loosen the others, move the screen a little and try again. Three
   screws are enough.

## Step 5: plate

1. Lower the plate over the glass. The gap around the glass is the same on all sides. If the plate
   touches the glass, loosen the four screws of the screen and move it a little.
   *If the plate stands up at the left end of the screen, stop:* the screws would press it onto
   the thin cables beside the glass.
2. Put a straight edge over plate and glass. The glass ends level with the plate or up to 0.5 mm
   below it. *If it stands higher, stop:* a finger or a hard object would then press on its edge.
   Measure the screen, it is thicker than its drawing.
3. Fit the 12 screws, start all of them, then tighten them.

## Step 6: card and hatch

1. Lay the closed board upside down on a soft cloth. The hatch is the opening in the corner,
   beside the air slots.
2. Put the card in through the hatch. Its contacts face the Pi's circuit board. Push it straight in
   until it lies level with the Pi's card socket. Then slide it away from the side wall into the
   socket, until it stops. There is only half a millimetre of room behind it.
3. Fit the hatch cover with two M3 x 8 screws.

Turn the board the right way up, plug in the USB-C supply and switch on. The screen shows the title
Main Menu and five rows, and each row reacts to a finger.

Go back to Main Menu. **No yellow line may stand under this title.** "Sensors not working", "Touch
not working" or "Weak supply" there means a fault: stop and find it.

Now try the plug the other way round. Choose Settings, then Shut Down, and wait until the screen is
dark. Switch off, pull the USB-C plug, turn it over, plug it in and switch on: the board starts
again. If it starts only one way round, R20 or R21 beside the USB-C socket has a bad joint.

**If the screen is still dark after a minute, switch off at once.** A plug that sits wrong can send
too much current into the Pi. Measure the ribbon again as in step 4.3. To get there, open the board
as [below](#taking-it-apart), with the card out first. If both readings are right, look at the card:
it may be empty or hold another file.

## Pieces

Each piece takes one magnet in the middle of its foot, level with the underside. The foot's
measurements are in [cad.md](cad.md#pieces). Try one piece on a finished board before you glue
all 32.

**Put the same pole down in all 32 pieces.** The sensors accept either pole, and the calculation
allows any mix. But the field of a magnet turns round beside it. When a piece is lifted between
others with the same pole down, its field and theirs are opposite at the sensor. They cancel on
the way up, which helps the sensor to let go. Between pieces with the other pole down they add up.

1. Leave the magnets in one stack: all of them then point the same way.
2. Mark the upper face of the top magnet with a pen, take it off, and go on with the next.
3. Glue each one in with its mark towards the piece. Use cold glue: heat above about 60 °C can
   weaken the magnet for good.

## Taking it apart

**Power plug out, hatch open, card out. Always in this order, before anything else.** Shut the
board down from its menu first, so that nothing is being written.

Slide the card towards the side wall until it is free of the Pi, then out through the hatch. Then:

| To reach | Take off |
|---|---|
| Memory card | Hatch cover |
| Top of the board, LEDs, sensors | Hatch cover and card, then the 12 plate screws. Lift the plate at the two finger notches in the front |
| Screen | The above. Take out its four screws, lift it at its long sides, and pull the plug of the ribbon off its pins. The other plug comes off the board through the large opening: pull it to the left, then up |
| Pi, underside of the board | The above, then the 20 board screws. Lift the front of the board a little and unplug the switch lead |

Put it back together from step 3, or from step 4 if only the screen was out. If the ribbon came
off the board too, plug it on again first, from above through the large opening. Its marked edge
lies on the side of the squares, and **no pin may stay visible beside the plug.** Nothing stops a
plug that is turned round. Only the measurement in step 4 finds it.
