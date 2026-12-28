//! What a frame draws from the LED supply, and how a frame is made to fit.
//!
//! The current of an SK9822 LED is its own supply current plus, for each colour,
//! a share of the full channel current given by the global level (out of 31) and
//! the colour value (out of 255). These are data-sheet figures, not measurements.

use embedded_graphics::pixelcolor::{Rgb888, RgbColor};

use super::{Brightness, LED_COUNT, LedFrame};

/// Most current a frame may draw. The farthest LED then keeps the voltage it needs.
pub const MAX_FRAME_CURRENT_MA: u32 = 370;
/// Most current a frame may draw while the Pi reports low voltage.
pub const WEAK_SUPPLY_FRAME_CURRENT_MA: u32 = 175;

/// What one LED draws, lit or not.
const LED_STANDING_MA: u32 = 1;
/// What one colour of one LED adds at most.
const CHANNEL_MA: u32 = 21;
#[allow(
    clippy::cast_possible_truncation,
    reason = "the chain has 64 LEDs and usize does not convert in a const"
)]
const STANDING_MA: u32 = LED_COUNT as u32 * LED_STANDING_MA;
/// A channel at full level and full colour value, in the units of [`demand`].
const FULL_CHANNEL: u32 = Brightness::MAX.level() as u32 * u8::MAX as u32;

/// The current `frame` would draw at `brightness`, rounded up.
#[cfg(test)]
pub(crate) fn frame_current_ma(frame: &LedFrame, brightness: Brightness) -> u32 {
    STANDING_MA + (demand(frame, brightness) * CHANNEL_MA).div_ceil(FULL_CHANNEL)
}

/// Global level times colour value, summed over all channels.
fn demand(frame: &LedFrame, brightness: Brightness) -> u32 {
    let colours: u32 = frame
        .chain()
        .flat_map(|colour| [colour.r(), colour.g(), colour.b()])
        .map(u32::from)
        .sum();
    colours * u32::from(brightness.level())
}

/// A brightness and a colour scale that keep one frame within a limit.
#[derive(Clone, Copy, Debug)]
pub(super) struct Fitted {
    pub(super) brightness: Brightness,
    /// Each colour value is multiplied by `numerator / denominator`, rounded down.
    numerator: u64,
    denominator: u64,
}

impl Fitted {
    /// Fits `frame` into `limit_ma`. A frame that already fits stays as it is.
    ///
    /// A frame that does not fit keeps the lowest global level that still
    /// reaches the limit, because the level sets the height of the current
    /// pulses while the colour value only sets their width.
    pub(super) fn new(frame: &LedFrame, brightness: Brightness, limit_ma: u32) -> Self {
        let demand = u64::from(demand(frame, brightness));
        let allowed = u64::from(limit_ma.saturating_sub(STANDING_MA) * FULL_CHANNEL / CHANNEL_MA);
        if demand <= allowed {
            return Self {
                brightness,
                numerator: 1,
                denominator: 1,
            };
        }
        let wanted = u64::from(brightness.level()) * allowed;
        let fitting = brightness.at_most(wanted.div_ceil(demand));
        Self {
            brightness: fitting,
            numerator: wanted,
            denominator: demand * u64::from(fitting.level()).max(1),
        }
    }

    pub(super) fn scale(self, colour: Rgb888) -> Rgb888 {
        let scaled = |value: u8| {
            let value = u64::from(value) * self.numerator / self.denominator;
            u8::try_from(value).unwrap_or(u8::MAX)
        };
        Rgb888::new(scaled(colour.r()), scaled(colour.g()), scaled(colour.b()))
    }
}

#[cfg(test)]
mod tests {
    use chess::Square;

    use super::*;

    const WHITE: LedFrame = LedFrame::filled(Rgb888::WHITE);

    fn level(level: u8) -> Brightness {
        Brightness::from_level(level)
    }

    #[test]
    fn all_white_draws_what_the_hardware_data_sheet_lists() {
        // 194.06, 324.13, 454.19 and 4096 mA, rounded up.
        for (brightness, expected) in [(1, 195), (2, 325), (3, 455), (31, 4096)] {
            assert_eq!(frame_current_ma(&WHITE, level(brightness)), expected);
        }
    }

    #[test]
    fn dark_leds_still_draw_their_standing_current() {
        assert_eq!(frame_current_ma(&LedFrame::DARK, Brightness::MAX), 64);
        assert_eq!(frame_current_ma(&WHITE, level(0)), 64);
    }

    #[test]
    fn one_colour_of_one_led_is_counted_by_level_and_value() {
        let mut frame = LedFrame::DARK;
        frame.set(Square::E4, Rgb888::new(255, 0, 0));
        assert_eq!(frame_current_ma(&frame, Brightness::MAX), 64 + 21);
        frame.set(Square::E4, Rgb888::new(0, 1, 0));
        assert_eq!(frame_current_ma(&frame, level(1)), 65, "rounded up");
    }

    #[test]
    fn a_frame_that_fits_is_left_alone() {
        let mut frame = LedFrame::DARK;
        frame.set(Square::E4, Rgb888::WHITE);
        let fitted = Fitted::new(&frame, Brightness::MAX, MAX_FRAME_CURRENT_MA);
        assert_eq!(fitted.brightness, Brightness::MAX);
        assert_eq!(fitted.scale(Rgb888::WHITE), Rgb888::WHITE);
    }

    #[test]
    fn a_frame_that_does_not_fit_drops_its_level_first() {
        let fitted = Fitted::new(&WHITE, Brightness::MAX, MAX_FRAME_CURRENT_MA);
        assert_eq!(fitted.brightness, level(3));
        assert_eq!(fitted.scale(Rgb888::WHITE), Rgb888::new(199, 199, 199));
    }

    #[test]
    fn a_limit_below_the_standing_current_leaves_every_led_dark() {
        let fitted = Fitted::new(&WHITE, Brightness::MAX, 10);
        assert_eq!(fitted.scale(Rgb888::WHITE), Rgb888::BLACK);
    }
}
