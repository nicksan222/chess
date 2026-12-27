# Final hardware design: data sheet

Numbers for the [design](2026-12-24-final-hardware-design.md). Stock and prices
were read on 2026-12-24 or, where the tables say so, on 2026-12-27. Read them again on
the day of an order.

**Coordinates** are board millimetres: origin at the centre of the playing area,
X right, Y up, Z up from the outside of the case floor, all seen from above.
White sits at −X, Black at +X, the strip is at −Y. `positions.csv` uses
PosX = x + 160 and PosY = y − 160.

**Evidence labels**: *read* = taken from a datasheet, drawing or shop page;
*calculated* = arithmetic only; *script* = checked by a throwaway script, not by
KiCad, Blender or SPICE; *bench* = still to be measured.

## 1. Parts

### On the board

| Part | Qty | Choice | LCSC | Stock: LCSC on 27 Dec, JLCPCB or LCSC on 24 Dec | Read | Marked active | Second source or substitute |
|---|---|---|---|---|---|---|---|
| Hall sensor | 64 | DRV5032FADBZR | C140921 | 139,686 | 24 Dec | yes | DigiKey 15,384. Toshiba TCS40DPR only after a magnet test |
| I²C expander | 8 | TCA9554PWR (TSSOP-16) | C477924 | 4,063 | 24 Dec | yes | DigiKey 10,051; NXP PCA9554PW,118 (C17230, 14,124). Never an "A" version: it answers at 0x38 to 0x3F, not 0x20 to 0x27 |
| LED | 64 | SK9822-A | C5378730 | 21,235 | 27 Dec | no | Single maker at LCSC. APA102C-5050 (SparkFun COM-24838) as substitute, pinout to be checked |
| LED buffer | 1 | SN74AHCT125DR | C155176 | 6,976 | 24 Dec | yes | DigiKey 4,998; Diodes 74AHCT125S14-13 |
| LED power switch | 1 | TPS2553DBVR | C55266 | 24,579 | 24 Dec | yes | Diodes AP22653W6-7 (DigiKey 109,634), only after a start-up test into 470 µF; its recommended input maximum is 5.5 V, below the highest over-voltage trip. Never TPS2552, TPS2553-1 or AP22653A |
| LED switch limit | 1 | 43 k 1 % 0603, RC0603FR-0743KL | C137719 | 409,800 | 27 Dec | DigiKey | DigiKey 85,938; UNI-ROYAL 0603WAF4302T5E (C23172, 116,600); any 43 k 1 % |
| Input eFuse | 1 | TPS259470ARPWR | C3662799 | 13,751 | 27 Dec | TI, DigiKey, both sold out | TPS259474LRPWR, same land (C2864845, 6,118; DigiKey 40,786, active); it stays off after an overload until power is cycled |
| eFuse limit | 1 | 1.30 k 1 % 0603, RC0603FR-071K3L | C125319 | 169,100 | 27 Dec | DigiKey | DigiKey 177,356; C22767 |
| Over-voltage divider, 47 k | 1 | 0.1 % 0603, RT0603BRD0747KL | C326725 | 30,488 | 24 Dec | yes | DigiKey 8,599; any 0.1 % thin film of the same value |
| Over-voltage divider, 13 k | 1 | 0.1 % 0603, RT0603BRD0713KL | C861121 | 20,920 | 27 Dec | DigiKey, sold out | any 0.1 % thin film of the same value |
| Rocker, 220 Ω 1206 | 1 | RC1206FR-07220RL | C137353 | 282,000 | 27 Dec | DigiKey | DigiKey 140,865; UNI-ROYAL 1206W4F2200T5E (C17957, 60,100); any 1 % of 0.25 W. Not 0805: a grounded lead puts 0.14 W on it |
| Rocker, 1 k 1206 | 1 | RC1206FR-071KL | C131398 | 2,617,000 | 27 Dec | DigiKey | DigiKey 442,748; UNI-ROYAL 1206W4F1001T5E (C4410, 497,800); any 1 % |
| Enable, 47 k 0603 | 1 | RC0603FR-0747KL | C105579 | 9,995,200 | 27 Dec | DigiKey, sold out | UNI-ROYAL 0603WAF4702T5E (C25819, 1,887,600); Panasonic ERJ-3EKF4702V (C278626, 22,600; DigiKey 466,288, active); any 1 % |
| Enable, 24 k 0603 | 1 | RC0603FR-0724KL | C137760 | 844,100 | 27 Dec | DigiKey | DigiKey 285,489; UNI-ROYAL 0603WAF2402T5E (C23352, 221,800); Yageo AC0603FR-0724KL (C144677, 16,500; DigiKey 58,956, active); any 1 % |
| USB-C socket | 1 | TYPE-C-31-M-12 | C165948 | 153,415 | 27 Dec | HQonline | HQonline 21,569. GCT USB4105-GF-A on the same land (DigiKey 275,480, active). Not the -060 version |
| CC resistors | 2 | 5.1 k 1 % 0603, RC0603FR-075K1L | C105580 | 4,257,600 | 27 Dec | DigiKey | DigiKey 1,104,801; UNI-ROYAL 0603WAF5101T5E (C23186, 6,327,100); any |
| Surge clamp | 1 | SMBJ20A, one-way: cathode to VBUS | C364296 | 146,010 | 27 Dec | DigiKey | DigiKey 9,000, by the reel from another seller; many makers |
| Input capacitor | 1 | 4.7 µF 25 V 0805, CL21A475KAQNNNE | C1779 | 979,820 | 27 Dec | DigiKey, sold out | TDK C2012X5R1E475K125AB (DigiKey 1,057,880, active), up to 1.45 mm high, not found at LCSC; any |
| Bulk capacitors | 2 | Rubycon 16ZLH470MEFC8X11.5, 470 µF 16 V, through-hole, underside | C109066 | 88,719 | 24 Dec | yes | DigiKey 19,539 |
| Display connector | 1 | HCTL HC-FPC-05-09-18RLTAG, 18-pin 0.5 mm, contacts both sides | C5213754 | 14,820 | 27 Dec | no | Hirose FH34SRJ-18S-0.5SH(50) (DigiKey 13,794, active). Makers number pin 1 from opposite ends: name pins by net |
| Pi socket | 1 | 2.54-2*20 female, 8.5 mm high | C2977589 | 23,970 | 27 Dec | no | Megastar C7499354 (14,374); Sullins PPPC202LFBN-RC (C3322233, 50; DigiKey 47,349, active) |
| Rocker header | 1 | JST B2B-XH-A | C158012 | 240,644 | 24 Dec | yes | DigiKey 149,127, same part |
| 100 nF 0603 | about 138 | CC0603KRX7R9BB104 | C14663 | 4,000, down from 13,601,159 on 24 Dec | 27 Dec | DigiKey | DigiKey 9,470,714; Walsin 0603B104K500CT (C314282, 1,344,000; DigiKey 4,767,218, active); any X7R 50 V. LCSC has none of Samsung CL10B104KB8NNNC (C1591) |
| 10 nF 0603 | 2 | CC0603KRX7R9BB103 | C100042 | 3,552,400 | 27 Dec | DigiKey | DigiKey 3,020,652; Fenghua 0603B103K500NT (C57112, 1,049,200), not from DigiKey, which sells another maker's part under that number; any X7R 50 V |
| 1 nF 0603 | 1 | CC0603KRX7R9BB102 | C100040 | 747,900 | 27 Dec | DigiKey | DigiKey 506,623; Samsung CL10B102KB8NNNC (C1588, only 50; DigiKey 1,060,541, active); any X7R 50 V |
| 10 µF 0805 | 6 | CL21A106KAYNNNE | C15850 | 1,999,980 | 27 Dec | DigiKey | DigiKey 61,786; any X5R 25 V |
| 1 k 0603 | recount | RC0603FR-071KL | C22548 | 7,911,900 | 27 Dec | DigiKey, sold out | UNI-ROYAL 0603WAF1001T5E (C21190, 5,571,000); Panasonic ERJ-3EKF1001V (C118155, 1,217,100; DigiKey 3,293,585, active); any |
| 10 k 0603 | recount | RC0603FR-0710KL | C98220 | 6,606,400 | 27 Dec | DigiKey | DigiKey 429,881; UNI-ROYAL 0603WAF1002T5E (C25804, 12,653,300); any |
| 100 k 0603 | recount | RC0603FR-07100KL | C14675 | 8,491,200 | 27 Dec | DigiKey, sold out | UNI-ROYAL 0603WAF1003T5E (C25803, 6,841,800); Panasonic ERJ-3EKF1003V (C189597, 234,900; DigiKey 121,344, active); any |
| 33 Ω 0603 | recount | RC0603FR-0733RL | C108661 | 2,102,800 | 27 Dec | DigiKey, sold out | UNI-ROYAL 0603WAF330JT5E (C23140, 1,337,400); any |
| 56 Ω 0603 | recount | RC0603FR-0756RL | C126360 | 90,900 | 27 Dec | DigiKey | DigiKey 96,013; UNI-ROYAL 0603WAF560JT5E (C25196, 332,200); any |
| Touch ESD array | 0 or 1 | ProTek SRV05-4-P-T7, footprint placed, fitting optional | C85364 | 174,870 | 27 Dec | HQonline | HQonline 45,480; R+O SRV05-4 on the same land (C7420376, 480,000) |

Removed: 12 switches, OLED and its connector, barrel jack, fuse, Q1, Q2, U75 and
their parts, the VH and SH wire harness, bought test points.

### Off the board

| Part | Qty | Choice | Seen in stock | Read | Marked active |
|---|---|---|---|---|---|
| Computer | 1 | Raspberry Pi 3 Model B (SC0022), $35 | DigiKey 9,004; PiShop.us 533; Adafruit; The Pi Hut; BerryBase; Welectron; Kubii; Vilros | 24 Dec | yes |
| Computer, substitutes | | 4B 1 to 4 GB, 3B+, Zero 2 WH, 3A+ | 4B 2 GB: DigiKey 9,778. 3A+: none found | 24 Dec | |
| Touchscreen | 1 + spare | Waveshare SKU 29318, $18.99 to $24.95 | Waveshare, no number; PiShop.us 40; Little Bird 24 at its supplier. PiShop.ca is down to 2 | 27 Dec | no |
| Touchscreen, substitute | | DFRobot DFR0669, $25.90, with a 120 mm cable JS05A-18P-120-4-8 (C5371216, 1,250). Its pin 12 (touch reset) is not connected | DigiKey 34 | 27 Dec | DigiKey |
| Display cable | 1 | 18-pin 0.5 mm, 50 mm, same-side contacts, JS05A-18P-050-4-8 (C2857498) | LCSC 2,130. Würth 687618050002 (DigiKey 20, active). Molex 0151660185, 51 mm (DigiKey 1,022, active; confirm 18 same-side contacts). JS05A contacts are tin plated and Hirose recommends gold: check the sample | 27 Dec | no |
| Supply | 1 | Raspberry Pi 15 W USB-C (SC0218), $8.80 | PiShop.us 1,710; Adafruit, no number | 27 Dec | DigiKey, which does not stock it |
| Supply, also approved | | Raspberry Pi 27 W (SC1158), $12 | DigiKey 7,683; PiShop.us 1,867 | 24 Dec | yes |
| Rocker | 1 | E-Switch RA11131121 | DigiKey 32,080, marked active. Two parts-search sites call it obsolete | 24 Dec | DigiKey |
| Rocker lead | 1 | Adafruit 3835, ready made, 212 mm | Adafruit, bag of 10 pairs, no number; Little Bird 96 at its supplier; DigiKey 1 | 27 Dec | DigiKey |
| Pi spacers | 4 | M2.5 × 11 mm, Harwin R25-1001102, plus 8 screws M2.5 × 6 | DigiKey 4,249 | 24 Dec | yes |
| PCB screws | 20 | M3 × 8 socket head ISO 4762 A2, with 9 mm washers DIN 9021 | not checked, standard hardware | | |
| Plate and hatch screws | 14 | M3 × 8 button head ISO 7380-1 A2 | not checked, standard hardware | | |
| Inserts | 34 | brass M3 × 5.7, 4.0 mm hole | 3DJake 402; ruthex, the maker, no number; CNC Kitchen, second brand | 27 Dec | no |
| Screen screws | 4 | M2.5 × 20 ISO 4762, washers, DIN 988 3 × 6 shims | not checked, standard hardware | | |
| Feet | 14 | 3M SJ-5003 | DigiKey 139,440 | 24 Dec | yes |
| Diffusers | 64 | self-adhesive thin white diffusion film, 6 × 6 mm squares | the named brand was hard to buy, so specify by type | | |
| microSD | 1 | genuine 32 GB or larger, Class 10, endurance grade | specify by type | | |
| Magnets | 32 + spares | 10 × 2 mm neodymium disc, N35 to N42 | supermagnete 506,750; first4magnets F670, N42, no number | 27 Dec | no |

## 2. Header pins

| Pin | GPIO | Net | External part |
|---|---|---|---|
| 1, 17 | | 3V3 | |
| 2, 4 | | +5V | |
| 6, 9, 14, 20, 25, 30, 34, 39 | | GND | |
| 3, 5 | 2, 3 | I2C_SDA, I2C_SCL (sensors only) | none, the Pi has 1.8 k |
| 7 | 4 | TOUCH_INT_N | the Pi's internal pull-up |
| 8, 10 | 14, 15 | UART_TX, UART_RX | three pads |
| 11 | 17 | TOUCH_RST_N | none, the module has 4.7 k up |
| 12 | 18 | no net, taken by SPI1 | |
| 13 | 27 | LCD_RST_N | none, the module has 4.7 k up |
| 16, 18 | 23, 24 | TOUCH_SDA, TOUCH_SCL | 10 k to 3V3 each |
| 19, 23 | 10, 11 | LCD_MOSI, LCD_SCLK | 56 Ω at the Pi |
| 21 | 9 | LCD_MISO | |
| 22 | 25 | LCD_DC | |
| 24 | 8 | LCD_CS_N | |
| 33 | 13 | LCD_BL_PWM | 1 k to GND |
| 35 | 19 | no net, taken by SPI1 | |
| 36 | 16 | LED_FAULT_N | 10 k to 3V3 |
| 37 | 26 | LED_EN | 1 k in series, 47 k to GND |
| 38, 40 | 20, 21 | LED data, LED clock | 33 Ω at the Pi |
| 27, 28 | 0, 1 | never connect | |
| 15, 26, 29, 31, 32 | 22, 7, 5, 6, 12 | spare | |

No pull-downs on the two reset lines: against the module's 4.7 k they give 2.24 V,
which is not a reset.

**Display cable, by net, 1 to 18:** VCC (3.3 V), BL, GND, SCLK, MOSI, MISO, DC,
LCD_RST, LCD_CS, SD_CS, –, TP_RST, TP_SCL, TP_SDA, TP_INT, –, –, –.

## 3. Power

**Chain.** USB-C (5.1 k on each CC pin) → SMBJ20A, 4.7 µF, 100 nF → eFuse → `+5V` →
Pi pins 2 and 4, and the LED switch → `LED_5V` → LEDs and LED buffer. 3.3 V for the
screen, sensors and expanders comes from the Pi.

- The USB-C shell connects to GND.
- eFuse: limit 1.30 k; 10 nF on dVdt; 1 nF on ITIMER; over-voltage divider 47 k / 13 k
  with 10 nF. Pin 3 open. Pin 4 only to a 100 k pull-up to 3V3 and a pad; never on the
  over-voltage node.
- Enable: VBUS → 220 Ω → rocker → node with 1 k to GND → 47 k → EN, with 24 k and
  100 nF to GND. Keep the 47 k, 24 k and 100 nF next to the eFuse.
- LED switch: limit 43 k, active-high enable. Firmware ignores FAULT for 20 ms after
  switching on.
- LED buffer runs from `LED_5V`. Used enables to GND, unused enables to `LED_5V`,
  unused inputs to GND, 10 k pull-downs and 56 Ω in series on both outputs.
- 470 µF on `+5V` and 470 µF on `LED_5V`.

**Limits** (calculated)

| Quantity | Value |
|---|---|
| LED frame current, all white | 1/31: 0.175 A. 2/31: 0.287 A. **3/31: 0.398 A.** Full: 3.52 A |
| eFuse limit | 2.26 / 2.57 / 2.82 A (min / typical / max) |
| LED switch limit | 0.547 / 0.607 / 0.676 A |
| Shorted LEDs plus a 3B at peak | 2.17 A, below the eFuse minimum |
| Over-voltage trip / restart | 5.445 to 5.660 V / 4.952 to 5.166 V |
| Rocker on / off threshold | 4.20 to 4.51 V / 3.82 to 4.11 V |
| Start-up current into `+5V` | 0.03 to 0.23 A, 0.10 A typical |

**Voltages at the Pi / farthest LED** with 0.398 A of LEDs (calculated)

| Supply case | Pi held to 0.75 A | 3B typical, 0.40 A | 3B peak, 1.34 A, no limit | 4B peak, 1.25 A, no limit |
|---|---|---|---|---|
| 5.10 V nominal, cable loss | 4.890 / 4.859 | 4.950 / 4.908 | 4.790 / 4.775 | 4.805 / 4.788 |
| 4.845 V at the plug | 4.723 / 4.692 | 4.759 / 4.718 | 4.663 / 4.649 | 4.672 / 4.655 |
| 4.845 V, cable loss on top | 4.635 / 4.604 | 4.695 / 4.653 | 4.535 / 4.520 | 4.550 / 4.533 |
| 4.743 V, cable loss on top | 4.533 / 4.502 | 4.593 / 4.551 | 4.433 / 4.418 | 4.448 / 4.431 |
| Same, 27 W supply | 4.566 / 4.534 | 4.617 / 4.575 | 4.480 / 4.465 | 4.493 / 4.476 |

Floors: 4.63 V Pi warning, 4.5 V LED buffer. Starting processor limits, to be confirmed on
the prototype: `[pi3] arm_freq=800`, `[pi4] arm_freq=1000`. When the Pi reports low voltage,
drop the LEDs to 0.175 A and show "weak supply".

**Open high-side risk.** An official supply at +5 % gives about 5.33 V at dark LEDs. Their
recommended maximum is 5.3 V and their limit 5.5 V. The over-voltage trip does not close this gap:
at its highest, 5.660 V, it is above the LEDs' limit. At its lowest, 5.445 V, it is just below
the 5.46 V that a supply at +5 % with a further 2 % would give, so the board could switch off.
Measure a real supply first.

## 4. PCB

- 320 × 400 × 1.6 mm, x −160..160, y −240..160, z 21.4..23.0. ENIG finish, green solder mask.
- Six layers, JLC06161H-7628, 1 oz outside, 0.5 oz inside: F.Cu signals; In1 GND; In2 power;
  In3 3V3; In4 GND; B.Cu signals.
- In2 is split at y = −145 with a 0.5 mm gap: `+5V` below, `LED_5V` above. The LED switch
  reaches `LED_5V` through a top pour at x −109..−96.6, with vias above y −144.2. A second top
  pour carries `+5V` behind the openings and beside the Pi: x −94..138, y −162..−146, and
  x 107..138 down to y −202.
- Planes keep 0.30 mm to other nets and are at least 0.20 mm wide. That leaves the webs of
  0.24 mm between the pins of the Pi's header. KiCad's own least width, 0.25 mm, cuts them.
- Strip rules: 0.20 mm track and gap, 0.6/0.3 mm via. At the display connector 0.15 mm
  track and gap, 0.5 mm via. The current rules elsewhere stay, except at the eight TSSOP-16
  expanders. Their pads are 0.20 mm apart, so they need a local rule like the eFuse's (0.16 mm
  gap, 0.20 mm track).
- One ground via within about 2 mm of every layer change on the display clock and the LED clock.
- Openings: screen x −46..41, y −229.1..−170.9; Pi sockets x 66..91, y −235..−180; corner
  radius 1.5 mm. Copper at least 0.5 mm from any edge.
- No copper on any layer in two antenna areas: x 143..160, y −229..−212 (full-size Pi) and
  x 116..139, y −214..−203 (Zero 2).
- Parts at least 2.5 mm from the board edge, except the USB-C socket, whose 0.3 mm overhang is
  intended. Edge rails go on the two 400 mm sides. State both on the order.
- The board goes to eight layers if, after one placement revision, any of these fails in KiCad:
  0 rule errors and 0 unrouted; `+5V` drop from eFuse to Pi at most 50 mV at 2.82 A; I²C rise
  time at most 500 ns; no ground gap under the display or LED clock.
- **Decision: six layers.** None of the four fails, see "Routed board" below.

**Holes**

| What | Where |
|---|---|
| 20 screws, 4.2 mm hole. No tracks, vias or ground fill on top within 5.5 mm: a steel washer can sit off centre | grid x, y = ±40, ±120; strip (−144, −200), (−62, −196), (58, −215), (110, −170) |
| 6 Pi spacer holes (4 used), 2.7 mm | x 94 and 152; y −232 (all), −209 (Zero), −183 (others) |

**Underside**

| Part | Centre |
|---|---|
| USB-C | x −75, front edge |
| Rocker header | (−131, −215) |
| 470 µF `+5V`, `LED_5V` | (−88, −212), (−104, −182) |
| Display connector | body x 52..57, y −205.45..−194.55, mouth facing −X |
| Pi socket | (123, −232). Pin n: x = 147.13 − 2.54 × ((n − 1) div 2); odd pins y −230.73, even pins y −233.27 |

**Top**

| Part | Centre |
|---|---|
| Surge clamp, eFuse | (−75, −227.5), (−75, −220) |
| Input capacitors 4.7 µF, 100 nF | (−80, −221), (−82.5, −221) |
| Output capacitors 10 µF | x −70, −67.5, −65 at y −221 |
| OVLO 47 k, 13 k, OVLO capacitor, ITIMER, limit, dVdt | x −81 to −69 in steps of 2.4, y −216 |
| EN 47 k, 24 k, 100 nF, FLT 100 k | x −81 to −73.8 in steps of 2.4, y −212.5 |
| CC resistors | (−84, −229), (−66, −229) |
| Rocker 220 Ω, 1 k | (−124, −218), (−124, −214.8) |
| LED switch, its capacitors, limit | (−104, −172), (−108.5, −172) and (−99.5, −172), (−104, −176) |
| LED enable 1 k, 47 k, FAULT 10 k | x −113.5, y −169.5, −172, −174.5 |
| LED buffer, capacitor | (−127, −172), (−120.5, −172) |
| 56 Ω clock, data; 10 k clock, data | (−133.5, −170.5), (−133.5, −173.5); (−133.5, −167.5), (−133.5, −176.5) |
| Display 10 µF, 100 nF, backlight 1 k | (51.5, −209.5), (49, −209.5), (53, −191.5) |
| Touch 10 k | (53, −189), (53, −186.5) |
| 56 Ω display clock, data, both upright | (119.19, −226), (124.27, −226) |
| 33 Ω LED clock, data, both upright | (98.87, −236.35), (101.41, −236.35) |
| UART pads, plated holes: GND, TX, RX | x 70, 72.54, 75.08 at y −167 |
| Alignment marks, both sides | (−155, −233), (155, −170), (−155, 155) |

**Tracks.** The [track plan](2026-12-24-final-hardware-strip-tracks.csv) has 105 tracks and
44 vias for the strip signals, with the display connector's pin 1 at y −204.25. The reversed
pin order passes the same check with only the last leg of each display track moved.

**Routed board** (calculated from the routed KiCad board; nothing here was measured)

| What | Result | Limit |
|---|---|---|
| KiCad rule check, whole board | 0 errors, 0 open connections | 0, 0 |
| `+5V`, eFuse to Pi pins 2 and 4, 2.82 A | 32.6 mV | 33.8 mV, used in section 3 |
| Ground, Pi to USB-C socket, 2.82 A | 11.8 mV | 12.4 mV, used in section 3 |
| VBUS, USB-C socket to eFuse, 2.82 A | 9.6 mV | 10.2 mV, used in section 3 |
| `LED_5V` to the farthest LED and back, 0.398 A | 3.1 mV | 3.6 mV, used in section 3 |
| 3V3, Pi pin 1 to the farthest part, 0.15 A | 1.5 mV | 10 mV |
| I²C rise time, SDA / SCL, 1.8 k + 5 % | 285 / 287 ns | 500 ns |
| Touch bus rise time, SDA / SCL, 10 k | 469 / 465 ns | 1000 ns at 100 kHz |
| Gap inside a plane's own copper | none below 0.15 mm | 0.15 mm |
| Ground beside the display and LED clocks, 69 nets | no gap | 2 mm |
| Ground via beside each of their layer changes | at every one | within 2 mm |
| Ground beside all other signals, 163 nets | no slot across them | 3 mm |

Copper at 60 °C, 1 oz outside and 0.5 oz inside, in cells of 0.5 mm. Cells of 0.25 mm change the
`+5V` result by less than 1 % and that of ground by 2 %, without another verdict. Rise times count
9.5 pF for each pad (TCA9554 maximum) and leave out the touch module and its cable. The 5 %
tolerance of the Pi's pull-ups is assumed.

**What the shop makes** (JLCPCB's page of PCB capabilities, multilayer with 1 oz outside, read on
2026-12-27: read it again before an order)

| Feature | Finest on this board | Shop's limit |
|---|---|---|
| Track / gap | 0.15 / 0.15 mm, only at the display connector | 0.09 / 0.09 mm |
| Via hole / via | 0.3 / 0.5 mm, only at the display connector | 0.15 / 0.25 mm |
| Via hole to other copper | rule 0.25 mm | 0.20 mm |
| Ring around the hole of a part | 0.20 mm, legs of the USB-C shell | 0.15 mm, 0.20 mm advised |
| Hole of a part to other copper | over 0.30 mm | 0.28 mm to a track, 0.30 mm inside |
| Hole of a part to the next one | over 0.45 mm | 0.45 mm |
| Plated slot, unplated hole | 0.6 mm, 0.6 mm | 0.35 mm, 0.50 mm |
| Copper to a routed edge | 0.5 mm | 0.2 mm |
| Print: height, line | 1.0 mm, 0.15 mm | 1.0 mm, 0.15 mm |
| Print to a mask opening | over 0.15 mm | 0.15 mm |
| Solder mask between two openings | 0.10 mm at the USB-C socket and the display connector | 0.10 mm green, 0.13 mm black or white |
| Board of six layers | 320 × 400 mm | 586 × 656 mm |

## 5. Case

- 346 × 426 × 30 mm. Wall 13 mm, floor 3 mm, PCB pocket 0.7 mm per side, ledge 2.5 mm.
- Plate 339.6 × 419.6 × 3 mm at z 27..30, 0.9 mm gap per side, rim 2.3 mm.
- Glass front z 29.9. Plate opening 93.64 × 62.20 mm, corner radius 6.6 mm, centre (0, −200).
- Colours: dark body; light top skin from z 29.6 to 30.0; the 32 dark squares are recessed 0.4 mm.
- Plate thinned by 1.0 mm from below at x 65.4..91.9, y −235.5..−179.1. The Pi sockets reach
  z 26.36, so 1.64 mm stays free.
- Screen posts: x −39.615 and 34.225, y −222.785 and −177.215; 8.5 mm outside, top z 18.6, 1.0 mm
  of shims, M2.5 × 20 from below. Through hole 3.4 mm, widened from below to 6.6 mm for 3.2 mm, which
  gives 3.1 mm of thread. Keep x 32..52, y −204.8..−195.2, z 7..21 empty: the slack of the display
  cable hangs there. The module's 18-pin slot faces +X.
- PCB bosses 7.6 mm outside; insert holes 4.0 × 8.0 mm. The PCB screw heads end at z 26.8, 0.2 mm
  under the plate, and support its middle.
- 12 plate screws: x 0 and ±164.4 with y −244.4, −40, 164.4 (none at (0, −40)), plus x ±164.4 with
  y −142 and 62. Slot 3.4 × 5.0, recess
  6.2 × 7.8 × 1.7 mm, so the 1.65 mm heads sit just below the surface. 1.3 mm of plate stays
  under each head.
- USB-C opening 15 × 9.5 mm at x −82.5..−67.5, z 14.95..24.45. Rocker at x −110, z 11, opening
  19.6 × 13.2 mm. Both in the −Y wall. The rocker snaps into a 1.6 mm panel: inside pocket
  x −122.3..−97.7, z 3.0..18.9.
- Card hatch in the floor: opening x 141..170.5, y −229.5..−200.5; flat cover 2.0 mm thick outside the floor, x 138..171.5,
  y −237..−193; screws (165.2, −234) and (165.2, −196). Card pocket in the +X wall to x 170.5,
  y −229.5..−200.5, z 3.0..13.5. Ledge cut away at x 157.5..160.7, y −230..−200, z 13.5..21.4, so a
  card tip cannot catch.
- Six floor vents 40 × 3 mm, x 96..136, from y −230 every 8 mm. Outlet slots in the −Y wall at
  x 48..66 and x 150..157, z 6..18. None at x 97.4..148.7: the 40-pin socket stands 3 mm inside
  the wall there and blocks the air. Whether this cools enough is a prototype measurement.
- 14 feet: x 0 and ±161 with y −244, −40, 164 (none at (0, −40)), (±40, ±40), and (±20, −200) under
  the screen.
- Two finger notches in the rim, 15 mm wide, x ±40 on the −Y side, y −253..−248, down to z 25.
- LED pockets 1.0 mm deep. Grooves 1.0 × 1.0 mm. Thinnest skin under the squares 1.6 mm.
- Large parts get their own clearance setting. `FDM_MAX_FIT_CLEARANCE_MM` stays for small parts.
  The print volume guard becomes 600 × 500 × 500 mm.
- Service tolerance assumed: ±0.2 % (PCBWay). A ±0.4 % service needs larger gaps and holes.
  Flatness asked for on the order: 1 mm over the full length of case and plate, confirmed in writing.

**Assembly order**

1. Inserts, rocker and feet into the case. 64 diffusers onto the underside of the plate.
2. Cable, spacers and Pi onto the PCB, **without the microSD card**.
3. Rocker lead, PCB into the case, 20 screws.
4. Shims on the four posts, each held with a dab of glue. Screen on top, cable in. Keep the case
   level with its front edge about 100 mm over the bench edge, and start the four screws from below.
5. Plate and 12 screws. Centre and level the glass, then tighten the four screws.
6. Card in through the hatch, then the hatch cover.

For service: card out first, always.

## 6. Chess orientation

New rank = old file number. New file = H for old rank 1 through A for old rank 8. Corners:
A1→H1, H1→H8, H8→A8, A8→A1. Every physical square changes colour. No copper changes.

| Expander | P0 to P7 |
|---|---|
| 0x20 | H1 H2 G1 G2 H3 H4 G3 G4 |
| 0x21 | H5 H6 G5 G6 H7 H8 G7 G8 |
| 0x22 | F1 F2 E1 E2 F3 F4 E3 E4 |
| 0x23 | F5 F6 E5 E6 F7 F8 E7 E8 |
| 0x24 | D1 D2 C1 C2 D3 D4 C3 C4 |
| 0x25 | D5 D6 C5 C6 D7 D8 C7 C8 |
| 0x26 | B1 B2 A1 A2 B3 B4 A3 A4 |
| 0x27 | B5 B6 A5 A6 B7 B8 A7 A8 |

The LED chain becomes H1–H8, G8–G1, F1–F8 and so on, ending at A1.

**Trap:** `hardware/pcb/board/board.py:973` turns each LED by its rank. Rank will run along X, so
the rule must use the physical row, or the LEDs on half the board are rotated.

Files with square names: `hardware/shared/{squares,hall_banks,wiring}.py` and their tests,
`hardware/pcb/board/{board,wiring}.py`, `hardware/cad/board/tests/dimensions_test.py`,
`apps/firmware/src/hardware/hall/bank.rs`, `docs/{host,hardware}.md`, and the PCB and CAD READMEs.
The tests in `apps/firmware/src/hardware/hall/{change,monitor,scanner}.rs` also depend on which
squares share an expander: use H1 and G4 in `change.rs`, H2 in `monitor.rs`; in `scanner.rs` expect H8
before A1 and use H5, H6, H7 for the failed expander.

## 7. Image and boot settings

- One image, machine `raspberrypi-armv8`, `DEFAULTTUNE = "cortexa53-nocrypto"`,
  `VC4DTBO = "vc4-kms-v3d"`, UART on.
- Move the Raspberry Pi layer to a commit whose boot files date from 17 May 2026 or later (for
  example `dff320e`). Newer 4B boards need them.
- Install by name, so a missing package fails the build: the I²C, SPI, spidev, PWM, i2c-gpio and
  Wi-Fi kernel modules, and the Wi-Fi firmware for all five models. Ship the `spi0-1cs`,
  `spi1-1cs` and `pwm` overlay files.
- Boot lines, in this order:

```text
dtoverlay=
dtparam=strict_gpiod
force_eeprom_read=0
dtoverlay=spi0-1cs
dtoverlay=spi1-1cs
dtoverlay=pwm,pin=13,func=4
dtoverlay=i2c-gpio,bus=7,i2c_gpio_sda=23,i2c_gpio_scl=24
dtoverlay=
dtparam=audio=off
gpio=23,24=pu
```

- Bus 7, because the 4B already uses the names of buses 3 to 6. `strict_gpiod` releases the pins
  when the firmware stops, so the LEDs go off.
- Devices: `/dev/spidev0.0` screen, `/dev/spidev1.0` LEDs, `/dev/i2c-1` sensors, `/dev/i2c-7` touch.
- Display clock 15 MHz requested; the chip's limit is 15.15 MHz. A full redraw takes 167 to
  177 ms, two menu rows about 50 ms.
- Touch chip at 0x38 (FT6336U) or 0x5D / 0x14 (GT911 on the substitute). Reset low for at least 5 ms, then
  wait 300 ms.
- `firmware.service`: add `WatchdogSec`, `StartLimitIntervalSec=0` and `Restart=always`. Enable the
  Pi's hardware watchdog.
- `crates/menu` gains one method that activates a row by its index. The crate stays unaware of screens.
- Expander pins that read sensors must always stay inputs: the new sensors drive their
  output both high and low.

## 8. Generator gaps to close

| Needed | Today |
|---|---|
| Openings in the board | rectangle only (`hardware/pcb/harness/base/pcbnew/outline.py`) |
| Copper on part of a layer | planes always fill the board (`.../render/layout.py`) |
| Tracks from bottom-side pads | the router assumes the top (`.../routing/copper.py`) |
| Explicit declared tracks and per-area rules | not available |
| Alignment marks, visible names, pin-1 marks, back text, revision | not available or hidden layer |
| Declared layer stack, copper and finish | only layer count and thickness are set |
| Pin roles, so electrical checks mean something | every pin is "unspecified"; 1,251 findings are written and never checked |
| Slotted and unplated holes, pads without paste | not available |
| No-copper areas | not available |
| Clearance check on escape vias | missing |

## 9. What was checked, and what was not

**Checked by script or calculation**

- Collisions: 1,451 to 1,466 checks for each of the five Pi models, none failed. An earlier version
  of the script caught 11 of 11 deliberate faults. It does not check the card against the case, in
  place or while the board is lowered, nor the card pocket, ledge cut, wall slots or finger notches.
  A reviewer checked those separately and found them clear.
- Strip tracks: 19,087 clearance checks against each other and 38,606 against parts, none failed. Each
  of the 23 planned nets is one unbroken path.
- Six layers: 223 of 223 signals connected in a trial with the repo's router and a stand-in for
  KiCad, using the old power parts. Only 2 of 20 runs managed it, both with the display connector left
  of the screen opening. All ten runs with it on the right left 5 to 12 signals open, always in the
  strip. The trial came before the 5.5 mm screw clearance: at the 16 screws under the squares, 20 of
  its tracks pass 3.85 to 5.25 mm from the hole centre and must move.
- `+5V` drop with both antenna areas: 32.5 mV at 2.82 A in a simplified copper calculation.
- Voltages: recalculated for five supply cases and two Pi models.
- Stock: a second reviewer re-read most lines on 2026-12-24.

**Not done**

- KiCad rule and electrical checks, SPICE, Blender, a Yocto build and the repo's own checks: those tools are
  not in the workspace where this was written.
- Any measurement on a real part.
- A price from JLCPCB. PCBWay's calculator showed $498 for five bare six-layer
  boards of this size with ENIG, and $630 with eight layers. No copy
  of the page was kept, so read both again before an order.
