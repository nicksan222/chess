# Host

The Raspberry Pi is the only processor of the board. It hangs under the board in a 40-pin
socket and runs one Rust program, the firmware. This page describes the connection
between the two: pins, buses, devices and boot settings.

- How the program is built: [firmware README](../apps/firmware/README.md).
- How the memory card image is built: [Yocto README](../apps/firmware/yocto/README.md).

**Nothing here has been tried on a real board.** Tests cover the firmware against
simulated devices, and the image recipes. What the firmware cannot do yet is in
[architecture](architecture.md#what-is-missing).

## Supported Raspberry Pi models

Six models fit the same socket, the same case and the same image.

| Model | Where it differs |
|---|---|
| 4 Model B | The reference, used in the parts list and the pictures. Any memory size and any revision will do. Its USB and Ethernet sockets reach up through an opening in the board |
| 3 Model B, 3 Model B+ | As the 4 Model B, with a processor limit of their own |
| 3 Model A+ | Shorter, without the tall sockets |
| Zero 2 W | Much smaller. It needs a header soldered on; the "WH" version has one. It cannot report low voltage |
| 5 | Prepared on paper only, see [below](#raspberry-pi-5). It needs a low heat sink |

Three things on the board exist because of these differences:

- **Six spacer holes, four used.** The two at the front edge fit every model. The Zero 2 W
  uses one pair behind them, the others the pair further back.
- **An opening for the tall sockets** of the full-size models.
- **Two areas without copper.** The Wi-Fi antenna of the Zero 2 W sits in another place
  than on the other models.

The shapes are in
[`dimensions/raspberry_pi.py`](../hardware/shared/dimensions/raspberry_pi.py).

## Header pins

[`hardware/shared/wiring.py`](../hardware/shared/wiring.py) decides which signal is on
which GPIO, and in which direction. The board takes its nets from there. The firmware lists
its pins by hand in [`pins.rs`](../apps/firmware/src/hardware/pins.rs). Tests compare that
file and the table below with it. To move a pin, change all three.

| Pin | GPIO | Signal | Use |
|---|---|---|---|
| 1, 17 | | `+3V3` | From the Pi: sensors, expanders, level shifters of the touch bus, pull-ups |
| 2, 4 | | `+5V` | To the Pi |
| 6, 9, 14, 20, 25, 30, 34, 39 | | `GND` | |
| 3, 5 | 2, 3 | `I2C_SDA`, `I2C_SCL` | Sensors |
| 7 | 4 | `TOUCH_INT_N` | Touch: a finger is on the screen |
| 8, 10 | 14, 15 | `UART_TX`, `UART_RX` | Serial console |
| 11 | 17 | `TOUCH_RST_N` | Touch: reset |
| 13 | 27 | `LCD_RST_N` | Screen: reset |
| 16, 18 | 23, 24 | `TOUCH_SDA`, `TOUCH_SCL` | Touch |
| 19, 21, 23, 24 | 10, 9, 11, 8 | `LCD_MOSI`, `LCD_MISO`, `LCD_SCLK`, `LCD_CS_N` | Screen |
| 22 | 25 | `LCD_DC` | Screen: command or data |
| 33 | 13 | `LCD_BL_PWM` | Screen: backlight |
| 36 | 16 | `LED_FAULT_N` | LED switch: fault |
| 37 | 26 | `LED_EN` | LED switch: on |
| 38, 40 | 20, 21 | `LED_DATA`, `LED_CLK` | LEDs |
| 12, 35 | 18, 19 | open | Taken by the driver of the LED bus |
| 27, 28 | 0, 1 | open, never connect | The Pi looks for a memory chip here at boot |
| 15, 26, 29, 31, 32 | 22, 7, 5, 6, 12 | open | Spare |

A name that ends in `_N` is active when it is low.

| Signal | Resistors on the board |
|---|---|
| `TOUCH_SDA`, `TOUCH_SCL` | 330 Ω in series, 10 kΩ each to `+3V3` |
| `TOUCH_RST_N`, `LCD_RST_N` | 330 Ω in series, 5.1 kΩ each to `+3V3` |
| `LCD_MOSI`, `LCD_SCLK` | 56 Ω in series at the Pi, 330 Ω at the ribbon of the screen |
| `LCD_CS_N`, `LCD_DC` | 330 Ω in series |
| `LCD_BL_PWM` | 330 Ω in series, 1 kΩ to `GND` |
| `LCD_MISO`, `TOUCH_INT_N` | 1 kΩ in series |
| `LED_FAULT_N` | 10 kΩ to `+3V3`. The firmware adds the Pi's internal pull-up |
| `LED_EN` | 1 kΩ in series, 47 kΩ to `GND` |
| `LED_DATA`, `LED_CLK` | 33 Ω in series at the Pi, 1 kΩ at the LED buffer |
| `UART_RX` | 1 kΩ in series, at the console holes |

`I2C_SDA` and `I2C_SCL` have 1.8 kΩ on the Pi itself, and `TOUCH_INT_N` uses the Pi's internal
pull-up. Until the firmware runs, the Pi pulls both reset lines down, a 4 Model B with only 18 kΩ.
Against that a pull-up of 10 kΩ would be too weak: it could leave less than the 2.0 V that the
screen needs. The 5.1 kΩ leave 2.4 V.

## Buses and devices

| Device | Carries | Speed |
|---|---|---|
| `/dev/i2c-1` | Eight sensor expanders, nothing else | 100 kHz |
| `/dev/i2c-7` | The touch controller, nothing else | At most 83 kHz, software bus |
| `/dev/spidev0.0` | The screen | 9 MHz write, 2 MHz read |
| `/dev/spidev1.0` | The LED chain, through the 5 V buffer | 2 MHz |
| `/dev/gpiochip0` | Reset, interrupt, enable and fault lines | |
| PWM channel 1 under `/sys/class/pwm` | The backlight | 1 kHz |
| `rpi_volt` under `/sys/class/hwmon` | The Pi's own low-voltage report | |
| `wlan0` | Wi-Fi, through NetworkManager | |

The names are in [`board.rs`](../apps/firmware/src/board.rs).

Sensors and touch have separate buses, so a touch chip that hangs cannot stop the
sensors. The touch bus has number 7 because the 4 Model B already uses 3 to 6.

**The screen depends on the serial console.** The Pi divides the SPI clocks from its core
clock, which stands still at 250 MHz only while the console is on (`ENABLE_UART`). The firmware
asks for 9 MHz, and the screen then gets 8.93 MHz. Without the console the core clock moves, and
the clock of the screen could rise to 14.3 MHz, on a 4 Model B to 20.8 MHz. The ribbon is made for
9 MHz. The Pi 5 divides a clock of 200 MHz that no setting moves, and the screen gets 8.33 MHz. A
[test](../hardware/shared/tests/test_spi_clocks.py) calculates this for every model.

## Boot settings

The image writes them into `config.txt`. Their source, with a reason for each line, is
[`kas/firmware.yml`](../apps/firmware/yocto/kas/firmware.yml). A
[test](../apps/firmware/tests/yocto_manifest_image.rs) checks that every line is there
and in order, and that the lines and the devices above fit the pins of the firmware. Another
[test](../hardware/shared/tests/test_image_pins.py) checks that each model gives every header
pin the function that the board wires.

| Setting | Effect |
|---|---|
| `dtparam=strict_gpiod` | A pin goes back to an input when the firmware stops. The LEDs go off |
| `force_eeprom_read=0` | The Pi does not look for an add-on memory chip |
| `dtoverlay=spi0-1cs`, `dtoverlay=spi1-1cs` | The buses of the screen and the LEDs |
| `dtoverlay=pwm,pin=13,func=4` | The backlight |
| `dtoverlay=i2c-gpio,bus=7,…` | The touch bus. Its delay of 6 µs keeps the start and stop times of the touch chip |
| `dtparam=audio=off` | Analogue sound would use the same PWM as the backlight |
| `gpio=23,24=pu` | Holds the touch bus high until its driver runs |
| `arm_64bit=1` | The kernel is 64-bit |
| `arm_freq` under `[pi3]`, `[pi02]`, `[pi4]` and `[pi5]` | Limits the processor, so that a weak supply holds. The Zero 2 W has the processor of the 3 Model B but reads only its own section. The values are starting points until a prototype confirms them |
| `dtparam=uart0_console` under `[pi5]` | Keeps the serial console of a Pi 5 on the header. Without it the console is there only while nothing is plugged into its own small socket, which is between the two HDMI sockets |

An empty `dtoverlay=` before a `dtparam` line is needed. Without it the line would belong
to the overlay above it.

## Raspberry Pi 5

**Nobody has tried a Pi 5 on this board.** Its maker's drawings, data sheets and kernel sources
say that it fits, and the tests check the board, the case, the image and the firmware against
them.

- **Heat sink.** Stick a passive one of at most 8 mm onto the processor. The official Active
  Cooler does not fit: there are 8.6 mm between the processor and the circuit board. Without any
  heat sink the processor slows itself down when it gets hot.
- **Power.** It gets its 5 V through the header, as every other model does. There it cannot ask
  the supply how much it may take, so it assumes 3 A and allows 0.6 A for its USB sockets.
  Nothing on this board needs them. What it takes is in [power](power.md#raspberry-pi-5).
- **Bootloader.** Two settings are in a chip on the Pi 5, not on the memory card, so the image
  cannot make them. Change them with `sudo rpi-eeprom-config --edit` on the
  [bench card](bring-up.md#the-bench-card):

| Setting | What it does | Needed |
|---|---|---|
| `PSU_MAX_CURRENT=3000` | The Pi 5 skips the question to the supply, which it cannot ask through the header | Only if it complains about the supply or does not start |
| `POWER_OFF_ON_HALT=1` | After `sudo halt` it takes 0.12 W and not 1.39 W. The 5 V stay on, the 3.3 V go off | No. The rocker switches everything off |

The firmware needs no setting. The kernel calls the pins, buses and lines by the same names as on
the other models. Only the chip of the backlight has another number, and the firmware finds it by
its place in the device tree of the running Pi.

Repeat these steps of [bring-up](bring-up.md) with the first Pi 5:

| Step | What is different |
|---|---|
| [Step 5](bring-up.md#step-5-the-pi), the Pi | Whether it starts at all on a 5 V supply that rises slowly, its current at rest, and `LED_5V` at 0 V during the whole boot |
| [Step 6](bring-up.md#step-6-sensors), sensors | It pulls the bus down harder than the others. Look at the falling edge at the last expander |
| [Step 7](bring-up.md#step-7-leds), LEDs | Another chip sends their data |
| [Step 8](bring-up.md#step-8-screen-and-touch), screen and touch | The same, with stronger outputs. The backlight must go up and down with the setting |
| [`pi-fit`](bring-up.md#pi-fit) | With the heat sink on: nothing may touch the circuit board |
| [`wifi-copper`](bring-up.md#wifi-copper) and [`wifi-range`](bring-up.md#wifi-range) | Its radio is at the same corner as that of the 4 Model B |
| [`heat`](bring-up.md#heat) and [`processor-load`](bring-up.md#processor-load) | It takes the most power of all models. A lower `arm_freq` is no remedy: 1500 MHz is the lowest clock that Raspberry Pi supports on it |

## Reading the board

Each square has one Hall sensor. It pulls its output low while a magnet is near, so **low
means occupied**. Eight expanders read eight sensors each. The Pi asks them in turn;
there is no interrupt line.

Which expander and which channel reads a square is in
[`hall_banks.py`](../hardware/shared/hall_banks.py). The firmware has the same table in
[`bank.rs`](../apps/firmware/src/hardware/hall/bank.rs), and a test compares them.

**The expanders are TCA9554 at the addresses 0x20 to 0x27.** Each has one 8-bit port.

| Step | Register | Value |
|---|---|---|
| Make all pins inputs | 0x03, configuration | write 0xFF |
| Read levels as they are | 0x02, polarity | write 0x00 |
| Read the eight sensors | 0x00, input | read |

The firmware does the first two steps at the start and again after every failed read, and
reads both registers back.

**Never make an expander pin an output.** The sensors drive their outputs both high and
low, so the two would work against each other. Register 0x01 is not used.

How a reading becomes a move of a piece:

1. All eight expanders are read every 25 ms. This takes about 3 ms of bus time
   (calculated).
2. A change counts after two scans in a row agree on it.
3. An expander that does not answer makes its squares **unknown, not empty**. When it
   answers again, only real differences are reported.

The sensors themselves look for a magnet about 20 times a second, so faster scans would
find nothing more. The two values can be changed on the board:
`FIRMWARE_HALL_SCAN_INTERVAL_MS` and `FIRMWARE_HALL_STABLE_SCANS`. See
[tuning](../apps/firmware/README.md#tuning).

The only pull-ups on this bus are those of the Pi. The board adds none.

## Screen and touch

The screen is an MSP3526, a 3.5 inch touchscreen module with 320 × 480 pixels. Several factories
build it. A ribbon with 14 wires joins it to J5 on the board, pin 1 to pin 1. The order of the
pins is in [`display_connector.py`](../hardware/shared/electronics/display_connector.py).

| Part | Chip | Notes |
|---|---|---|
| Panel | ST7796S or ST7796U, the maker uses both names | Its shortest write cycle allows 15.15 MHz. The firmware asks for 9 MHz, because the ribbon has a single ground wire |
| Touch | FT6336U at address 0x38 | The firmware polls the interrupt line, then reads the position |

- The module runs from 5 V and makes its own 3.3 V. Its touch bus rests at 5 V, so the board has
  a level shifter in each of the two lines (Q10, Q11).
- The firmware sends only the rows that changed. A full picture takes about 0.3 s
  (calculated).
- Every 2 s the firmware checks the panel's settings and sends a tenth of the picture again.
  Wrong pixels after a disturbed transfer are therefore gone within 20 s.
- The screen shows a status bar and up to six rows, each about 10 mm high.
- A tap counts when the finger lifts from the same row that it touched.
- "Turn Screen" in the settings turns the picture and the touch positions for the other
  player.

**Not every 3.5 inch module with 14 pins fits.** The firmware has drivers for these two chips
only, and the MSP3525, which looks the same, has no touch panel.

## LEDs

Nothing in the firmware lights them yet; the driver is ready.

The LEDs are one chain of 64. It starts at H1, runs along the file to H8, comes back from
G8 to G1, and so on. It ends at A1.

**Current.** The firmware calculates what each frame would draw and dims a frame that is
above the limit:

| Supply | Limit of one frame |
|---|---|
| Good | 370 mA, a fully white board a fifth below brightness 3 of 31 |
| The Pi reports low voltage | 175 mA, a fully white board a tenth below brightness 1 of 31 |

The limits are in [`current.rs`](../apps/firmware/src/hardware/leds/current.rs). They
rest on the largest values in the data sheets of the LED. The full limit returns after the
warning has stayed away for a while.

**Colour order.** Each LED takes blue first, then green, then red, as the data sheet of the
ordered LED draws it (SK9822-001 Rev B/1, page 7). The SK9822-A of the same maker takes red,
blue, green. The order is therefore a setting, `FIRMWARE_LED_COLOUR_ORDER`, one for the whole
chain. The first lit LED shows whether it is right.

**Power.** The chain has power only while something is lit. The order of switching is in
[power](power.md#led-rail-switch).

## Serial console

Three plated holes beside the opening of the Pi sockets carry the console of the Pi: GND,
TX, RX. TX is what the Pi sends. The kernel writes its messages there at 115200 baud, and
the firmware its log. The image has no login, so this is the only place to read them. A Pi 5
sends its first messages, those of its bootloader, to its own small socket.

**The pads carry 3.3 V.** Use a 3.3 V serial adapter: a 5 V adapter exceeds what the Pi allows
while it runs. Do not connect the supply wire of the adapter. To read the messages, connect only
GND and TX. A resistor in the RX line limits what an adapter pushes into a board that is
switched off to a few milliamperes.

## When something fails

| What | What the firmware does |
|---|---|
| Low voltage | Lowers the LED limit and shows "Weak supply" |
| Touch | Resets the controller after growing waits and shows "Touch not working" |
| One expander | Keeps the other squares working, tries it again in every scan and shows "Sensors not working" |
| Screen or LEDs | Sets the device up again after growing waits. The rest keeps running |
| Settings cannot be stored | Keeps them in memory |
| The firmware hangs, or any part of it crashes | It ends, and systemd starts it again. With its end the LEDs go off, while the screen keeps its last picture |
| A setting has a value that is not allowed | Ends at its start, again and again. The screen stays dark |
| Linux itself hangs | The Pi's hardware watchdog resets the Pi |

The screen shows one warning at a time, the one that stands higher in this table, until the
part works again. A weak supply comes first because it can cause the other two. The warning
about the sensors gives way to news of the open menu, such as the result of an update check.

The log of the firmware names the cause. Read it at the [serial console](#serial-console).

## Wi-Fi

NetworkManager runs the radio. The firmware talks to it over D-Bus and can read the
state, scan, open a protected hotspot and join a network.

The plan for a board without a known network is a hotspot with a web page: the player
opens it on a phone, picks a network and types the password there, so the board needs no
keyboard. One radio cannot be a hotspot and a client at the same time, so the two steps
follow each other. The hotspot start, the page and the menu entries for it are not
written yet.
