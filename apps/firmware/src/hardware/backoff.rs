//! How long to wait before trying a failed device again.

use std::time::Duration;

/// Waits that double after every failure in a row, up to a limit, so a device
/// that is gone for good costs almost nothing while a brief fault clears fast.
#[derive(Clone, Copy, Debug)]
pub struct Backoff {
    first: Duration,
    longest: Duration,
    next: Duration,
}

impl Backoff {
    pub const fn new(first: Duration, longest: Duration) -> Self {
        Self {
            first,
            longest,
            next: first,
        }
    }

    /// The wait after one more failure.
    pub fn after_failure(&mut self) -> Duration {
        let wait = self.next.min(self.longest);
        self.next = wait.saturating_mul(2);
        wait
    }

    /// The device works: the next failure starts from the first wait again.
    pub const fn reset(&mut self) {
        self.next = self.first;
    }

    /// Whether no failure has happened since the last [`Self::reset`].
    pub fn is_fresh(&self) -> bool {
        self.next == self.first
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const SECOND: Duration = Duration::from_secs(1);

    #[test]
    fn waits_double_up_to_the_limit_and_start_over_after_success() {
        let mut backoff = Backoff::new(SECOND, 5 * SECOND);
        assert!(backoff.is_fresh());
        let waits: Vec<_> = (0..5).map(|_| backoff.after_failure().as_secs()).collect();
        assert_eq!(waits, [1, 2, 4, 5, 5]);
        assert!(!backoff.is_fresh());
        backoff.reset();
        assert!(backoff.is_fresh());
        assert_eq!(backoff.after_failure(), SECOND);
    }

    #[test]
    fn a_limit_below_the_first_wait_wins() {
        let mut backoff = Backoff::new(5 * SECOND, SECOND);
        assert_eq!(backoff.after_failure(), SECOND);
        assert_eq!(backoff.after_failure(), SECOND);
    }
}
