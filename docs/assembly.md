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
| The display cable sits crooked, twisted or the wrong way round | Supply, ground and signals meet the wrong contacts. That can destroy the screen and the Pi's pins |
| A screw is longer than listed | In the screen it goes through the standoff into the module. In the case it meets the bottom of its hole and pushes the insert out |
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
| Calipers, straight edge, 0.2 mm feeler gauge | Checks |
| Multimeter | Pin 1 of the display cable |
| Tweezers and a little glue that stays soft for a minute | Diffusers and shims |

## Screws

| Where | Screw | Pieces |
|---|---|---|
| Pi spacers, from above and from below | M2.5 x 6 pan head | 8 |
| Board to case | M3 x 8 socket head, each with a 9 mm washer | 20 |
| Screen, from below | M2.5 x 20 socket head, each with a 6 mm washer | 4 |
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

## Step 1: case and plate

1. **Inserts.** Melt 34 threaded inserts into the case: 20 into the posts, 12 into the frame
   under the plate, 2 into the floor beside the hatch, from outside. An insert must end level
   with the plastic or slightly below it, and stand straight.
   *Before the first one:* try the iron's temperature on a spare piece of the same plastic, with a
   hole of 4.0 mm. An insert cannot be taken out without damage.
2. **Power switch.** Push it into the front wall from outside until both clips hold.
   *Before you push:* check that its frame faces the way you want to read it. The clips are not
   made to be opened often.
3. **Rubber feet.** Stick 14 feet into the shallow round marks under the case. Clean the plastic
   first.
4. **Diffusers.** Turn the plate over and stick one 6 x 6 mm square of white film into each of
   the 64 pockets, flat against the roof, over the small window.

## Step 2: circuit board and Pi

1. **Display cable into the board.** Turn the board over. Lift the lock of the connector marked
   `SCREEN`, push the cable straight in, and close the lock. Leave the other end free.
   *Before you push it in:* find out with a meter
   [which end is pin 1](bring-up.md#which-end-of-the-display-cable-is-pin-1), with this screen and
   this cable. Later the board covers the connector.
2. **Spacers.** Screw four 11 mm spacers to the underside, with four M2.5 x 6 screws from above. The
   board has six holes for them:

   | Pi | Holes |
   |---|---|
   | 3B, 3B+, 4B, 3A+ | The outer four |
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
   loose end of the display cable comes up through the large opening.
5. Look through the opening in the front wall: the USB-C socket stands in its middle.
6. Put a washer and an M3 x 8 screw into each of the 20 holes. Start all of them, then tighten
   from the middle outwards.

## Step 4: screen

The screen stands on four posts in the case, held from below. Rings on the posts (shims) set its
height. The glass must end between level with the plate and 0.2 mm below it.

1. **Stack the shims dry, without glue.** On each post: one of 0.5 mm, two of 0.2 mm, one of 0.1 mm.
2. **Plug the cable into the screen.** The slot on its back points to the right, towards the Pi.
   Do not twist the cable. Contact 1 (VCC) of the slot and the end marked `VCC` at the board's
   connector both point to the front.
   *Before you go on, measure with the meter:* the metal shell of the screen's card socket to TP9
   reads below 1 Ω, and TP8 to TP9 is no short.
3. Lower the screen onto the posts. The slack of the cable hangs down in a loop.
4. **Test the height.** Lay the plate on and put a straight edge over plate and glass. Take off or
   add a 0.1 mm ring on every post until the glass is right.
5. Take plate and screen off again. Fix each stack with one small dab of glue. Keep the glue out of
   the hole.
6. Put the screen back. Move the case until its front edge stands about 100 mm over the edge of
   the bench. Keep it level, or the screen slides.
7. Start the four M2.5 x 20 screws with their washers from below. **Leave them loose.**

## Step 5: plate

1. Lower the plate over the glass. Fit the 12 screws, start all of them, then tighten them.
2. Centre the glass in its frame, with the same gap on all sides.
3. Check the height again with the straight edge.
4. Tighten the four screen screws from below.

## Step 6: card and hatch

1. Lay the closed board upside down on a soft cloth. The hatch is the opening in the corner,
   beside the air slots.
2. Put the card in through the hatch. Its contacts face the Pi's circuit board. Push it straight in
   until it lies level with the Pi's card socket. Then slide it away from the side wall into the
   socket, until it stops. There is only half a millimetre of room behind it.
3. Fit the hatch cover with two M3 x 8 screws.

Turn the board the right way up, plug in the USB-C supply and switch on. The screen shows a status
bar and the main menu.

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
| Screen | The above. Move the front edge over the bench again, take out the four screws from below, lift the screen and open the lock of its cable |
| Pi, underside of the board | The above, then the 20 board screws. Lift the front of the board a little and unplug the switch lead |

Put it back together from step 3. The shims stay glued to their posts, so the height of the glass
stays right.
