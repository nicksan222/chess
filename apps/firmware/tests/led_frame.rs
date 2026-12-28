//! One frame, byte by byte, against `led_frame.txt`. The tests of the circuit board
//! clock the same file through its wiring, so both sides keep to the same bytes.

use chess::Square;
use embedded_graphics::pixelcolor::Rgb888;
use firmware::{
    hardware::leds::{Brightness, LedFrame, encode},
    tuning::Tuning,
};

const FRAME: &str = include_str!("led_frame.txt");

/// Every colour names its square, as the head of the file explains.
fn frame_that_names_its_squares() -> LedFrame {
    let mut frame = LedFrame::DARK;
    for square in Square::all() {
        let index = square.index().value();
        let (rank, file) = (index / Square::FILES + 1, index % Square::FILES + 1);
        frame.set(square, Rgb888::new(0x10 + file, 0x20 + rank, 0x30));
    }
    frame
}

#[test]
fn a_frame_goes_out_as_it_was_clocked_through_the_board() {
    let sent = encode(
        &frame_that_names_its_squares(),
        Brightness::from_level(1),
        Tuning::DEFAULT.leds.colour_order,
    );
    let lines: Vec<_> = FRAME
        .lines()
        .filter(|line| !line.starts_with('#'))
        .collect();
    assert_eq!(sent.len(), 4 * lines.len());
    for (line, word) in lines.into_iter().zip(sent.chunks(4)) {
        let mut fields = line.split_whitespace();
        let name = fields.next();
        let expected: Vec<_> = fields
            .map(|byte| u8::from_str_radix(byte, 16).unwrap())
            .collect();
        assert_eq!(word, expected, "{name:?}");
    }
}
