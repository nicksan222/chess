/// The global level of every LED, from 0 (off) to 31 (full current).
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct Brightness(u8);

impl Brightness {
    pub const MAX: Self = Self(31);

    /// The level of an SK9822 LED; anything above 31 is 31.
    pub const fn from_level(level: u8) -> Self {
        if level < Self::MAX.0 {
            Self(level)
        } else {
            Self::MAX
        }
    }

    pub const fn level(self) -> u8 {
        self.0
    }

    /// This level, or `level` when that is lower.
    pub(super) fn at_most(self, level: u64) -> Self {
        Self(u8::try_from(level).map_or(self.0, |level| level.min(self.0)))
    }
}

#[cfg(test)]
mod tests {
    use super::Brightness;

    #[test]
    fn a_level_never_exceeds_the_leds_range() {
        for (level, expected) in [(0, 0), (30, 30), (31, 31), (32, 31), (u8::MAX, 31)] {
            assert_eq!(Brightness::from_level(level).level(), expected);
        }
    }

    #[test]
    fn a_level_is_only_ever_lowered() {
        let brightness = Brightness::from_level(10);
        assert_eq!(brightness.at_most(3).level(), 3);
        assert_eq!(brightness.at_most(11).level(), 10);
        assert_eq!(brightness.at_most(u64::MAX).level(), 10);
    }
}
