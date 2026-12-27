# Assembly files

- `assembly-bom.csv`: the parts on the board, one row per product with its LCSC code.
- `positions.csv`: where each part goes, for both sides, as JLCPCB counts it. Mid X and
  Mid Y are the middle of the pads, in millimetres from the origin of the Gerber files.
  Rotation counts counterclockwise as seen from above the component, so an underside part
  is read from below. It starts from JLCPCB's own drawing of the part, so it can differ
  from the angle in KiCad by quarter turns.
- `shopping-list.md`: everything that is not soldered to the board.

## Look at the placement preview before an order

Look at both sides. Every part must lie on its pads, with pin 1 at the printed dot and the
plus leg at the printed plus sign. Compare the marks and not only the pads: many chips,
LEDs, diodes and capacitors still fit their pads after half a turn. `docs/fabrication.md`
says how each underside part must lie.

- All parts of one kind lie turned: JLCPCB has changed its drawing, or the order names a
  substitute with another one. Read the drawing, correct `library_turn` in the part's file
  in `hardware/shared/components/`, and generate again.
- All underside parts lie turned or mirrored: JLCPCB reads them from another side than
  `positions.csv` assumes. It does not document the side, so ask JLCPCB before you change
  anything.
