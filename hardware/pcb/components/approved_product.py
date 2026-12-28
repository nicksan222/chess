"""Turn the shared record of an approved part into a component's product."""

from pcb.harness import Product
from shared.components import ComponentSpec


def approved_product(spec: ComponentSpec, *, length_along_y: bool = False) -> Product:
    """Name the purchased part and give its body as its land pattern sees it.

    The shared record lists the body as length, width and height, and most parts lie
    with their length along X. A package drawn with its pin rows left and right stands
    upright instead, so ``length_along_y`` exchanges the first two sizes.
    """
    length, width, height = spec.require_body_mm()
    return Product(
        key=spec.key,
        manufacturer=spec.manufacturer,
        part_number=spec.mpn,
        package=spec.package,
        body_mm=(width, length, height) if length_along_y else (length, width, height),
        datasheet=spec.datasheet,
        description=spec.description,
    )
