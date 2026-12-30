//! The bytes an SK9822 chain takes for one frame.

use embedded_graphics::pixelcolor::{Rgb888, RgbColor};

use super::{Brightness, LED_COUNT, LedFrame, MAX_FRAME_CURRENT_MA, current::Fitted};

/// Zeros that tell the chain a new frame starts.
const START: [u8; 4] = [0x00; 4];
/// Clocks until the last LED shows its colours. An SK9822 does so in the first
/// clock after 32 zeros, an APA102 at once. Each LED passes the data on half a
/// clock late, so the last one is 31.5 clocks behind.
const END_CLOCKS: usize = 32 + 1 + LED_COUNT / 2;
/// Zeros for these clocks, in whole 32-bit words like the rest of the frame.
const END: [u8; END_CLOCKS.div_ceil(32) * 4] = [0x00; END_CLOCKS.div_ceil(32) * 4];
/// The three bits in front of the global level.
const LED_MARK: u8 = 0b1110_0000;

const FRAME_BYTES: usize = START.len() + LED_COUNT * 4 + END.len();

/// Which colour each LED takes first, second and third. The default is the order
/// in the data sheet of the ordered LED, SK9822-001 Rev B/1. The SK9822-A of the
/// same maker takes red, blue, green, so every order can be chosen without a new
/// build and the first lit board decides.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum ColourOrder {
    GreenRedBlue,
    #[default]
    BlueGreenRed,
    RedGreenBlue,
    RedBlueGreen,
    GreenBlueRed,
    BlueRedGreen,
}

impl ColourOrder {
    /// The order a setting's number stands for, or `None` for another number.
    pub const fn from_setting(number: u64) -> Option<Self> {
        match number {
            0 => Some(Self::GreenRedBlue),
            1 => Some(Self::BlueGreenRed),
            2 => Some(Self::RedGreenBlue),
            3 => Some(Self::RedBlueGreen),
            4 => Some(Self::GreenBlueRed),
            5 => Some(Self::BlueRedGreen),
            _ => None,
        }
    }

    fn arrange(self, colour: Rgb888) -> [u8; 3] {
        let (red, green, blue) = (colour.r(), colour.g(), colour.b());
        match self {
            Self::GreenRedBlue => [green, red, blue],
            Self::BlueGreenRed => [blue, green, red],
            Self::RedGreenBlue => [red, green, blue],
            Self::RedBlueGreen => [red, blue, green],
            Self::GreenBlueRed => [green, blue, red],
            Self::BlueRedGreen => [blue, red, green],
        }
    }
}

/// Encodes `frame`, scaled down where needed so that the LEDs never draw more
/// than [`MAX_FRAME_CURRENT_MA`].
pub fn encode(frame: &LedFrame, brightness: Brightness, order: ColourOrder) -> Vec<u8> {
    encode_within(frame, brightness, order, MAX_FRAME_CURRENT_MA)
}

/// Encodes `frame`, scaled down where needed so that the LEDs draw no more than
/// `limit_ma` and never more than [`MAX_FRAME_CURRENT_MA`].
pub fn encode_within(
    frame: &LedFrame,
    brightness: Brightness,
    order: ColourOrder,
    limit_ma: u32,
) -> Vec<u8> {
    let fitted = Fitted::new(frame, brightness, limit_ma.min(MAX_FRAME_CURRENT_MA));
    let mark = LED_MARK | fitted.brightness.level();
    let mut bytes = Vec::with_capacity(FRAME_BYTES);
    bytes.extend(START);
    for colour in frame.chain() {
        bytes.push(mark);
        bytes.extend(order.arrange(fitted.scale(colour)));
    }
    bytes.extend(END);
    bytes
}

/// A frame that switches every LED off.
pub(super) fn encode_blank() -> Vec<u8> {
    let mut bytes = Vec::with_capacity(FRAME_BYTES);
    bytes.extend(START);
    bytes.extend([LED_MARK, 0, 0, 0].repeat(LED_COUNT));
    bytes.extend(END);
    bytes
}

#[cfg(test)]
mod tests {
    use chess::Square;

    use super::*;
    use crate::hardware::leds::{
        WEAK_SUPPLY_FRAME_CURRENT_MA, frame_current_ma,
        model::{Latch, ModelChain},
    };

    const ORDERS: [ColourOrder; 6] = [
        ColourOrder::GreenRedBlue,
        ColourOrder::BlueGreenRed,
        ColourOrder::RedGreenBlue,
        ColourOrder::RedBlueGreen,
        ColourOrder::GreenBlueRed,
        ColourOrder::BlueRedGreen,
    ];

    fn levels() -> impl Iterator<Item = Brightness> {
        (0..=31).map(Brightness::from_level)
    }

    /// The current the bytes on the wire ask for, worked out without the driver:
    /// 1 mA for each LED plus 21 mA for each channel at full level and value.
    fn milliamps_on_the_wire(bytes: &[u8]) -> f64 {
        let leds = &bytes[4..4 + 64 * 4];
        leds.chunks(4)
            .map(|led| {
                assert_eq!(led[0] >> 5, 0b111, "every LED starts with its mark");
                let level = f64::from(led[0] & 0x1F) / 31.0;
                let channels: f64 = led[1..].iter().map(|&value| f64::from(value) / 255.0).sum();
                1.0 + 21.0 * level * channels
            })
            .sum()
    }

    /// Another colour for every LED.
    fn mixed() -> LedFrame {
        let mut mixed = LedFrame::DARK;
        for (index, square) in (0_u8..64).zip(Square::all()) {
            mixed.set(square, Rgb888::new(index * 4, 255 - index, 7));
        }
        mixed
    }

    /// Frames that stress rounding: full white, dim white, single colours, a lone
    /// LED and a mix.
    fn frames() -> Vec<LedFrame> {
        let mut lone = LedFrame::DARK;
        lone.set(Square::D4, Rgb888::WHITE);
        let mut frames: Vec<_> = [
            Rgb888::WHITE,
            Rgb888::new(254, 253, 251),
            Rgb888::new(1, 1, 1),
            Rgb888::RED,
            Rgb888::BLUE,
        ]
        .map(LedFrame::filled)
        .into();
        frames.extend([lone, mixed(), LedFrame::DARK]);
        frames
    }

    #[test]
    fn a_frame_starts_and_ends_with_zeros() {
        let bytes = encode(&mixed(), Brightness::MAX, ColourOrder::default());
        assert_eq!(bytes.len(), 272);
        assert_eq!(bytes[..4], [0x00; 4]);
        assert_eq!(bytes[260..], [0x00; 12]);
    }

    #[test]
    fn a_blank_frame_is_level_zero_and_no_colour() {
        let bytes = encode_blank();
        assert_eq!(bytes.len(), 272);
        assert_eq!(bytes[..4], [0x00; 4]);
        assert_eq!(bytes[4..260], [0xE0, 0, 0, 0].repeat(64));
        assert_eq!(bytes[260..], [0x00; 12]);
    }

    #[test]
    fn a_frame_sent_once_is_shown_by_every_led() {
        let encoded = |frame| encode(&frame, Brightness::MAX, ColourOrder::default());
        let mut wire: Vec<_> = frames().into_iter().map(encoded).collect();
        wire.push(encode_blank());
        // Zeros at the end of its own colours would help the last LED to show them.
        assert!(wire.iter().any(|bytes| bytes[259] & 1 == 1));
        for latch in [Latch::AtOnce, Latch::AfterZeros] {
            let mut chain = ModelChain::new(latch);
            for bytes in &wire {
                chain.send(bytes);
                assert_eq!(chain.shown(), bytes[4..260], "{latch:?}");
            }
        }
    }

    #[test]
    fn the_end_frame_of_the_data_sheet_would_show_each_frame_too_late() {
        let lit = encode(&mixed(), Brightness::MAX, ColourOrder::default());
        let drawn = [&lit[..260], &[0xFF; 4]].concat();
        let mut chain = ModelChain::new(Latch::AfterZeros);
        chain.send(&drawn);
        assert_eq!(chain.shown(), [0xE0, 0, 0, 0].repeat(64));
        chain.send(&drawn);
        assert_eq!(chain.shown(), lit[4..260]);
    }

    #[test]
    fn colours_go_out_in_the_chosen_order() {
        let mut frame = LedFrame::DARK;
        frame.set(Square::H2, Rgb888::new(0x11, 0x22, 0x33));
        let brightness = Brightness::from_level(2);
        for (order, expected) in ORDERS.into_iter().zip([
            [0xE2, 0x22, 0x11, 0x33],
            [0xE2, 0x33, 0x22, 0x11],
            [0xE2, 0x11, 0x22, 0x33],
            [0xE2, 0x11, 0x33, 0x22],
            [0xE2, 0x22, 0x33, 0x11],
            [0xE2, 0x33, 0x11, 0x22],
        ]) {
            let bytes = encode(&frame, brightness, order);
            // H2 is the second LED of the chain.
            assert_eq!(bytes[8..12], expected, "{order:?}");
            assert_eq!(bytes[4..8], [0xE2, 0, 0, 0]);
        }
    }

    #[test]
    fn a_setting_names_each_order_once() {
        for (number, order) in (0..).zip(ORDERS) {
            assert_eq!(ColourOrder::from_setting(number), Some(order));
        }
        assert_eq!(ColourOrder::from_setting(6), None);
    }

    #[test]
    fn no_brightness_or_frame_exceeds_either_current_limit() {
        for limit in [MAX_FRAME_CURRENT_MA, WEAK_SUPPLY_FRAME_CURRENT_MA] {
            for brightness in levels() {
                for frame in frames() {
                    for order in ORDERS {
                        let bytes = encode_within(&frame, brightness, order, limit);
                        let drawn = milliamps_on_the_wire(&bytes);
                        assert!(
                            drawn <= f64::from(limit),
                            "{drawn} mA at {brightness:?}, limit {limit} mA"
                        );
                    }
                }
            }
        }
    }

    #[test]
    fn a_caller_cannot_raise_the_limit() {
        let white = LedFrame::filled(Rgb888::WHITE);
        let order = ColourOrder::default();
        assert_eq!(
            encode_within(&white, Brightness::MAX, order, u32::MAX),
            encode(&white, Brightness::MAX, order)
        );
    }

    #[test]
    fn a_limited_frame_uses_nearly_all_the_current_it_may() {
        let white = LedFrame::filled(Rgb888::WHITE);
        for brightness in levels().filter(|brightness| brightness.level() >= 3) {
            let bytes = encode(&white, brightness, ColourOrder::default());
            let drawn = milliamps_on_the_wire(&bytes);
            assert!(drawn > 368.0, "{drawn} mA at {brightness:?}");
        }
    }

    #[test]
    fn the_estimate_is_never_below_the_wire() {
        for brightness in levels() {
            for frame in frames() {
                let estimate = frame_current_ma(&frame, brightness);
                if estimate > MAX_FRAME_CURRENT_MA {
                    continue;
                }
                let bytes = encode(&frame, brightness, ColourOrder::default());
                let drawn = milliamps_on_the_wire(&bytes);
                assert!(drawn <= f64::from(estimate) + 1e-9);
                assert!(drawn > f64::from(estimate) - 1.0 - 1e-9);
            }
        }
    }
}
