"""The tracks that `clock_edges.py` and `ribbon.py` simulate are those of the finished board.

Every line is measured from the pin that drives it to the farthest pin on its net. The
simulated length must cover it, but not by so much that it describes another board.
"""

from pathlib import Path

import pcbnew
import pytest

from pcb.board.board import Board
from pcb.board.design_rules import SCREEN_CLOCK_TRACK_MM
from pcb.board.nets import BoardNet
from pcb.board.signals.clock_edges import (
    BUFFER_PIECE_MM,
    DISPLAY_CLOCK_TRACK_MM,
    DISPLAY_TRACK_MM,
    FIRST_LED_TRACK_MM,
    FIRST_LED_WIDTH_MM,
    LED_BUFFER_TRACK_MM,
    RIBBON_PIECE_MM,
    TRACK_WIDTH_MM,
)
from pcb.board.stackup import STACKUP
from pcb.board.wiring.led_supply import FIRST_LINK_DATA_COLUMN_X_MM
from pcb.harness.checks.pcbnew.net_copper import net_tracks
from pcb.harness.checks.pcbnew.net_routes import NetRoute, RoutedTrack, net_routes
from shared.dimensions import PCB_SIZE_MM
from shared.electronics.references import ComponentReference as Ref

PI = "J1"
DISPLAY = (DISPLAY_TRACK_MM, TRACK_WIDTH_MM)
DISPLAY_CLOCK = (DISPLAY_CLOCK_TRACK_MM, SCREEN_CLOCK_TRACK_MM)
LED_BUFFER = (LED_BUFFER_TRACK_MM, TRACK_WIDTH_MM)
FIRST_LED = (FIRST_LED_TRACK_MM, FIRST_LED_WIDTH_MM)
# Each simulated line, the part at its start, and the length and width in its simulation.
LINES = {
    BoardNet.LCD_SCLK_R: (Ref.DISPLAY_CLOCK_SERIES, DISPLAY_CLOCK),
    BoardNet.LCD_MOSI_R: (Ref.DISPLAY_DATA_SERIES, DISPLAY_CLOCK),
    BoardNet.LCD_CS_N: (PI, DISPLAY),
    BoardNet.LCD_DC: (PI, DISPLAY),
    BoardNet.LCD_RST_N: (PI, DISPLAY),
    BoardNet.LCD_MISO: (PI, DISPLAY),
    BoardNet.LED_CLK_R: (Ref.LED_CLOCK_HOST_SERIES, LED_BUFFER),
    BoardNet.LED_DATA_R: (Ref.LED_DATA_HOST_SERIES, LED_BUFFER),
    BoardNet.LED_CLK_5V: (Ref.LED_CLOCK_TERMINATION, FIRST_LED),
    BoardNet.LED_DATA_5V: (Ref.LED_DATA_TERMINATION, FIRST_LED),
}
# The nets behind the second resistors, with the parts at their two ends.
CLOCK_PIECES = {
    BoardNet.LCD_SCLK_CABLE: {Ref.DISPLAY_CLOCK_CABLE_SERIES, Ref.DISPLAY_CONNECTOR},
    BoardNet.LCD_MOSI_CABLE: {Ref.DISPLAY_DATA_CABLE_SERIES, Ref.DISPLAY_CONNECTOR},
}
RIBBON_PIECES = {
    BoardNet.LCD_CS_N_CABLE: {Ref.DISPLAY_SELECT_SERIES, Ref.DISPLAY_CONNECTOR},
    BoardNet.LCD_RST_N_CABLE: {Ref.DISPLAY_RESET_SERIES, Ref.DISPLAY_CONNECTOR},
    BoardNet.LCD_DC_CABLE: {Ref.DISPLAY_COMMAND_SERIES, Ref.DISPLAY_CONNECTOR},
    BoardNet.LCD_MISO_CABLE: {Ref.DISPLAY_ANSWER_SERIES, Ref.DISPLAY_CONNECTOR},
}
BUFFER_PIECES = {
    BoardNet.LED_CLK_IN: {Ref.LED_CLOCK_BUFFER_SERIES, Ref.LED_LEVEL_SHIFTER},
    BoardNet.LED_DATA_IN: {Ref.LED_DATA_BUFFER_SERIES, Ref.LED_LEVEL_SHIFTER},
}


@pytest.fixture
def board(routed_file: Path) -> pcbnew.BOARD:
    return pcbnew.LoadBoard(str(routed_file))


def longest_way(net: BoardNet, route: NetRoute) -> tuple[RoutedTrack, ...]:
    """The tracks from the part at the start of a line to the farthest pin."""
    start = next(pin for pin in route.pins if pin.reference == LINES[net][0])
    farthest = max(route.pins, key=lambda pin: route.length_mm(start, pin))
    return route.way(start, farthest)


def length_mm(net: BoardNet, route: NetRoute) -> float:
    """Every via counts as the whole thickness of the board."""
    tracks_mm = sum(track.length_mm for track in longest_way(net, route))
    return tracks_mm + len(route.vias) * STACKUP.thickness_mm()


def check_simulated_lines(board: pcbnew.BOARD) -> None:
    for label, route in net_routes(board, LINES).items():
        net = BoardNet(label)
        simulated_mm, simulated_width_mm = LINES[net][1]
        if (routed_mm := length_mm(net, route)) > simulated_mm:
            raise ValueError(
                f"{label} is {routed_mm:.1f} mm long, simulated with {simulated_mm} mm"
            )
        widths_mm = {track.width_mm for track in longest_way(net, route)}
        if widths_mm != {simulated_width_mm}:
            raise ValueError(
                f"{label} is {sorted(widths_mm)} mm wide, "
                f"simulated with {simulated_width_mm} mm"
            )


def test_every_simulated_track_is_as_long_and_wide_as_the_routed_one(
    routed_board: Board, board: pcbnew.BOARD
) -> None:
    assert routed_board.host_header.reference == PI
    check_simulated_lines(board)


def test_no_simulated_track_is_much_longer_than_the_longest_routed_one(
    board: pcbnew.BOARD,
) -> None:
    routes = net_routes(board, LINES)
    for simulated in (DISPLAY, DISPLAY_CLOCK, LED_BUFFER, FIRST_LED):
        nets = [net for net, (_, line) in LINES.items() if line == simulated]
        longest_mm = max(length_mm(net, routes[net.label]) for net in nets)
        assert longest_mm > 0.9 * simulated[0], nets


@pytest.mark.parametrize(
    ("pieces", "width_mm", "simulated_mm"),
    [
        (CLOCK_PIECES, SCREEN_CLOCK_TRACK_MM, RIBBON_PIECE_MM),
        (RIBBON_PIECES, TRACK_WIDTH_MM, RIBBON_PIECE_MM),
        (BUFFER_PIECES, TRACK_WIDTH_MM, BUFFER_PIECE_MM),
    ],
    ids=["screen clock", "ribbon", "buffer"],
)
def test_the_second_resistors_are_as_near_to_the_input_as_simulated(
    board: pcbnew.BOARD,
    pieces: dict[BoardNet, set[Ref]],
    width_mm: float,
    simulated_mm: float,
) -> None:
    lengths_mm: list[float] = []
    for label, route in net_routes(board, pieces).items():
        assert {pin.reference for pin in route.pins} == pieces[BoardNet(label)]
        assert not route.vias
        way = route.way(*route.pins)
        assert {track.width_mm for track in way} == {width_mm}
        lengths_mm.append(sum(track.length_mm for track in way))
    assert 0.8 * simulated_mm < max(lengths_mm) <= simulated_mm


def test_a_detour_to_the_first_led_is_noticed(board: pcbnew.BOARD) -> None:
    """The data line runs down one column, which is moved 5 mm further out here."""
    column = pcbnew.FromMM(PCB_SIZE_MM[0] / 2 + FIRST_LINK_DATA_COLUMN_X_MM)
    for track in net_tracks(board, BoardNet.LED_DATA_5V.label):
        for end, move in (
            (track.GetStart(), track.SetStart),
            (track.GetEnd(), track.SetEnd),
        ):
            if end.x == column:
                move(pcbnew.VECTOR2I(end.x - pcbnew.FromMM(5.0), end.y))
    with pytest.raises(ValueError, match=r"LED_DATA_5V is 6\d\.\d mm long"):
        check_simulated_lines(board)


def test_a_narrower_track_is_noticed(board: pcbnew.BOARD) -> None:
    for track in net_tracks(board, BoardNet.LED_CLK_5V.label):
        track.SetWidth(pcbnew.FromMM(TRACK_WIDTH_MM))
    with pytest.raises(ValueError, match=r"LED_CLK_5V is \[0.2\] mm wide"):
        check_simulated_lines(board)


def test_a_screen_clock_in_two_widths_is_noticed(board: pcbnew.BOARD) -> None:
    first, *_ = (
        track
        for track in net_tracks(board, BoardNet.LCD_SCLK_R.label)
        if not isinstance(track, pcbnew.PCB_VIA)
    )
    first.SetWidth(pcbnew.FromMM(TRACK_WIDTH_MM))
    with pytest.raises(ValueError, match=r"LCD_SCLK_R is \[0.127, 0.2\] mm wide"):
        check_simulated_lines(board)
