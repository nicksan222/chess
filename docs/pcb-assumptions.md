# Engineering assumptions

The design rests on these points, and nobody has shown yet that they are true. Each row
says what the point rests on and what would disprove it. **No measurement has been made.**

On 1 January 2027 the owner accepted these points as risks, for two or three prototypes. That is a
decision and no proof. Ask again before a larger order.

The last column names the record that settles a point. [Bring-up](bring-up.md) has the
steps. A record is a file in `hardware/pcb/board/evidence`; the folder appears with the
first one. A dash means that no record is asked for: look at the point when the prototype
is on the bench.

Remove a row once it is settled, and write the measured value where the estimate stood in
the code. A [test](../hardware/pcb/board/tests/assumptions_document_test.py) compares the figures
of the input switch Q3, of its reference U81 and of a supply that runs away with their calculation.

## Supply and cable

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The approved supplies stay within the tolerances of their product briefs | Raspberry Pi product briefs | A voltage at the plug outside the rows of the voltage table | `supply-voltage` |
| The voltage in the brief may count before the cable. The calculations subtract the cable loss as well | The brief does not say where it counts | The voltage at the plug under load. It may show that the lowest rows are too strict | `supply-voltage` |
| Cable loss follows from the wire gauge and length in the briefs, at about 40 °C | [`supply.py`](../hardware/pcb/board/power/supply.py) | A larger drop between no load and full load | `supply-voltage` |
| Each USB-C contact has at most 50 mΩ, each header contact at most 20 mΩ | The USB-C specification at the end of a contact's life; the drawing of a similar header | A larger drop across the socket or the header | - |
| A cable has 0.05 to 2 µH, so the ringing at plug-in stays below the 36 V of the comparators, even with a source of 20 V | An estimate per metre of wire, in [`running_board.py`](../hardware/pcb/board/power/running_board.py) and [`wrong_supply_test.py`](../hardware/pcb/board/tests/wrong_supply_test.py) | A higher peak on `VBUS` while a cable is plugged in | - |
| A supply that fails changes its voltage by at most 30 V in a millisecond | The limit of USB Power Delivery for a wanted change. See [`supply_faults.py`](../hardware/pcb/board/power/supply_faults.py) | More than 6.0 V on `+5V` when a supply runs away | - |
| The ripple of the supply is slow and reaches every part in full. The 27 W supply has no more of it than the 120 mV of the 15 W supply | The brief of the 15 W supply gives no frequency, that of the 27 W supply no ripple | A larger or smaller ripple on `+5V` under load | - |
| The resistor R33 stands the pulse of a source of 20 V | The maker's pulse curve and a simulation. See [`input_damping.py`](../hardware/pcb/board/power/input_damping.py). Without R33 the input rings higher, and by simulation every part still stands it | R33 no longer measures 1 Ω after such a source was plugged in | - |
| A supply gives way for some milliseconds while the board starts, and does not switch off. The start takes up to 3.2 A, if Q3 is one that conducts early | A simulation with supplies that hold their current. The briefs do not say what a supply does above its rating | A supply that switches off, or a board that needs several tries | - |
| Q3 stands a short on `+5V` that stays, from both approved supplies. The 15 W supply gives at most 4.0 A into it, the 27 W supply 6.5 A, and each has a capacitor of about 1000 µF at its output, with 20 mΩ in series | A simulation with every part and voltage at its worst, in [`switch_heat_test.py`](../hardware/pcb/board/tests/switch_heat_test.py). It takes Q3 to 106 °C and 144 °C, and 150 °C are allowed. That is a pessimistic mix of the worse values of both transistors that fit, and no real part. On its own the DMP4015SSS comes to 123 °C of its 150 °C, and the SQ4401CEY to 143 °C of its 175 °C. The briefs state neither the current nor the capacitor nor its resistance. The mix stays below its limit from 300 to 3000 µF; with 100 µF it would reach 152 °C, and with 100 mΩ 154 °C. Each real transistor stays below its own limit from 100 to 3000 µF with up to 100 mΩ, at worst by 7 °C | Q3 that is damaged after such a short | - |
| No large load goes away all at once, and no LED is shorted, while the supply is above 5.3 V, or 5.2 V with a Pi 5 | A simulation with the cables of the approved supplies, in [`vanishing_load_test.py`](../hardware/pcb/board/tests/vanishing_load_test.py) and [`short_circuit_test.py`](../hardware/pcb/board/tests/short_circuit_test.py). Above it the board may switch off for about half a second. In the cold a short at the LEDs may do that from 5.1 V at the plug on. With the 27 W supply, a worn C1 and a Pi that takes little it may do that even at the normal voltage | A Pi that starts again when a heavy load ends or an LED is shorted | `supply-voltage` |
| Ceramic capacitors lose as much under voltage as the maker's typical curve says, and the voltage of the surge clamp rises evenly with its current | Samsung's product pages; two points of the clamp's sheet. See [`usb_input.py`](../hardware/pcb/board/power/usb_input.py) | A higher peak on `VBUS` while a cable is plugged in | - |
| A supply at the top of its tolerance does not switch the board off, and a short at the LEDs seldom does. The reference U81 holds its voltage with the 0.3 mA that it gets here | Its sheet states the voltage at 10 mA. With less it may fall by up to 0.4 Ω times the difference. That takes 4 mV off the reference and 18 mV off the trip point of the input switch. A supply at the top of its tolerance leaves only 10 mV. A short at the LEDs would switch the board off in [a few more cases](power.md#what-happens-when-something-goes-wrong), by the simulation in [`short_circuit_test.py`](../hardware/pcb/board/tests/short_circuit_test.py) | A trip point below 5.527 V, a board that switches off for half a second again and again while its supply is within its tolerance, or one that does so once when an LED is shorted | - |
| A supply at the top of its tolerance does not harm the LEDs | Nothing. This is an [open risk](power.md#open-risk-a-supply-that-is-too-high). Its ripple stays 10 mV below the earliest trip point of the input switch | A supply above the LEDs' recommended maximum | `supply-voltage` |

## Power on the board

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The screen takes up to 0.10 A at 5 V | The specification of the module: 95 mA for the backlight, 0.5 W in all | A higher current of the screen module | `screen` |
| The sensors take up to 0.05 A at 3.3 V on average | An estimate | A higher current without screen and LEDs | - |
| The Pi's own 3.3 V stays within 5 %, and it can give 0.18 A for up to a tenth of a millisecond, when all sensors wake at once | Nothing. Raspberry Pi gives no tolerance and no limit for header pins 1 and 17 | Less than 3.14 V or more than 3.46 V at TP8, or a dip while the Pi switches on | - |
| The processor limits in the boot settings hold a Pi to 0.75 A | Published currents of the models at rest and at full clock. Nobody publishes them at the limited clock. For a Pi 5 it is doubtful: it takes 0.59 A at rest and 1.98 A with a fan and every core busy at full clock | A higher current, or a low-voltage warning, while a game is played | `processor-load` |
| The Pi warns about low voltage before the LEDs fail | The typical level of its detector. At the low end of the detector's tolerance the warning comes too late | LEDs that show wrong colours without a warning | `processor-load` |
| The LED switch fills its capacitor without a pause for heat | A model that does not know the temperature of the switch | `LED_5V` that rises in steps, or a fault after the time that the firmware ignores | - |
| The rocker's contact stays clean at a few milliamperes | The load resistor. The maker states no smallest current | A contact resistance that grows with use | - |
| The rocker bounces for at most 5 ms and a knock opens it for at most 0.2 ms | An estimate; the maker states neither. See [`rocker_threshold_test.py`](../hardware/pcb/board/tests/rocker_threshold_test.py) | A board that starts twice, or restarts when it is knocked | - |
| Copper a little thinner than in the maker's table, and the few milliamperes of the rocker, the comparators and the LED buffer, do not matter. The voltage table leaves them out | A calculation: with copper a tenth thinner together about 2 mV at the farthest LED. On the weakest supply 29 mV are left | Less than 4.5 V at the LED of A8 | `processor-load` |
| Every Pi stands up to 6.0 V on its 5 V supply for a moment | The data sheets of the 4 Model B and of the Compute Modules 3+ and 4. Raspberry Pi gives no limit for the 3 Model B, 3B+, 3A+, Zero 2 W and 5 | A Pi that fails after a supply ran away | - |
| A Pi rides through 100 µs below 4.40 V when the LEDs are shorted | Nothing. Raspberry Pi states no time | A Pi that restarts when `LED_5V` is shorted | - |
| During a short, and while a supply runs away, the comparators and the LED switch react as fast as their sheets say | Typical values, as the sheets have no others. See [`switch_model.py`](../hardware/pcb/board/power/switch_model.py) and [`running_board.py`](../hardware/pcb/board/power/running_board.py). A runaway supply leaves only 0.03 V to the limit of the Pi | A longer dip on `+5V` during a short, or more than 6.0 V on it when a supply runs away | - |
| The comparators U80 decide rightly when the supply is too low for the board. They then have about 3 V themselves, and both inputs lie at 1.24 V | Nothing. The sheets of all comparators that fit ask for 2 V between the two when it is cold or warm. When a supply is too high there is room enough | Start and stop points outside the [table of bring-up](bring-up.md#where-the-board-switches-on-and-off) | - |
| Q3 follows the curves of its sheet between off and on, where it holds a short for a moment, and warms up in a pulse as its sheet says | A model from typical curves, with the thresholds at both ends of the sheets. The sheet of the DMP4015SSS contradicts itself about short pulses, so the model takes the curve that gives more heat. See [`switch_model.py`](../hardware/pcb/board/power/switch_model.py) | Q3 that gets warm in the [short of step 3](bring-up.md#a-short-on-5v) | - |
| An overload that leaves `+5V` up ends at the supply | Nothing on the board limits it. The copper and the contacts are calculated for 3 A, and the 27 W supply gives 5 A | A contact or a via that gets hot while something at the Pi takes too much | - |
| A worn C1 has lost a quarter of its capacitance and has twice its resistance | The end-of-life limit of the maker; the resistance is an estimate | More than 6.0 V on `+5V` when a supply runs away | - |
| Contacts side by side share the current equally | An estimate. With one contact missing the others still carry the largest normal load | A contact of J1 or J6 that gets warm | - |
| The input switch and the LED switch get rid of their heat as well as on the makers' test boards, and a via may get 25 K warmer than the board | The sheets, and the IPC-2221 formula for tracks. The warmest hole comes to 19 K | A hot spot behind the input switch, or a switch more than 23 °C (input switch) or 11 °C (LED switch) warmer than the board, at full load | `heat` |
| Copper is at most 60 °C warm | An estimate for the closed case | A hotter board. The copper then loses more voltage | `heat` |

## LEDs

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The LEDs stay dark when their supply rises without data | The data sheet, page 3, and the first data and clock input, which the board holds low | Light, or more than their idle current, before the first frame | `leds-dark` |
| Each colour takes at most 21 mA and each LED 1 mA on its own | The highest figure in the sheets of this maker, for the SK9822-A at 25 °C. The sheet of the ordered LED has typical values only, 17 mA and 1 mA | A white frame at the limit that takes more | - |
| The LEDs survive 5.51 V on their supply, and up to 5.74 V for a moment when a supply runs away | An older sheet of the same LED allows 5.5 V, and nothing covers the moment above it. The sheet of the ordered part gives no number | An answer of the maker with a lower number | - |
| The colour order is blue, green, red | The sheet of the ordered LED, page 7. Its page 3 lists the outputs as RBG | A wrong colour on the first LED. The firmware has a setting for it | - |
| The LEDs take the 2 MHz of the firmware | The sheet of the ordered LED, page 3: up to 15 MHz. Its page 6 calls 800 kbit/s the typical rate | Wrong or dark LEDs that a slower clock cures | - |
| The LEDs show a frame once zeros follow it | Published measurements of this LED. The maker's sheet draws ones there and does not say when a frame shows | An LED test in which every colour comes one frame late, or not at all | - |
| The assembler follows the moisture rules of the LED | The data sheet asks for soldering within 24 hours of opening the bag, or baking | LEDs that crack or fail after soldering | - |

## Fast lines

The files in [`signals`](../hardware/pcb/board/signals) calculate the levels of all lines and
simulate the edges of the fast ones, the links between LEDs and the noise from line to line.

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The strongest output of the Pi and of the buffer, and edges of 1 to 3 ns | Estimates; the sheets state only the weakest output | A scope picture that rings beyond the rating of an input | - |
| The clock and the data of the screen on a Pi 5 have outputs of 9.8 to 30 Ω, twice as strong as the others, and may take the input of the module further below ground than its rating | The published currents of a pin set to 12 mA, as its kernel sets them. The sheet of the module's input allows it while the current stays small | A scope picture at the module with a Pi 5 | - |
| An output of a Pi 4B loses at most 0.4 V at 2 mA, so it has at most 200 Ω | The data sheet of the 4B, release 1.1. The online documentation promises more, at most 175 Ω. All lines count with the 200 Ω. With it the sensor bus takes about 80 ns to fall, but settles within about 11 ns once a chip reads low | Wrong pixels on a 4B | - |
| Pictures arrive at 9 MHz through the ribbon, which has one ground wire for all its lines. The clock is the narrowest point: it stays low for 16.5 ns, where the screen asks for 15 ns | A simulation of all 14 wires with everything at its limit, in [`ribbon.py`](../hardware/pcb/board/signals/ribbon.py). It leaves out the tracks on the Pi and inside the module | Wrong pixels, most likely on a 4B | `screen` |
| The ribbon is one of those tried: wires AWG 22 to 26, 1.27 or 2.54 mm apart, with a permittivity of 1.3 to 2.5 around them, 200 mm long | The usual sizes. No ribbon has a data sheet | As above | - |
| Input capacitances of the screen module (4 to 15 pF), the buffer and the LEDs | Estimates; one input of the module's buffer has 5 pF | As above | - |
| Track impedance within 15 % of the calculated value | The calculation knows the thickness of the copper and the solder mask. The 15 % are an estimate, because the stack is ordered without controlled impedance | As above | - |
| Every fast input sees each edge once, without a step back past its level. The buffer on the screen module may see a step back of 0.05 V, half of what its kind of input ignores | A simulation of every combination of the limits in this table, with outputs from the strongest to the weakest. It leaves out the tracks on the Pi and inside the module, and every contact on the way | A scope picture at the module or at the LED buffer where an edge steps back, or wrong pixels | `screen` |
| The output of an LED has 15 to 130 Ω, edges of 1 to 3 ns, and passes a pulse on as long as it saw it. Its inputs leak at most 10 µA | The strength of the buffer in front of the chain. No sheet says it | Wrong colours far down the chain | `all-squares` |
| The resistors of the module are right within 5 % | An estimate; the schematic gives no tolerance | Touches that fail, or a backlight that glows when it is off | - |
| The backlight transistor of the module is off below 0.5 V and carries its 95 mA from 2.3 V on | Two points in the sheet of that transistor. Every backlight takes a little current below that level | A backlight that glows when it is off, or is dimmer on this board than with 5 V at its pin | `screen` |
| The Pi makes at most the 9 MHz that the firmware asks for, 8.93 MHz by calculation and 8.33 MHz on a Pi 5 | Its core clock, which the serial console holds at 250 MHz, or the fixed 200 MHz of a Pi 5 | A faster clock at the screen on a scope, or wrong pixels | - |
| The Pi moves the select lines of the screen at least one clock period before the first clock | The driver does so in steps of its own | A first byte that the screen misses | - |
| All neighbours of a line switch in the worst moment and with their strongest output | An estimate on the safe side | A scope picture with more noise than calculated | - |

## Slow buses

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The Pi's pull-ups are 1.8 kΩ within 5 % | The published value of the resistors; their tolerance is an estimate | A slower rise on the sensor bus than calculated | - |
| The touch controller pulls its bus down to 0.4 V at 3 mA | The I²C standard. The sheet of the controller promises its level only at 0.1 mA, and the pull-ups on this bus ask for 1.2 mA | More than 0.55 V at J1 pin 16 while the controller answers, or touches that are lost | - |
| The ribbon and the module add at most 25 pF to each line of the touch bus, beside their chips. The bus then rises within 949 ns, where 1000 ns are allowed | An estimate | A longer rise on a scope, or touches that are lost | - |
| The touch chip sees an edge of its clock less than 1.3 µs after the Pi does | The delay of the software bus, 6 µs, against the 4.7 µs that the chip asks for | Touches that are lost or read wrongly | - |
| A Pi 5 pulls its I²C lines down in 3 ns or more | Its pins keep the slow edge that they have after a reset, and nobody says how slow. At 2 ns the sensor bus would ring for 55 ns | A scope picture at the last expander with a Pi 5 | - |
| The Pi and the touch controller ignore a spike of 50 ns, as the expanders do | The sheet of the expanders. The other two give no value | Bus errors on a scope trace with a clean rising edge | - |
| The ringing after a falling edge does no harm to the input diode of the last expander | Nothing. A simulated diode with 0 to 20 Ω at this chip alone carries 24 to 46 mA with the strongest output assumed for the older models, and 39 to 64 mA with that of a Pi 5 and its edge of 3 ns. A faster edge gives more. 20 mA are allowed | A scope picture at the last expander that goes below -0.5 V for long | - |
| The input of an expander reads a sensor without a resistor | The sensor drives both levels | A square that flickers | `all-squares` |

## Sensing

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The magnet of a piece switches its own sensor and no other, and a lifted piece frees its square | Calculated in [`piece_field.py`](../hardware/pcb/board/piece_field.py) from the sensor's thresholds, the grades N42 to N52 and the heights in [`stack.py`](../hardware/shared/dimensions/stack.py): 4.88 mT where 4.8 are needed, 0.48 mT where 0.5 are allowed | A square that misses a piece, or stays occupied after a move | `sensor-magnet`, `all-squares` |
| The board is never used in a room colder than 10 °C | Nothing. Cold makes the magnets stronger, by 0.12 % per kelvin | A square between many pieces that stays occupied after a move | `all-squares` |
| The magnet sits at most 0.2 mm above the underside of the foot and 0.5 mm off its middle, and the piece stands in its groove | A rule for whoever makes the pieces, in [cad.md](cad.md#pieces) | A piece that its square misses | `all-squares` |
| The plate is 2.8 to 3.2 mm thick on a light square | An estimate. A thicker one holds the magnets too high | A printed sample outside these limits | `printed-samples` |
| The steel screws near some sensors do not change that | Nothing | A sensor beside a screw that switches at another distance | `sensor-magnet` |

## Screen and ribbon

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The delivered screen has the pins and the sizes of the maker's drawing, within 0.2 mm | The drawing of 2023. Several factories build this module | Other names beside the pins, or another size | `screen` |
| The display chip answers and keeps time as an ST7796S. The maker's drawing and specification call it ST7796U | The manual and the example program of the same maker, which say ST7796S. No data sheet of the ST7796U is public (searched on 2026-12-30), so the clock of 9 MHz, the levels and the answers that the firmware expects come from the ST7796S | A log that says "the screen lost its settings", or a picture with errors. See [step 8](bring-up.md#step-8-screen-and-touch) | - |
| The top of the picture is at the end away from the 14 pins, so White reads the menu upright, and nothing is mirrored | The settings and the touch positions in the maker's demo program | A status bar at the other end, a mirrored text, or taps that land elsewhere | `screen` |
| A ribbon that is plugged one pin off or the wrong way round never harms the board, and the Pi probably survives if somebody switches off at once. The screen may be lost: up to 3.6 A flow through an input that stands 50 mA, until the fuse F1 trips. If that input burns open, F1 may recover, and up to 0.13 A flow into the Pi for as long as the board is on. The pins of a Pi may give 0.05 A together, and no document says what they may take | A calculation with the schematic of the module, in [`wrong_plug.py`](../hardware/pcb/board/signals/wrong_plug.py). It knows no short spikes and no chip that fails in another way | A Pi that no longer works after such a mistake. Nobody should try it on purpose | - |
| The housings of the ribbon are 14 mm deep and 2.54 mm thick, and the ribbon folds up below the screen | The usual size of such housings | A screen that does not go down onto its posts | `screen` |

## Raspberry Pi and Wi-Fi

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The tall sockets, the card and the underside of every model fit | Official drawings where they have the value, else estimates | A socket that touches the plate, or a card that touches the case | `pi-fit` |
| The pins of the older Pi models survive as much as those of the Compute Module 4, and after a reset GPIO 0 to 8 are pulled up and 9 to 27 down on every model | No document gives a rating for the older models, or the pulls for those between the BCM2835 and the BCM2711. For the Pi 5 the online documentation names the pulls, but only in general. See [`raspberry_pi.py`](../hardware/pcb/board/signals/levels/raspberry_pi.py) | A document of the maker with a lower rating; LEDs or a backlight that light up before the firmware runs | - |
| A serial adapter is no weaker than the two most common chips, FT232R and CP2102 | Their data sheets; no adapter is approved | The data sheet of the adapter | - |
| A Pi without a supply bears 5 mA into the receive pin of its console | Chosen; no document has a limit. See [`raspberry_pi.py`](../hardware/pcb/board/signals/levels/raspberry_pi.py) | A Pi that stays silent after an adapter was connected to a board that was off | - |
| Wi-Fi works under the board with the copper left out above the antenna | The estimated places of the two antennas | A weaker signal than without the board | `wifi-copper`, `wifi-range` |
| The Pi stays cool enough in the closed case, a Pi 5 with a heat sink of at most 8 mm | The vents; no calculation exists | A Pi that slows down, or a case that gets hot | `heat` |

## Dimensions

[`unverified.py`](../hardware/shared/dimensions/unverified.py) lists the dimensions that
need a real part, with the reason for each. The release command prints them in the stage
`prototype`. The stage `proven` stays open while an entry is left.

| Entry | What it is |
|---|---|
| `PI_MODELS` | Heights and card positions of the Pi models |
| `SCREEN_POST_POSITIONS_MM` | Places of the four holes of the screen, and its height |
| `SCREEN_PICTURE_CENTRE_MM` | The middle of the lit picture |
| `SCREEN_CABLE_RESERVE_MM` | The housings of the ribbon, and the space for its slack |
| `TILE_PLATE_SCREEN_POCKETS_MM` | What stands up beside the glass of the screen |
| `CASE_USB_OPENING_X_MM` | The plug body of the approved supplies |
| `CASE_ROCKER_BAY_DEPTH_MM` | The space behind the rocker |
| `TILE_PLATE_SCREEN_OPENING_MM` | The outline of the screen's glass |

The gaps of the printed parts also assume a print service that keeps sizes within the
tolerance in [`printing.py`](../hardware/shared/dimensions/printing.py). The first case and
plate show whether it does (`printed-samples`, `printed-fit`).

## The board maker

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| PCBWay makes the finest features as regular ones. The contacts of the USB-C socket are 0.30 mm wide, which is where regular pads begin | Its [capability page](https://www.pcbway.com/capabilities.html), read on 2026-12-29. [`shop_limits.py`](../hardware/pcb/board/shop_limits.py) has the values beside those of the board | A question from the maker, or a higher price | - |
| A hole of 0.2 mm goes through this board | The same page: up to a thickness of 1.6 mm. The board has 1.55 mm, and with the tolerance of 0.18 mm up to 1.73 mm | A question from the maker, or an open net in its electrical test | - |
| The stack has the thicknesses in [`stackup.py`](../hardware/pcb/board/stackup.py) | PCBWay's [table of standard stacks](https://www.pcbway.com/multi-layer-laminated-structure.html), 6 layers, 1.6 mm, number 1, read on 2026-12-29 | Another stack on the order confirmation | - |
| Parts on the underside are placed the right way round | KiCad's own position file, which PCBWay's guide asks for. No page says how PCBWay reads the angle of an underside part | The photos before shipping, compared with the printed marks | - |
| Two pads or tracks stay joined when etching takes 0.05 mm from every edge | Half of the finest track that PCBWay makes. The maker gives no value for the loss | An open net in the maker's electrical test | - |
| The solder mask lies within 0.05 mm of its place | No page of the maker says it. It is as far as the largest opening of this board reaches past its pad | A value from the maker, or copper of another net that shows in an opening | - |
