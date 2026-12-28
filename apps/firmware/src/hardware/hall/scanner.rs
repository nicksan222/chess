//! One complete scan of the eight banks: reads, filters and reports changes.
//! Kept free of timers and buses so it can be stepped directly in tests.

use embedded_hal::i2c::I2c;

use super::{HallBank, filter::Filter, monitor::Monitor};
use crate::{
    hardware::{PieceEvent, health::Health},
    tuning::HallTuning,
};

pub(super) struct Scanner {
    banks: [(Monitor, Filter); HallBank::COUNT],
    /// How many scans in a row a bank has to fail before that is reported.
    stable_scans: u8,
    reported: Health,
}

impl Scanner {
    pub(super) fn new(tuning: HallTuning) -> Self {
        Self {
            banks: HallBank::all()
                .map(|bank| (Monitor::new(bank), Filter::new(tuning.stable_scans))),
            stable_scans: tuning.stable_scans,
            reported: Health::Working,
        }
    }

    /// Whether every bank could be read, if that changed since the last call.
    pub(super) fn health_change(&mut self) -> Option<Health> {
        let failed = |(monitor, _): &(Monitor, Filter)| monitor.failures() >= self.stable_scans;
        let health = if self.banks.iter().any(failed) {
            Health::Failed
        } else {
            Health::Working
        };
        (health != self.reported).then(|| {
            self.reported = health;
            health
        })
    }

    /// Scans every bank once, in address order, and returns the confirmed
    /// piece changes. A bank that fails reports nothing: its squares are
    /// unknown, not empty, and it is reconciled on recovery.
    #[cfg(test)]
    fn scan<I: I2c>(&mut self, i2c: &mut I) -> Vec<PieceEvent> {
        self.scan_while(i2c, || true)
    }

    pub(super) fn scan_while<I: I2c>(
        &mut self,
        i2c: &mut I,
        keep_scanning: impl Fn() -> bool,
    ) -> Vec<PieceEvent> {
        let mut events = Vec::new();
        for (monitor, filter) in &mut self.banks {
            if !keep_scanning() {
                break;
            }
            match monitor.read(i2c) {
                Some(occupied) => {
                    if let Some(change) = filter.observe(occupied) {
                        events.extend(change.events(monitor.bank()));
                    }
                }
                None => filter.interrupt(),
            }
        }
        events
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::hardware::hall::fake::Expanders;
    use chess::Square;

    const TUNING: HallTuning = HallTuning::DEFAULT;

    /// Scans until the readings have been stable long enough to report.
    fn settle(scanner: &mut Scanner, expanders: &mut Expanders) -> Vec<PieceEvent> {
        (0..TUNING.stable_scans)
            .flat_map(|_| scanner.scan(expanders))
            .collect()
    }

    #[test]
    fn startup_configures_every_bank_then_reports_the_stable_position() {
        let mut expanders = Expanders::new();
        expanders.place(Square::A1);
        expanders.place(Square::H8);
        let mut scanner = Scanner::new(TUNING);

        assert_eq!(scanner.scan(&mut expanders), []);
        let expected: Vec<_> = HallBank::all()
            .map(HallBank::address)
            .into_iter()
            .flat_map(|address| [(address, vec![0x03, 0xFF]), (address, vec![0x02, 0x00])])
            .collect();
        assert_eq!(expanders.settings(), expected);

        assert_eq!(
            scanner.scan(&mut expanders),
            [
                PieceEvent::Placed(Square::H8),
                PieceEvent::Placed(Square::A1)
            ]
        );
        assert_eq!(scanner.scan(&mut expanders), []);
    }

    #[test]
    fn a_reading_seen_in_one_scan_only_is_ignored() {
        let mut expanders = Expanders::new();
        let mut scanner = Scanner::new(TUNING);
        settle(&mut scanner, &mut expanders);

        expanders.place(Square::D3);
        assert_eq!(scanner.scan(&mut expanders), []);
        expanders.remove(Square::D3);
        assert_eq!(settle(&mut scanner, &mut expanders), []);

        expanders.place(Square::D3);
        assert_eq!(
            settle(&mut scanner, &mut expanders),
            [PieceEvent::Placed(Square::D3)]
        );
        expanders.remove(Square::D3);
        assert_eq!(
            settle(&mut scanner, &mut expanders),
            [PieceEvent::Removed(Square::D3)]
        );
    }

    #[test]
    fn readings_on_both_sides_of_a_failure_do_not_add_up() {
        let mut expanders = Expanders::new();
        let mut scanner = Scanner::new(TUNING);
        settle(&mut scanner, &mut expanders);

        expanders.place(Square::D3);
        assert_eq!(scanner.scan(&mut expanders), []);
        // The D1–C4 expander.
        expanders.absent[4] = true;
        assert_eq!(scanner.scan(&mut expanders), []);
        expanders.absent[4] = false;
        assert_eq!(scanner.scan(&mut expanders), []);
        assert_eq!(
            scanner.scan(&mut expanders),
            [PieceEvent::Placed(Square::D3)]
        );
    }

    #[test]
    fn a_failed_bank_is_reconciled_with_what_changed_while_it_was_unknown() {
        let mut expanders = Expanders::new();
        expanders.place(Square::H5);
        expanders.place(Square::H7);
        let mut scanner = Scanner::new(TUNING);
        settle(&mut scanner, &mut expanders);

        // The H5–G8 expander drops off the bus; failure is not emptiness.
        expanders.absent[1] = true;
        assert_eq!(settle(&mut scanner, &mut expanders), []);

        // Meanwhile H7 left and H6 arrived; H5 never moved, so it is not
        // reported again.
        expanders.remove(Square::H7);
        expanders.place(Square::H6);
        expanders.absent[1] = false;
        assert_eq!(
            settle(&mut scanner, &mut expanders),
            [
                PieceEvent::Placed(Square::H6),
                PieceEvent::Removed(Square::H7)
            ]
        );
    }

    #[test]
    fn the_sensors_have_failed_while_any_bank_keeps_failing() {
        let mut expanders = Expanders::new();
        let mut scanner = Scanner::new(TUNING);
        let mut health_after_scan = |absent: &[usize]| {
            expanders.absent = [false; HallBank::COUNT];
            for &bank in absent {
                expanders.absent[bank] = true;
            }
            scanner.scan(&mut expanders);
            scanner.health_change()
        };
        assert_eq!(health_after_scan(&[]), None, "working is the start");
        assert_eq!(health_after_scan(&[4]), None, "one scan proves nothing");
        assert_eq!(health_after_scan(&[4]), Some(Health::Failed));
        assert_eq!(health_after_scan(&[4, 6]), None);
        assert_eq!(health_after_scan(&[6]), None, "another bank still fails");
        assert_eq!(health_after_scan(&[]), Some(Health::Working));
    }
}
