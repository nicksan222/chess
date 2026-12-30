"""The magnet of a piece switches its own sensor, and a lifted piece frees its square.

Every square is calculated at the worst of size, material, temperature, heights and gaps,
with all other pieces of the set crowded around it. `piece_field.py` lists what the model
leaves out. Real magnets and sensors are measured in the bench checks `sensor-magnet` and
`all-squares`.
"""

from dataclasses import dataclass, replace
from math import cos, hypot, isclose, pi, sqrt, tau

import pytest

from pcb.board.board import Board
from pcb.board.piece_field import (
    COLDEST_CELSIUS,
    EARTH_FIELD_MILLITESLA,
    ELEMENT_ABOVE_BOARD_MM,
    ELEMENT_OFF_CENTRE_MM,
    DiscMagnet,
    MagnetType,
    SeatedPieces,
    empty_square_fields,
    occupied_square_fields,
)
from shared.components import HALL_SENSOR
from shared.dimensions import PIECE_LOCATING_FOOT_HEIGHT_MM, SQUARE_SIZE_MM

BOARD = Board()
APPROVED = MagnetType.approved()
SEATED = SeatedPieces.approved()
# TI SLVSDC7H 6.6, in millitesla for either pole, over all supplies and temperatures: the
# lowest and the highest operate point BOP and the lowest release point BRP.
THRESHOLDS = {
    "DRV5032FADBZR": (1.5, 4.8, 0.5),
    "DRV5032AJDBZR": (4.0, 9.5, 3.0),
    "DRV5032ZEDBZR": (33.0, 63.0, 30.0),
}
# Section 8.2.1.2: a magnet must give more than the highest BOP "to reliably activate the
# sensor", and less than the lowest BRP "to reliably release" it.
MAY_SWITCH, SURELY_SWITCHES, SURELY_RELEASES = THRESHOLDS[HALL_SENSOR.mpn]


def missed_pieces(
    magnet: MagnetType = APPROVED,
    seated: SeatedPieces = SEATED,
    board: Board = BOARD,
) -> list[str]:
    return [
        f"{square}: {field:.2f} mT, the sensor needs more than {SURELY_SWITCHES} mT"
        for square, field in occupied_square_fields(board, magnet, seated).items()
        if field <= SURELY_SWITCHES
    ]


def stuck_squares(
    magnet: MagnetType = APPROVED, seated: SeatedPieces = SEATED
) -> list[str]:
    return [
        f"{square}: {field:.2f} mT, the sensor lets go below {SURELY_RELEASES} mT"
        for square, field in empty_square_fields(BOARD, magnet, seated).items()
        if field >= SURELY_RELEASES
    ]


def test_every_piece_switches_the_sensor_of_its_own_square() -> None:
    assert not missed_pieces()


def test_every_square_is_free_once_its_piece_is_lifted() -> None:
    assert not stuck_squares()


def test_a_piece_on_the_line_between_two_squares_switches_neither() -> None:
    crowd = max(empty_square_fields(BOARD, APPROVED, SEATED).values())
    piece = APPROVED.strongest(COLDEST_CELSIUS).field_millitesla(
        SQUARE_SIZE_MM / 2 - SEATED.plate_play_mm, SEATED.lowest_mm
    )
    assert abs(piece) + crowd < MAY_SWITCH


# Remanence of the grades at 20 °C: Arnold Magnetic Technologies, catalogue 151021.
N35, N40, N42 = (1.17, 1.25), (1.25, 1.32), (1.28, 1.35)


@pytest.mark.parametrize(
    "magnet",
    [MagnetType(10, 2, N42), MagnetType(8, 1, N35), MagnetType(5, 2, N40)],
    ids=["10 x 2 mm N42", "8 x 1 mm N35", "5 x 2 mm N40"],
)
def test_a_larger_magnet_would_hold_the_squares_around_it(magnet: MagnetType) -> None:
    assert not missed_pieces(magnet)
    assert "E4: " in " ".join(stuck_squares(magnet))


@pytest.mark.parametrize(
    "magnet",
    [replace(APPROVED, diameter_mm=5), replace(APPROVED, remanence_tesla=N35)],
    ids=["5 x 1 mm", "6 x 1 mm N35"],
)
def test_a_weaker_magnet_would_be_missed_on_every_square(magnet: MagnetType) -> None:
    assert len(missed_pieces(magnet)) == 64


@pytest.mark.parametrize(
    "higher_mm",
    [0.2, PIECE_LOCATING_FOOT_HEIGHT_MM],
    ids=["magnet higher in the foot", "piece beside its groove"],
)
def test_a_magnet_that_is_held_higher_would_be_missed(higher_mm: float) -> None:
    higher = replace(SEATED, highest_mm=SEATED.highest_mm + higher_mm)
    assert missed_pieces(seated=higher)


def test_a_less_sensitive_sensor_would_miss_the_pieces() -> None:
    strongest = max(occupied_square_fields(BOARD, APPROVED, SEATED).values())
    for part_number in ("DRV5032AJDBZR", "DRV5032ZEDBZR"):
        _, needed, _ = THRESHOLDS[part_number]
        assert strongest < needed


@dataclass(frozen=True)
class SubstituteSensor:
    """A sensor that `hall_sensor.py` names, with its element in another place."""

    surely_switches: float
    surely_releases: float
    element_above_board_mm: tuple[float, float] = ELEMENT_ABOVE_BOARD_MM
    element_off_centre_mm: float = ELEMENT_OFF_CENTRE_MM

    def seated(self) -> SeatedPieces:
        low, high = ELEMENT_ABOVE_BOARD_MM
        lowest, highest = self.element_above_board_mm
        aside = self.element_off_centre_mm - ELEMENT_OFF_CENTRE_MM
        return replace(
            SEATED,
            lowest_mm=SEATED.lowest_mm + high - highest,
            highest_mm=SEATED.highest_mm + low - lowest,
            plate_play_mm=SEATED.plate_play_mm + aside,
        )

    def weakest_piece(self) -> float:
        return min(occupied_square_fields(BOARD, APPROVED, self.seated()).values())

    def strongest_crowd(self) -> float:
        return max(empty_square_fields(BOARD, APPROVED, self.seated()).values())


# TI SLYS042D 7.6, stated at 25 °C only; figure 8-6 puts the element where the approved
# sensor has it.
TMAG5231 = SubstituteSensor(4.0, 1.2)
# Diodes DS41112 rev. 3-2, page 4, over -40 to 85 °C. Page 7: the body is 1.0 to 1.3 mm high
# and stands 0.013 to 0.1 mm off the board; the element lies 0.595 to 0.715 mm below its top.
AH1912 = SubstituteSensor(4.2, 1.2, (1.013 - 0.715, 1.4 - 0.595), 0.25)
# Toshiba TCS40DPR, 2015-04-03, page 3 at 25 °C. Pages 5 and 6: the body is 0.75 to 0.88 mm
# high, the element lies 0.4 +-0.1 mm below its top and 0.25 +-0.15 mm off its middle.
TCS40 = SubstituteSensor(4.4, 0.9, (0.75 - 0.5, 0.88 - 0.3), 0.4)


@pytest.mark.parametrize("sensor", [TMAG5231, AH1912], ids=["TMAG5231C1D", "AH1912"])
def test_two_substitute_sensors_see_every_piece_on_paper(
    sensor: SubstituteSensor,
) -> None:
    assert sensor.weakest_piece() > sensor.surely_switches
    assert sensor.strongest_crowd() < sensor.surely_releases


def test_the_third_substitute_sensor_needs_a_magnet_test() -> None:
    assert MAY_SWITCH < TCS40.weakest_piece() < TCS40.surely_switches
    assert TCS40.strongest_crowd() < TCS40.surely_releases


def test_a_sensor_beside_the_middle_of_its_square_would_miss_its_piece() -> None:
    board = Board()
    sensor = board.sensors["C6"]
    moved = replace(sensor.placement, x_mm=sensor.placement.x_mm + 2)
    object.__setattr__(sensor, "placement", moved)
    assert [line[:3] for line in missed_pieces(board=board)] == ["C6:"]


def test_the_heights_and_gaps_are_those_worked_out_by_hand() -> None:
    # Lowest: washer 0.8, screw head 3.0, plate 2.8, less the element at 0.73 mm.
    # Highest: gap 4.0, plate 3.2, less the element at 0.57 mm. Then a board that is 0.18
    # thin, a case that is 0.06 too high, a plate that bulges by 1.0 and a magnet 0.2 up.
    heights = (SEATED.lowest_mm, SEATED.highest_mm)
    assert tuple(round(height, 3) for height in heights) == (5.87, 8.07)
    # A piece: 0.25 in its groove, the magnet 0.5 in the foot. The plate: 0.2 around its
    # own screws, 0.6 around those of the board, the element 0.07 in its package.
    gaps = (SEATED.piece_play_mm, SEATED.plate_play_mm)
    assert tuple(round(gap, 3) for gap in gaps) == (0.75, 0.87)


# --- The model against other ways to calculate the same field -------------------

DISCS = [DiscMagnet(6, 1, 1.35), DiscMagnet(10, 2, 1.3), DiscMagnet(5, 5, 1.17)]


def equation_of_the_sensor_maker(magnet: DiscMagnet, distance_mm: float) -> float:
    """TI SLVSDC7H 8.2.1.2, equation 2: the field on the axis of a cylinder."""

    def share(length_mm: float) -> float:
        return length_mm / sqrt((0.5 * magnet.diameter_mm) ** 2 + length_mm**2)

    far = distance_mm + magnet.thickness_mm
    return 1000 * magnet.remanence_tesla / 2 * (share(far) - share(distance_mm))


def charged_faces(magnet: DiscMagnet, beside_mm: float, below_mm: float) -> float:
    """The two flat faces as sheets of magnetic charge, cut into small patches."""
    rings, sectors = 40, 60
    ring_mm = magnet.diameter_mm / 2 / rings

    def face(depth_mm: float) -> float:
        pull = 0.0
        for ring in range(rings):
            radius = (ring + 0.5) * ring_mm
            patch = radius * ring_mm * tau / sectors
            for sector in range(sectors):
                along = radius * cos((sector + 0.5) * tau / sectors)
                apart = sqrt(radius**2 + beside_mm**2 - 2 * beside_mm * along)
                pull += patch * depth_mm / hypot(apart, depth_mm) ** 3
        return pull

    charge = 1000 * magnet.remanence_tesla / (4 * pi)
    return charge * (face(below_mm) - face(below_mm + magnet.thickness_mm))


@pytest.mark.parametrize("magnet", DISCS)
def test_below_the_magnet_the_model_is_the_equation_of_the_sensor_maker(
    magnet: DiscMagnet,
) -> None:
    for distance_mm in (1, 6, 8, 25):
        assert isclose(
            magnet.field_millitesla(0, distance_mm),
            equation_of_the_sensor_maker(magnet, distance_mm),
        )


@pytest.mark.parametrize("magnet", DISCS)
def test_beside_the_magnet_the_model_is_the_field_of_two_charged_faces(
    magnet: DiscMagnet,
) -> None:
    for beside_mm in (2.5, 5, 20, 40, 57):
        assert isclose(
            magnet.field_millitesla(beside_mm, 6),
            charged_faces(magnet, beside_mm, 6),
            rel_tol=1e-3,
        )


# The 31 squares nearest to E4, in squares beside and above it, and how many there are.
CROWD_AROUND_E4 = {
    (1, 0): 4,
    (1, 1): 4,
    (2, 0): 4,
    (2, 1): 8,
    (2, 2): 4,
    (3, 0): 4,
    (3, 1): 3,
}
LEVEL_WITH_THE_SENSORS = SeatedPieces(0, 0, 0, 0, 0, 0)


@pytest.mark.parametrize(
    ("pitch_mm", "nearer_mm", "light_higher_mm"),
    [(40, 0, 0), (40, 2, 0), (39.2, 0, 0), (40, 0, 8)],
    ids=["exact", "pieces 2 mm nearer", "plate 2 % too small", "light squares higher"],
)
def test_a_crowd_adds_up_like_31_small_magnets(
    pitch_mm: float, nearer_mm: float, light_higher_mm: float
) -> None:
    disc = APPROVED.strongest(COLDEST_CELSIUS)
    volume_mm3 = pi / 4 * disc.diameter_mm**2 * disc.thickness_mm
    by_hand = 0.0
    for (right, up), pieces in CROWD_AROUND_E4.items():
        beside_mm = hypot(
            right * pitch_mm - nearer_mm, max(up * pitch_mm - nearer_mm, 0)
        )
        # E4 is light, so every second square from it is light as well.
        above_mm = light_higher_mm if (right + up) % 2 == 0 else 0
        shape = beside_mm**2 - 2 * above_mm**2
        by_hand += pieces * shape / hypot(beside_mm, above_mm) ** 5
    by_hand *= 1000 * disc.remanence_tesla * volume_mm3 / (4 * pi)
    seated = replace(
        LEVEL_WITH_THE_SENSORS,
        lowest_mm=light_higher_mm,
        dark_square_depth_mm=light_higher_mm,
        piece_play_mm=nearer_mm,
        plate_scale_error=1 - pitch_mm / SQUARE_SIZE_MM,
    )
    calculated = empty_square_fields(BOARD, APPROVED, seated)["E4"]
    assert isclose(calculated, by_hand + EARTH_FIELD_MILLITESLA, rel_tol=0.01)


@pytest.mark.parametrize("corner", ["A1", "A8", "H1", "H8"])
def test_a_plate_can_shift_the_whole_crowd_towards_a_corner(corner: str) -> None:
    # All pieces lie on the same two sides of a corner, so the shift of the plate brings
    # them as near as if each had moved alone.
    plate = replace(LEVEL_WITH_THE_SENSORS, plate_play_mm=2)
    pieces = replace(LEVEL_WITH_THE_SENSORS, piece_play_mm=2)
    assert isclose(
        empty_square_fields(BOARD, APPROVED, plate)[corner],
        empty_square_fields(BOARD, APPROVED, pieces)[corner],
        rel_tol=0.01,
    )
