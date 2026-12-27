//! Text in the two sizes the screen uses.

use embedded_graphics::{
    Drawable, Pixel,
    draw_target::DrawTarget,
    geometry::{Dimensions, Point, Size},
    mono_font::{
        MonoFont, MonoTextStyle,
        ascii::{FONT_7X14_BOLD, FONT_10X20},
    },
    pixelcolor::Rgb565,
    primitives::Rectangle,
    text::{Alignment, Baseline, Text, TextStyleBuilder},
};

/// How large a line of text is. Every character of a size is equally wide.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Font {
    /// Titles and row labels: 14 by 28 pixels, readable at arm's length.
    Large,
    /// Notices and details: 10 by 20 pixels.
    Small,
}

impl Font {
    const fn font(self) -> &'static MonoFont<'static> {
        match self {
            Self::Large => &FONT_7X14_BOLD,
            Self::Small => &FONT_10X20,
        }
    }

    /// Screen pixels for each pixel of the font.
    const fn scale(self) -> u32 {
        match self {
            Self::Large => 2,
            Self::Small => 1,
        }
    }

    const fn character(self) -> Size {
        let size = self.font().character_size;
        Size::new(size.width * self.scale(), size.height * self.scale())
    }

    pub(super) const fn height(self) -> u32 {
        self.character().height
    }
}

/// Whether `text` fits into a line of `width` pixels.
pub fn fits(text: &str, font: Font, width: u32) -> bool {
    text_width(text, font) <= width
}

pub(super) fn text_width(text: &str, font: Font) -> u32 {
    u32::try_from(text.chars().count()).map_or(u32::MAX, |count| {
        count.saturating_mul(font.character().width)
    })
}

/// One line of text, centred vertically in its area and cut off at its edges.
#[derive(Clone, Copy, Debug)]
pub(super) struct Line<'a> {
    pub(super) text: &'a str,
    pub(super) font: Font,
    pub(super) colour: Rgb565,
    pub(super) alignment: Alignment,
}

impl Line<'_> {
    pub(super) fn draw<D>(self, area: Rectangle, target: &mut D) -> Result<(), D::Error>
    where
        D: DrawTarget<Color = Rgb565>,
    {
        let mut scaled = Scaled {
            target,
            area,
            scale: self.font.scale(),
        };
        let bounds = scaled.bounding_box();
        let x = match self.alignment {
            Alignment::Left => 0,
            Alignment::Center => bounds.center().x,
            Alignment::Right => bounds.bottom_right().map_or(0, |corner| corner.x),
        };
        Text::with_text_style(
            self.text,
            Point::new(x, bounds.center().y),
            MonoTextStyle::new(self.font.font(), self.colour),
            TextStyleBuilder::new()
                .alignment(self.alignment)
                .baseline(Baseline::Middle)
                .build(),
        )
        .draw(&mut scaled)
        .map(drop)
    }
}

/// Draws into `area` with every pixel enlarged, clipping what does not fit.
struct Scaled<'a, D> {
    target: &'a mut D,
    area: Rectangle,
    scale: u32,
}

impl<D> Dimensions for Scaled<'_, D> {
    fn bounding_box(&self) -> Rectangle {
        Rectangle::new(Point::zero(), self.area.size / self.scale)
    }
}

impl<D: DrawTarget<Color = Rgb565>> DrawTarget for Scaled<'_, D> {
    type Color = Rgb565;
    type Error = D::Error;

    fn draw_iter<I>(&mut self, pixels: I) -> Result<(), Self::Error>
    where
        I: IntoIterator<Item = Pixel<Self::Color>>,
    {
        let scale = i32::try_from(self.scale).unwrap_or(1);
        for Pixel(point, colour) in pixels {
            let enlarged = Rectangle::new(
                self.area.top_left + point * scale,
                Size::new_equal(self.scale),
            );
            let visible = enlarged.intersection(&self.area);
            self.target.fill_solid(&visible, colour)?;
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use embedded_graphics::{mock_display::MockDisplay, pixelcolor::RgbColor};

    use super::*;

    #[test]
    fn text_is_as_wide_as_its_characters() {
        assert_eq!(text_width("Play", Font::Large), 56);
        assert_eq!(text_width("Play", Font::Small), 40);
        assert!(fits("Play", Font::Large, 56));
        assert!(!fits("Play", Font::Large, 55));
        assert!(fits("", Font::Small, 0));
    }

    #[test]
    fn a_line_never_draws_outside_its_area() {
        let area = Rectangle::new(Point::new(5, 7), Size::new(31, 33));
        for font in [Font::Large, Font::Small] {
            for alignment in [Alignment::Left, Alignment::Center, Alignment::Right] {
                let mut display = MockDisplay::new();
                display.set_allow_overdraw(true);
                Line {
                    text: "WWWWWWWW",
                    font,
                    colour: Rgb565::WHITE,
                    alignment,
                }
                .draw(area, &mut display)
                .unwrap();
                let drawn = display.affected_area();
                assert!(!drawn.is_zero_sized());
                assert_eq!(drawn.intersection(&area), drawn, "{font:?} {alignment:?}");
            }
        }
    }
}
