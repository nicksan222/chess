//! Which squares each Hall-sensor expander reads, and on which channel.
//!
//! Hand-maintained mirror of `hardware/shared/hall_banks.py`;
//! `hardware/shared/tests/test_firmware_hall_banks.py` parses this table and
//! fails if it disagrees with the contract.

use chess::Square;

/// Seven-bit I2C address of bank zero; bank `n` answers at `FIRST_ADDRESS + n`.
pub const FIRST_ADDRESS: u8 = 0x20;

/// A table of square names, checked at compile time.
macro_rules! banks {
    ($([$($square:ident),+ $(,)?]),+ $(,)?) => {
        [$([$(Square::$square),+]),+]
    };
}

/// The square on each expander channel, one row per bank in address order. Each
/// bank reads four ranks of two files: P0–P3 serve its lower ranks and P4–P7
/// its higher ones. File H lies nearest the screen.
const BANKS: [[Square; HallBank::CHANNELS]; HallBank::COUNT] = banks![
    //P0 P1  P2  P3  P4  P5  P6  P7
    [H1, H2, G1, G2, H3, H4, G3, G4],
    [H5, H6, G5, G6, H7, H8, G7, G8],
    [F1, F2, E1, E2, F3, F4, E3, E4],
    [F5, F6, E5, E6, F7, F8, E7, E8],
    [D1, D2, C1, C2, D3, D4, C3, C4],
    [D5, D6, C5, C6, D7, D8, C7, C8],
    [B1, B2, A1, A2, B3, B4, A3, A4],
    [B5, B6, A5, A6, B7, B8, A7, A8],
];

/// One TCA9554 expander and the block of squares it reads.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HallBank {
    index: u8,
}

impl HallBank {
    /// Number of expanders on the board.
    pub const COUNT: usize = 8;
    /// Input channels on one expander, one per square.
    pub const CHANNELS: usize = 8;

    /// Every bank, in the address order the board is scanned.
    pub fn all() -> [Self; Self::COUNT] {
        [0, 1, 2, 3, 4, 5, 6, 7].map(|index| Self { index })
    }

    pub const fn address(self) -> u8 {
        FIRST_ADDRESS + self.index
    }

    /// The squares on channels P0–P7.
    pub const fn squares(self) -> &'static [Square; Self::CHANNELS] {
        &BANKS[self.index as usize]
    }

    /// Diagonal-corner name such as "H1-G4", matching the contract's labels.
    pub fn label(self) -> String {
        let squares = self.squares();
        format!("{}-{}", squares[0], squares[Self::CHANNELS - 1]).to_ascii_uppercase()
    }
}

#[cfg(test)]
mod tests {
    use std::collections::HashSet;

    use super::*;

    #[test]
    fn banks_cover_every_square_exactly_once() {
        let squares: HashSet<_> = BANKS.iter().flatten().collect();
        assert_eq!(squares.len(), 64);
    }

    /// The square's rank and file as zero-based numbers.
    fn rank_and_file(square: Square) -> (u8, u8) {
        let index = square.index().value();
        (index / Square::FILES, index % Square::FILES)
    }

    /// From the screen's edge, file H is nearest and rank 1 is on the left.
    #[test]
    fn each_bank_is_four_ranks_by_two_files_split_into_halves() {
        for (number, bank) in (0..).zip(HallBank::all()) {
            for (channel, &square) in (0..).zip(bank.squares()) {
                let (half, file, rank) = (channel / 4, channel / 2 % 2, channel % 2);
                assert_eq!(
                    rank_and_file(square),
                    (
                        number % 2 * 4 + half * 2 + rank,
                        7 - (number / 2 * 2 + file)
                    ),
                    "bank {number} channel {channel}"
                );
            }
        }
    }

    #[test]
    fn a_label_names_the_first_and_last_square() {
        let labels = HallBank::all().map(HallBank::label);
        assert_eq!(
            labels,
            [
                "H1-G4", "H5-G8", "F1-E4", "F5-E8", "D1-C4", "D5-C8", "B1-A4", "B5-A8"
            ]
        );
    }

    #[test]
    fn addresses_are_consecutive_from_the_first_strap() {
        let addresses = HallBank::all().map(HallBank::address);
        assert_eq!(addresses, [0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27]);
    }
}
