use crate::hardware::leds;

/// How bright the screen and the LEDs are.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum Brightness {
    Low,
    Medium,
    #[default]
    High,
}

impl Brightness {
    /// The next step; after the highest comes the lowest.
    #[must_use]
    pub const fn next(self) -> Self {
        match self {
            Self::Low => Self::Medium,
            Self::Medium => Self::High,
            Self::High => Self::Low,
        }
    }

    pub const fn label(self) -> &'static str {
        match self {
            Self::Low => "Low",
            Self::Medium => "Medium",
            Self::High => "High",
        }
    }

    /// The screen's backlight, in percent of full.
    pub const fn backlight(self) -> u8 {
        match self {
            Self::Low => 20,
            Self::Medium => 50,
            Self::High => 100,
        }
    }

    /// The global level of the LEDs. The highest is the level at which a fully
    /// white board reaches the LED current limit.
    pub const fn leds(self) -> leds::Brightness {
        match self {
            Self::Low => leds::Brightness::from_level(1),
            Self::Medium => leds::Brightness::from_level(2),
            Self::High => leds::Brightness::from_level(3),
        }
    }
}

#[cfg(test)]
mod tests {
    use embedded_graphics::pixelcolor::{Rgb888, RgbColor};

    use super::Brightness;
    use crate::hardware::leds::{LedFrame, MAX_FRAME_CURRENT_MA, frame_current_ma};

    const ALL: [Brightness; 3] = [Brightness::Low, Brightness::Medium, Brightness::High];

    #[test]
    fn stepping_visits_every_brightness_and_starts_over() {
        let mut brightness = Brightness::Low;
        for expected in [Brightness::Medium, Brightness::High, Brightness::Low] {
            brightness = brightness.next();
            assert_eq!(brightness, expected);
        }
    }

    #[test]
    fn every_step_is_visibly_brighter_than_the_one_before() {
        for pair in ALL.windows(2) {
            assert!(pair[0].backlight() < pair[1].backlight());
            assert!(pair[0].leds() < pair[1].leds());
        }
        assert!(Brightness::Low.backlight() > 0, "the screen stays readable");
        assert_eq!(Brightness::High.backlight(), 100);
    }

    #[test]
    fn a_white_board_is_scaled_down_by_a_hair_at_most() {
        let white = LedFrame::filled(Rgb888::WHITE);
        let drawn = frame_current_ma(&white, Brightness::High.leds());
        assert!(drawn <= MAX_FRAME_CURRENT_MA + 1, "{drawn} mA");
    }
}
