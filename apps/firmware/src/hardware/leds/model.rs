//! A chain that takes its frames one bit at a time, to see what its LEDs show.

use super::LED_COUNT;

/// When an LED shows the colours it has received.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Latch {
    /// As the APA102 does.
    AtOnce,
    /// In the first clock after 32 zeros, as the SK9822 does.
    AfterZeros,
}

/// The four bytes of an LED that is off.
const DARK: u32 = 0xE000_0000;

/// Keeps the first colours after a start frame and passes on what follows them.
#[derive(Clone, Copy)]
struct Led {
    latch: Latch,
    shown: u32,
    own: u32,
    own_bits: u32,
    zeros: u32,
}

impl Led {
    const fn dark(latch: Latch) -> Self {
        Self {
            latch,
            shown: DARK,
            own: DARK,
            own_bits: u32::BITS,
            zeros: 0,
        }
    }

    /// Takes one bit and returns the one for the next LED.
    fn clock(&mut self, bit: bool) -> bool {
        if self.zeros == 32 {
            self.shown = self.own;
            self.own_bits = 0;
        }
        self.zeros = if bit { 0 } else { self.zeros + 1 };
        if self.own_bits == u32::BITS {
            return bit;
        }
        if self.own_bits > 0 || bit {
            self.own = self.own << 1 | u32::from(bit);
            self.own_bits += 1;
        }
        if self.latch == Latch::AtOnce && self.own_bits == u32::BITS {
            self.shown = self.own;
        }
        false
    }
}

/// The LEDs in a row, each half a clock behind the one before it.
pub(super) struct ModelChain {
    leds: [Led; LED_COUNT],
    wires: [bool; LED_COUNT + 1],
}

impl ModelChain {
    pub(super) const fn new(latch: Latch) -> Self {
        Self {
            leds: [Led::dark(latch); LED_COUNT],
            wires: [false; LED_COUNT + 1],
        }
    }

    pub(super) fn send(&mut self, bytes: &[u8]) {
        for byte in bytes {
            for shift in (0..8).rev() {
                self.clock(byte >> shift & 1 == 1);
            }
        }
    }

    /// An LED passes a bit on at the end of its own clock. For every second LED that
    /// is the middle of the clock on the first one's input.
    fn clock(&mut self, bit: bool) {
        self.wires[0] = bit;
        for first in [1, 0] {
            for place in (first..LED_COUNT).step_by(2) {
                self.wires[place + 1] = self.leds[place].clock(self.wires[place]);
            }
        }
    }

    /// The four bytes that each LED shows, the first LED's first.
    pub(super) fn shown(&self) -> Vec<u8> {
        self.leds
            .iter()
            .flat_map(|led| led.shown.to_be_bytes())
            .collect()
    }
}
