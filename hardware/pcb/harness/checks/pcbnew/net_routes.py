"""Follow the tracks of one net from pin to pin on a finished board.

This is what a model of a signal line needs: how long and wide the copper is between a
driver and each input, where it branches and where it changes layer. The net must be a
tree. A loop, a gap or a plane has no single way from pin to pin and is refused.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, replace
from itertools import pairwise

import pcbnew

from pcb.harness import Endpoint, Net

from .net_copper import copper_stack, pour_zones

# A place on one copper layer: its KiCad id, then x and y in nanometres.
type _Place = tuple[int, int, int]


@dataclass(frozen=True)
class RoutedTrack:
    """A straight piece of track from one joint to the next, without a branch."""

    joints: tuple[int, int]
    length_mm: float
    width_mm: float


@dataclass(frozen=True)
class NetRoute:
    """The tracks of one net and the joints between them, which are numbered from 0.

    A pad is one joint, however large it is, and so is a via on all its layers.
    """

    pins: Mapping[Endpoint, int]
    tracks: tuple[RoutedTrack, ...]
    vias: tuple[int, ...]

    def way(self, start: Endpoint, end: Endpoint) -> tuple[RoutedTrack, ...]:
        """The tracks between two pins, in the order in which a signal passes them."""
        reached: dict[int, tuple[RoutedTrack, ...]] = {self.pins[start]: ()}
        beside = _neighbours(self.tracks)
        waiting = [self.pins[start]]
        while waiting:
            joint = waiting.pop()
            for track, other in beside[joint]:
                if other not in reached:
                    reached[other] = (*reached[joint], track)
                    waiting.append(other)
        return reached[self.pins[end]]

    def length_mm(self, start: Endpoint, end: Endpoint) -> float:
        return sum(track.length_mm for track in self.way(start, end))


def net_routes(board: pcbnew.BOARD, nets: Iterable[Net]) -> dict[str, NetRoute]:
    """Read the way of every given net, by its label."""
    wanted = {net.label for net in nets}
    planes = wanted & {zone.GetNetname() for zone in pour_zones(board)}
    if planes:
        raise ValueError(f"no single way from pin to pin: {sorted(planes)} have planes")
    copper: dict[str, _NetCopper] = {net: _NetCopper([], [], []) for net in wanted}
    for item in board.GetTracks():
        if (found := copper.get(item.GetNetname())) is not None:
            if isinstance(item, pcbnew.PCB_VIA):
                found.vias.append(item)
            else:
                found.tracks.append(_Segment.of(item))
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            if (found := copper.get(pad.GetNetname())) is not None:
                found.pads.append(pad)
    stack = copper_stack(board)
    return {net: _route(net, found, stack) for net, found in copper.items()}


@dataclass(frozen=True)
class _NetCopper:
    tracks: list[_Segment]
    vias: list[pcbnew.PCB_VIA]
    pads: list[pcbnew.PAD]


def _route(net: str, copper: _NetCopper, stack: tuple[int, ...]) -> NetRoute:
    """Find out which tracks, vias and pads touch."""
    joints = _Joints()
    for track in copper.tracks:
        joints.add(track.start)
        joints.add(track.end)
    vias = [
        [(layer, via.GetPosition().x, via.GetPosition().y) for layer in stack]
        for via in copper.vias
    ]
    for via in vias:
        joints.join(*via)
    pins: dict[Endpoint, _Place] = {}
    for pad in copper.pads:
        centre = _join_pad(joints, pad, stack)
        pin = Endpoint(pad.GetParentFootprint().GetReference(), pad.GetNumber())
        joints.join(pins.setdefault(pin, centre), centre)
    pieces = [piece for track in copper.tracks for piece in _split(joints, track)]
    number = joints.numbered()
    route = NetRoute(
        pins={pin: number[joints.find(place)] for pin, place in pins.items()},
        tracks=tuple(
            RoutedTrack(
                (number[joints.find(piece.start)], number[joints.find(piece.end)]),
                pcbnew.ToMM(piece.length_nm),
                pcbnew.ToMM(piece.width_nm),
            )
            for piece in pieces
            if joints.find(piece.start) != joints.find(piece.end)
        ),
        vias=tuple(number[joints.find(via[0])] for via in vias),
    )
    _require_tree(net, route, len(number))
    return route


@dataclass(frozen=True)
class _Segment:
    """One straight track. ``length_nm`` survives when an end moves to a joint."""

    start: _Place
    end: _Place
    width_nm: int
    length_nm: float

    @classmethod
    def of(cls, track: pcbnew.PCB_TRACK) -> _Segment:
        layer, start, end = track.GetLayer(), track.GetStart(), track.GetEnd()
        return cls(
            (layer, start.x, start.y),
            (layer, end.x, end.y),
            track.GetWidth(),
            math.dist((start.x, start.y), (end.x, end.y)),
        )

    def passes(self, place: _Place) -> float | None:
        """How far along the track a place lies, or None if the track misses it."""
        if place[0] != self.start[0] or not self.length_nm:
            return None
        along_x, along_y = (
            (end - start) / self.length_nm
            for start, end in zip(self.start[1:], self.end[1:], strict=True)
        )
        x, y = place[1] - self.start[1], place[2] - self.start[2]
        along = min(max(x * along_x + y * along_y, 0), self.length_nm)
        beside = math.hypot(x - along * along_x, y - along * along_y)
        return along if beside <= self.width_nm / 2 else None


class _Joints:
    """Places that touching copper turns into one."""

    def __init__(self) -> None:
        self._parent: dict[_Place, _Place] = {}

    def add(self, place: _Place) -> None:
        self._parent.setdefault(place, place)

    def find(self, place: _Place) -> _Place:
        """The place that stands for all places of its joint."""
        while (parent := self._parent[place]) != place:
            place = parent
        return place

    def join(self, first: _Place, *others: _Place) -> None:
        for place in (first, *others):
            self.add(place)
            self._parent[self.find(place)] = self.find(first)

    def places(self) -> tuple[_Place, ...]:
        return tuple(self._parent)

    def numbered(self) -> dict[_Place, int]:
        """A number for the place that stands for each joint."""
        standing = (place for place in self._parent if self.find(place) == place)
        return {place: index for index, place in enumerate(standing)}


def _join_pad(joints: _Joints, pad: pcbnew.PAD, stack: tuple[int, ...]) -> _Place:
    """Whatever ends on the land of a pad touches it. Returns the pad's centre."""
    at = pad.GetPosition()
    centres = [(layer, at.x, at.y) for layer in stack if pad.IsOnLayer(layer)]
    for layer, x, y in joints.places():
        if pad.IsOnLayer(layer) and pad.HitTest(pcbnew.VECTOR2I(x, y)):
            joints.join(centres[0], (layer, x, y))
    joints.join(*centres)
    return centres[0]


def _split(joints: _Joints, track: _Segment) -> Iterator[_Segment]:
    """Cut a track at every joint that lies on it. One at an end joins that end."""
    stops: dict[float, _Place] = {0.0: track.start, track.length_nm: track.end}
    for place in joints.places():
        along = track.passes(place)
        if along is not None:
            joints.join(stops.setdefault(along, place), place)
    for start, end in pairwise(sorted(stops)):
        yield replace(track, start=stops[start], end=stops[end], length_nm=end - start)


def _neighbours(
    tracks: tuple[RoutedTrack, ...],
) -> Mapping[int, list[tuple[RoutedTrack, int]]]:
    """The tracks that end at each joint, with the joint at their other end."""
    beside: dict[int, list[tuple[RoutedTrack, int]]] = defaultdict(list)
    for track in tracks:
        first, second = track.joints
        beside[first].append((track, second))
        beside[second].append((track, first))
    return beside


def _require_tree(net: str, route: NetRoute, joints: int) -> None:
    beside = _neighbours(route.tracks)
    reached = {next(iter(route.pins.values()))}
    waiting = list(reached)
    while waiting:
        for _, other in beside[waiting.pop()]:
            if other not in reached:
                reached.add(other)
                waiting.append(other)
    if len(reached) < joints:
        raise ValueError(f"{net} is not in one piece")
    if len(route.tracks) >= joints:
        raise ValueError(f"the tracks of {net} form a loop")
