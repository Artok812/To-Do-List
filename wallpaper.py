"""Render the To-Do list to an image of a given aspect ratio and set Windows wallpaper."""

from __future__ import annotations

import ctypes
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

from PIL import Image, ImageDraw, ImageFont

from storage import (
    TaskItem,
    filter_completed_today,
    format_fixed_date,
    get_task_note,
    get_task_text,
    is_long_term_due_today,
    is_long_term_overdue,
    sort_long_term_tasks,
)


SPI_SETDESKWALLPAPER = 20
SPIF_UPDATEINIFILE = 0x01
SPIF_SENDCHANGE = 0x02


FontType = ImageFont.FreeTypeFont | ImageFont.ImageFont


def _load_font(size: int, bold: bool = False) -> FontType:
    """Load a clean Windows sans-serif font, falling back to Pillow default."""
    win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    candidates = (
        ["segoeuib.ttf", "arialbd.ttf", "calibrib.ttf"]
        if bold
        else ["segoeui.ttf", "arial.ttf", "calibri.ttf"]
    )
    for name in candidates:
        font_path = win_fonts / name
        if font_path.exists():
            try:
                return ImageFont.truetype(str(font_path), size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _load_mono_font(size: int) -> FontType:
    """Load a fixed-width Windows monospace font for uniform-length date badges."""
    win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    for name in ("consola.ttf", "cour.ttf", "lucon.ttf"):
        font_path = win_fonts / name
        if font_path.exists():
            try:
                return ImageFont.truetype(str(font_path), size=size)
            except OSError:
                continue
    return _load_font(size, bold=False)


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: FontType, max_width: int) -> list[str]:
    """Word-wrap text to fit within max_width pixels."""
    words = text.split()
    if not words:
        return [""]

    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip() if current else word
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
                current = word
            else:
                # Hard-break a single very long token
                chunk = ""
                for ch in word:
                    test = chunk + ch
                    tb = draw.textbbox((0, 0), test, font=font)
                    if tb[2] - tb[0] <= max_width or not chunk:
                        chunk = test
                    else:
                        lines.append(chunk)
                        chunk = ch
                current = chunk
    if current:
        lines.append(current)
    return lines


def _draw_task_panel(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    title: str,
    tasks: Sequence[str | tuple[str, str] | tuple[str, str, bool] | Mapping[str, Any]],
    accent_color: tuple[int, int, int],
    is_completed: bool,
    scale: float,
    empty_msg: str | None = None,
) -> None:
    """Draw a rounded card containing a section header and wrapped task rows."""
    x1, y1, x2, y2 = box
    radius = max(10, int(20 * scale))
    pad = max(14, int(28 * scale))

    # Card background and subtle border
    draw.rounded_rectangle(
        box,
        radius=radius,
        fill=(25, 25, 25),
        outline=(48, 48, 48),
        width=max(1, int(2 * scale)),
    )

    title_font = _load_font(max(16, int(30 * scale)), bold=True)
    item_font = _load_font(max(13, int(22 * scale)), bold=False)
    count_font = _load_font(max(12, int(18 * scale)), bold=True)

    # Top accent pill + section title
    bar_w = max(4, int(6 * scale))
    bar_h = max(18, int(30 * scale))
    draw.rounded_rectangle(
        (x1 + pad, y1 + pad, x1 + pad + bar_w, y1 + pad + bar_h),
        radius=max(2, bar_w // 2),
        fill=accent_color,
    )
    draw.text(
        (x1 + pad + bar_w + int(12 * scale), y1 + pad - int(2 * scale)),
        title,
        font=title_font,
        fill=(242, 245, 250),
    )

    count_text = str(len(tasks))
    cb = draw.textbbox((0, 0), count_text, font=count_font)
    cw = cb[2] - cb[0]
    ch = cb[3] - cb[1]
    pill_pad_x = int(12 * scale)
    pill_pad_y = int(5 * scale)
    pill_x2 = x2 - pad
    pill_x1 = pill_x2 - cw - pill_pad_x * 2
    pill_y1 = y1 + pad
    pill_y2 = pill_y1 + ch + pill_pad_y * 2
    draw.rounded_rectangle(
        (pill_x1, pill_y1, pill_x2, pill_y2),
        radius=max(6, int(12 * scale)),
        fill=(40, 40, 40),
    )
    draw.text(
        (pill_x1 + pill_pad_x, pill_y1 + pill_pad_y - int(2 * scale)),
        count_text,
        font=count_font,
        fill=accent_color,
    )

    # Divider line
    cursor_y = y1 + pad + bar_h + int(16 * scale)
    draw.line(
        (x1 + pad, cursor_y, x2 - pad, cursor_y),
        fill=(48, 48, 48),
        width=max(1, int(1.5 * scale)),
    )
    cursor_y += int(18 * scale)

    if not tasks:
        fallback_msg = "No completed tasks yet." if is_completed else "All caught up! Nothing pending."
        draw.text((x1 + pad, cursor_y), empty_msg or fallback_msg, font=item_font, fill=(138, 148, 166))
        return

    line_height = max(18, int(28 * scale))
    note_font = _load_font(max(11, int(17 * scale)), bold=False)
    note_line_height = max(14, int(22 * scale))
    note_gap = max(2, int(3 * scale))
    row_gap = max(8, int(14 * scale))
    bottom_limit = y2 - pad - line_height

    mono_font = _load_mono_font(max(11, int(17 * scale)))
    sample_bbox = draw.textbbox((0, 0), "00-AAA-0000", font=mono_font)
    badge_text_w = int(sample_bbox[2] - sample_bbox[0])
    badge_text_h = int(sample_bbox[3] - sample_bbox[1])
    badge_pad_x = max(6, int(10 * scale))
    badge_pad_y = max(3, int(5 * scale))
    badge_w = badge_text_w + badge_pad_x * 2
    badge_h = badge_text_h + badge_pad_y * 2
    badge_gap = max(8, int(12 * scale))

    bullet_d = max(6, int(8 * scale))
    bullet_gap = max(8, int(12 * scale))

    for idx, entry in enumerate(tasks):
        bullet_x = x1 + pad
        badge_text: str | None = None
        note_text: str | None = None
        is_overdue = False
        is_due_today = False
        if isinstance(entry, Mapping):
            task_text = str(entry.get("task", ""))
            badge_text = entry.get("badge")
            raw_note = str(entry.get("note") or "").strip()
            note_text = None if is_completed or not raw_note else raw_note
            is_overdue = bool(entry.get("overdue", False))
            is_due_today = bool(entry.get("due_today", False))
        elif isinstance(entry, tuple):
            if len(entry) == 3:
                badge_text, task_text, is_overdue = entry
            else:
                badge_text, task_text = entry
        else:
            task_text = str(entry)

        if badge_text is not None:
            bx1 = bullet_x + bullet_d + bullet_gap
            text_x = bx1 + badge_w + badge_gap
        else:
            bx1 = 0
            text_x = bullet_x + bullet_d + bullet_gap

        max_text_w = max(60, (x2 - pad) - text_x)
        wrapped = _wrap_text(draw, task_text, item_font, max_text_w)
        wrapped_note = _wrap_text(draw, note_text, note_font, max_text_w) if note_text else []
        task_h = len(wrapped) * line_height
        note_h = (note_gap + len(wrapped_note) * note_line_height) if wrapped_note else 0
        needed_h = task_h + note_h + row_gap
        if cursor_y + needed_h > bottom_limit and idx < len(tasks):
            remaining = len(tasks) - idx
            draw.text(
                (x1 + pad, cursor_y),
                f"+ {remaining} more task{'s' if remaining != 1 else ''}...",
                font=item_font,
                fill=(154, 165, 184),
            )
            break

        if is_overdue:
            item_accent = (248, 113, 113)
            badge_fill = (46, 24, 26)
            badge_outline = (110, 44, 48)
        elif is_due_today:
            item_accent = (245, 179, 66)
            badge_fill = (38, 34, 24)
            badge_outline = (88, 70, 36)
        elif badge_text is not None:
            item_accent = (74, 222, 128)
            badge_fill = (22, 42, 30)
            badge_outline = (42, 96, 62)
        else:
            item_accent = accent_color
            badge_fill = (38, 34, 24)
            badge_outline = (88, 70, 36)

        bullet_top = cursor_y + max(2, (line_height - bullet_d) // 2 + int(2 * scale))
        draw.ellipse(
            (bullet_x, bullet_top, bullet_x + bullet_d, bullet_top + bullet_d),
            fill=item_accent,
        )

        if badge_text is not None:
            by1 = cursor_y + max(0, (line_height - badge_h) // 2)
            draw.rounded_rectangle(
                (bx1, by1, bx1 + badge_w, by1 + badge_h),
                radius=max(4, int(6 * scale)),
                fill=badge_fill,
                outline=badge_outline,
                width=max(1, int(1.2 * scale)),
            )
            draw.text(
                (bx1 + badge_pad_x, by1 + badge_pad_y - int(1 * scale)),
                badge_text,
                font=mono_font,
                fill=item_accent,
            )

        text_color = (182, 190, 204) if is_completed else (234, 238, 245)
        for line_idx, line in enumerate(wrapped):
            ly = cursor_y + line_idx * line_height
            draw.text((text_x, ly), line, font=item_font, fill=text_color)

        if wrapped_note:
            note_top = cursor_y + task_h + note_gap
            for note_idx, line in enumerate(wrapped_note):
                draw.text(
                    (text_x, note_top + note_idx * note_line_height),
                    line,
                    font=note_font,
                    fill=(142, 152, 168),
                )

        cursor_y += task_h + note_h + row_gap


def render_todo_image(
    pending: Sequence[TaskItem],
    completed: Sequence[TaskItem],
    pixel_size: tuple[int, int],
    output_path: Path,
    long_term: Sequence[Mapping[str, str]] = (),
) -> Path:
    """Render active, completed, and long-term tasks into an image of exact pixel_size and save it."""
    width, height = pixel_size
    img = Image.new("RGB", (width, height), (0, 0, 0))
    draw = ImageDraw.Draw(img)

    scale = min(width, height) / 1080.0
    scale = max(0.35, min(scale, 2.5))

    margin_x = max(24, int(width * 0.055))
    margin_top = max(24, int(height * 0.055))
    margin_bottom = max(36, int(height * 0.075))  # Extra breathing room for Windows taskbar
    gap = max(16, int(28 * scale))

    header_font = _load_font(max(20, int(42 * scale)), bold=True)
    sub_font = _load_font(max(12, int(20 * scale)), bold=False)

    # Header
    draw.text((margin_x, margin_top), "To-Do List", font=header_font, fill=(246, 248, 252))
    now = datetime.now()
    date_str = now.strftime("%A, %b %d, %Y")
    time_str = now.strftime("%I:%M %p").lstrip("0")
    subtitle = f"{date_str}  •  {time_str}"
    hb = draw.textbbox((margin_x, margin_top), "To-Do List", font=header_font)
    sub_y = int(hb[3]) + max(6, int(10 * scale))
    draw.text((margin_x, sub_y), subtitle, font=sub_font, fill=(148, 160, 180))
    sb = draw.textbbox((margin_x, sub_y), subtitle, font=sub_font)

    content_top = int(sb[3]) + max(16, int(28 * scale))
    content_bottom = height - margin_bottom
    content_left = margin_x
    content_right = width - margin_x

    active_items: list[dict[str, Any]] = [
        {"task": get_task_text(item), "note": get_task_note(item)}
        for item in pending
    ]
    completed_texts = [get_task_text(item) for item in filter_completed_today(completed)]
    sorted_long_term = sort_long_term_tasks([dict(item) for item in long_term])
    long_term_items: list[dict[str, Any]] = [
        {
            "badge": format_fixed_date(item.get("date", "TBD")),
            "task": item.get("task", ""),
            "note": get_task_note(item),
            "overdue": is_long_term_overdue(item.get("date", "TBD")),
            "due_today": is_long_term_due_today(item.get("date", "TBD")),
        }
        for item in sorted_long_term
    ]

    # Landscape (3 columns) vs Portrait/Square (3 stacked rows)
    if width >= height * 1.15:
        col_w = (content_right - content_left - 2 * gap) // 3
        box_1 = (content_left, content_top, content_left + col_w, content_bottom)
        box_2 = (box_1[2] + gap, content_top, box_1[2] + gap + col_w, content_bottom)
        box_3 = (box_2[2] + gap, content_top, content_right, content_bottom)
    else:
        row_h = (content_bottom - content_top - 2 * gap) // 3
        box_1 = (content_left, content_top, content_right, content_top + row_h)
        box_2 = (content_left, box_1[3] + gap, content_right, box_1[3] + gap + row_h)
        box_3 = (content_left, box_2[3] + gap, content_right, content_bottom)

    _draw_task_panel(draw, box_1, "Active Tasks", active_items, (88, 166, 255), False, scale)
    _draw_task_panel(draw, box_2, "Completed Tasks", completed_texts, (63, 185, 118), True, scale)
    _draw_task_panel(
        draw,
        box_3,
        "Long-Term Tasks",
        long_term_items,
        (245, 179, 66),
        False,
        scale,
        empty_msg="No long-term tasks yet.",
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.suffix.lower() in (".jpg", ".jpeg"):
        img.save(str(output_path), quality=95)
    else:
        img.save(str(output_path))
    return output_path


def set_windows_wallpaper(image_path: Path) -> None:
    """Set the Windows desktop wallpaper to image_path."""
    abs_path = str(image_path.resolve())
    if not os.path.exists(abs_path):
        raise FileNotFoundError(f"Wallpaper image not found: {abs_path}")

    ok = ctypes.windll.user32.SystemParametersInfoW(
        SPI_SETDESKWALLPAPER,
        0,
        abs_path,
        SPIF_UPDATEINIFILE | SPIF_SENDCHANGE,
    )
    if not ok:
        raise OSError(f"Windows SystemParametersInfoW failed when setting wallpaper to {abs_path}")
