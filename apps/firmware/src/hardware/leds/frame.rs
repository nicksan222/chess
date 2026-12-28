//! One colour for each square, and where each square sits on the LED chain.

use chess::Square;
use embedded_graphics::pixelcolor::{Rgb888, RgbColor};

/// LEDs on the chain, one under each square.
pub const LED_COUNT: usize = 64;

const FILES: usize = 8;

/// The colour of every square, addressed the way a chess player would.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LedFrame {
    /// In chain order, so encoding walks the array once.
    colours: [Rgb888; LED_COUNT],
}

impl LedFrame {
    /// Every LED off.
    pub const DARK: Self = Self::filled(Rgb888::BLACK);

    /// Every LED in one colour.
    pub const fn filled(colour: Rgb888) -> Self {
        Self {
            colours: [colour; LED_COUNT],
        }
    }

    pub fn set(&mut self, square: Square, colour: Rgb888) {
        self.colours[chain_index(square)] = colour;
    }

    pub fn colour(&self, square: Square) -> Rgb888 {
        self.colours[chain_index(square)]
    }

    pub fn is_dark(&self) -> bool {
        self.colours.iter().all(|&colour| colour == Rgb888::BLACK)
    }

    /// The colours in the order the chain takes them.
    pub fn chain(&self) -> impl Iterator<Item = Rgb888> {
        self.colours.iter().copied()
    }
}

impl Default for LedFrame {
    fn default() -> Self {
        Self::DARK
    }
}

/// The chain starts at H1 and runs up the h-file, down the g-file and so on,
/// ending at A1.
fn chain_index(square: Square) -> usize {
    // Squares are numbered along the ranks, from A1 to H8.
    let index = usize::from(square.index().value());
    let (rank, file) = (index / FILES, index % FILES);
    let files_passed = FILES - 1 - file;
    let along_file = if files_passed.is_multiple_of(2) {
        rank
    } else {
        FILES - 1 - rank
    };
    files_passed * FILES + along_file
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The chain as the board is wired: back and forth from H1 to A1.
    const CHAIN: &str = "H1 H2 H3 H4 H5 H6 H7 H8 G8 G7 G6 G5 G4 G3 G2 G1 \
                         F1 F2 F3 F4 F5 F6 F7 F8 E8 E7 E6 E5 E4 E3 E2 E1 \
                         D1 D2 D3 D4 D5 D6 D7 D8 C8 C7 C6 C5 C4 C3 C2 C1 \
                         B1 B2 B3 B4 B5 B6 B7 B8 A8 A7 A6 A5 A4 A3 A2 A1";

    #[test]
    fn squares_follow_the_chain_of_the_turned_board() {
        let mut squares: Vec<Square> = Square::all().collect();
        squares.sort_by_key(|&square| chain_index(square));
        let names: Vec<String> = squares
            .iter()
            .map(|square| square.to_string().to_uppercase())
            .collect();
        assert_eq!(names, CHAIN.split_whitespace().collect::<Vec<_>>());
    }

    #[test]
    fn a_square_lights_its_own_led_only() {
        let mut frame = LedFrame::default();
        assert!(frame.is_dark());
        frame.set(Square::G8, Rgb888::GREEN);
        assert!(!frame.is_dark());
        assert_eq!(frame.colour(Square::G8), Rgb888::GREEN);
        assert_eq!(frame.colour(Square::H8), Rgb888::BLACK);
        let lit: Vec<usize> = frame
            .chain()
            .enumerate()
            .filter(|&(_, colour)| colour != Rgb888::BLACK)
            .map(|(index, _)| index)
            .collect();
        assert_eq!(lit, [8]);
        frame.set(Square::G8, Rgb888::BLACK);
        assert_eq!(frame, LedFrame::DARK);
    }
}
