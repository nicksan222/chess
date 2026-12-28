"""Materialise layer stack, planes, holes, alignment marks and silkscreen."""

import math

import pcbnew

from ...geometry import Side
from ...net import Net
from ..layout import BoardLayout, Fiducial, MountingHole
from ..outline import BoardOutline
from .silkscreen import render_label, render_line
from .units import native_point
from .zones import render_planes, render_rule_areas


def configure_board[BoardNet: Net](
    board: pcbnew.BOARD, layout: BoardLayout[BoardNet]
) -> None:
    if layout.copper_layers not in (2, 4, 6, 8):
        raise ValueError("supported copper layer counts are 2, 4, 6 and 8")
    for dimension in (
        layout.thickness_mm,
        layout.minimum_clearance_mm,
        layout.minimum_track_width_mm,
        layout.edge_clearance_mm,
    ):
        if dimension is not None and (not math.isfinite(dimension) or dimension <= 0):
            raise ValueError("layout dimensions must be finite and positive")
    if layout.stackup is not None:
        layout.stackup.require(
            copper_layers=layout.copper_layers, thickness_mm=layout.thickness_mm
        )
    board.SetCopperLayerCount(layout.copper_layers)
    settings = board.GetDesignSettings()
    settings.SetBoardThickness(pcbnew.FromMM(layout.thickness_mm))
    if layout.minimum_clearance_mm is not None:
        settings.m_MinClearance = pcbnew.FromMM(layout.minimum_clearance_mm)
    if layout.minimum_track_width_mm is not None:
        settings.m_TrackMinWidth = pcbnew.FromMM(layout.minimum_track_width_mm)
    if layout.edge_clearance_mm is not None:
        settings.m_CopperEdgeClearance = pcbnew.FromMM(layout.edge_clearance_mm)
    if layout.identity is not None:
        title = pcbnew.TITLE_BLOCK()
        title.SetTitle(layout.identity.name)
        title.SetRevision(layout.identity.revision)
        title.SetDate(layout.identity.date)
        board.SetTitleBlock(title)


def _board_feature(
    board: pcbnew.BOARD, reference: str, value: str, position: pcbnew.VECTOR2I
) -> pcbnew.FOOTPRINT:
    """A footprint that belongs to the bare board, so nobody buys or places it."""
    footprint = pcbnew.FOOTPRINT(board)
    footprint.SetReference(reference)
    footprint.SetValue(value)
    footprint.SetPosition(position)
    footprint.SetBoardOnly(True)
    footprint.SetExcludedFromBOM(True)
    footprint.SetExcludedFromPosFiles(True)
    footprint.Reference().SetVisible(False)
    footprint.Value().SetVisible(False)
    return footprint


def _render_hole(
    board: pcbnew.BOARD, hole: MountingHole, outline: BoardOutline
) -> None:
    if not math.isfinite(hole.diameter_mm):
        raise ValueError("mounting hole diameter must be finite")
    if (
        hole.diameter_mm <= 0
        or outline.copper_margin(hole.center) <= hole.diameter_mm / 2
    ):
        raise ValueError("mounting hole must lie inside the board")
    footprint = _board_feature(
        board, hole.reference, "Mounting hole", native_point(hole.center, outline)
    )
    pad = pcbnew.PAD(footprint)
    pad.SetPosition(footprint.GetPosition())
    diameter = pcbnew.FromMM(hole.diameter_mm)
    pad.SetSize(pcbnew.VECTOR2I(diameter, diameter))
    pad.SetDrillSize(pcbnew.VECTOR2I(diameter, diameter))
    pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
    pad.SetLayerSet(pad.UnplatedHoleMask())
    footprint.Add(pad)
    board.Add(footprint)


def _render_fiducial(
    board: pcbnew.BOARD, mark: Fiducial, outline: BoardOutline
) -> None:
    if outline.copper_margin(mark.center) < mark.mask_mm / 2:
        raise ValueError(f"{mark.reference}: mask opening must lie inside the board")
    footprint = _board_feature(
        board, mark.reference, "Fiducial", native_point(mark.center, outline)
    )
    pad = pcbnew.PAD(footprint)
    pad.SetPosition(footprint.GetPosition())
    diameter = pcbnew.FromMM(mark.copper_mm)
    pad.SetSize(pcbnew.VECTOR2I(diameter, diameter))
    pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    pad.SetProperty(pcbnew.PAD_PROP_FIDUCIAL_GLBL)
    layers = pcbnew.LSET()
    layers.AddLayer(pcbnew.F_Cu)
    layers.AddLayer(pcbnew.F_Mask)
    pad.SetLayerSet(layers)
    pad.SetLocalSolderMaskMargin(pcbnew.FromMM((mark.mask_mm - mark.copper_mm) / 2))
    footprint.Add(pad)
    board.Add(footprint)
    if mark.side is Side.BOTTOM:
        footprint.Flip(footprint.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)


def render_layout[BoardNet: Net](
    board: pcbnew.BOARD, layout: BoardLayout[BoardNet], outline: BoardOutline
) -> None:
    """Add every board feature that belongs to no component."""
    references = [footprint.GetReference() for footprint in board.GetFootprints()]
    references += [feature.reference for feature in (*layout.holes, *layout.fiducials)]
    if not all(references) or len(set(references)) != len(references):
        raise ValueError("mounting holes and fiducials require unique references")
    for hole in layout.holes:
        _render_hole(board, hole, outline)
    for mark in layout.fiducials:
        _render_fiducial(board, mark, outline)
    for label in layout.labels:
        render_label(board, label, outline)
    for line in layout.lines:
        render_line(board, line, outline)
    render_planes(board, layout, outline)
    render_rule_areas(board, layout, outline)
