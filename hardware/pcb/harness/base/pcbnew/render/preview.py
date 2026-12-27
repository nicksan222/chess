"""Choose and prepare the review pictures of a board, without altering its copper."""

import xml.etree.ElementTree as ET
from pathlib import Path

from ...net import Net
from ..layout import BoardLayout
from ..route import CopperLayer

# KiCad's layer names for the outer faces, and the inner layers in stack order.
_OUTER_NAMES = {CopperLayer.TOP: "F.Cu", CopperLayer.BOTTOM: "B.Cu"}
_INNER_NAMES = {
    layer: f"In{number}.Cu"
    for number, layer in enumerate(
        (layer for layer in CopperLayer if layer not in _OUTER_NAMES), 1
    )
}


def routing_picture_layers[BoardNet: Net](layout: BoardLayout[BoardNet]) -> str:
    """List the layers of the routing picture the way ``kicad-cli`` expects them.

    Both faces carry tracks even where a pour surrounds them. An inner layer with
    a plane is left out, because its solid copper would cover the whole picture.
    """
    enabled = tuple(_INNER_NAMES)[: layout.copper_layers - 2]
    planes = {plane.layer for plane in layout.planes}
    signals = (_INNER_NAMES[layer] for layer in enabled if layer not in planes)
    return ",".join((*_OUTER_NAMES.values(), *signals, "F.SilkS", "Edge.Cuts"))


def prepare_svg(path: Path, side: str) -> None:
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    tree = ET.parse(path)
    root = tree.getroot()
    x, y, width, height = root.attrib["viewBox"].split()
    namespace = "{http://www.w3.org/2000/svg}"
    background = ET.Element(
        namespace + "rect",
        {"x": x, "y": y, "width": width, "height": height, "fill": "#164936"},
    )
    title = root.find(namespace + "title")
    if title is not None:
        title.text = f"PCB {side} copper and assembly markings"
    root.insert(0, background)
    tree.write(path, encoding="utf-8", xml_declaration=True)
