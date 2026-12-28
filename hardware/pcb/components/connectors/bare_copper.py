"""What the pads without a part have in common: they belong to the board itself.

Such pads need nets, places and checks like any part, but there is nothing to buy. The
board house makes them, so they have no maker, no part number and no data sheet.
"""

from pcb.harness import Model3D, Product, Solid3D

# Outer copper of 1 oz, as in the board's data sheet: the pads stand hardly proud.
COPPER_THICKNESS_MM = 0.035
COPPER_COLOR = (0.72, 0.45, 0.20)


def bare_copper_product(key: str, name: str, size_mm: tuple[float, float]) -> Product:
    """Name a group of pads where the schematic asks for a product."""
    return Product(
        key=key,
        manufacturer="none, copper of this board",
        part_number=name,
        package="bare copper",
        body_mm=(*size_mm, COPPER_THICKNESS_MM),
        datasheet="none, copper of this board",
    )


def copper_discs(diameter_mm: float, centers_x_mm: tuple[float, ...]) -> Model3D:
    """Round pads in one row, as thin as they are."""
    return Model3D(
        tuple(
            Solid3D(
                f"Pad {index}",
                (diameter_mm, diameter_mm, COPPER_THICKNESS_MM),
                (x_mm, 0.0, COPPER_THICKNESS_MM / 2),
                COPPER_COLOR,
                "cylinder",
            )
            for index, x_mm in enumerate(centers_x_mm, 1)
        )
    )
