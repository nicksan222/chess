# Assembly files

For the people at PCBWay who solder the board, and for the owner who checks their photos.

- `assembly-bom.csv`: the parts of one board, one row per product. The notes name the shops'
  codes, the substitutes and what a part needs. Ask before you fit a substitute.
- `positions.csv`: where every part goes, in millimetres and degrees, for both sides. Parts
  with legs in holes are listed too.
- `assembly-top.pdf` and `assembly-bottom.pdf`: the name and the place of every part, one
  page for each side. Enlarge them on the screen. The underside is drawn as seen from below.
  A1 to H8 beside the sensors are names of chess squares, not of parts.
- `loose-parts.csv`: everything else to buy for one product, in the same columns.

## How the positions count

- **Mid X and Mid Y** are the middle of the pads. They count from the origin of the Gerber
  files, the upper left corner of the board, so Y is negative. X is not mirrored for the
  underside.
  The middle of the body of J6 lies 1.31 mm further down than Mid.
- **Rotation** is the angle that KiCad writes, for both sides: counterclockwise as seen from
  above the board. On the underside, 0 is the part as drawn from above, mirrored so that its
  upper edge becomes its lower edge; left stays left.
  Example: C1 has 180.00, and its plus leg is at X 73.75, Y -372.00.
- **0 degrees** is how this project draws a part. Your library may draw it another way, so
  compare the printed marks before you solder.

## Compare the marks before you solder

A printed dot is at pin 1, on a diode at the cathode. A printed plus sign is at the plus leg
of a capacitor. Compare these marks and not only the pads: many chips, LEDs, diodes and
capacitors still fit their pads after half a turn, and then they fail or burst.

Please solder one board first and send photos of both its sides. Solder the others after the
owner has agreed. The owner compares the marks in the photos with the two drawings.
`board-3d-top.png` and `board-3d-bottom.png` show what a soldered board looks like,
`board-top.svg` and `board-bottom.svg` the copper, the print and the names.
