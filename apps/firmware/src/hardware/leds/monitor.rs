//! Keeps the chain showing what was asked for, and backs off when it fails.

use tokio::time::Instant;

use super::{
    Brightness, Chain, ColourOrder, LedError, LedFrame, MAX_FRAME_CURRENT_MA,
    WEAK_SUPPLY_FRAME_CURRENT_MA, encoding::encode_within,
};
use crate::{
    hardware::{backoff::Backoff, supply::Supply},
    tuning::RecoveryTuning,
};

/// Everything that decides which bytes the chain is sent.
#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct Scene {
    pub(super) frame: LedFrame,
    pub(super) brightness: Brightness,
    pub(super) supply: Supply,
}

impl Scene {
    fn encode(&self, order: ColourOrder) -> Vec<u8> {
        let limit = match self.supply {
            Supply::Good => MAX_FRAME_CURRENT_MA,
            Supply::Weak => WEAK_SUPPLY_FRAME_CURRENT_MA,
        };
        encode_within(&self.frame, self.brightness, order, limit)
    }
}

pub(super) struct Monitor<C, O> {
    open: O,
    chain: Option<C>,
    order: ColourOrder,
    backoff: Backoff,
    retry_at: Option<Instant>,
}

impl<C, O> Monitor<C, O>
where
    C: Chain,
    O: FnMut() -> Result<C, LedError>,
{
    pub(super) const fn new(open: O, order: ColourOrder, recovery: RecoveryTuning) -> Self {
        Self {
            open,
            chain: None,
            order,
            backoff: Backoff::new(recovery.retry_delay, recovery.longest_retry_delay),
            retry_at: None,
        }
    }

    /// Shows `scene`, again if it is already shown: a frame disturbed on its way
    /// down the chain is then put right by the next one.
    pub(super) fn update(&mut self, scene: &Scene, now: Instant) {
        if scene.frame.is_dark() {
            // Dark needs no power, so it also ends any outage.
            self.retry_at = None;
            self.switch_off();
            return;
        }
        if self.retry_at.is_some_and(|retry_at| now < retry_at) {
            return;
        }
        self.retry_at = None;
        if let Err(error) = self.show(scene, now) {
            self.fail(&error, now);
        }
    }

    fn show(&mut self, scene: &Scene, now: Instant) -> Result<(), LedError> {
        let chain = match &mut self.chain {
            Some(chain) => chain,
            missing => missing.insert((self.open)()?),
        };
        if chain.check(now)? {
            self.backoff.reset();
        }
        chain.show(&scene.encode(self.order), now)
    }

    fn switch_off(&mut self) {
        if let Some(chain) = &mut self.chain
            && let Err(error) = chain.switch_off()
        {
            logger::error!("switching the LEDs off: {error}");
        }
    }

    fn fail(&mut self, error: &LedError, now: Instant) {
        // One line for each outage; the retries after it would repeat it.
        if self.backoff.is_fresh() {
            logger::error!("{error}; the LEDs stay off until a retry succeeds");
        }
        self.switch_off();
        self.retry_at = Some(now + self.backoff.after_failure());
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use chess::Square;
    use embedded_graphics::pixelcolor::{Rgb888, RgbColor};

    use super::*;
    use crate::hardware::leds::{
        encoding::{encode, encode_blank},
        fake::{FakeChain, Opened, Step},
    };

    const RECOVERY: RecoveryTuning = RecoveryTuning {
        check_interval: Duration::from_secs(2),
        retry_delay: Duration::from_secs(1),
        longest_retry_delay: Duration::from_secs(4),
    };

    type Open = Box<dyn FnMut() -> Result<Opened, LedError>>;

    fn monitor(chain: &FakeChain) -> Monitor<Opened, Open> {
        let chain = chain.clone();
        let open: Open = Box::new(move || chain.open());
        Monitor::new(open, ColourOrder::default(), RECOVERY)
    }

    fn scene(frame: LedFrame) -> Scene {
        Scene {
            frame,
            brightness: Brightness::from_level(2),
            supply: Supply::Good,
        }
    }

    fn one_square() -> LedFrame {
        let mut frame = LedFrame::DARK;
        frame.set(Square::E2, Rgb888::GREEN);
        frame
    }

    fn encoded(frame: &LedFrame) -> Vec<u8> {
        encode(frame, Brightness::from_level(2), ColourOrder::default())
    }

    fn times(start: Instant) -> impl Fn(u64) -> Instant {
        move |millis| start + Duration::from_millis(millis)
    }

    #[tokio::test]
    async fn a_dark_board_never_gets_power() {
        let chain = FakeChain::default();
        let mut monitor = monitor(&chain);
        monitor.update(&scene(LedFrame::DARK), Instant::now());
        drop(monitor);
        assert_eq!(chain.take_steps(), []);
    }

    #[tokio::test]
    async fn power_on_streams_blank_frames_for_ten_milliseconds_first() {
        let chain = FakeChain::default();
        monitor(&chain).update(&scene(one_square()), Instant::now());

        let steps = chain.take_steps();
        let first_real = steps
            .iter()
            .position(|step| *step == Step::Sent(encoded(&one_square())))
            .unwrap();
        assert_eq!(steps[0], Step::Enable(true));
        let mut waited = 0;
        for step in &steps[1..first_real] {
            match step {
                Step::WaitMs(ms) => waited += ms,
                Step::Sent(bytes) => assert_eq!(*bytes, encode_blank()),
                Step::Enable(_) => panic!("the switch moved while blanking"),
            }
        }
        assert_eq!(waited, 10);
    }

    #[tokio::test]
    async fn going_dark_blanks_the_chain_and_then_cuts_its_power() {
        let chain = FakeChain::default();
        let mut monitor = monitor(&chain);
        monitor.update(&scene(one_square()), Instant::now());
        chain.take_steps();
        let off = [Step::Sent(encode_blank()), Step::Enable(false)];

        monitor.update(&scene(LedFrame::DARK), Instant::now());
        assert_eq!(chain.take_steps(), off);
        monitor.update(&scene(LedFrame::DARK), Instant::now());
        assert_eq!(chain.take_steps(), []);

        // The same happens when the driver goes away while the LEDs are lit.
        monitor.update(&scene(one_square()), Instant::now());
        chain.take_steps();
        drop(monitor);
        assert_eq!(chain.take_steps(), off);
    }

    #[tokio::test]
    async fn the_power_is_cut_even_when_the_blank_frame_cannot_be_sent() {
        let chain = FakeChain::default();
        let mut monitor = monitor(&chain);
        monitor.update(&scene(one_square()), Instant::now());
        chain.take_steps();
        chain.state().bus_down = true;
        drop(monitor);
        assert_eq!(chain.take_steps(), [Step::Enable(false)]);
    }

    #[tokio::test]
    async fn a_fault_in_the_first_twenty_milliseconds_is_ignored() {
        let chain = FakeChain::default();
        let mut monitor = monitor(&chain);
        let at = times(Instant::now());
        chain.state().faulty = true;
        monitor.update(&scene(one_square()), at(0));
        monitor.update(&scene(one_square()), at(19));
        assert!(!chain.take_steps().contains(&Step::Enable(false)));

        monitor.update(&scene(one_square()), at(20));
        assert_eq!(
            chain.take_steps(),
            [Step::Sent(encode_blank()), Step::Enable(false)]
        );
    }

    #[tokio::test]
    async fn a_lasting_fault_is_retried_after_growing_waits() {
        let chain = FakeChain::default();
        let mut monitor = monitor(&chain);
        let at = times(Instant::now());
        chain.state().faulty = true;
        let mut switched_on = Vec::new();
        for millis in (0..20_000).step_by(100) {
            monitor.update(&scene(one_square()), at(millis));
            if chain.take_steps().contains(&Step::Enable(true)) {
                switched_on.push(millis);
            }
        }
        // On at 0, faulty at 100, then after 1, 2, 4, 4 and 4 seconds.
        assert_eq!(switched_on, [0, 1100, 3200, 7300, 11_400, 15_500, 19_600]);

        chain.state().faulty = false;
        monitor.update(&scene(one_square()), at(30_000));
        monitor.update(&scene(one_square()), at(30_100));
        assert_eq!(
            chain.take_steps().last(),
            Some(&Step::Sent(encoded(&one_square())))
        );
        assert!(monitor.backoff.is_fresh());
    }

    #[tokio::test]
    async fn a_failing_bus_switches_the_power_off() {
        let chain = FakeChain::default();
        let mut monitor = monitor(&chain);
        let at = times(Instant::now());
        monitor.update(&scene(one_square()), at(0));
        chain.take_steps();
        chain.state().bus_down = true;
        monitor.update(&scene(one_square()), at(100));
        assert_eq!(chain.take_steps(), [Step::Enable(false)]);
        assert!(monitor.retry_at.is_some());
    }

    #[tokio::test]
    async fn a_dark_frame_ends_the_wait_for_the_next_retry() {
        let chain = FakeChain::default();
        let mut monitor = monitor(&chain);
        let at = times(Instant::now());
        chain.state().bus_down = true;
        monitor.update(&scene(one_square()), at(0));
        chain.state().bus_down = false;
        chain.take_steps();
        monitor.update(&scene(one_square()), at(100));
        assert_eq!(chain.take_steps(), [], "the retry is not due yet");

        monitor.update(&scene(LedFrame::DARK), at(200));
        monitor.update(&scene(one_square()), at(300));
        assert_eq!(chain.take_steps()[0], Step::Enable(true));
    }

    #[tokio::test]
    async fn a_weak_supply_lowers_the_frame() {
        let chain = FakeChain::default();
        let mut monitor = monitor(&chain);
        let white = Scene {
            frame: LedFrame::filled(Rgb888::WHITE),
            brightness: Brightness::MAX,
            supply: Supply::Weak,
        };
        monitor.update(&white, Instant::now());
        let expected = encode_within(
            &white.frame,
            Brightness::MAX,
            ColourOrder::default(),
            WEAK_SUPPLY_FRAME_CURRENT_MA,
        );
        assert_eq!(chain.take_steps().last(), Some(&Step::Sent(expected)));
    }

    #[tokio::test]
    async fn a_chain_that_appears_late_is_opened_then() {
        let chain = FakeChain::default();
        let mut monitor = monitor(&chain);
        let at = times(Instant::now());
        chain.state().absent = true;
        monitor.update(&scene(one_square()), at(0));
        monitor.update(&scene(one_square()), at(1000));
        assert_eq!(chain.take_steps(), []);
        chain.state().absent = false;
        monitor.update(&scene(one_square()), at(3000));
        assert_eq!(chain.take_steps()[0], Step::Enable(true));
    }
}
