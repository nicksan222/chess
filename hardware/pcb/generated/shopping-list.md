# Shopping list for the parts off the board

Quantities are for one board. The assembler buys the parts on the board from `assembly-bom.csv`; they are not repeated here. Not on this list either: the three printed parts, a little glue for the shims and the magnets, and the tools. See docs/fabrication.md and docs/assembly.md.

The shop pages were read on 2026-12-24. Read them again on the day of the order, and make the check that a substitute asks for before you buy it.

| Name | Part | Per board | Sold as | Shop and order code | Substitute | Note |
|---|---|---|---|---|---|---|
| `RASPBERRY_PI` | Raspberry Pi 3 Model B, 1 GB (Raspberry Pi Ltd, SC0022) | 1 | each | DigiKey 2648-SC0022-ND<br>PiShop.us Pi3B | Raspberry Pi 4 Model B, 1 to 4 GB (2 GB: DigiKey SC0193(13), 9,778)<br>Raspberry Pi 3 Model B+<br>Raspberry Pi Zero 2 WH<br>Raspberry Pi 3 Model A+ (none found in stock) |  |
| `MICRO_SD` | 32 GB or larger Class 10 high-endurance microSD card (SanDisk or any genuine maker, SDSQQNR-032G-GN6IA) | 1 | each | any shop | Samsung PRO Endurance 64 GB |  |
| `POWER_SUPPLY` | 5.1 V 3 A USB-C power supply (Raspberry Pi Ltd, SC0218) | 1 | each | PiShop.us 1663<br>Adafruit 4298 | Raspberry Pi 27 W supply, see `POWER_SUPPLY_27W`<br>the same supply with another mains plug has another number |  |
| `POWER_SUPPLY_27W` | 5.1 V 5 A USB-C power supply (Raspberry Pi Ltd, SC1158) | 1 | each | DigiKey 2648-SC1158-ND<br>PiShop.us 1795-1 |  | Buy instead of `POWER_SUPPLY`, not as well. |
| `TOUCHSCREEN` | 3.5 in 320x480 IPS capacitive touch module, ST7796S + FT6336U, 18-pin FPC (Waveshare, 29318) | 1 | each | PiShop.us 1850-1<br>Waveshare 29318<br>Little Bird Electronics WS-29318 | DFRobot DFR0669 (DigiKey 1738-DFR0669-ND, 34), marked active: do not buy it yet. It needs the 120 mm cable, a printed adapter frame and ring, and its own display and touch drivers, and only the cable exists | Buy one spare. |
| `DISPLAY_CABLE` | 18-pin 0.5 mm FFC, 50 mm, same-side contacts (JUSHUO, JS05A-18P-050-4-8) | 1 | each | LCSC C2857498 | Wurth 687618050002 (DigiKey 732-3563-ND, 20), marked active<br>Molex 0151660185 (DigiKey WM11332-ND, 1,022), marked active, 51 mm, only after 18 same-side contacts are confirmed<br>JS05A-18P-120-4-8 (C5371216), 120 mm, for the DFR0669 screen |  |
| `POWER_SWITCH` | Panel snap-in SPST rocker switch, 0.187 in quick-connect tabs, marked (E-Switch, RA11131121) | 1 | each | DigiKey EG5617-ND | E-Switch RA11131100, the same body without the marking |  |
| `ROCKER_LEAD` | Quick-connect wire pair 0.187 in to JST XH 2-pin, 212 mm (Adafruit, 3835) | 1 | bag of 10 pairs | Adafruit 3835<br>Little Bird Electronics AF-3835 | two wires soldered to the rocker tabs |  |
| `PI_SPACER` | M2.5 female-female hex spacer, 11 mm, brass (Harwin, R25-1001102) | 4 | each | DigiKey R25-1001102-ND | any M2.5 x 11 mm female-female spacer of at most 5.0 mm across flats |  |
| `PI_SPACER_SCREW` | M2.5 x 6 pan head screw, A2 stainless (any maker, to the standard, ISO 7045 M2.5x6 A2) | 8 | each | any shop |  |  |
| `PCB_SCREW` | M3 x 8 socket head cap screw, A2 stainless (any maker, to the standard, ISO 4762 M3x8 A2) | 20 | each | any shop |  |  |
| `PCB_WASHER` | M3 wide washer 9 x 0.8 mm, A2 stainless (any maker, to the standard, DIN 9021 M3 A2) | 20 | each | any shop |  |  |
| `PLATE_SCREW` | M3 x 8 button head screw, A2 stainless (any maker, to the standard, ISO 7380-1 M3x8 A2) | 14 | each | any shop |  |  |
| `THREADED_INSERT` | M3 x 5.7 brass heat-set threaded insert (ruthex, GE-M3x57-001) | 34 | bag of 100 | 3DJake RUT-GE-M3x57-001<br>ruthex GE-M3x57-001 | CNC Kitchen M3 x 5.7 (TC-M3x5.7) |  |
| `SCREEN_SCREW` | M2.5 x 20 socket head cap screw, A2 stainless (any maker, to the standard, ISO 4762 M2.5x20 A2) | 4 | each | any shop |  |  |
| `SCREEN_WASHER` | M2.5 flat washer 6 x 0.5 mm, A2 stainless (any maker, to the standard, ISO 7089 M2.5 A2) | 4 | each | any shop |  |  |
| `SCREEN_SHIM` | Shim ring 3 x 6 mm, 0.1, 0.2 and 0.5 mm thick (any maker, to the standard, DIN 988 3x6) | 16 | each | any shop |  | Each post takes one of 0.5 mm, two of 0.2 mm and one of 0.1 mm. Buy extra: the glass height is set with them. |
| `RUBBER_FOOT` | Self-adhesive rubber foot 11.18 x 5.0 mm, black (3M, SJ-5003 (BLACK)) | 14 | each | DigiKey SJ5003-0-ND | any 11 x 5 mm self-adhesive rubber foot |  |
| `LED_DIFFUSER` | Thin self-adhesive white diffusion film, cut to 6 x 6 mm (any maker, white diffusion film, self-adhesive) | 64 | sheet | any shop | Rosco Cinegel 3026 with thin double-sided tape<br>LEE 216 |  |
| `PIECE_MAGNET` | Neodymium disc 10 x 2 mm, axial, nickel plated, N42 (supermagnete, S-10-02-N) | 32 | each | supermagnete S-10-02-N | first4magnets F670: 10 x 2 mm, N42, nickel plated, poles on the flat faces<br>any 10 x 2 mm axial neodymium disc, N35 to N42 | Buy a few spares. |
