use core::fmt;

/// Why the touch controller could not be read.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum TouchError {
    /// The I2C transfer failed.
    Bus(String),
    /// The reset or interrupt line could not be used.
    Line(String),
    /// A register holds a value the running controller never has.
    Register {
        register: u8,
        expected: u8,
        found: u8,
    },
    /// The controller reports more fingers than it can follow.
    FingerCount(u8),
}

impl TouchError {
    pub(crate) fn bus(cause: impl fmt::Debug) -> Self {
        Self::Bus(format!("{cause:?}"))
    }

    pub(crate) fn line(cause: impl fmt::Debug) -> Self {
        Self::Line(format!("{cause:?}"))
    }
}

impl fmt::Display for TouchError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Bus(cause) => write!(formatter, "touch I2C error: {cause}"),
            Self::Line(cause) => write!(formatter, "touch control line error: {cause}"),
            Self::Register {
                register,
                expected,
                found,
            } => write!(
                formatter,
                "touch register {register:#04x} reads {found:#04x}, expected {expected:#04x}"
            ),
            Self::FingerCount(count) => {
                write!(formatter, "touch controller reports {count} fingers")
            }
        }
    }
}

impl std::error::Error for TouchError {}
