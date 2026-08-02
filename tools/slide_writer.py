import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_AUTO_SIZE

OUTPUT_PATH = "output/presentation.pptx"

# The Python list is the single source of truth for the deck's content.
# The .pptx file is fully regenerated from this list on every write/revise
# call, rather than being opened and mutated in place. This trades a small
# amount of redundant work (rebuilding N slides on every call) for complete
# reliability — python-pptx's slide deletion has real internal limitations
# (orphaned parts causing filename collisions on save) that made in-place
# editing unreliable. Rebuilding from a clean list sidesteps that entirely.
_slide_specs = []

# --- Simple theme, applied consistently across every slide ---
ACCENT_COLOR = RGBColor(0x2E, 0x74, 0xB5)   # deep blue
TEXT_COLOR = RGBColor(0x2B, 0x2B, 0x2B)     # near-black, softer than pure black
FONT_NAME = "Century Gothic"

ICON_POSITIONS = {
    "top_right": (Inches(8.6), Inches(0.15)),
    "top_left": (Inches(0.4), Inches(0.15)),
    "bottom_right": (Inches(8.6), Inches(6.2)),
    "bottom_left": (Inches(0.4), Inches(6.2)),
}
ICON_HEIGHT = Inches(0.8)
POSITION_CYCLE = ["top_right", "top_left", "bottom_right", "bottom_left"]

# A large feature illustration occupies the right half of the slide,
# instead of sitting in a small corner like a regular icon
LARGE_ILLUSTRATION_POS = (Inches(6.3), Inches(1.9))
LARGE_ILLUSTRATION_HEIGHT = Inches(4.6)

LIGHT_TINT = RGBColor(0xEA, 0xF2, 0xFA)   # very light blue, for subtle panels
DIVIDER_COLOR = RGBColor(0xD5, 0xD9, 0xDD)  # soft grey, for the two_column divider

# Tracks the last icon position used, so we can rotate automatically if the
# model requests the same corner repeatedly instead of varying it itself.
_last_icon_position = {"value": None}


def _resolve_icon_position(requested: str) -> str:
    if requested != _last_icon_position["value"]:
        _last_icon_position["value"] = requested
        return requested
    next_index = (POSITION_CYCLE.index(requested) + 1) % len(POSITION_CYCLE)
    new_position = POSITION_CYCLE[next_index]
    _last_icon_position["value"] = new_position
    return new_position


def _clean_text(text: str) -> str:
    """
    Strips common markdown syntax (**bold**, leading '* ' bullets) that the
    model sometimes includes in free-text fields, since we render plain
    text, not markdown, and literal asterisks look broken on a slide.
    """
    if not text:
        return text
    lines = text.split("\n")
    cleaned_lines = []
    for line in lines:
        line = line.strip()
        line = line.lstrip("*").strip() if line.startswith("* ") else line
        line = line.replace("**", "")
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


def _safe_save(prs: Presentation):
    try:
        prs.save(OUTPUT_PATH)
    except PermissionError:
        raise PermissionError(
            "Can't save — output/presentation.pptx is currently open in PowerPoint. "
            "Close it and try again."
        )


def _rebuild_pptx():
    """
    Builds a brand-new Presentation from scratch and replays every slide
    spec in _slide_specs, in order, then saves it. Called after every
    write_slide or revise_slide call. Icon-position rotation naturally
    stays consistent across rebuilds since specs always replay in the
    same order.
    """
    os.makedirs("output", exist_ok=True)
    _last_icon_position["value"] = None  # reset rotation so a full replay is deterministic
    prs = Presentation()
    for spec in _slide_specs:
        _build_slide(prs, **spec)
    _safe_save(prs)
    return prs


def _style_title(slide, title, top_icon_side=None):
    """
    Draws the title with word-wrap enabled, leaving room on whichever side
    (left/right/none) a top-row icon will occupy, then places the accent
    bar below it. Returns the Y position where body content can safely
    start, so slides never overlap the title or the icon.
    """
    if top_icon_side == "right":
        title_x, title_width_in = Inches(0.5), 6.8
    elif top_icon_side == "left":
        title_x, title_width_in = Inches(1.4), 7.6
    else:
        title_x, title_width_in = Inches(0.5), 8.5

    title_box = slide.shapes.add_textbox(title_x, Inches(0.3), Inches(title_width_in), Inches(1.3))
    tf = title_box.text_frame
    tf.word_wrap = True
    tf.text = title
    run = tf.paragraphs[0].runs[0]
    run.font.size = Pt(30)
    run.font.bold = True
    run.font.color.rgb = TEXT_COLOR
    run.font.name = FONT_NAME

    chars_per_line = title_width_in * 3.3
    estimated_lines = max(1, -(-len(title) // int(chars_per_line)))
    bar_y = Inches(1.15) if estimated_lines == 1 else Inches(1.75)

    bar = slide.shapes.add_shape(1, title_x, bar_y, Inches(1.2), Pt(4))
    bar.fill.solid()
    bar.fill.fore_color.rgb = ACCENT_COLOR
    bar.line.fill.background()

    return bar_y + Inches(0.35)


def _build_slide(prs, layout, title, bullets, stat_number, stat_label,
                  left_content, right_content, notes, icons):
    """
    Does the actual work of building one slide's content — title, layout-
    specific body, icons, and speaker notes. Shared by write_slide (adds a
    new slide) and revise_slide (replaces an existing one), so both use
    identical rendering logic instead of two copies that could drift apart.
    """
    if layout not in ("bullets", "stat_callout", "two_column"):
        if left_content or right_content:
            layout = "two_column"
        elif stat_number:
            layout = "stat_callout"
        else:
            layout = "bullets"

    blank_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank_layout)

    resolved_icons = []
    for icon in (icons or []):
        if icon.get("size") == "large":
            resolved_icons.append({"path": icon.get("path"), "position": "large"})
            continue
        requested_position = icon.get("position", "top_right")
        resolved_icons.append({
            "path": icon.get("path"),
            "position": _resolve_icon_position(requested_position),
        })

    top_icon_side = None
    for icon in resolved_icons:
        if icon["position"] == "top_right":
            top_icon_side = "right"
            break
        elif icon["position"] == "top_left":
            top_icon_side = "left"
            break

    has_large_illustration = any(icon["position"] == "large" for icon in resolved_icons)

    content_start = _style_title(slide, title, top_icon_side=top_icon_side)

    if layout == "bullets":
        effective_bullets = bullets
        if not effective_bullets:
            combined = "\n".join(filter(None, [left_content, right_content]))
            if combined:
                effective_bullets = [line.strip() for line in combined.split("\n") if line.strip()]
        if not effective_bullets and notes:
            effective_bullets = [s.strip() for s in notes.split(". ") if s.strip()][:4]
        effective_bullets = effective_bullets or ["(No content provided)"]
        effective_bullets = [_clean_text(b) for b in effective_bullets]

        total_chars = sum(len(b) for b in effective_bullets)
        if total_chars > 500:
            body_font_size = Pt(14)
        elif total_chars > 350:
            body_font_size = Pt(16)
        elif total_chars > 200:
            body_font_size = Pt(18)
        else:
            body_font_size = Pt(20)

        available_height = Inches(7.2) - content_start
        body_width = Inches(5.3) if has_large_illustration else Inches(6)
        body_box = slide.shapes.add_textbox(Inches(0.5), content_start, body_width, available_height)
        tf = body_box.text_frame
        tf.word_wrap = True
        for i, bullet in enumerate(effective_bullets):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_after = Pt(10)

            dot_run = p.add_run()
            dot_run.text = "●  "
            dot_run.font.size = body_font_size
            dot_run.font.color.rgb = ACCENT_COLOR
            dot_run.font.name = FONT_NAME
            dot_run.font.bold = True

            text_run = p.add_run()
            text_run.text = bullet
            text_run.font.size = body_font_size
            text_run.font.color.rgb = TEXT_COLOR
            text_run.font.name = FONT_NAME

    elif layout == "stat_callout":
        effective_number = stat_number or "—"
        effective_label = _clean_text(stat_label or (notes[:100] if notes else "(No content provided)"))

        is_short = len(effective_number) <= 8
        stat_font_size = Pt(64) if is_short else Pt(30)

        panel_width = Inches(5.2) if has_large_illustration else Inches(6.5)
        panel = slide.shapes.add_shape(
            1, Inches(0.5), content_start + Inches(0.2), panel_width, Inches(2.9)
        )
        panel.fill.solid()
        panel.fill.fore_color.rgb = LIGHT_TINT
        panel.line.fill.background()
        panel.shadow.inherit = False

        text_width = Inches(4.4) if has_large_illustration else Inches(8.3)
        label_width = Inches(4.4) if has_large_illustration else Inches(7.5)

        stat_box = slide.shapes.add_textbox(Inches(0.9), content_start + Inches(0.5), text_width, Inches(1.8))
        tf = stat_box.text_frame
        tf.word_wrap = True
        tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
        tf.text = effective_number
        tf.paragraphs[0].font.size = stat_font_size
        tf.paragraphs[0].font.bold = True
        tf.paragraphs[0].font.color.rgb = ACCENT_COLOR
        tf.paragraphs[0].font.name = FONT_NAME

        label_box = slide.shapes.add_textbox(Inches(0.9), content_start + Inches(2.2), label_width, Inches(1))
        tf2 = label_box.text_frame
        tf2.word_wrap = True
        tf2.text = effective_label
        tf2.paragraphs[0].font.size = Pt(22)
        tf2.paragraphs[0].font.color.rgb = TEXT_COLOR
        tf2.paragraphs[0].font.name = FONT_NAME

    elif layout == "two_column":
        effective_left = left_content or (notes[:len(notes) // 2] if notes else "(No content provided)")
        effective_right = right_content or (notes[len(notes) // 2:] if notes else "")
        effective_left = _clean_text(effective_left)
        effective_right = _clean_text(effective_right)

        available_height = Inches(7.2) - content_start

        divider = slide.shapes.add_shape(1, Inches(4.9), content_start, Pt(2), available_height)
        divider.fill.solid()
        divider.fill.fore_color.rgb = DIVIDER_COLOR
        divider.line.fill.background()
        divider.shadow.inherit = False

        for content, x in [(effective_left, Inches(0.5)), (effective_right, Inches(5.2))]:
            box = slide.shapes.add_textbox(x, content_start, Inches(4.3), available_height)
            tf = box.text_frame
            tf.word_wrap = True
            tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
            tf.text = content
            tf.paragraphs[0].font.size = Pt(18)
            tf.paragraphs[0].font.color.rgb = TEXT_COLOR
            tf.paragraphs[0].font.name = FONT_NAME

    for icon in resolved_icons:
        path = icon.get("path")
        position = icon.get("position")
        if not (path and os.path.exists(path)):
            continue
        if position == "large":
            x, y = LARGE_ILLUSTRATION_POS
            slide.shapes.add_picture(path, x, y, height=LARGE_ILLUSTRATION_HEIGHT)
        elif position in ICON_POSITIONS:
            x, y = ICON_POSITIONS[position]
            slide.shapes.add_picture(path, x, y, height=ICON_HEIGHT)

    try:
        notes_slide = slide.notes_slide
        if notes_slide is not None and notes_slide.notes_text_frame is not None:
            notes_slide.notes_text_frame.text = notes
        else:
            print(f"[Warning: could not attach speaker notes to slide '{title}' — notes_text_frame unavailable]")
    except Exception as e:
        print(f"[Warning: failed to attach speaker notes to slide '{title}': {e}]")

    return layout


def write_slide(
    title: str,
    layout: str = None,
    bullets: list[str] = None,
    stat_number: str = None,
    stat_label: str = None,
    left_content: str = None,
    right_content: str = None,
    notes: str = "",
    icons: list[dict] = None,
) -> str:
    """
    Adds a new slide to the end of the presentation using a specific layout.
    Defensive by design: if the expected content for a layout is missing,
    falls back to using the notes text instead of producing a blank slide.
    If 'layout' itself is missing or invalid, it's inferred from whichever
    content fields were actually provided.
    """
    spec = dict(
        layout=layout, title=title, bullets=bullets, stat_number=stat_number,
        stat_label=stat_label, left_content=left_content, right_content=right_content,
        notes=notes, icons=icons,
    )
    _slide_specs.append(spec)
    _rebuild_pptx()
    return f"Slide '{title}' added. Deck now has {len(_slide_specs)} slides."


def revise_slide(
    slide_number: int,
    title: str,
    layout: str = None,
    bullets: list[str] = None,
    stat_number: str = None,
    stat_label: str = None,
    left_content: str = None,
    right_content: str = None,
    notes: str = "",
    icons: list[dict] = None,
) -> str:
    """
    Replaces an existing slide (by its 1-indexed position, matching the
    numbering shown by read_deck) with newly built content, keeping it in
    the same position in the deck. This is what makes the agent's
    self-critique step real: after read_deck, it can actually fix a slide
    it judges to be weak, not just note that it should. Implemented as a
    spec replacement + full rebuild, not in-place file editing, since
    python-pptx's slide deletion has real internal limitations that made
    in-place editing unreliable.
    """
    total = len(_slide_specs)
    if slide_number < 1 or slide_number > total:
        return f"Invalid slide_number {slide_number}. The deck currently has {total} slides."

    spec = dict(
        layout=layout, title=title, bullets=bullets, stat_number=stat_number,
        stat_label=stat_label, left_content=left_content, right_content=right_content,
        notes=notes, icons=icons,
    )
    _slide_specs[slide_number - 1] = spec
    _rebuild_pptx()
    return f"Slide {slide_number} revised (now '{title}'). Deck still has {len(_slide_specs)} slides."