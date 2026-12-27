"""Native copper primitives shared by exact escapes and grid paths."""

from typing import TypedDict, Unpack

import pcbnew


class TraceStyle(TypedDict, total=False):
    """Optional `add_trace` keywords: copper layer id and width in millimetres."""

    layer: int
    width: float


def pad_face(pad: pcbnew.PAD) -> int | None:
    """The one outer layer a surface pad touches, or None for a drilled pad."""
    if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
        return None
    return pcbnew.B_Cu if pad.IsOnLayer(pcbnew.B_Cu) else pcbnew.F_Cu


def new_trace(
    board: pcbnew.BOARD,
    net: pcbnew.NETINFO_ITEM,
    start: pcbnew.VECTOR2I,
    end: pcbnew.VECTOR2I,
    **style: Unpack[TraceStyle],
) -> pcbnew.PCB_TRACK:
    """A track that is not on the board yet."""
    trace = pcbnew.PCB_TRACK(board)
    trace.SetStart(start)
    trace.SetEnd(end)
    trace.SetWidth(pcbnew.FromMM(style.get("width", 0.31)))
    trace.SetLayer(style.get("layer", pcbnew.F_Cu))
    trace.SetNet(net)
    return trace


def add_trace(
    board: pcbnew.BOARD,
    net: pcbnew.NETINFO_ITEM,
    start: pcbnew.VECTOR2I,
    end: pcbnew.VECTOR2I,
    **style: Unpack[TraceStyle],
) -> None:
    if start != end:
        board.Add(new_trace(board, net, start, end, **style))


def new_via(
    board: pcbnew.BOARD,
    net: pcbnew.NETINFO_ITEM,
    at: pcbnew.VECTOR2I,
    diameter_mm: float,
    drill_mm: float,
) -> pcbnew.PCB_VIA:
    """A via that is not on the board yet."""
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(at)
    via.SetWidth(pcbnew.FromMM(diameter_mm))
    via.SetDrill(pcbnew.FromMM(drill_mm))
    via.SetNet(net)
    return via


def add_via(
    board: pcbnew.BOARD,
    net: pcbnew.NETINFO_ITEM,
    at: pcbnew.VECTOR2I,
    diameter_mm: float = 0.9,
    drill_mm: float = 0.4,
) -> None:
    board.Add(new_via(board, net, at, diameter_mm, drill_mm))
