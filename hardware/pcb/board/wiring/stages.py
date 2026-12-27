"""Put pieces of copper that belong together into one routing stage."""

from collections.abc import Iterable

from pcb.harness import RouteStage


def joined(stages: Iterable[RouteStage]) -> RouteStage:
    parts = tuple(stages)
    return RouteStage(
        paths=tuple(path for part in parts for path in part.paths),
        vias=tuple(via for part in parts for via in part.vias),
        links=tuple(link for part in parts for link in part.links),
        nets=tuple(net for part in parts for net in part.nets),
    )
