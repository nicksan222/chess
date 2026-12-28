//! Draws a [`View`] with `embedded-graphics`.

use embedded_graphics::{
    Drawable,
    draw_target::DrawTarget,
    geometry::{AnchorPoint, Point, Size},
    pixelcolor::{Rgb565, RgbColor},
    primitives::{Polyline, Primitive, PrimitiveStyle, Rectangle},
    text::Alignment,
};

use super::{
    Body, Detail, Notice, Row, Target, View,
    layout::{back_area, body, row, status_bar},
    text::{Font, Line},
    view::CANCEL_ROW,
};

const BACKGROUND: Rgb565 = Rgb565::BLACK;
const BAR: Rgb565 = Rgb565::new(3, 8, 6);
const TILE: Rgb565 = Rgb565::new(5, 13, 8);
const PRESSED: Rgb565 = Rgb565::new(6, 30, 24);
const TEXT: Rgb565 = Rgb565::WHITE;
const QUIET_TEXT: Rgb565 = Rgb565::new(22, 46, 24);
const WARNING_TEXT: Rgb565 = Rgb565::new(31, 46, 4);

/// Space between the screen's edge and text.
const MARGIN: u32 = 16;
/// Where the title and the notice stand when there are both.
const TITLE_TOP: i32 = 8;
const NOTICE_TOP: i32 = 44;
const CHEVRON: Size = Size::new(10, 20);
const CHEVRON_STROKE: u32 = 3;
/// Space between two lines of a message.
const LINE_SPACING: u32 = 8;

/// Draws the whole screen. The display sends only the rows that changed.
///
/// # Errors
///
/// Returns the target's error.
pub fn draw<D>(view: &View, target: &mut D) -> Result<(), D::Error>
where
    D: DrawTarget<Color = Rgb565>,
{
    target.clear(BACKGROUND)?;
    draw_status_bar(view, target)?;
    match &view.body {
        Body::Menu { rows, .. } => {
            for (index, content) in rows.iter().enumerate() {
                draw_row(index, content, view.pressed, target)?;
            }
            Ok(())
        }
        Body::Message { lines, cancel } => {
            draw_message(lines, target)?;
            if *cancel {
                draw_cancel(view.pressed, target)?;
            }
            Ok(())
        }
    }
}

fn draw_status_bar<D>(view: &View, target: &mut D) -> Result<(), D::Error>
where
    D: DrawTarget<Color = Rgb565>,
{
    fill(status_bar(), BAR, target)?;
    if view.has_back() {
        if view.pressed == Some(Target::Back) {
            fill(back_area(), PRESSED, target)?;
        }
        draw_chevron(back_area().center(), Pointing::Left, target)?;
    }
    let title = Line {
        text: view.title,
        font: Font::Large,
        colour: TEXT,
        alignment: Alignment::Left,
    };
    let area = status_text_area(view);
    let (text, colour) = match &view.notice {
        Some(Notice::Information(text)) => (text, QUIET_TEXT),
        Some(Notice::Warning(text)) => (text, WARNING_TEXT),
        None => return title.draw(area, target),
    };
    let line = |top: i32, font: Font| {
        Rectangle::new(
            Point::new(area.top_left.x, top),
            Size::new(area.size.width, font.height()),
        )
    };
    title.draw(line(TITLE_TOP, Font::Large), target)?;
    Line {
        text,
        font: Font::Small,
        colour,
        alignment: Alignment::Left,
    }
    .draw(line(NOTICE_TOP, Font::Small), target)
}

/// The part of the status bar that text may use: right of the back area, if there
/// is one.
fn status_text_area(view: &View) -> Rectangle {
    let left = if view.has_back() {
        back_area().size.width
    } else {
        MARGIN
    };
    let bar = status_bar().size;
    Rectangle::new(
        Point::new(left.cast_signed(), 0),
        Size::new(bar.width - left - MARGIN, bar.height),
    )
}

fn draw_row<D>(
    index: usize,
    content: &Row,
    pressed: Option<Target>,
    target: &mut D,
) -> Result<(), D::Error>
where
    D: DrawTarget<Color = Rgb565>,
{
    let Some(inside) = draw_tile(index, pressed, target)? else {
        return Ok(());
    };
    Line {
        text: content.label,
        font: Font::Large,
        colour: TEXT,
        alignment: Alignment::Left,
    }
    .draw(inside, target)?;
    match content.detail {
        Detail::Nothing => Ok(()),
        Detail::Submenu => {
            let end = inside.anchor_point(AnchorPoint::CenterRight);
            let centre = end - Point::new(CHEVRON.width.cast_signed() / 2, 0);
            draw_chevron(centre, Pointing::Right, target)
        }
        Detail::Value(value) => Line {
            text: value,
            font: Font::Small,
            colour: QUIET_TEXT,
            alignment: Alignment::Right,
        }
        .draw(inside, target),
    }
}

fn draw_message<D>(lines: &[&str], target: &mut D) -> Result<(), D::Error>
where
    D: DrawTarget<Color = Rgb565>,
{
    let pitch = Font::Small.height() + LINE_SPACING;
    let count = u32::try_from(lines.len()).unwrap_or(0);
    // The cancel row keeps the same place whatever the message says, so the text
    // is centred in what is left above it.
    let above_cancel = body().size.height - row(CANCEL_ROW).map_or(0, |area| area.size.height);
    let top = body().top_left.y + (above_cancel.saturating_sub(count * pitch) / 2).cast_signed();
    let first = Rectangle::new(
        Point::new(0, top),
        Size::new(body().size.width, Font::Small.height()),
    );
    let mut offset = Point::zero();
    for text in lines {
        let area = Rectangle::new(first.top_left + offset, first.size);
        Line {
            text,
            font: Font::Small,
            colour: TEXT,
            alignment: Alignment::Center,
        }
        .draw(area, target)?;
        offset.y += pitch.cast_signed();
    }
    Ok(())
}

fn draw_cancel<D>(pressed: Option<Target>, target: &mut D) -> Result<(), D::Error>
where
    D: DrawTarget<Color = Rgb565>,
{
    let Some(inside) = draw_tile(CANCEL_ROW, pressed, target)? else {
        return Ok(());
    };
    Line {
        text: "Cancel",
        font: Font::Large,
        colour: TEXT,
        alignment: Alignment::Center,
    }
    .draw(inside, target)
}

/// Fills the row with this index and returns the area its text may use.
fn draw_tile<D>(
    index: usize,
    pressed: Option<Target>,
    target: &mut D,
) -> Result<Option<Rectangle>, D::Error>
where
    D: DrawTarget<Color = Rgb565>,
{
    let Some(area) = row(index) else {
        return Ok(None);
    };
    let colour = if pressed == Some(Target::Row(index)) {
        PRESSED
    } else {
        TILE
    };
    fill(area, colour, target)?;
    Ok(Some(text_area(area)))
}

/// The part of a tile that text may use.
fn text_area(tile: Rectangle) -> Rectangle {
    let size = Size::new(tile.size.width - 2 * MARGIN, tile.size.height);
    Rectangle::with_center(tile.center(), size)
}

#[derive(Clone, Copy)]
enum Pointing {
    Left,
    Right,
}

fn draw_chevron<D>(centre: Point, pointing: Pointing, target: &mut D) -> Result<(), D::Error>
where
    D: DrawTarget<Color = Rgb565>,
{
    let half = Point::new(
        CHEVRON.width.cast_signed() / 2,
        CHEVRON.height.cast_signed() / 2,
    );
    let (open, tip) = match pointing {
        Pointing::Left => (centre.x + half.x, centre.x - half.x),
        Pointing::Right => (centre.x - half.x, centre.x + half.x),
    };
    Polyline::new(&[
        Point::new(open, centre.y - half.y),
        Point::new(tip, centre.y),
        Point::new(open, centre.y + half.y),
    ])
    .into_styled(PrimitiveStyle::with_stroke(QUIET_TEXT, CHEVRON_STROKE))
    .draw(target)
}

fn fill<D>(area: Rectangle, colour: Rgb565, target: &mut D) -> Result<(), D::Error>
where
    D: DrawTarget<Color = Rgb565>,
{
    target.fill_solid(&area, colour)
}

/// Every text that does not fit where [`draw`] puts it.
#[cfg(test)]
pub(crate) fn clipped(view: &View) -> Vec<&str> {
    use super::text::text_width;

    let status = status_text_area(view).size.width;
    let tile = text_area(body()).size.width;
    let notice = view.notice.iter().map(|notice| match notice {
        Notice::Information(text) | Notice::Warning(text) => (text.as_str(), Font::Small, status),
    });
    let content: Vec<(&str, Font, u32)> = match &view.body {
        Body::Menu { rows, .. } => rows
            .iter()
            .map(|row| {
                let detail = match row.detail {
                    Detail::Nothing => 0,
                    Detail::Submenu => MARGIN + CHEVRON.width,
                    Detail::Value(value) => MARGIN + text_width(value, Font::Small),
                };
                (row.label, Font::Large, tile.saturating_sub(detail))
            })
            .collect(),
        Body::Message { lines, .. } => lines
            .iter()
            .map(|line| (*line, Font::Small, tile))
            .collect(),
    };
    [(view.title, Font::Large, status)]
        .into_iter()
        .chain(notice)
        .chain(content)
        .filter(|(text, font, width)| text_width(text, *font) > *width)
        .map(|(text, ..)| text)
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_text_that_is_too_long_for_its_place_is_named() {
        let row = |label, detail| Row { label, detail };
        let menu = View {
            title: "Sixteen letters.",
            notice: Some(Notice::Warning("x".repeat(23))),
            body: Body::Menu {
                back: true,
                rows: vec![
                    row("Twenty characters ok", Detail::Nothing),
                    row("Twenty characters no", Detail::Submenu),
                    row("Fourteen chars", Detail::Value("Medium")),
                    row("Sixteen no more.", Detail::Value("Medium")),
                ],
            },
            pressed: None,
        };
        assert_eq!(clipped(&menu), ["Twenty characters no", "Sixteen no more."]);
        let message = View {
            title: "Twenty characters ok",
            notice: Some(Notice::Information("y".repeat(29))),
            body: Body::Message {
                lines: vec![
                    "28 characters fit on a line.",
                    "29 characters do not fit here",
                ],
                cancel: true,
            },
            pressed: None,
        };
        assert_eq!(
            clipped(&message),
            ["y".repeat(29).as_str(), "29 characters do not fit here"]
        );
    }
}
