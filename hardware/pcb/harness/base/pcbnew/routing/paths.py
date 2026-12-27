"""Deterministic multilayer grid search and copper obstacle rasterization.

Role: the pathfinding engine behind the routing policies in `policies.py`. Given a
board, a net and two endpoints it (1) rasterizes all copper of *other* nets onto a
0.25 mm grid as blocked cells, (2) runs an A* search over (x, y, layer) cells, and
(3) `apply_route` turns the resulting path into exact KiCad tracks and vias.

Why a custom grid router: output must be reproducible byte for byte (ties are broken
by insertion order, never by hashing), and routing happens inside the same Python
build as placement, so there is no external router in the loop for these nets.
Coordinates here are KiCad's (absolute, Y down); grid cells are integers in units of
`GRID_MM`.
"""

from __future__ import annotations

import heapq
import math
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, replace
from itertools import pairwise
from typing import TypedDict, Unpack

import pcbnew

from . import copper as native
from .rules import AreaCopper, Box, CopperRules
from .settings import GRID_MARGIN_MM, RoutingSettings

# Routing grid pitch. Endpoints are snapped to it; `apply_route` re-attaches the
# exact (off-grid) pad positions with short stubs.
GRID_MM = 0.25
DEFAULT_SETTINGS = RoutingSettings()
DEFAULT_RULES = CopperRules(DEFAULT_SETTINGS)


def mm(value: int) -> float:
    return pcbnew.ToMM(value)


def grid_cell(position: pcbnew.VECTOR2I) -> tuple[int, int]:
    return (round(mm(position.x) / GRID_MM), round(mm(position.y) / GRID_MM))


def position(cell: tuple[int, int]) -> pcbnew.VECTOR2I:
    """Inverse of `grid_cell`: the KiCad position of a cell's centre."""
    return pcbnew.VECTOR2I(
        pcbnew.FromMM(cell[0] * GRID_MM), pcbnew.FromMM(cell[1] * GRID_MM)
    )


# Extra margin around drilled pads: a via may not land where a drill already is.
DRILL_KEEPOUT_MM = 0.25
# How far a polygon may stray from a true arc, far below the 0.02 mm margin.
ARC_ERROR_NM = 1000

Cells = set[tuple[int, int]]
CellBounds = tuple[int, int, int, int]


def _cells_in_box(
    left_mm: float,
    right_mm: float,
    top_mm: float,
    bottom_mm: float,
    bounds: CellBounds,
) -> Iterator[tuple[int, int]]:
    """Grid cells of an mm rectangle, rounded outward and clipped to `bounds`."""
    x0, y0, x1, y1 = bounds
    left = math.floor(left_mm / GRID_MM)
    right = math.ceil(right_mm / GRID_MM)
    top = math.floor(top_mm / GRID_MM)
    bottom = math.ceil(bottom_mm / GRID_MM)
    for ix in range(max(x0, left), min(x1, right) + 1):
        for iy in range(max(y0, top), min(y1, bottom) + 1):
            yield ix, iy


def _cell_reach(reach_mm: float) -> float:
    """How far a round obstacle blocks cells, so that no track between them is near.

    Half way between two free cells a track is closest to an obstacle beside it. The
    margin in `reach_mm` covers that from 0.38 mm on; finer copper needs more.
    """
    return max(reach_mm, math.hypot(reach_mm - GRID_MARGIN_MM, GRID_MM / 2))


def _rasterize_circle(
    position: pcbnew.VECTOR2I,
    radius: float,
    targets: tuple[Cells, ...],
    extra: float,
    bounds: CellBounds,
) -> None:
    """Mark every cell within `radius + extra` of a circle's centre."""
    centre_x, centre_y = mm(position.x), mm(position.y)
    reach = _cell_reach(radius + extra)
    for ix, iy in _cells_in_box(
        centre_x - reach, centre_x + reach, centre_y - reach, centre_y + reach, bounds
    ):
        dx = ix * GRID_MM - centre_x
        dy = iy * GRID_MM - centre_y
        if dx * dx + dy * dy <= reach * reach:
            for cells in targets:
                cells.add((ix, iy))


def _rasterize_box(
    box: pcbnew.BOX2I, targets: tuple[Cells, ...], extra: float, bounds: CellBounds
) -> None:
    """Mark every cell inside a bounding box grown by `extra`.

    Conservative for non-circular pads and for tracks, whose boxes over-cover
    diagonals.
    """
    for cell in _cells_in_box(
        mm(box.GetLeft()) - extra,
        mm(box.GetRight()) + extra,
        mm(box.GetTop()) - extra,
        mm(box.GetBottom()) + extra,
        bounds,
    ):
        for cells in targets:
            cells.add(cell)


def _rasterize_segment(
    track: pcbnew.PCB_TRACK,
    targets: tuple[Cells, ...],
    extra: float,
    bounds: CellBounds,
) -> None:
    """Cells within reach of the segment itself, not of its bounding box.

    A diagonal track's bounding box can span tens of millimetres and would wall
    off whole regions of a layer that the copper never occupies.
    """
    start, end = track.GetStart(), track.GetEnd()
    ax, ay, bx, by = mm(start.x), mm(start.y), mm(end.x), mm(end.y)
    reach = _cell_reach(mm(track.GetWidth()) / 2 + extra)
    dx, dy = bx - ax, by - ay
    length = dx * dx + dy * dy
    for ix, iy in _cells_in_box(
        min(ax, bx) - reach,
        max(ax, bx) + reach,
        min(ay, by) - reach,
        max(ay, by) + reach,
        bounds,
    ):
        px, py = ix * GRID_MM, iy * GRID_MM
        t = 0.0 if length == 0 else ((px - ax) * dx + (py - ay) * dy) / length
        t = min(max(t, 0.0), 1.0)
        if math.hypot(ax + t * dx - px, ay + t * dy - py) <= reach:
            for cells in targets:
                cells.add((ix, iy))


def _rasterize_polygon(
    area: pcbnew.SHAPE_POLY_SET,
    targets: tuple[Cells, ...],
    extra: float,
    bounds: CellBounds,
) -> None:
    """Mark every cell within `extra` of a polygon, one grid row at a time.

    A board opening covers a hundred thousand cells, so a row is filled between
    the points where it crosses the grown polygon instead of testing each cell.
    Most searches see only a small window, so an area outside it is skipped.
    """
    x0, y0, x1, y1 = bounds
    box = area.BBox(pcbnew.FromMM(extra))
    if (
        mm(box.GetRight()) < x0 * GRID_MM
        or mm(box.GetLeft()) > x1 * GRID_MM
        or mm(box.GetBottom()) < y0 * GRID_MM
        or mm(box.GetTop()) > y1 * GRID_MM
    ):
        return
    grown = pcbnew.SHAPE_POLY_SET(area)
    grown.Inflate(
        pcbnew.FromMM(extra), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, ARC_ERROR_NM
    )
    for index in range(grown.OutlineCount()):
        chain = grown.Outline(index)
        points = [
            (mm(point.x) / GRID_MM, mm(point.y) / GRID_MM)
            for point in (chain.CPoint(i) for i in range(chain.PointCount()))
        ]
        rows: defaultdict[int, list[float]] = defaultdict(list)
        for (ax, ay), (bx, by) in pairwise((*points, points[0])):
            first, last = sorted((ay, by))
            for iy in range(max(y0, math.ceil(first)), min(y1 + 1, math.ceil(last))):
                rows[iy].append(ax + (iy - ay) / (by - ay) * (bx - ax))
        for iy, crossings in rows.items():
            crossings.sort()
            for left, right in zip(crossings[::2], crossings[1::2], strict=True):
                span = range(max(x0, math.ceil(left)), min(x1, math.floor(right)) + 1)
                for cells in targets:
                    cells.update((ix, iy) for ix in span)


@dataclass(frozen=True, slots=True)
class GridScan:
    """What to rasterize: a board, the net whose copper stays open, and the window.

    With an `area`, the map holds for copper that follows that area's rules, so the
    gap depends on whether the obstacle lies in the area too.
    """

    board: pcbnew.BOARD
    netcode: int
    bounds: CellBounds
    layers: tuple[int, ...]
    settings: RoutingSettings = DEFAULT_SETTINGS
    rules: CopperRules = DEFAULT_RULES
    area: AreaCopper | None = None

    def beside(self, obstacle: pcbnew.PAD | pcbnew.PCB_TRACK) -> RoutingSettings:
        """The sizes of the net's own copper and the gap it keeps to an obstacle."""
        if self.area is None:
            return self.settings
        return self.rules.beside(self.settings, self.area, obstacle)


def _block_pads(
    scan: GridScan, blocked: dict[int, Cells], via_forbidden: Cells
) -> None:
    """Pads are the fixed obstacles; same-net pads stay open as destinations."""
    board, netcode, bounds = scan.board, scan.netcode, scan.bounds
    layers = scan.layers
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            is_hole = pad.GetAttribute() in {
                pcbnew.PAD_ATTRIB_PTH,
                pcbnew.PAD_ATTRIB_NPTH,
            }
            if is_hole:
                # Retain the separate drill keepout even for same-net pads.
                _rasterize_box(
                    pad.GetBoundingBox(), (via_forbidden,), DRILL_KEEPOUT_MM, bounds
                )
            # Same-net copper is a valid destination/tree. NPTH holes have no net
            # and must always remain clear on every routing layer.
            if pad.GetNetCode() == netcode and netcode != 0:
                continue
            copper_layers = [layer for layer in layers if pad.IsOnLayer(layer)]
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                copper_layers = list(layers)
            track_targets = tuple(blocked[layer] for layer in copper_layers)
            # Through vias cross outer pads even when routing only on inner layers.
            via_targets = (
                (via_forbidden,) if is_hole or pad.GetLayerSet().CuStack() else ()
            )
            settings = scan.beside(pad)
            for targets, extra in (
                (track_targets, settings.track_keepout_mm),
                (via_targets, settings.via_keepout_mm),
            ):
                if not targets:
                    continue
                if pad.GetShape() == pcbnew.PAD_SHAPE_CIRCLE:
                    size = pad.GetSize()
                    _rasterize_circle(
                        pad.GetPosition(),
                        max(mm(size.x), mm(size.y)) / 2,
                        targets,
                        extra,
                        bounds,
                    )
                else:
                    _rasterize_box(pad.GetBoundingBox(), targets, extra, bounds)


def _block_vias(
    via: pcbnew.PCB_TRACK,
    bounds: CellBounds,
    blocked: dict[int, Cells],
    via_forbidden: Cells,
    settings: RoutingSettings,
) -> None:
    """A foreign via blocks vias and, on every layer, tracks."""
    box = via.GetBoundingBox()
    _rasterize_box(box, (via_forbidden,), settings.via_keepout_mm, bounds)
    _rasterize_box(box, tuple(blocked.values()), settings.track_keepout_mm, bounds)


def _block_tracks(
    scan: GridScan, blocked: dict[int, Cells], via_forbidden: Cells
) -> None:
    """Copper already routed for other nets, including earlier routing stages."""
    board, netcode, bounds = scan.board, scan.netcode, scan.bounds
    layers = scan.layers
    for track in board.GetTracks():
        if track.GetNetCode() == netcode and netcode != 0:
            continue
        settings = scan.beside(track)
        if isinstance(track, pcbnew.PCB_VIA):
            _block_vias(track, bounds, blocked, via_forbidden, settings)
            continue
        _rasterize_segment(track, (via_forbidden,), settings.via_keepout_mm, bounds)
        if track.GetLayer() in layers:
            _rasterize_segment(
                track,
                (blocked[track.GetLayer()],),
                settings.track_keepout_mm,
                bounds,
            )


def _block_closed_areas(
    scan: GridScan, blocked: dict[int, Cells], via_forbidden: Cells
) -> None:
    """Board openings keep the edge clearance; rule areas forbid what they name.

    A rule area bounds the copper itself, so only half the track or via width is
    added around it.
    """
    settings = scan.settings
    track_reach = settings.track_width_mm / 2 + 0.02
    via_reach = settings.via_diameter_mm / 2 + 0.02
    edges = pcbnew.SHAPE_POLY_SET()
    if not scan.board.GetBoardPolygonOutlines(edges):
        # KiCad still returns a rectangle, but without a single opening.
        raise ValueError("board edges must form closed loops")
    for board_index in range(edges.OutlineCount()):
        for index in range(edges.HoleCount(board_index)):
            opening = pcbnew.SHAPE_POLY_SET()
            opening.AddOutline(edges.Hole(board_index, index))
            clearance = settings.edge_clearance_mm
            _rasterize_polygon(
                opening, tuple(blocked.values()), clearance + track_reach, scan.bounds
            )
            _rasterize_polygon(
                opening, (via_forbidden,), clearance + via_reach, scan.bounds
            )
    for zone in scan.board.Zones():
        if not zone.GetIsRuleArea():
            continue
        if zone.GetDoNotAllowTracks():
            targets = tuple(
                blocked[layer] for layer in blocked if zone.IsOnLayer(layer)
            )
            _rasterize_polygon(zone.Outline(), targets, track_reach, scan.bounds)
        if zone.GetDoNotAllowVias():
            _rasterize_polygon(zone.Outline(), (via_forbidden,), via_reach, scan.bounds)


def blocked_cells(
    scan: GridScan, additional_via_keepouts: frozenset[tuple[int, int]]
) -> tuple[dict[int, Cells], Cells]:
    """Rasterize every obstacle separately for tracks and full-stack vias.

    Returns (blocked, via_forbidden). `blocked[layer]` holds cells where a track
    centre may not go on that layer. `via_forbidden` is layer-independent: a through
    via pierces every layer, so it must also avoid copper and drills on layers the
    route does not use. `bounds` limits work to the search window
    (x0, y0, x1, y1 in cells); `additional_via_keepouts` adds caller-owned via bans.
    Copper on `netcode` is skipped (it is a legal destination); net 0 never matches.
    """
    blocked: dict[int, Cells] = {layer: set() for layer in scan.layers}
    via_forbidden = set(additional_via_keepouts)
    _block_pads(scan, blocked, via_forbidden)
    _block_tracks(scan, blocked, via_forbidden)
    _block_closed_areas(scan, blocked, via_forbidden)
    return blocked, via_forbidden


# Default routing layers: the two outer copper layers. Policies pass internal
# signal layers explicitly when they route inside the stack.
LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)


class RoutingOptions(TypedDict, total=False):
    """Typed search-policy keywords shared by native subsystem routing stages.

    Via keepouts are deliberately absent: the board-level routing boundary owns
    those, rather than allowing individual stages to bypass header protection.
    """

    margin_mm: float
    preferred_layer_index: int | None
    required_end_layer_index: int | None
    allow_vias: bool
    layers: tuple[int, ...]
    diagonals: bool
    routing_bounds_mm: tuple[float, float, float, float] | None


@dataclass(frozen=True, slots=True)
class GridNode:
    """One routing-grid cell on a specific index into a route's layers.

    `layer_index` indexes the `layers` tuple of the search, not a KiCad layer id.
    """

    x: int
    y: int
    layer_index: int

    @classmethod
    def from_cell(cls, cell: tuple[int, int], layer_index: int) -> GridNode:
        return cls(cell[0], cell[1], layer_index)

    @property
    def cell(self) -> tuple[int, int]:
        return (self.x, self.y)

    def direction_from(self, other: GridNode) -> tuple[int, int, int]:
        """Step vector from `other` to this node; used to detect corners."""
        return (
            self.x - other.x,
            self.y - other.y,
            self.layer_index - other.layer_index,
        )


@dataclass(frozen=True, slots=True)
class Route:
    """Simplified raster points with layer indices, not native KiCad layer IDs.

    `points` keeps only endpoints, corners and layer changes; `layers` is the tuple
    the indices refer to, so `apply_route` can map them back to KiCad layers.
    """

    points: tuple[GridNode, ...]
    layers: tuple[int, ...]


# Search costs in planar-step units. A via costs 16 steps: layer changes cost copper
# and manufacturability, so the search only makes one when it saves a lot of detour.
STEP_COST = 1
DIAGONAL_COST = 2
VIA_COST = 16
UNREACHED = 1 << 60


def _cell_range(box: Box) -> CellBounds:
    """The cells whose centres lie in a rectangle of KiCad units."""
    pitch = pcbnew.FromMM(GRID_MM)
    left, top, right, bottom = box
    return -(-left // pitch), -(-top // pitch), right // pitch, bottom // pitch


def _overlap(first: CellBounds, second: CellBounds) -> CellBounds:
    """The cells both windows share; the result may be empty."""
    return (
        max(first[0], second[0]),
        max(first[1], second[1]),
        min(first[2], second[2]),
        min(first[3], second[3]),
    )


def _is_in(cell: tuple[int, int], bounds: CellBounds) -> bool:
    return bounds[0] <= cell[0] <= bounds[2] and bounds[1] <= cell[1] <= bounds[3]


def _via_window(board: pcbnew.BOARD, settings: RoutingSettings) -> CellBounds:
    """Vias are bigger than tracks, so they need a larger edge inset."""
    edge = board.GetBoardEdgesBoundingBox()
    inset = settings.edge_clearance_mm + settings.via_diameter_mm / 2
    return (
        math.ceil((mm(edge.GetLeft()) + inset) / GRID_MM),
        math.ceil((mm(edge.GetTop()) + inset) / GRID_MM),
        math.floor((mm(edge.GetRight()) - inset) / GRID_MM),
        math.floor((mm(edge.GetBottom()) - inset) / GRID_MM),
    )


def _search_window(
    board: pcbnew.BOARD,
    endpoints: tuple[pcbnew.VECTOR2I, pcbnew.VECTOR2I],
    margin_mm: float,
    routing_bounds_mm: tuple[float, float, float, float] | None,
    settings: RoutingSettings,
) -> tuple[CellBounds, CellBounds]:
    """Return (search cell bounds, via cell bounds), validating both endpoints."""
    start, end = endpoints
    # Stay inside the board edge by the pour margin plus half a track. Check exact
    # endpoints before snapping: a legal cell can hide an illegal stub.
    start_cell, end_cell = grid_cell(start), grid_cell(end)
    margin = round(margin_mm / GRID_MM)
    edge = board.GetBoardEdgesBoundingBox()
    inset = settings.edge_clearance_mm + settings.track_width_mm / 2
    exact_bounds = (
        mm(edge.GetLeft()) + inset,
        mm(edge.GetTop()) + inset,
        mm(edge.GetRight()) - inset,
        mm(edge.GetBottom()) - inset,
    )
    if routing_bounds_mm is not None:
        left, top, right, bottom = routing_bounds_mm
        exact_bounds = (
            max(exact_bounds[0], left),
            max(exact_bounds[1], top),
            min(exact_bounds[2], right),
            min(exact_bounds[3], bottom),
        )
    left, top, right, bottom = exact_bounds
    if left > right or top > bottom:
        raise ValueError(f"empty routing bounds: {exact_bounds}")
    for label, endpoint in (("start", start), ("end", end)):
        if not (left <= mm(endpoint.x) <= right and top <= mm(endpoint.y) <= bottom):
            raise ValueError(
                f"{label} endpoint is outside routing bounds {exact_bounds}"
            )
    # Convert the allowed rectangle to cells, rounding inward so a snapped cell is
    # never outside the exact bounds.
    board_bounds = (
        math.ceil(left / GRID_MM),
        math.ceil(top / GRID_MM),
        math.floor(right / GRID_MM),
        math.floor(bottom / GRID_MM),
    )
    # Search window: the endpoints' box grown by `margin`, clipped to the board.
    bounds = (
        max(board_bounds[0], min(start_cell[0], end_cell[0]) - margin),
        max(board_bounds[1], min(start_cell[1], end_cell[1]) - margin),
        min(board_bounds[2], max(start_cell[0], end_cell[0]) + margin),
        min(board_bounds[3], max(start_cell[1], end_cell[1]) + margin),
    )
    if bounds[0] > bounds[2] or bounds[1] > bounds[3]:
        raise ValueError(f"empty routing cell bounds: {bounds}")
    for label, cell in (("start", start_cell), ("end", end_cell)):
        if not (
            bounds[0] <= cell[0] <= bounds[2] and bounds[1] <= cell[1] <= bounds[3]
        ):
            raise ValueError(
                f"snapped {label} endpoint is outside routing cell bounds {bounds}"
            )
    return bounds, _via_window(board, settings)


def _neighbours(
    node: GridNode, layer_count: int, diagonals: bool, allow_vias: bool
) -> list[tuple[int, int, int, int]]:
    """Candidate (x, y, layer index, step cost) moves in a fixed, tie-stable order."""
    x, y, layer_index = node.x, node.y, node.layer_index
    candidates = [
        (x + 1, y, layer_index, STEP_COST),
        (x - 1, y, layer_index, STEP_COST),
        (x, y + 1, layer_index, STEP_COST),
        (x, y - 1, layer_index, STEP_COST),
    ]
    if diagonals:
        candidates.extend(
            (
                (x + 1, y + 1, layer_index, DIAGONAL_COST),
                (x + 1, y - 1, layer_index, DIAGONAL_COST),
                (x - 1, y + 1, layer_index, DIAGONAL_COST),
                (x - 1, y - 1, layer_index, DIAGONAL_COST),
            )
        )
    if allow_vias:
        candidates.extend(
            (x, y, other_layer, VIA_COST)
            for other_layer in range(layer_count)
            if other_layer != layer_index
        )
    return candidates


@dataclass(frozen=True, slots=True)
class _SearchGrid:
    """The obstacle maps and windows one A* search moves through.

    `areas` holds a grid of its own for every rule area in the window, the one
    declared last first. Its windows are the cells where copper of the area's
    sizes is wholly inside the area.
    """

    layers: tuple[int, ...]
    blocked: dict[int, Cells]
    via_forbidden: Cells
    bounds: CellBounds
    via_bounds: CellBounds
    areas: tuple[_SearchGrid, ...] = ()

    def under(self, left: GridNode, right: GridNode) -> _SearchGrid:
        """The grid whose rules a step between two nodes follows."""
        is_via = left.layer_index != right.layer_index
        for area in self.areas:
            window = area.via_bounds if is_via else area.bounds
            if _is_in(left.cell, window) and _is_in(right.cell, window):
                return area
        return self

    def open_cells(self, *cells: tuple[int, int]) -> None:
        """Endpoints sit on pads of the routed net, so they must be reachable even
        if a neighbour's keepout touches their cell."""
        for grid in (self, *self.areas):
            for blocked in grid.blocked.values():
                blocked.difference_update(cells)


def _area_grids(
    scan: GridScan, via_keepouts: frozenset[tuple[int, int]]
) -> tuple[_SearchGrid, ...]:
    """One obstacle map for each rule area that the search window touches."""
    grids: list[_SearchGrid] = []
    for area in reversed(scan.rules.areas):
        window = _overlap(scan.bounds, _cell_range(area.box))
        if window[0] > window[2] or window[1] > window[3]:
            continue
        sizes = scan.rules.inside(scan.settings, area)
        blocked, via_forbidden = blocked_cells(
            replace(scan, bounds=window, settings=sizes, area=area), via_keepouts
        )
        tracks = _overlap(window, _cell_range(area.centres(sizes.track_width_mm)))
        vias = _overlap(tracks, _cell_range(area.centres(sizes.via_diameter_mm)))
        grids.append(
            _SearchGrid(
                scan.layers,
                blocked,
                via_forbidden,
                tracks,
                _overlap(vias, _via_window(scan.board, sizes)),
            )
        )
    return tuple(grids)


def _move_allowed(
    node: GridNode, target: tuple[int, int, int], grid: _SearchGrid, diagonals: bool
) -> bool:
    """Whether a track or via may enter (nx, ny) on layer index `nl`."""
    nx, ny, nl = target
    if grid.areas:
        grid = grid.under(node, GridNode(nx, ny, nl))
        # The step may be the first under these rules, so its start must obey them too.
        if node.cell in grid.blocked[grid.layers[node.layer_index]]:
            return False
    layers, blocked, via_forbidden = grid.layers, grid.blocked, grid.via_forbidden
    bounds, via_bounds = grid.bounds, grid.via_bounds
    if not (bounds[0] <= nx <= bounds[2] and bounds[1] <= ny <= bounds[3]):
        return False
    cell = (nx, ny)
    if cell in blocked[layers[nl]]:
        return False
    # Forbid cutting a corner between two blocked cells on a diagonal step.
    if (
        diagonals
        and nx != node.x
        and ny != node.y
        and ((nx, node.y) in blocked[layers[nl]] or (node.x, ny) in blocked[layers[nl]])
    ):
        return False
    # A through via needs clearance on its source and destination. The
    # layer-independent via_forbidden map covers copper on other layers.
    return not (
        nl != node.layer_index
        and (
            cell in blocked[layers[node.layer_index]]
            or cell in via_forbidden
            or not (
                via_bounds[0] <= nx <= via_bounds[2]
                and via_bounds[1] <= ny <= via_bounds[3]
            )
        )
    )


def _reconstruct(
    found: GridNode,
    starts: list[GridNode],
    previous: dict[GridNode, GridNode],
    grid: _SearchGrid,
) -> list[GridNode]:
    """Walk predecessors back to a start node, keeping endpoints, layer changes,
    corners and the places where a track enters or leaves a rule area."""
    path = [found]
    while path[-1] not in starts:
        path.append(previous[path[-1]])
    path.reverse()
    simple = [path[0]]
    for index in range(1, len(path) - 1):
        before, here, after = path[index - 1], path[index], path[index + 1]
        if here.direction_from(before) != after.direction_from(here) or (
            grid.areas and grid.under(before, here) is not grid.under(here, after)
        ):
            simple.append(here)
    simple.append(path[-1])
    return simple


def _require_layer_indices(
    layers: tuple[int, ...],
    preferred_layer_index: int | None,
    required_end_layer_index: int | None,
) -> None:
    if not layers:
        raise ValueError("at least one routing layer is required")
    for label, index in (
        ("preferred start", preferred_layer_index),
        ("required end", required_end_layer_index),
    ):
        if index is not None and not 0 <= index < len(layers):
            raise ValueError(f"{label} layer index {index} is outside {layers}")


class FindRouteOptions(RoutingOptions, total=False):
    """Every optional `find_route` keyword: the shared policy plus board-level ones."""

    additional_via_keepouts: frozenset[tuple[int, int]]
    settings: RoutingSettings
    rules: CopperRules


def find_route(
    board: pcbnew.BOARD,
    net: pcbnew.NETINFO_ITEM,
    start: pcbnew.VECTOR2I,
    end: pcbnew.VECTOR2I,
    **options: Unpack[FindRouteOptions],
) -> Route:
    """Find a path whose point layers are indices into ``layers``.

    ``routing_bounds_mm`` is an absolute KiCad-coordinate rectangle ordered
    (left, top, right, bottom), with Y increasing downward. It limits track
    centre lines (including exact endpoint stubs), not the full copper width.
    Board-edge restrictions additionally reserve clearance for tracks and vias.

    Other parameters: `margin_mm` pads the search window around the endpoints'
    bounding box (bigger is slower but finds detours). `preferred_layer_index`
    fixes the layer the route starts on and `required_end_layer_index` the layer it
    must finish on (None = any). `allow_vias` permits layer changes; `diagonals`
    permits 45-degree steps. `additional_via_keepouts` are extra cells where vias
    are banned. `rules` names the areas with their own copper sizes; a step follows
    an area's rules when its copper lies wholly inside the area. Raises RuntimeError
    when no path exists, and ValueError when the endpoints themselves are illegal;
    callers rely on the former to try fallbacks.
    """
    margin_mm = options.get("margin_mm", 150.0)
    preferred_layer_index = options.get("preferred_layer_index")
    required_end_layer_index = options.get("required_end_layer_index")
    allow_vias = options.get("allow_vias", True)
    layers = options.get("layers", LAYERS)
    diagonals = options.get("diagonals", False)
    additional_via_keepouts = options.get("additional_via_keepouts", frozenset())
    routing_bounds_mm = options.get("routing_bounds_mm")
    settings = options.get("settings", DEFAULT_SETTINGS)
    rules = options.get("rules", CopperRules(settings))
    _require_layer_indices(layers, preferred_layer_index, required_end_layer_index)

    start_cell, end_cell = grid_cell(start), grid_cell(end)
    bounds, via_bounds = _search_window(
        board, (start, end), margin_mm, routing_bounds_mm, settings
    )
    scan = GridScan(board, net.GetNetCode(), bounds, layers, settings, rules)
    grid = _SearchGrid(
        layers,
        *blocked_cells(scan, additional_via_keepouts),
        bounds,
        via_bounds,
        _area_grids(scan, additional_via_keepouts),
    )
    grid.open_cells(start_cell, end_cell)

    # A* search. Start on any layer (or the preferred one) and finish on any layer
    # (or the required one).
    start_layers = (
        range(len(layers))
        if preferred_layer_index is None
        else (preferred_layer_index,)
    )
    starts = [GridNode.from_cell(start_cell, layer) for layer in start_layers]
    target_layers = (
        range(len(layers))
        if required_end_layer_index is None
        else (required_end_layer_index,)
    )
    targets = {GridNode.from_cell(end_cell, layer) for layer in target_layers}
    # Serial numbers preserve neighbour order when A* scores tie. Via changes cost
    # more than planar steps so the search prefers staying on the current layer.
    queue: list[tuple[int, int, GridNode]] = []
    serial = 0
    # Best known cost to each node, and the predecessor for path reconstruction.
    distance: dict[GridNode, int] = {}
    previous: dict[GridNode, GridNode] = {}
    for node in starts:
        distance[node] = 0
        heuristic = abs(node.x - end_cell[0]) + abs(node.y - end_cell[1])
        heapq.heappush(queue, (heuristic, serial, node))
        serial += 1

    found = None
    while queue:
        _score, _serial, node = heapq.heappop(queue)
        cost = distance[node]
        if node in targets:
            found = node
            break
        for nx, ny, nl, step_cost in _neighbours(
            node, len(layers), diagonals, allow_vias
        ):
            if not _move_allowed(node, (nx, ny, nl), grid, diagonals):
                continue
            candidate = GridNode(nx, ny, nl)
            new_cost = cost + step_cost
            if new_cost >= distance.get(candidate, UNREACHED):
                continue
            distance[candidate] = new_cost
            previous[candidate] = node
            heuristic = abs(nx - end_cell[0]) + abs(ny - end_cell[1])
            heapq.heappush(queue, (new_cost + heuristic, serial, candidate))
            serial += 1
    if found is None:
        raise RuntimeError(f"no route for {net.GetNetname()} in {bounds}")
    return Route(tuple(_reconstruct(found, starts, previous, grid)), layers)


class ApplyRouteOptions(TypedDict, total=False):
    """Optional `apply_route` keywords; they must match those of the search."""

    settings: RoutingSettings
    rules: CopperRules


def apply_route(
    board: pcbnew.BOARD,
    net: pcbnew.NETINFO_ITEM,
    start: pcbnew.VECTOR2I,
    end: pcbnew.VECTOR2I,
    route: Route,
    **options: Unpack[ApplyRouteOptions],
) -> None:
    """Materialize a raster route as exact KiCad tracks and vias.

    `start`/`end` are the true (possibly off-grid) pad positions; short stubs join
    them to the first/last grid cell. Each layer change becomes a via at that cell.
    """
    settings = options.get("settings", DEFAULT_SETTINGS)
    rules = options.get("rules", CopperRules(settings))
    points = list(route.points)
    first = position(points[0].cell)
    last = position(points[-1].cell)

    def trace(a: pcbnew.VECTOR2I, b: pcbnew.VECTOR2I, layer_index: int) -> None:
        if a == b:
            return
        native.add_trace(
            board,
            net,
            a,
            b,
            layer=route.layers[layer_index],
            width=rules.for_track(settings, a, b).track_width_mm,
        )

    trace(start, first, points[0].layer_index)
    for left, right in pairwise(points):
        at = position(left.cell)
        destination = position(right.cell)
        if left.layer_index == right.layer_index:
            trace(at, destination, left.layer_index)
        else:
            sizes = rules.for_via(settings, at)
            native.add_via(board, net, at, sizes.via_diameter_mm, sizes.via_drill_mm)
    trace(last, end, points[-1].layer_index)
