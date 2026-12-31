//! The picture in memory, and which of its rows the panel does not show yet.

use core::{convert::Infallible, ops::Range};

use embedded_graphics::{
    Pixel,
    draw_target::DrawTarget,
    geometry::{OriginDimensions, Point, Size},
    pixelcolor::{Rgb565, RgbColor},
};

use super::{HEIGHT, WIDTH};

const COLUMNS: usize = WIDTH as usize;
const ROWS: usize = HEIGHT as usize;
/// Rows of one refresh: a tenth of the picture, sent in about 27 ms.
const REFRESHED_ROWS: usize = ROWS / 10;

/// A full picture. Drawing changes `drawn`; `shown` remembers what the panel
/// was last sent, so a flush sends only rows that differ.
pub(super) struct Frame {
    drawn: Vec<Rgb565>,
    /// `None` while the panel's contents are unknown.
    shown: Option<Vec<Rgb565>>,
    /// First row of the next refresh.
    refresh_at: usize,
}

impl Frame {
    pub(super) fn new() -> Self {
        Self {
            drawn: vec![Rgb565::BLACK; COLUMNS * ROWS],
            shown: None,
            refresh_at: 0,
        }
    }

    /// Runs of neighbouring rows the panel does not show yet, top to bottom.
    pub(super) fn stale_rows(&self) -> Vec<Range<usize>> {
        let mut runs: Vec<Range<usize>> = Vec::new();
        for row in (0..ROWS).filter(|&row| self.is_stale(row)) {
            match runs.last_mut() {
                Some(run) if run.end == row => run.end += 1,
                _ => runs.push(row..row + 1),
            }
        }
        runs
    }

    fn is_stale(&self, row: usize) -> bool {
        let pixels = row * COLUMNS..(row + 1) * COLUMNS;
        self.shown
            .as_ref()
            .is_none_or(|shown| shown[pixels.clone()] != self.drawn[pixels])
    }

    /// The rows to send again, although they did not change. Each call goes on
    /// where the last one ended, and starts over at the bottom.
    pub(super) fn next_refresh(&mut self) -> Range<usize> {
        let rows = self.refresh_at..self.refresh_at + REFRESHED_ROWS;
        self.refresh_at = rows.end % ROWS;
        rows
    }

    pub(super) fn pixels(&self, rows: Range<usize>) -> &[Rgb565] {
        &self.drawn[rows.start * COLUMNS..rows.end * COLUMNS]
    }

    /// Records that the panel shows the drawn picture.
    pub(super) fn mark_shown(&mut self) {
        match &mut self.shown {
            Some(shown) => shown.copy_from_slice(&self.drawn),
            None => self.shown = Some(self.drawn.clone()),
        }
    }

    /// Records that the panel's contents are unknown, so every row is sent next.
    pub(super) fn forget_shown(&mut self) {
        self.shown = None;
    }
}

impl OriginDimensions for Frame {
    fn size(&self) -> Size {
        Size::new(u32::from(WIDTH), u32::from(HEIGHT))
    }
}

impl DrawTarget for Frame {
    type Color = Rgb565;
    type Error = Infallible;

    fn draw_iter<I>(&mut self, pixels: I) -> Result<(), Self::Error>
    where
        I: IntoIterator<Item = Pixel<Self::Color>>,
    {
        for Pixel(point, colour) in pixels {
            if let Some(index) = index(point) {
                self.drawn[index] = colour;
            }
        }
        Ok(())
    }

    fn clear(&mut self, colour: Self::Color) -> Result<(), Self::Error> {
        self.drawn.fill(colour);
        Ok(())
    }
}

/// Where `point` is stored, or `None` when it lies off the screen.
fn index(point: Point) -> Option<usize> {
    let column = usize::try_from(point.x).ok().filter(|&x| x < COLUMNS)?;
    let row = usize::try_from(point.y).ok().filter(|&y| y < ROWS)?;
    Some(row * COLUMNS + column)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn dot(frame: &mut Frame, x: i32, y: i32) {
        frame
            .draw_iter([Pixel(Point::new(x, y), Rgb565::WHITE)])
            .unwrap();
    }

    fn shown() -> Frame {
        let mut frame = Frame::new();
        frame.mark_shown();
        frame
    }

    #[test]
    fn a_panel_with_unknown_contents_needs_every_row() {
        let mut frame = Frame::new();
        assert_eq!(frame.stale_rows(), vec![0..480]);
        frame.mark_shown();
        assert!(frame.stale_rows().is_empty());
        frame.forget_shown();
        assert_eq!(frame.stale_rows(), vec![0..480]);
    }

    #[test]
    fn neighbouring_rows_join_into_one_run_and_others_stay_apart() {
        let mut frame = shown();
        for (x, y) in [(319, 0), (5, 1), (0, 7), (9, 479)] {
            dot(&mut frame, x, y);
        }
        assert_eq!(frame.stale_rows(), vec![0..2, 7..8, 479..480]);
    }

    #[test]
    fn drawing_what_is_already_shown_makes_no_row_stale() {
        let mut frame = shown();
        dot(&mut frame, 3, 3);
        frame.clear(Rgb565::BLACK).unwrap();
        assert!(frame.stale_rows().is_empty());
    }

    #[test]
    fn pixels_off_the_screen_are_dropped() {
        let mut frame = shown();
        for (x, y) in [(-1, 0), (0, -1), (320, 0), (0, 480), (i32::MAX, i32::MIN)] {
            dot(&mut frame, x, y);
        }
        assert!(frame.stale_rows().is_empty());
    }
}
