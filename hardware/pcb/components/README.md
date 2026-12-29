# Board components

One plainly named file per part, with its test beside it. The folders are the kinds of
part: `resistors`, `capacitors`, `connectors`, `hall_sensors`, `gpio_expanders`, `leds`,
`level_shifters`, `power` and `tvs_diodes`.

A component file fixes what is the same for every copy of the part: the product, its
solder lands, the marks printed around it and the electrical kind of each pin. The
module docstring names the maker's drawing and page that the lands come from, and every
deviation from that drawing is explained beside the number. Where the maker draws the
openings of the stencil too, the pad declares them (`paste_openings`); the paste of every
other pad covers its whole land. The reference, the purpose and the place belong to the
copy on the board.

The class takes one named connection per function and knows the pins behind it. The
USB-C socket, for example, takes `vbus`, `ground`, `shell`, `cc1` and `cc2`; the four
supply contacts, the four ground contacts and the reasons why the data contacts stay
open are its own business. Callers never write a pin map.

`PackageRouting` beside the lands holds the copper that leaves the package: escape
distances, exact paths, vias and clearances. Fine-pitch parts that need thinner tracks
than the rest of the board offer them as a rule area, for example
`DisplayConnector18Pin.escape_area()`. The harness turns all of this with the part.

## Parts on the underside

Lands are drawn as seen from the side the part is soldered on, and the harness mirrors
them for the underside. The Pi socket is the exception: the Pi fixes its holes, so they
are drawn as seen from above the board (`board_top_view`). A mirrored connector makes a
board useless, so the connector tests place each one where `shared.dimensions` puts it
and read the pads and the pin 1 mark back from the KiCad board, in board millimetres.

## Pads without a part

Test pads and the holes for a serial console are copper of the board itself. Their
definitions say `bare_copper=True`: they have nets, places and checks, but take no
solder paste, and KiCad leaves them out of its parts and position lists.

## Catalogue

`catalog.py` lists every definition, one line each. The automatic checks in
[harness/checks/](../harness/checks/README.md) compare the list with
`shared.components.BOARD_COMPONENTS` and test each footprint on both sides and in four
rotations. What is bought besides the board stands in
`shared.components.OFF_BOARD_COMPONENTS`, with the quantities in `shared/kit.py`; those
parts have no class here.

The contracts in `hardware/shared` stay the authority for products, pin names and
places. Change them first.

## Limits

Resistors and capacitors have ideal simulation models. The model of a Hall sensor drives
its output high and low, and that of an expander has inputs with pull-ups. The I2C
protocol is not modelled, and parts without a model refuse simulation. The field of the magnets
is calculated in [`piece_field.py`](../board/piece_field.py).

The tests compare footprints with drawings. They do not show that a delivered part
matches its drawing, that it solders well or that a cable mates: check those on the
first samples. [datasheet-audit.md](datasheet-audit.md) lists the documents.
