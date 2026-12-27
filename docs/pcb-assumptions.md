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
| A cable has about 1 µH, so the ringing at plug-in stays below the rating of the eFuse | An estimate per metre of wire, in [`usb_inrush.py`](../hardware/pcb/board/power/usb_inrush.py) | A higher peak on `VBUS` while a cable is plugged in | - |
| A supply at the top of its tolerance does not harm the LEDs or trip the eFuse | Nothing. This is an [open risk](power.md#open-risk-a-supply-that-is-too-high) | A supply above the LEDs' recommended maximum | `supply-voltage` |

## Power on the board

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The screen takes up to 0.10 A and the sensors 0.05 A at 3.3 V | Estimates | A higher current of the screen module | `screen` |
| The processor limits in the boot settings hold a Pi to 0.75 A | Published currents of the models | A higher current, or a low-voltage warning, while a game is played | `processor-load` |
| The Pi warns about low voltage before the LEDs fail | The typical level of its detector. At the low end of the detector's tolerance the warning comes too late | LEDs that show wrong colours without a warning | `processor-load` |
| The LED switch fills its capacitor without a pause for heat | A model that does not know the temperature of the switch | `LED_5V` that rises in steps, or a fault after the time that the firmware ignores | - |
| The rocker's contact stays clean at a few milliamperes | The load resistor. The maker states no smallest current | A contact resistance that grows with use | - |
| The rocker bounces for at most 5 ms and a knock opens it for at most 0.2 ms | An estimate; the maker states neither. See [`rocker_threshold_test.py`](../hardware/pcb/board/tests/rocker_threshold_test.py) | A board that starts twice, or restarts when it is knocked | - |
| Copper a little thinner than in the maker's table, and the few milliamperes of the rocker, the eFuse and the LED buffer, do not matter. The voltage table leaves them out | A calculation: together about 3 mV at the farthest LED. The table counts 1 mA per colour more than the LEDs' limit, which is worth more | Less than 4.5 V at the LED of A8 | `processor-load` |
| Copper is at most 60 °C warm | An estimate for the closed case | A hotter board. The copper then loses more voltage | `heat` |

## LEDs

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The LEDs stay dark when their supply rises without data | The board holds the first data and clock input low. The data sheet leaves the state open | Light, or more than their idle current, before the first frame | `leds-dark` |
| Each colour takes at most 18 mA and each LED 1 mA on its own | The data sheet, whose own pages disagree by 1 mA per colour | A white frame at the limit that takes more | - |
| The colour order is green, red, blue | The maker's sheet. Sheets of the same part disagree | A wrong colour on the first LED. The firmware has a setting for it | - |
| The LEDs show a frame once zeros follow it | Published measurements of this LED. The maker's sheet draws ones there and does not say when a frame shows | An LED test in which every colour comes one frame late, or not at all | - |
| The assembler follows the moisture rules of the LED | The data sheet asks for soldering within 24 hours of opening the bag, or baking | LEDs that crack or fail after soldering | - |

## Fast lines

[`clock_edges.py`](../hardware/pcb/board/clock_edges.py) simulates the screen clock, the
LED clock to the buffer and the first LED.

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The strongest output of the Pi and of the buffer, and edges of 1 to 3 ns | Estimates; the sheets state only the weakest output | A scope picture that rings beyond the rating of an input | - |
| Input capacitances of the screen, the buffer and the LEDs | Estimates | As above | - |
| Track impedance within 15 % of the calculated value | The stack is ordered without controlled impedance | As above | - |
| The screen cable behaves like a line of 90 to 130 Ω | Its pitch, with ground on one side of the clock | As above, or wrong pixels | - |
| The LEDs pass on data as cleanly as they receive it | The data sheet gives no output strength. The links between LEDs are not simulated | Wrong colours far down the chain | `all-squares` |

## Slow buses

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The Pi's pull-ups are 1.8 kΩ within 5 % | The published value of the resistors; their tolerance is an estimate | A slower rise on the sensor bus than calculated | - |
| The touch module and its cable add little capacitance | Nothing. The calculated rise time leaves them out | A rise time above the limit on the touch bus | - |
| The input of an expander reads a sensor without a resistor | The sensor drives both levels | A square that flickers | `all-squares` |

## Sensing

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The magnet of a piece switches its own sensor and no other | The sensor's thresholds and the heights in [`stack.py`](../hardware/shared/dimensions/stack.py) | A square that misses a piece, or reports the one beside it | `sensor-magnet`, `all-squares` |
| The steel screws near some sensors do not change that | Nothing | A sensor beside a screw that switches at another distance | `sensor-magnet` |

## Screen and cable

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| Pin 1 of the cable arrives at the pin that the board calls VCC | The maker's drawings; makers number the contacts from opposite ends. The connector touches both faces of the cable | A meter between the module's VCC and that pin | `screen` |
| The top of the picture is at the end that the module's 18-pin slot opens to, so White reads the menu upright | Nothing. The maker does not say at which end the panel has its first row | A status bar at the other end | `screen` |
| Tin-plated cable contacts work in the connector | One maker of the connector advises gold | Pixels or touches that fail after some months | - |

## Raspberry Pi and Wi-Fi

| Assumption | Rests on | Disproved by | Record |
|---|---|---|---|
| The tall sockets, the card and the underside of every model fit | Official drawings where they have the value, else estimates | A socket that touches the plate, or a card that touches the case | `pi-fit` |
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
| JLCPCB can make the finest features | Its capability page, read through a page summariser. The values are in the [data sheet, section 4](superpowers/specs/2026-12-24-final-hardware-data.md#4-pcb) | The page itself, or a question from the maker. Read it before an order | - |
| The stack has the thicknesses in [`stackup.py`](../hardware/pcb/board/stackup.py) | The maker's table | Another stack on the order confirmation | - |
| Parts on the underside are placed the right way round | The rule of the tool that JLCPCB's KiCad guide recommends. The maker itself does not say from which side it reads a rotation | The placement preview. Compare every part that has a pin 1 or a polarity | - |
| JLCPCB still draws every part as on the day in the part's file | Its library, compared pad by pad | The placement preview: all parts of one kind lie turned | - |
