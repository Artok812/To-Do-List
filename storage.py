"""Persistent configuration, JSON task tracking, and aspect-ratio helpers."""

from __future__ import annotations

import calendar
from datetime import date, datetime
import json
import math
import os
from pathlib import Path
import re
from typing import Any, Sequence

TaskItem = str | dict[str, str]

SUPPORTED_UNITS = ("pixels", "inches", "cm", "mm", "ratio")
MAX_TASK_LENGTH = 50
MAX_NOTE_LENGTH = 100

DEFAULT_ASPECT_RATIO: dict[str, Any] = {
    "width": 1920,
    "height": 1080,
    "unit": "pixels",
    "ratio": round(1920 / 1080, 6),
    "label": "16:9",
}


def get_config_dir() -> Path:
    """Return the per-user configuration directory for the app."""
    appdata = os.getenv("APPDATA")
    base = Path(appdata) if appdata else Path.home()
    return base / "ToDoWallpaper"


def get_config_path() -> Path:
    """Return the path to the persistent app settings file."""
    return get_config_dir() / "config.json"


def get_default_data_path() -> Path:
    """Return a default writable JSON path for initial launch."""
    docs = Path.home() / "Documents" / "ToDoWallpaper"
    return docs / "todos.json"


def get_default_image_dir() -> Path:
    """Return a sensible default directory for exported wallpaper images."""
    pictures = Path.home() / "Pictures"
    if pictures.exists():
        return pictures
    return Path.home() / "Documents"


def load_app_config(config_path: Path | None = None) -> dict[str, Any]:
    """Load remembered paths and preferences from config.json."""
    path = config_path or get_config_path()
    default_cfg: dict[str, Any] = {
        "last_json_path": "",
        "last_image_dir": str(get_default_image_dir()),
        "last_image_name": "todo_wallpaper.png",
        "keep_image": False,
    }
    if not path.exists():
        return default_cfg

    try:
        with path.open("r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            default_cfg.update(loaded)
    except (OSError, json.JSONDecodeError):
        pass
    return default_cfg


def save_app_config(config: dict[str, Any], config_path: Path | None = None) -> None:
    """Persist remembered paths and preferences to config.json."""
    path = config_path or get_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)


def compute_aspect_ratio_info(width: float, height: float, unit: str) -> dict[str, Any]:
    """Validate dimensions and return normalized aspect ratio metadata."""
    if width <= 0 or height <= 0:
        raise ValueError("Width and height must be positive numbers.")
    if unit not in SUPPORTED_UNITS:
        raise ValueError(f"Unsupported unit '{unit}'. Choose from: {', '.join(SUPPORTED_UNITS)}")

    ratio = width / height

    # Produce a simplified ratio label when values have at most 2 decimal places
    scale = 100
    w_int = round(width * scale)
    h_int = round(height * scale)
    divisor = math.gcd(w_int, h_int) or 1
    sim_w = w_int // divisor
    sim_h = h_int // divisor
    if sim_w <= 100 and sim_h <= 100:
        label = f"{sim_w}:{sim_h}"
    else:
        label = f"{ratio:.4f}:1"

    return {
        "width": int(width) if float(width).is_integer() else round(float(width), 4),
        "height": int(height) if float(height).is_integer() else round(float(height), 4),
        "unit": unit,
        "ratio": round(ratio, 6),
        "label": label,
    }


def resolve_export_pixel_size(
    width: float,
    height: float,
    unit: str,
    min_long_edge: int = 1920,
    max_edge: int = 5120,
) -> tuple[int, int]:
    """Convert width, height, and unit into crisp wallpaper pixel dimensions preserving aspect ratio."""
    if width <= 0 or height <= 0:
        raise ValueError("Width and height must be positive numbers.")

    dpi = 150.0
    if unit == "pixels":
        px_w = float(width)
        px_h = float(height)
        # If someone enters small ratio-like numbers in pixel mode, scale up so text stays legible
        if max(px_w, px_h) < 300:
            scale = min_long_edge / max(px_w, px_h)
            px_w *= scale
            px_h *= scale
    elif unit == "inches":
        px_w = width * dpi
        px_h = height * dpi
    elif unit == "cm":
        px_w = (width / 2.54) * dpi
        px_h = (height / 2.54) * dpi
    elif unit == "mm":
        px_w = (width / 25.4) * dpi
        px_h = (height / 25.4) * dpi
    elif unit == "ratio":
        px_w = float(width)
        px_h = float(height)
        scale = min_long_edge / max(px_w, px_h)
        px_w *= scale
        px_h *= scale
    else:
        raise ValueError(f"Unsupported unit: {unit}")

    # Ensure physical units produce at least Full-HD sharpness when small (e.g., 6x4 in)
    if unit in ("inches", "cm", "mm") and max(px_w, px_h) < min_long_edge:
        scale = min_long_edge / max(px_w, px_h)
        px_w *= scale
        px_h *= scale

    # Cap extreme dimensions so huge inputs don't exhaust memory
    if max(px_w, px_h) > max_edge:
        scale = max_edge / max(px_w, px_h)
        px_w *= scale
        px_h *= scale

    return max(200, round(px_w)), max(200, round(px_h))


_MONTH_MAP = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}
_MONTH_PATTERN = "|".join(_MONTH_MAP)
_PRECISE_DATE_FORMATS = (
    "%d-%b-%Y",
    "%d-%B-%Y",
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%m-%d-%Y",
    "%m/%d/%Y",
    "%b %d, %Y",
    "%B %d, %Y",
    "%b %d %Y",
    "%B %d %Y",
    "%d %b %Y",
    "%d %B %Y",
)


def get_current_timestamp() -> str:
    """Return the current local timestamp in ISO-8601 format (seconds precision)."""
    return datetime.now().isoformat(timespec="seconds")


def get_timestamp_date(timestamp: str | None) -> date | None:
    """Parse a stored timestamp string into a local date, or return None if invalid."""
    if not timestamp:
        return None
    text = str(timestamp).strip()
    if not text:
        return None
    iso_text = f"{text[:-1]}+00:00" if text.endswith("Z") else text
    try:
        parsed = datetime.fromisoformat(iso_text)
        if parsed.tzinfo is not None:
            return parsed.astimezone().date()
        return parsed.date()
    except ValueError:
        return _parse_precise_date(text)


def get_task_text(item: TaskItem) -> str:
    """Return the visible task text for a pending or completed item."""
    if isinstance(item, dict):
        return str(item.get("task", ""))
    return str(item)


def get_task_hidden_date(item: TaskItem) -> str | None:
    """Return the preserved long-term date on an active/completed item, if any."""
    if isinstance(item, dict):
        val = str(item.get("date", "")).strip()
        return val or None
    return None


def get_task_note(item: TaskItem) -> str | None:
    """Return the optional note on a task item, if any."""
    if isinstance(item, dict):
        val = str(item.get("note", "")).strip()
        return val or None
    return None


def get_task_timestamp(item: TaskItem) -> str | None:
    """Return the creation timestamp on a task item, if recorded."""
    if isinstance(item, dict):
        val = str(item.get("created_at", "")).strip()
        return val or None
    return None


def get_task_completed_timestamp(item: TaskItem) -> str | None:
    """Return the completion timestamp on a task item, if recorded."""
    if isinstance(item, dict):
        val = str(item.get("completed_at", "")).strip()
        return val or None
    return None


def is_completed_today(item: TaskItem, today: date | None = None) -> bool:
    """Return True only when the task has a completed_at timestamp matching today."""
    completed_date = get_timestamp_date(get_task_completed_timestamp(item))
    if completed_date is None:
        return False
    return completed_date == (today or date.today())


def filter_completed_today(items: Sequence[TaskItem], today: date | None = None) -> list[TaskItem]:
    """Return only completed tasks whose completed_at timestamp is on the given date."""
    target = today or date.today()
    return [item for item in items if is_completed_today(item, today=target)]


def make_task_item(
    text: str,
    *,
    date_str: str | None = None,
    note: str | None = None,
    created_at: str | None = None,
    completed_at: str | None = None,
) -> TaskItem:
    """Build a task entry dict when metadata is present, else a plain string."""
    clean_text = str(text)
    clean_date = str(date_str).strip() if date_str else ""
    clean_note = str(note).strip() if note else ""
    clean_created = str(created_at).strip() if created_at else ""
    clean_completed = str(completed_at).strip() if completed_at else ""
    if not (clean_date or clean_note or clean_created or clean_completed):
        return clean_text
    entry: dict[str, str] = {"task": clean_text}
    if clean_date:
        entry["date"] = clean_date
    if clean_note:
        entry["note"] = clean_note
    if clean_created:
        entry["created_at"] = clean_created
    if clean_completed:
        entry["completed_at"] = clean_completed
    return entry


def with_task_text(item: TaskItem, new_text: str) -> TaskItem:
    """Return an updated item preserving any hidden date, note, and timestamps."""
    return make_task_item(
        new_text,
        date_str=get_task_hidden_date(item),
        note=get_task_note(item),
        created_at=get_task_timestamp(item),
        completed_at=get_task_completed_timestamp(item),
    )


def with_task_note(item: TaskItem, new_note: str | None) -> TaskItem:
    """Return an updated item with its note replaced or cleared while preserving metadata."""
    return make_task_item(
        get_task_text(item),
        date_str=get_task_hidden_date(item),
        note=new_note,
        created_at=get_task_timestamp(item),
        completed_at=get_task_completed_timestamp(item),
    )


def with_task_completed(item: TaskItem, completed_at: str | None = None) -> TaskItem:
    """Return an item marked completed with a completed_at timestamp, preserving metadata."""
    return make_task_item(
        get_task_text(item),
        date_str=get_task_hidden_date(item),
        note=get_task_note(item),
        created_at=get_task_timestamp(item),
        completed_at=completed_at or get_current_timestamp(),
    )


def without_task_completed(item: TaskItem) -> TaskItem:
    """Return an item reverted from completed, dropping completed_at while keeping other metadata."""
    return make_task_item(
        get_task_text(item),
        date_str=get_task_hidden_date(item),
        note=get_task_note(item),
        created_at=get_task_timestamp(item),
    )


def _parse_precise_date(text: str) -> date | None:
    for fmt in _PRECISE_DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def get_long_term_sort_key(date_str: str) -> date:
    """Return the effective end date used ONLY for sorting long-term tasks.

    Partial dates resolve to the last day of their period (e.g. Q2 2027 -> 2027-06-30).
    TBD sorts last (date.max).
    """
    text = " ".join(str(date_str).strip().split())
    if not text or text.lower() == "tbd":
        return date.max

    precise = _parse_precise_date(text)
    if precise is not None:
        return precise

    # Year only: YYYY -> Dec 31
    if re.fullmatch(r"(?:19|20|21)\d{2}", text):
        return date(int(text), 12, 31)

    # YYYY-MM or YYYY/MM -> last day of month
    m = re.fullmatch(r"((?:19|20|21)\d{2})[-/](0?[1-9]|1[0-2])", text)
    if m:
        yr, mo = int(m.group(1)), int(m.group(2))
        return date(yr, mo, calendar.monthrange(yr, mo)[1])

    # MM/YYYY or MM-YYYY -> last day of month
    m = re.fullmatch(r"(0?[1-9]|1[0-2])[-/]((?:19|20|21)\d{2})", text)
    if m:
        mo, yr = int(m.group(1)), int(m.group(2))
        return date(yr, mo, calendar.monthrange(yr, mo)[1])

    # Month Year (e.g. "June 2027", "Jun 2027")
    m = re.fullmatch(rf"({_MONTH_PATTERN}),?\s+((?:19|20|21)\d{{2}})", text, re.IGNORECASE)
    if m:
        mo = _MONTH_MAP[m.group(1).lower()]
        yr = int(m.group(2))
        return date(yr, mo, calendar.monthrange(yr, mo)[1])

    # Year Month (e.g. "2027 Jun")
    m = re.fullmatch(rf"((?:19|20|21)\d{{2}})\s+({_MONTH_PATTERN})", text, re.IGNORECASE)
    if m:
        yr = int(m.group(1))
        mo = _MONTH_MAP[m.group(2).lower()]
        return date(yr, mo, calendar.monthrange(yr, mo)[1])

    # Quarter Year (e.g. "Q2 2027", "Q2-2027", "2027 Q2", "2027-Q2")
    m = re.fullmatch(r"Q([1-4])[-\s]+((?:19|20|21)\d{2})", text, re.IGNORECASE)
    if m:
        q, yr = int(m.group(1)), int(m.group(2))
        end_mo = q * 3
        return date(yr, end_mo, calendar.monthrange(yr, end_mo)[1])

    m = re.fullmatch(r"((?:19|20|21)\d{2})[-\s]+Q([1-4])", text, re.IGNORECASE)
    if m:
        yr, q = int(m.group(1)), int(m.group(2))
        end_mo = q * 3
        return date(yr, end_mo, calendar.monthrange(yr, end_mo)[1])

    return date.max


def sort_long_term_tasks(tasks: Sequence[dict[str, str]]) -> list[dict[str, str]]:
    """Return long-term tasks sorted chronologically by effective end date (TBD last)."""
    return sorted(
        (dict(item) for item in tasks),
        key=lambda item: get_long_term_sort_key(item.get("date", "TBD")),
    )


def is_long_term_overdue(date_str: str, today: date | None = None) -> bool:
    """Return True if a long-term task's due date is strictly before today.

    Partial dates become overdue only after their period ends (e.g. Dec 2026 after 2026-12-31).
    TBD and unparseable dates are never overdue.
    """
    due = get_long_term_sort_key(date_str)
    if due == date.max:
        return False
    return due < (today or date.today())


def is_long_term_due_today(date_str: str, today: date | None = None) -> bool:
    """Return True if a long-term task's date (or partial period's last day) is today.

    TBD and unparseable dates are never due today.
    """
    due = get_long_term_sort_key(date_str)
    if due == date.max:
        return False
    return due == (today or date.today())


def format_fixed_date(date_str: str, width: int = 11) -> str:
    """Format any long-term date to an exact fixed character length for the wallpaper image."""
    text = " ".join(str(date_str).strip().split())
    if not text or text.lower() == "tbd":
        core = "TBD"
    else:
        precise = _parse_precise_date(text)
        if precise is not None:
            core = precise.strftime("%d-%b-%Y")
        else:
            # Normalize month-year forms like "2027-06" or "June 2027" -> "Jun 2027" (8 chars)
            m_iso = re.fullmatch(r"((?:19|20|21)\d{2})[-/](0?[1-9]|1[0-2])", text)
            m_my = re.fullmatch(rf"({_MONTH_PATTERN}),?\s+((?:19|20|21)\d{{2}})", text, re.IGNORECASE)
            m_q = re.fullmatch(r"Q([1-4])[-\s]+((?:19|20|21)\d{2})", text, re.IGNORECASE)
            m_yq = re.fullmatch(r"((?:19|20|21)\d{2})[-\s]+Q([1-4])", text, re.IGNORECASE)
            if m_iso:
                yr, mo = int(m_iso.group(1)), int(m_iso.group(2))
                core = date(yr, mo, 1).strftime("%b %Y")
            elif m_my:
                mo = _MONTH_MAP[m_my.group(1).lower()]
                yr = int(m_my.group(2))
                core = date(yr, mo, 1).strftime("%b %Y")
            elif m_q:
                core = f"Q{m_q.group(1)} {m_q.group(2)}"
            elif m_yq:
                core = f"Q{m_yq.group(2)} {m_yq.group(1)}"
            else:
                core = text[:width]
    if len(core) > width:
        core = core[:width]
    return core.center(width)


def load_todo_data(json_path: Path) -> dict[str, Any]:
    """Load pending, completed, and long_term tasks plus aspect_ratio from a JSON file."""
    data: dict[str, Any] = {
        "pending": [],
        "completed": [],
        "long_term": [],
        "aspect_ratio": dict(DEFAULT_ASPECT_RATIO),
    }
    if not json_path.exists():
        return data

    with json_path.open("r", encoding="utf-8") as f:
        loaded = json.load(f)

    if not isinstance(loaded, dict):
        raise ValueError("JSON root must be an object with task lists.")

    pending_raw = loaded.get("pending", [])
    completed_raw = loaded.get("completed", [])
    long_term_raw = loaded.get("long_term", [])

    def _parse_task_list(raw_list: Any) -> list[TaskItem]:
        parsed: list[TaskItem] = []
        if not isinstance(raw_list, list):
            return parsed
        for item in raw_list:
            if isinstance(item, dict):
                task_text = str(item.get("task", "")).strip()
                if task_text:
                    parsed.append(
                        make_task_item(
                            task_text,
                            date_str=str(item.get("date", "")).strip() or None,
                            note=str(item.get("note", "")).strip() or None,
                            created_at=str(item.get("created_at", "")).strip() or None,
                            completed_at=str(item.get("completed_at", "")).strip() or None,
                        )
                    )
            elif item is not None:
                text = str(item).strip()
                if text:
                    parsed.append(text)
        return parsed

    data["pending"] = _parse_task_list(pending_raw)
    data["completed"] = _parse_task_list(completed_raw)

    parsed_long_term: list[dict[str, str]] = []
    if isinstance(long_term_raw, list):
        for item in long_term_raw:
            if isinstance(item, dict):
                task_text = str(item.get("task", "")).strip()
                date_text = str(item.get("date", "TBD")).strip() or "TBD"
                note_text = str(item.get("note", "")).strip()
                created_at = str(item.get("created_at", "")).strip()
                if task_text:
                    entry = {"task": task_text, "date": date_text}
                    if note_text:
                        entry["note"] = note_text
                    if created_at:
                        entry["created_at"] = created_at
                    parsed_long_term.append(entry)
            elif isinstance(item, str) and item.strip():
                parsed_long_term.append({"task": item.strip(), "date": "TBD"})
    data["long_term"] = parsed_long_term

    ar = loaded.get("aspect_ratio")
    if isinstance(ar, dict):
        try:
            w = float(ar.get("width", DEFAULT_ASPECT_RATIO["width"]))
            h = float(ar.get("height", DEFAULT_ASPECT_RATIO["height"]))
            u = str(ar.get("unit", DEFAULT_ASPECT_RATIO["unit"]))
            data["aspect_ratio"] = compute_aspect_ratio_info(w, h, u)
        except (TypeError, ValueError):
            pass

    return data


def save_todo_data(
    json_path: Path,
    pending: Sequence[TaskItem],
    completed: Sequence[TaskItem],
    aspect_ratio: dict[str, Any],
    long_term: Sequence[dict[str, str]] = (),
) -> None:
    """Save pending, completed, and long_term tasks plus aspect ratio metadata to the JSON file."""
    json_path.parent.mkdir(parents=True, exist_ok=True)

    def _serialize_item(item: TaskItem) -> TaskItem:
        return make_task_item(
            get_task_text(item),
            date_str=get_task_hidden_date(item),
            note=get_task_note(item),
            created_at=get_task_timestamp(item),
            completed_at=get_task_completed_timestamp(item),
        )

    def _serialize_long_term(item: dict[str, str]) -> dict[str, str]:
        entry = {"task": str(item["task"]), "date": str(item.get("date", "TBD"))}
        note = get_task_note(item)
        if note:
            entry["note"] = note
        created_at = get_task_timestamp(item)
        if created_at:
            entry["created_at"] = created_at
        return entry

    payload = {
        "pending": [_serialize_item(item) for item in pending],
        "completed": [_serialize_item(item) for item in completed],
        "long_term": [_serialize_long_term(item) for item in long_term],
        "aspect_ratio": {
            "width": aspect_ratio["width"],
            "height": aspect_ratio["height"],
            "unit": aspect_ratio["unit"],
        },
    }
    with json_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
