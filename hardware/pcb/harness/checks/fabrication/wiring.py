"""Whether the copper of the files joins exactly the pins that the circuit joins.

The pads of the parts give each piece of copper its net. KiCad's own notes about nets are
not read, because they say what KiCad meant and not what the copper does.
"""

from collections import defaultdict
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass

from pcb.harness.base.circuit import Circuit
from pcb.harness.base.connections import Endpoint, NetConnection
from pcb.harness.base.geometry import Side
from pcb.harness.base.net import Net

from .bare_board import BareBoard
from .gerber import GerberFile, Item, Kind
from .lands import Land
from .shapes import Place, Shape, words

_MOST_NAMES = 5


def declared_nets[BoardNet: Net](circuit: Circuit[BoardNet]) -> dict[Endpoint, str]:
    """The net of every pin. A pin that stays open gets a name of its own."""
    return {
        pin: connection.net.label
        if isinstance(connection, NetConnection)
        else f"open pin {pin.reference}.{pin.pin}"
        for part in circuit.components()
        for pin, connection in part.pin_connections()
    }


@dataclass(frozen=True)
class Gap:
    """Two pieces of copper that come near each other on one layer."""

    file: str
    names: tuple[str, str]
    at: Place
    millimetres: float

    def __str__(self) -> str:
        return (
            f"{self.millimetres:.3f} mm between {' and '.join(self.names)} at "
            f"{words(self.at)} in {self.file}"
        )


@dataclass(frozen=True, eq=False)
class Wiring:
    """The copper of the files, and the nets of the pins that stand on each piece."""

    copper: tuple[GerberFile, ...]
    board: BareBoard
    contacts: Mapping[Land, str]
    nets: Mapping[int, frozenset[str]]

    @classmethod
    def read(
        cls,
        copper: Sequence[GerberFile],
        walls: Sequence[Shape],
        contacts: Mapping[Land, str],
        reach_mm: float,
    ) -> "Wiring":
        """Join the copper. Gaps up to the reach are kept for ``gaps``."""
        layers = [[item.shape for item in file.items] for file in copper]
        board = BareBoard.joined(layers, walls, reach_mm)
        nets: dict[int, set[str]] = defaultdict(set)
        for land, piece in pieces_under(board, tuple(contacts)).items():
            nets[piece].add(contacts[land])
        frozen = {piece: frozenset(names) for piece, names in nets.items()}
        return cls(tuple(copper), board, contacts, frozen)

    def name(self, piece: int) -> str:
        return ", ".join(sorted(self.nets.get(piece, ()))) or "copper without a pin"

    def joined_findings(self) -> Iterator[str]:
        """Nets that must be apart and are not."""
        for piece, names in self.nets.items():
            if len(names) > 1:
                yield f"these nets touch: {self.name(piece)}"

    def open_findings(self, joint_mm: float) -> Iterator[str]:
        """Nets that fall apart where a joint is narrower than the shop's finest track.

        Every pad and track loses half of that at each edge, and must still touch the next
        one. A filled area keeps its size, because KiCad fills no place that is narrower
        than the least width of the plane.
        """
        thin = BareBoard.joined(
            [_thinned(file.items, joint_mm / 2) for file in self.copper],
            self.board.walls,
        )
        whole = _pins_by_net(self.contacts, self.board)
        for net, pieces in _pins_by_net(self.contacts, thin).items():
            if len(pieces) > 1:
                is_open = len(whole[net]) > 1
                yield (
                    f"{net} is in {len(pieces)} pieces"
                    f"{'' if is_open else f' but for joints narrower than {joint_mm} mm'}: "
                    f"{_shortened(min(pieces.values(), key=len))} on the smallest"
                )

    def gaps(self) -> Iterator[Gap]:
        """Copper of two pieces, wherever it is nearer than the reach.

        Walls are left out: around each of them lies a pad, whose own gaps are here.
        """
        for file, near, pieces in zip(
            self.copper, self.board.gaps, self.board.pieces, strict=True
        ):
            for (one, other), millimetres in near.items():
                if other < len(file.items) and pieces[one] != pieces[other]:
                    first, second = file.items[one], file.items[other]
                    # An area starts anywhere, and a pad or a track is where it says.
                    at = second.at if first.kind is Kind.AREA else first.at
                    names = self.name(pieces[one]), self.name(pieces[other])
                    yield Gap(file.name, names, at, millimetres)


def pieces_under(board: BareBoard, lands: Sequence[Land]) -> dict[Land, int]:
    """The piece of copper under each pad. Copper that is missing is not reported here."""
    found: dict[Land, int] = {}
    for side in Side:
        there = [land for land in lands if land.side is side]
        pieces = board.pieces_at(board.outer_layer(side), [land.at for land in there])
        for land, piece in zip(there, pieces, strict=True):
            if piece is not None:
                found[land] = piece
    return found


def _pins_by_net(
    contacts: Mapping[Land, str], board: BareBoard
) -> dict[str, dict[int, list[str]]]:
    """For every net the names of its pads, by the piece of copper that they stand on."""
    nets: dict[str, dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))
    for land, piece in pieces_under(board, tuple(contacts)).items():
        nets[contacts[land]][piece].append(land.name)
    return nets


def _thinned(items: Sequence[Item], by_mm: float) -> list[Shape]:
    """What etching leaves. Of a track that is too thin that is nothing."""
    shapes = (
        item.shape if item.kind is Kind.AREA else item.shape.thinned(by_mm)
        for item in items
    )
    return [shape for shape in shapes if shape is not None]


def _shortened(names: list[str]) -> str:
    rest = len(names) - _MOST_NAMES
    return ", ".join(names[:_MOST_NAMES]) + (f" and {rest} more" if rest > 0 else "")
