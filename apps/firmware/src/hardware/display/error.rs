use core::fmt;

/// Why the panel could not be driven. Each variant keeps the cause as text,
/// because every bus and line has an error type of its own.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum DisplayError {
    /// The SPI transfer failed.
    Bus(String),
    /// The reset or data/command line could not be driven.
    Line(String),
    /// The panel library refused its settings.
    Settings(String),
}

impl DisplayError {
    pub(crate) fn bus(cause: impl fmt::Debug) -> Self {
        Self::Bus(format!("{cause:?}"))
    }

    pub(crate) fn line(cause: impl fmt::Debug) -> Self {
        Self::Line(format!("{cause:?}"))
    }
}

impl fmt::Display for DisplayError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Bus(cause) => write!(formatter, "display SPI error: {cause}"),
            Self::Line(cause) => write!(formatter, "display control line error: {cause}"),
            Self::Settings(cause) => write!(formatter, "display settings refused: {cause}"),
        }
    }
}

impl std::error::Error for DisplayError {}
