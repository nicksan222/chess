# Engineering assumptions

The design rests on these points, and nobody has shown yet that they are true. Each row
says what the point rests on and what would disprove it. **No measurement has been made.**

The last column names the record that settles a point. [Bring-up](bring-up.md) has the
steps. A record is a file in `hardware/pcb/board/evidence`; the folder appears with the
first one. A dash means that no record is asked for: look at the point when the prototype
is on the bench.

Remove a row once it is settled, and write the measured value where the estimate stood in
the code.

## Supply and cable

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The approved supplies stay within the tolerances of their product briefs | Raspberry Pi product briefs | A voltage at the plug outside the rows of the voltage table | `supply-voltage` |
| The voltage in the brief may count before the cable. The calculations subtract the cable loss as well | The brief does not say where it counts | The voltage at the plug under load. It may show that the lowest rows are too strict | `supply-voltage` |
| Cable loss follows from the wire gauge and length in the briefs, at about 40 °C | [`supply.py`](../hardware/pcb/board/power/supply.py) | A larger drop between no load and full load | `supply-voltage` |
| Each USB-C contact has at most 50 mΩ, each header contact at most 20 mΩ | The USB-C specification at the end of a contact's life; the drawing of a similar header | A larger drop across the socket or the header | - |
| A cable has 0.2 to 2 µH, so the ringing at plug-in stays below the rating of the eFuse, even with a source of 20 V. A cable shorter than about 20 cm on such a source lets `VBUS` rise and fall faster than the eFuse allows | An estimate per metre of wire, in [`usb_inrush.py`](../hardware/pcb/board/power/usb_inrush.py) and [`wrong_supply_ringing_test.py`](../hardware/pcb/board/tests/wrong_supply_ringing_test.py) | A higher peak on `VBUS` while a cable is plugged in | - |
| A supply that fails changes its voltage by at most 30 V in a millisecond | The limit of USB Power Delivery for a wanted change. See [`supply_faults.py`](../hardware/pcb/board/power/supply_faults.py) | More than 6.0 V on `+5V` when a supply runs away | - |
| The ripple of the supply is slow and reaches every part in full. The 27 W supply has no more of it than the 120 mV of the 15 W supply | The brief of the 15 W supply gives no frequency, that of the 27 W supply no ripple | A larger or smaller ripple on `+5V` under load | - |
| The resistor R33 stands the pulse of a source of 20 V | The maker's pulse curve and a simulation. See [`input_damping.py`](../hardware/pcb/board/power/input_damping.py) | R33 no longer measures 1 Ω after such a source was plugged in | - |
| Ceramic capacitors lose as much under voltage as the maker's typical curve says, and the voltage of the surge clamp rises evenly with its current | Samsung's product pages; two points of the clamp's sheet. See [`usb_input.py`](../hardware/pcb/board/power/usb_input.py) | A higher peak on `VBUS` while a cable is plugged in | - |
| A supply at the top of its tolerance does not harm the LEDs | Nothing. This is an [open risk](power.md#open-risk-a-supply-that-is-too-high). Such a supply can also trip the eFuse, see [Power](power.md#what-happens-when-something-goes-wrong) | A supply above the LEDs' recommended maximum | `supply-voltage` |

## Power on the board

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The screen takes up to 0.10 A and the sensors 0.05 A at 3.3 V | Estimates | A higher current of the screen module | `screen` |
| The Pi's own 3.3 V stays within 5 %, and it can give 0.28 A for up to a tenth of a millisecond, when all sensors wake at once | Nothing. Raspberry Pi gives no tolerance and no limit for header pins 1 and 17 | Less than 3.14 V or more than 3.46 V at TP8, or a dip while the Pi switches on | - |
| The processor limits in the boot settings hold a Pi to 0.75 A | Published currents of the models | A higher current, or a low-voltage warning, while a game is played | `processor-load` |
| The Pi warns about low voltage before the LEDs fail | The typical level of its detector. At the low end of the detector's tolerance the warning comes too late | LEDs that show wrong colours without a warning | `processor-load` |
| The LED switch fills its capacitor without a pause for heat | A model that does not know the temperature of the switch | `LED_5V` that rises in steps, or a fault after the time that the firmware ignores | - |
| The rocker's contact stays clean at a few milliamperes | The load resistor. The maker states no smallest current | A contact resistance that grows with use | - |
| The rocker bounces for at most 5 ms and a knock opens it for at most 0.2 ms | An estimate; the maker states neither. See [`rocker_threshold_test.py`](../hardware/pcb/board/tests/rocker_threshold_test.py) | A board that starts twice, or restarts when it is knocked | - |
| Copper a little thinner than in the maker's table, and the few milliamperes of the rocker, the eFuse and the LED buffer, do not matter. The voltage table leaves them out | A calculation: with copper a tenth thinner together about 3 mV at the farthest LED. On the weakest supply 5.6 mV are left, which copper almost a third thinner would use up | Less than 4.5 V at the LED of A8 | `processor-load` |
| Every Pi stands up to 6.0 V on its 5 V supply for a moment | The data sheets of the 4 Model B and of the Compute Modules 3+ and 4. Raspberry Pi gives no limit for the 3 Model B, 3B+, 3A+ and Zero 2 W | A Pi that fails after a supply ran away | - |
| A Pi rides through 100 µs below 4.40 V when the LEDs are shorted | Nothing. Raspberry Pi states no time | A Pi that restarts when `LED_5V` is shorted | - |
| During a short, and while a supply runs away, the eFuse and the LED switch react as fast as their sheets say. The speed at which the eFuse's input falls after a short, and on a cable below 0.4 µH (60 cm) also rises, does no harm | Typical values, as the sheets have no others. See [`running_board.py`](../hardware/pcb/board/power/running_board.py) | A longer dip on `+5V` during a short, or an eFuse that fails after one | - |
| A worn C1 has lost a quarter of its capacitance and has twice its resistance | The end-of-life limit of the maker; the resistance is an estimate | More than 6.0 V on `+5V` when a supply runs away | - |
| Contacts side by side share the current equally | An estimate. With one contact missing the others still carry the largest normal load | A contact of J1 or J6 that gets warm | - |
| The eFuse and the LED switch get rid of their heat as well as on the makers' test boards, and a via may get 25 K warmer than the board | The sheets, and the IPC-2221 formula for tracks. The warmest via comes to 22 K | A hot spot behind the eFuse, or a switch more than 27 °C (eFuse) or 11 °C (LED switch) warmer than the board, at full load | `heat` |
| Copper is at most 60 °C warm | An estimate for the closed case | A hotter board. The copper then loses more voltage | `heat` |

## LEDs

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The LEDs stay dark when their supply rises without data | The board holds the first data and clock input low. The data sheet leaves the state open | Light, or more than their idle current, before the first frame | `leds-dark` |
| Each colour takes at most 21 mA and each LED 1 mA on its own | The sheet of the ordered LED. It gives the 21 mA at 25 °C only, and the 1 mA as a typical value | A white frame at the limit that takes more | - |
| The LEDs survive up to 5.5 V on their supply | An older sheet of the same LED. The sheet of the ordered part gives no number | An answer of the maker with a lower number | - |
| The colour order is red, blue, green | The sheet of the ordered LED, page 7. An older sheet of the same maker says green, red, blue | A wrong colour on the first LED. The firmware has a setting for it | - |
| The LEDs show a frame once zeros follow it | Published measurements of this LED. The maker's sheet draws ones there and does not say when a frame shows | An LED test in which every colour comes one frame late, or not at all | - |
| The assembler follows the moisture rules of the LED | The data sheet asks for soldering within 24 hours of opening the bag, or baking | LEDs that crack or fail after soldering | - |

## Fast lines

The files in [`signals`](../hardware/pcb/board/signals) calculate the levels of all lines and
simulate the edges of the fast ones, the links between LEDs and the noise from line to line.

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The strongest output of the Pi and of the buffer, and edges of 1 to 3 ns | Estimates; the sheets state only the weakest output | A scope picture that rings beyond the rating of an input | - |
| An output of a Pi 4B loses at most 0.4 V at 2 mA, so it has at most 200 Ω | The data sheet of the 4B, release 1.1. The online documentation promises more, at most 175 Ω. The levels at rest and the fast lines count with the 200 Ω. The sensor bus and the touch bus count with 0.4 V at 3 to 4 mA: with 200 Ω they would only fall more slowly | Wrong pixels on a 4B | - |
| The data of the screen comes early enough: 10.6 ns before its clock, where the screen asks for 10 ns | A simulation with everything at its limit. It leaves out the pull-ups inside the level shifter, which cost up to 1.2 ns. With an output of 200 Ω they would leave 9.5 ns, with 175 Ω 12.6 ns | Wrong pixels on a 4B | `screen` |
| Input capacitances of the screen module (up to 15 pF with its connector), the buffer and the LEDs | Estimates; the level shifter alone has 5.5 pF | As above | - |
| Track impedance within 15 % of the calculated value | The calculation knows the thickness of the copper and the solder mask. The 15 % are an estimate, because the stack is ordered without controlled impedance | As above | - |
| Every fast input sees each edge once, without a step back past its level. For the level shifter of the screen these are the 0.15 V and 2.9 V that its sheet recommends | A simulation of every combination of the limits in this table, with 17 outputs from the strongest to the weakest. It leaves out the tracks on the Pi and inside the module, and every contact on the way | A scope picture at the module or at the LED buffer where an edge steps back, or wrong pixels | `screen` |
| The screen cable behaves like a line of 90 to 130 Ω | Its pitch, with ground on one side of the clock | As above, or wrong pixels | - |
| The output of an LED has 15 to 130 Ω, edges of 1 to 3 ns, and passes a pulse on as long as it saw it. Its inputs leak at most 10 µA and survive 0.3 V beyond the supply | The strength of the buffer in front of the chain. No sheet says it | Wrong colours far down the chain | `all-squares` |
| The level shifter on the screen module drives like the Pi and lets a disturbance through like a wire. Its pull-ups are right within 50 %, the resistors of the module within 5 % | The sheet of the shifter gives no strongest output and no tolerance | Wrong pixels, or touches that fail while the LEDs are busy | `screen` |
| The backlight transistor of the module is off below 0.4 V and fully on above 2 V | An estimate | A backlight that glows when it is off | `screen` |
| The Pi makes exactly the 12.5 MHz that the firmware asks for | Its core clock, which the serial console holds at 250 MHz | A faster clock at the screen on a scope, or wrong pixels | - |
| The Pi moves the select lines of the screen at least one clock period before the first clock | The driver does so in steps of its own | A first byte that the screen misses | - |
| All neighbours of a line switch in the worst moment and with their strongest output | An estimate on the safe side | A scope picture with more noise than calculated | - |

## Slow buses

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The Pi's pull-ups are 1.8 kΩ within 5 % | The published value of the resistors; their tolerance is an estimate | A slower rise on the sensor bus than calculated | - |
| The touch module and its cable add little capacitance | Nothing. The calculated rise time leaves them out | A rise time above the limit on the touch bus | - |
| The touch chip sees an edge of its clock less than 1.3 µs after the Pi does | The delay of the software bus, 6 µs, against the 4.7 µs that the chip asks for | Touches that are lost or read wrongly | - |
| The Pi and the touch controller ignore a spike of 50 ns, as the expanders do | The sheet of the expanders. The other two give no value | Bus errors on a scope trace with a clean rising edge | - |
| The ringing after a falling edge does no harm to the input diode of the last expander | Nothing. With the strongest output assumed for the Pi a simulated diode with 0 to 20 Ω carries 27 to 44 mA, and 20 mA are allowed | A scope picture at the last expander that goes below -0.5 V for long | - |
| The input of an expander reads a sensor without a resistor | The sensor drives both levels | A square that flickers | `all-squares` |

## Sensing

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The magnet of a piece switches its own sensor and no other, and a lifted piece frees its square | Calculated in [`piece_field.py`](../hardware/pcb/board/piece_field.py) from the sensor's thresholds, the grades N42 to N52 and the heights in [`stack.py`](../hardware/shared/dimensions/stack.py): 4.88 mT where 4.8 are needed, 0.48 mT where 0.5 are allowed | A square that misses a piece, or stays occupied after a move | `sensor-magnet`, `all-squares` |
| The board is never used in a room colder than 10 °C | Nothing. Cold makes the magnets stronger, by 0.12 % per kelvin | A square between many pieces that stays occupied after a move | `all-squares` |
| The magnet sits at most 0.2 mm above the underside of the foot and 0.5 mm off its middle, and the piece stands in its groove | A rule for whoever makes the pieces, in [cad.md](cad.md#pieces) | A piece that its square misses | `all-squares` |
| The plate is 2.8 to 3.2 mm thick on a light square | An estimate. A thicker one holds the magnets too high | A printed sample outside these limits | `printed-samples` |
| The steel screws near some sensors do not change that | Nothing | A sensor beside a screw that switches at another distance | `sensor-magnet` |

## Screen and cable

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| Pin 1 of the cable arrives at the pin that the board calls VCC | The maker's drawings; makers number the contacts from opposite ends. The connector touches both faces of the cable. The other way round, neither supply nor ground is joined, see [`display_cable_test.py`](../hardware/pcb/board/tests/display_cable_test.py) | A meter between the module's VCC and that pin | `screen` |
| The top of the picture is at the end that the module's 18-pin slot opens to, so White reads the menu upright | Nothing. The maker does not say at which end the panel has its first row | A status bar at the other end | `screen` |
| Tin-plated cable contacts work in the connector | One maker of the connector advises gold | Pixels or touches that fail after some months | - |

## Raspberry Pi and Wi-Fi

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The tall sockets, the card and the underside of every model fit | Official drawings where they have the value, else estimates | A socket that touches the plate, or a card that touches the case | `pi-fit` |
| The pins of the older Pi models survive as much as those of the Compute Module 4, and after a reset GPIO 0 to 8 are pulled up and 9 to 27 down on every model | No document gives a rating for the older models, or the pulls for those between the BCM2835 and the BCM2711. See [`raspberry_pi.py`](../hardware/pcb/board/signals/levels/raspberry_pi.py) | A document of the maker with a lower rating; LEDs or a backlight that light up before the firmware runs | - |
| A serial adapter is no weaker than the two most common chips, FT232R and CP2102 | Their data sheets; no adapter is approved | The data sheet of the adapter | - |
| A Pi without a supply bears 5 mA into the receive pin of its console | Chosen; no document has a limit. See [`raspberry_pi.py`](../hardware/pcb/board/signals/levels/raspberry_pi.py) | A Pi that stays silent after an adapter was connected to a board that was off | - |
| Wi-Fi works under the board with the copper left out above the antenna | The estimated places of the two antennas | A weaker signal than without the board | `wifi-copper`, `wifi-range` |
| The Pi stays cool enough in the closed case | The vents; no calculation exists | A Pi that slows down, or a case that gets hot | `heat` |

## Dimensions

[`unverified.py`](../hardware/shared/dimensions/unverified.py) lists the dimensions that
need a real part, with the reason for each. The release command prints them in the stage
`prototype`. The stage `proven` stays open while an entry is left.

| Entry | What it is |
|---|---|
| `PI_MODELS` | Heights and card positions of the Pi models |
| `SCREEN_POST_POSITIONS_MM` | Places and thread of the screen's standoffs |
| `SCREEN_CABLE_RESERVE_MM` | The path of the screen cable |
| `CASE_USB_OPENING_X_MM` | The plug body of the approved supplies |
| `CASE_ROCKER_BAY_DEPTH_MM` | The space behind the rocker |
| `TILE_PLATE_SCREEN_OPENING_MM` | The outline of the screen's glass |

The gaps of the printed parts also assume a print service that keeps sizes within the
tolerance in [`printing.py`](../hardware/shared/dimensions/printing.py). The first case and
plate show whether it does (`printed-samples`, `printed-fit`).

## The board maker

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| PCBWay makes the finest features as regular ones, and eight pads of the eFuse U74 as an advanced one. The four middle ones and the arms of the four corner ones are 0.25 mm wide, where regular pads begin at 0.30 mm and advanced ones at 0.23 mm | Its [capability page](https://www.pcbway.com/capabilities.html), read on 2026-12-29. [`shop_limits.py`](../hardware/pcb/board/shop_limits.py) has the values beside those of the board | A question from the maker, or a higher price | - |
| A hole of 0.2 mm goes through this board | The same page: up to a thickness of 1.6 mm. The board has 1.55 mm, and with the tolerance of 0.18 mm up to 1.73 mm | A question from the maker, or an open net in its electrical test | - |
| The stack has the thicknesses in [`stackup.py`](../hardware/pcb/board/stackup.py) | PCBWay's [table of standard stacks](https://www.pcbway.com/multi-layer-laminated-structure.html), 6 layers, 1.6 mm, number 1, read on 2026-12-29 | Another stack on the order confirmation | - |
| Parts on the underside are placed the right way round | KiCad's own position file, which PCBWay's guide asks for. No page says how PCBWay reads the angle of an underside part | The photos before shipping, compared with the printed marks | - |
| Two pads or tracks stay joined when etching takes 0.05 mm from every edge | Half of the finest track that PCBWay makes. The maker gives no value for the loss | An open net in the maker's electrical test | - |
| The solder mask lies within 0.05 mm of its place | No page of the maker says it. It is as far as the largest opening of this board reaches past its pad | A value from the maker, or copper of another net that shows in an opening | - |
