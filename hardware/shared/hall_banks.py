"""Chess names of the physical squares, and which expander reads each of them.

Role: the single source of truth for two mappings. `square_at` names the square at a
physical place on the board; `banks` says which squares each Hall-sensor GPIO expander
reads, on which channel (P0-P7), and at which I2C address. `dimensions/board.py` builds
`HALL_BANKS` from it; `wiring.py` and the PCB assemblies must agree with it, as must the
host acquisition contract in `docs/host.md` and the firmware's hand-maintained table in
`apps/firmware/src/hardware/hall/bank.rs` (checked by `tests/test_firmware_hall_banks.py`).

White sits at -X and Black at +X, so ranks run along X and files along Y; the h-file is
beside the control strip. Expanders and LEDs are wired by physical place, and only
`square_at` knows the chess names, so turning the board again would change one function.

A bank is a block of 4 x 2 squares, eight for the eight expander channels. Keeping a
bank's sensors adjacent keeps its sense nets short. Changing the block shape changes the
channel order and the PCB routing together.
"""

from dataclasses import dataclass

# Chess file letters, a-file first. Also fixes the 8x8 grid size used for validation.
FILES = "ABCDEFGH"
# A bank is a block of 4 columns x 2 rows (8 squares = the 8 expander pins).
BANK_COLUMNS = 4
BANK_ROWS = 2
# The expander package has one pin bank per side, so a bank splits into a left and
# a right half of this many columns each (see HallBank.members).
_BANK_HALF_COLUMNS = BANK_COLUMNS // 2


@dataclass(frozen=True, order=True, slots=True)
class SquarePosition:
    """A square's zero-based file and rank coordinates.

    `file_index` 0 is the A file and `rank` 0 is rank 1 (White's back rank), so
    A1 is (0, 0). Hashable and ordered so squares can key dicts and sort stably.
    """

    file_index: int
    rank: int

    def __post_init__(self) -> None:
        # Reject out-of-board coordinates at construction so no later code needs to.
        if self.file_index not in range(len(FILES)) or self.rank not in range(
            len(FILES)
        ):
            raise ValueError(
                f"invalid square coordinates {(self.file_index, self.rank)}"
            )

    @classmethod
    def parse(cls, name: str) -> "SquarePosition":
        """Parse standard chess notation without exposing its string encoding.

        Case-insensitive and whitespace-tolerant ("e4", " E4 "); anything else,
        including an out-of-range rank, raises ValueError.
        """
        text = name.strip().upper()
        if len(text) < 2 or text[0] not in FILES:
            raise ValueError(f"invalid square {name!r}")
        try:
            return cls(FILES.index(text[0]), int(text[1:]) - 1)
        except ValueError as error:
            raise ValueError(f"invalid square {name!r}") from error

    @property
    def name(self) -> str:
        """Standard notation, e.g. "E4"; used in net names and references."""
        return f"{FILES[self.file_index]}{self.rank + 1}"


def square_at(column: int, row: int) -> SquarePosition:
    """The square at a physical place: column 0 is the lowest X, row 0 the lowest Y.

    Seen by White, who sits at -X, the a-file is on the left: at +Y.
    """
    return SquarePosition(file_index=len(FILES) - 1 - row, rank=column)


@dataclass(frozen=True)
class HallBank:
    """One GPIO expander and the 4x2 block of squares whose Hall sensors it reads.

    `first_column`/`first_row` locate the block's lower-left square on the board;
    `index` orders the banks (see `banks()`) and also selects the I2C address straps.
    """

    index: int
    first_column: int
    first_row: int

    @property
    def members(self) -> tuple[SquarePosition, ...]:
        """P0–P3 serve the left half; P4–P7 the right, matching the package sides.

        The tuple position is the expander channel number (P-port index), so this
        order is a contract with the PCB wiring and the host contract in `docs/host.md`.
        """
        return tuple(
            square_at(
                self.first_column + half * _BANK_HALF_COLUMNS + column,
                self.first_row + row,
            )
            for half in range(2)
            for row in range(BANK_ROWS)
            for column in range(_BANK_HALF_COLUMNS)
        )

    @property
    def label(self) -> str:
        """Lower-left and upper-right square, "H1-G4"; used in sheet and file names."""
        first = square_at(self.first_column, self.first_row)
        last = square_at(
            self.first_column + BANK_COLUMNS - 1,
            self.first_row + BANK_ROWS - 1,
        )
        return f"{first.name}-{last.name}"

    @property
    def address(self) -> int:
        """7-bit I2C address: base 0x20 plus the bank index (A0-A2 straps).

        Must match `straps` and the 0x20-0x27 map in `docs/host.md`.
        """
        return 0x20 + self.index

    @property
    def straps(self) -> tuple[bool, bool, bool]:
        """A0, A1, A2; true is VCC and false is GND.

        The strap bits are the binary digits of `index`, so each bank gets a
        unique address on the shared bus without any jumpers or configuration.
        """
        return (
            bool(self.index & 0b001),
            bool(self.index & 0b010),
            bool(self.index & 0b100),
        )

    def centre(self, pitch: float, span: float) -> tuple[float, float]:
        """Block centre in board mm (origin at board centre, Y up).

        `pitch` is the square size and `span` the playing-area width, passed in so
        this module stays free of the dimensions package (no import cycle).
        """
        return (
            (self.first_column + BANK_COLUMNS / 2) * pitch - span / 2,
            (self.first_row + BANK_ROWS / 2) * pitch - span / 2,
        )


def banks(grid_count: int) -> tuple[HallBank, ...]:
    """Tile the grid with banks, left to right then bottom to top.

    Bank order is the bank index, hence the address; reordering renumbers the
    expanders on the real board.
    """
    return tuple(
        HallBank(index, column, row)
        for index, (column, row) in enumerate(
            (column, row)
            for row in range(0, grid_count, BANK_ROWS)
            for column in range(0, grid_count, BANK_COLUMNS)
        )
    )
