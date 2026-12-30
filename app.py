"""Modern desktop To-Do List app using pywebview, JSON storage, and Windows wallpaper export."""

from __future__ import annotations

import base64
from collections.abc import Mapping, Sequence
import ctypes
import os
from pathlib import Path
import re
import sys
from typing import Any
import webview

from embedded_assets import APP_ICON_B64, UI_HTML
from storage import (
    DEFAULT_ASPECT_RATIO,
    MAX_NOTE_LENGTH,
    MAX_TASK_LENGTH,
    TaskItem,
    compute_aspect_ratio_info,
    get_config_dir,
    get_current_timestamp,
    get_default_data_path,
    get_default_image_dir,
    get_long_term_sort_key,
    get_task_hidden_date,
    get_task_note,
    get_task_text,
    get_task_timestamp,
    is_completed_today,
    is_long_term_due_today,
    is_long_term_overdue,
    load_app_config,
    load_todo_data,
    make_task_item,
    resolve_export_pixel_size,
    save_app_config,
    save_todo_data,
    sort_long_term_tasks,
    with_task_completed,
    with_task_text,
    without_task_completed,
)
from wallpaper import render_todo_image, set_windows_wallpaper


APP_TITLE = "To-Do List & Wallpaper"
isTesting: bool = False
WM_SETICON = 0x0080
ICON_SMALL = 0
ICON_BIG = 1
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010


def resource_path(relative_path: str) -> Path:
    """Resolve a resource path whether running from source or a PyInstaller bundle."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative_path


def _load_ui_html() -> str:
    """Load ui/index.html from disk and inline local CSS/JS assets, falling back to embedded HTML."""
    ui_path = resource_path("ui/index.html")
    if not ui_path.exists():
        return UI_HTML

    html = ui_path.read_text(encoding="utf-8")
    css_path = ui_path.parent / "style.css"
    js_path = ui_path.parent / "script.js"
    if css_path.exists():
        css = css_path.read_text(encoding="utf-8")
        html = re.sub(
            r'<link\b[^>]*href=["\']style\.css["\'][^>]*/?>',
            lambda _: f"<style>\n{css}\n</style>",
            html,
            flags=re.IGNORECASE,
        )
    if js_path.exists():
        js = js_path.read_text(encoding="utf-8")
        html = re.sub(
            r'<script\b[^>]*src=["\']script\.js["\'][^>]*>\s*</script>',
            lambda _: f"<script>\n{js}\n</script>",
            html,
            flags=re.IGNORECASE,
        )
    return html


def _ensure_icon_path() -> Path:
    """Return path to images/app_icon.ico on disk, materializing from embedded bytes if needed."""
    bundled = resource_path("images/app_icon.ico")
    if bundled.exists():
        return bundled
    cached = get_config_dir() / "app_icon.ico"
    if not cached.exists():
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(base64.b64decode(APP_ICON_B64))
    return cached


def _first_dialog_path(result: Sequence[str] | str | None) -> Path | None:
    """Convert a pywebview file dialog return value into a Path, or None if cancelled."""
    if not result:
        return None
    if isinstance(result, str):
        return Path(result)
    return Path(result[0])


def _apply_window_chrome(window: webview.Window, icon_path: Path) -> None:
    """Enable Windows dark titlebar and set window/taskbar icons explicitly."""
    try:
        hwnd = int(str(window.native.Handle)) if window.native else ctypes.windll.user32.FindWindowW(None, APP_TITLE)
        if not hwnd:
            return
        dark = ctypes.c_int(1)
        res = ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))
        if res != 0:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(dark), ctypes.sizeof(dark))

        if icon_path.exists():
            icon_str = str(icon_path)
            big = ctypes.windll.user32.LoadImageW(0, icon_str, IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
            small = ctypes.windll.user32.LoadImageW(0, icon_str, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
            if big:
                ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, big)
            if small:
                ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, small)
    except Exception:
        pass


def _parse_bool_str(raw: str) -> bool | None:
    val = raw.strip().lower()
    if val in ("1", "true", "yes", "on"):
        return True
    if val in ("0", "false", "no", "off"):
        return False
    return None


def _resolve_is_testing(
    default: bool | None = None,
    argv: Sequence[str] | None = None,
    env: Mapping[str, str] | None = None,
) -> bool:
    """Resolve whether past-date validation is bypassed via isTesting."""
    result = bool(isTesting if default is None else default)
    env_map = env if env is not None else os.environ
    for key in ("isTesting", "ISTESTING", "IS_TESTING"):
        if key in env_map:
            parsed = _parse_bool_str(env_map[key])
            if parsed is not None:
                result = parsed
                break

    args = list(sys.argv[1:] if argv is None else argv)
    i = 0
    while i < len(args):
        token = args[i].strip()
        lower = token.lower()
        if lower in ("--istesting", "--is-testing", "istesting"):
            if i + 1 < len(args):
                nxt = _parse_bool_str(args[i + 1])
                if nxt is not None:
                    result = nxt
                    i += 2
                    continue
            result = True
        elif "=" in lower:
            name, _, val = token.partition("=")
            if name.lstrip("-").lower() in ("istesting", "is-testing"):
                parsed = _parse_bool_str(val)
                if parsed is not None:
                    result = parsed
        i += 1
    return result


class TodoApi:
    """Python API exposed to the pywebview frontend."""

    def __init__(self, is_testing: bool | None = None) -> None:
        self.is_testing: bool = _resolve_is_testing() if is_testing is None else bool(is_testing)
        self._window: webview.Window | None = None
        self.config_data: dict[str, Any] = load_app_config()
        self.pending_tasks: list[TaskItem] = []
        self.completed_tasks: list[TaskItem] = []
        self.long_term_tasks: list[dict[str, str]] = []
        self.aspect_ratio: dict[str, Any] = dict(DEFAULT_ASPECT_RATIO)

        remembered_json = str(self.config_data.get("last_json_path", "")).strip()
        if remembered_json:
            self._data_path = Path(remembered_json)
        else:
            self._data_path = get_default_data_path()
            self.config_data["last_json_path"] = str(self._data_path)
            save_app_config(self.config_data)

        remembered_img_dir = str(self.config_data.get("last_image_dir", "")).strip()
        self._image_dir = Path(remembered_img_dir) if remembered_img_dir else get_default_image_dir()
        self.image_name = str(self.config_data.get("last_image_name", "todo_wallpaper.png")).strip() or "todo_wallpaper.png"

        self._load_active_json(create_if_missing=True)

    def _attach_window(self, window: webview.Window) -> None:
        self._window = window

    def _remember_paths(self) -> None:
        self.config_data["last_json_path"] = str(self._data_path)
        self.config_data["last_image_dir"] = str(self._image_dir)
        self.config_data["last_image_name"] = self.image_name
        save_app_config(self.config_data)

    def _completed_today_entries(self) -> list[dict[str, Any]]:
        """Return only today's completed tasks with their real archive index for safe UI actions."""
        entries: list[dict[str, Any]] = []
        for idx, item in enumerate(self.completed_tasks):
            if is_completed_today(item):
                entries.append(
                    {
                        "index": idx,
                        "text": get_task_text(item),
                        "has_hidden_date": bool(get_task_hidden_date(item)),
                    }
                )
        return entries

    def _format_load_status(self) -> str:
        completed_today = sum(1 for item in self.completed_tasks if is_completed_today(item))
        archived = len(self.completed_tasks) - completed_today
        completed_part = (
            f"{completed_today} completed ({archived} archived)"
            if archived > 0
            else f"{completed_today} completed"
        )
        return (
            f"Loaded {len(self.pending_tasks)} active, {completed_part}, "
            f"{len(self.long_term_tasks)} long-term from {self._data_path.name}"
        )

    def _state(self, status: str = "", status_color: str = "#3b82f6") -> dict[str, Any]:
        self.long_term_tasks = sort_long_term_tasks(self.long_term_tasks)
        return {
            "data_path": str(self._data_path),
            "image_path": str(self._image_dir / self.image_name),
            "width": self.aspect_ratio["width"],
            "height": self.aspect_ratio["height"],
            "unit": self.aspect_ratio["unit"],
            "keep_image": bool(self.config_data.get("keep_image", False)),
            "pending": [
                {
                    "text": get_task_text(item),
                    "note": get_task_note(item) or "",
                    "has_hidden_date": bool(get_task_hidden_date(item)),
                }
                for item in self.pending_tasks
            ],
            "completed": self._completed_today_entries(),
            "long_term": [
                {
                    "task": item.get("task", ""),
                    "date": item.get("date", "TBD"),
                    "note": get_task_note(item) or "",
                    "sort_key": get_long_term_sort_key(item.get("date", "TBD")).isoformat(),
                    "overdue": is_long_term_overdue(item.get("date", "TBD")),
                    "due_today": is_long_term_due_today(item.get("date", "TBD")),
                }
                for item in self.long_term_tasks
            ],
            "limits": {"task": MAX_TASK_LENGTH, "note": MAX_NOTE_LENGTH},
            "is_testing": self.is_testing,
            "status": status,
            "status_color": status_color,
        }

    def _load_active_json(self, create_if_missing: bool = False) -> str:
        if self._data_path.exists():
            loaded = load_todo_data(self._data_path)
            self.pending_tasks = loaded["pending"]
            self.completed_tasks = loaded["completed"]
            self.long_term_tasks = sort_long_term_tasks(loaded.get("long_term", []))
            self.aspect_ratio = loaded["aspect_ratio"]
            self._remember_paths()
            return self._format_load_status()
        if create_if_missing:
            self._save_json_now()
            return f"Initialized new JSON at {self._data_path}"
        return "JSON file not found."

    def _save_json_now(self) -> bool:
        try:
            save_todo_data(
                self._data_path,
                self.pending_tasks,
                self.completed_tasks,
                self.aspect_ratio,
                long_term=self.long_term_tasks,
            )
            self._remember_paths()
        except Exception:
            return False
        return True

    def _export_current_wallpaper(self) -> str:
        w = float(self.aspect_ratio["width"])
        h = float(self.aspect_ratio["height"])
        u = str(self.aspect_ratio["unit"])
        px_size = resolve_export_pixel_size(w, h, u)
        keep_image = bool(self.config_data.get("keep_image", False))
        if self.config_data.get("image_path_picked", False):
            target_path = self._image_dir / self.image_name
        else:
            target_path = get_config_dir() / self.image_name

        saved_path = render_todo_image(
            pending=self.pending_tasks,
            completed=self.completed_tasks,
            pixel_size=px_size,
            output_path=target_path,
            long_term=self.long_term_tasks,
        )
        set_windows_wallpaper(saved_path)
        if keep_image:
            self._remember_paths()
            return f"Exported ({px_size[0]}×{px_size[1]} px) & set wallpaper: {saved_path}"

        saved_path.unlink(missing_ok=True)
        self._remember_paths()
        return f"Set wallpaper ({px_size[0]}×{px_size[1]} px); temporary image deleted"

    def get_initial_state(self) -> dict[str, Any]:
        return self._state(self._format_load_status(), "#3b82f6")

    def pick_json(self) -> dict[str, Any]:
        if not self._window:
            return self._state()
        initial_dir = str(self._data_path.parent) if self._data_path.parent.exists() else str(Path.home())
        result = self._window.create_file_dialog(
            webview.FileDialog.OPEN,
            directory=initial_dir,
            file_types=("JSON files (*.json)", "All files (*.*)"),
        )
        chosen = _first_dialog_path(result)
        if not chosen:
            return self._state()
        self._data_path = chosen
        msg = self._load_active_json(create_if_missing=False)
        return self._state(msg, "#3b82f6")

    def new_json(self) -> dict[str, Any]:
        if not self._window:
            return self._state()
        initial_dir = str(self._data_path.parent) if self._data_path.parent.exists() else str(Path.home())
        result = self._window.create_file_dialog(
            webview.FileDialog.SAVE,
            directory=initial_dir,
            save_filename="todos.json",
            file_types=("JSON files (*.json)",),
        )
        chosen = _first_dialog_path(result)
        if not chosen:
            return self._state()
        self._data_path = chosen
        self.pending_tasks = []
        self.completed_tasks = []
        self.long_term_tasks = []
        self._save_json_now()
        return self._state(f"Created new JSON: {self._data_path}", "#3b82f6")

    def pick_image_path(self) -> dict[str, Any]:
        if not self._window:
            return self._state()
        initial_dir = str(self._image_dir) if self._image_dir.exists() else str(get_default_image_dir())
        result = self._window.create_file_dialog(
            webview.FileDialog.SAVE,
            directory=initial_dir,
            save_filename=self.image_name,
            file_types=("PNG Image (*.png)", "JPEG Image (*.jpg;*.jpeg)", "Bitmap Image (*.bmp)"),
        )
        chosen = _first_dialog_path(result)
        if not chosen:
            return self._state()
        self._image_dir = chosen.parent
        self.image_name = chosen.name
        self.config_data["image_path_picked"] = True
        self._remember_paths()
        return self._state(f"Image save location set to {chosen}", "#3b82f6")

    def pick_image_folder(self) -> dict[str, Any]:
        if not self._window:
            return self._state()
        initial_dir = str(self._image_dir) if self._image_dir.exists() else str(get_default_image_dir())
        result = self._window.create_file_dialog(
            webview.FileDialog.FOLDER,
            directory=initial_dir,
        )
        chosen = _first_dialog_path(result)
        if not chosen:
            return self._state()
        self._image_dir = chosen
        self.config_data["image_path_picked"] = True
        self._remember_paths()
        return self._state(f"Image folder set to {self._image_dir}", "#3b82f6")

    def _set_aspect_ratio_from_inputs(self, width: Any, height: Any, unit: str) -> None:
        w = float(str(width).strip())
        h = float(str(height).strip())
        self.aspect_ratio = compute_aspect_ratio_info(w, h, str(unit).strip())

    def save_aspect_ratio(self, width: Any, height: Any, unit: str) -> dict[str, Any]:
        try:
            self._set_aspect_ratio_from_inputs(width, height, unit)
        except ValueError as exc:
            return self._state(f"Invalid dimensions: {exc}", "#ef4444")
        self._save_json_now()
        ar = self.aspect_ratio
        return self._state(f"Saved aspect ratio ({ar['width']} × {ar['height']} {ar['unit']}, {ar['label']})", "#3b82f6")

    def set_keep_image(self, enabled: bool) -> dict[str, Any]:
        self.config_data["keep_image"] = bool(enabled)
        self._remember_paths()
        return {"ok": True}

    def export_wallpaper(self, width: Any, height: Any, unit: str) -> dict[str, Any]:
        try:
            self._set_aspect_ratio_from_inputs(width, height, unit)
        except ValueError as exc:
            return self._state(f"Invalid dimensions: {exc}", "#ef4444")

        if self.config_data.get("keep_image", False) and not self.config_data.get("image_path_picked", False):
            self.pick_image_path()
            if not self.config_data.get("image_path_picked", False):
                return self._state("Export cancelled.", "#8b94a5")

        self._save_json_now()
        try:
            msg = self._export_current_wallpaper()
            return self._state(msg, "#22c55e")
        except Exception as exc:
            return self._state(f"Wallpaper error: {exc}", "#ef4444")

    def _clean_note(self, note: str | None) -> str:
        return " ".join(str(note or "").splitlines()).strip()

    def _validate_lengths(self, task_text: str, note_text: str = "") -> str | None:
        if len(task_text) > MAX_TASK_LENGTH:
            return f"Task cannot exceed {MAX_TASK_LENGTH} characters."
        if len(note_text) > MAX_NOTE_LENGTH:
            return f"Note cannot exceed {MAX_NOTE_LENGTH} characters."
        return None

    def add_active_task(self, text: str, note: str = "") -> dict[str, Any]:
        clean = text.strip()
        if not clean:
            return self._state()
        clean_note = self._clean_note(note)
        error = self._validate_lengths(clean, clean_note)
        if error:
            return self._state(error, "#ef4444")
        self.pending_tasks.append(
            make_task_item(clean, note=clean_note or None, created_at=get_current_timestamp())
        )
        self._save_json_now()
        return self._state(f"Added task: {clean}", "#3b82f6")

    def complete_active_task(self, idx: int) -> dict[str, Any]:
        if not (0 <= idx < len(self.pending_tasks)):
            return self._state()
        item = self.pending_tasks.pop(idx)
        self.completed_tasks.append(with_task_completed(item))
        self._save_json_now()
        return self._state(f"Completed: {get_task_text(item)}", "#22c55e")

    def edit_active_task(self, idx: int, new_text: str, new_note: str | None = None) -> dict[str, Any]:
        clean = new_text.strip()
        if not clean or not (0 <= idx < len(self.pending_tasks)):
            return self._state()
        existing = self.pending_tasks[idx]
        final_note = get_task_note(existing) or "" if new_note is None else self._clean_note(new_note)
        error = self._validate_lengths(clean, final_note)
        if error:
            return self._state(error, "#ef4444")
        updated = with_task_text(existing, clean)
        if new_note is not None:
            updated = make_task_item(
                get_task_text(updated),
                date_str=get_task_hidden_date(updated),
                note=final_note or None,
                created_at=get_task_timestamp(updated),
            )
        self.pending_tasks[idx] = updated
        self._save_json_now()
        return self._state(f"Updated task: {clean}", "#3b82f6")

    def reorder_active_task(self, from_idx: int, to_idx: int) -> dict[str, Any]:
        src = int(from_idx)
        dst = int(to_idx)
        n = len(self.pending_tasks)
        if not (0 <= src < n and 0 <= dst < n) or src == dst:
            return self._state()
        item = self.pending_tasks.pop(src)
        self.pending_tasks.insert(dst, item)
        self._save_json_now()
        return self._state(f"Reordered: {get_task_text(item)}", "#3b82f6")

    def _validate_long_term_date(self, date_str: str) -> str | None:
        if not self.is_testing and is_long_term_overdue(date_str):
            return f"Past date '{date_str}' is not allowed unless isTesting is true."
        return None

    def move_active_to_long_term(self, idx: int, chosen_date: str) -> dict[str, Any]:
        if not (0 <= idx < len(self.pending_tasks)):
            return self._state()
        item = self.pending_tasks[idx]
        saved_date = get_task_hidden_date(item)
        final_date = saved_date or (chosen_date.strip() or "TBD")
        if not saved_date:
            date_error = self._validate_long_term_date(final_date)
            if date_error:
                return self._state(date_error, "#ef4444")
        self.pending_tasks.pop(idx)
        task_text = get_task_text(item)
        note_text = get_task_note(item)
        created_at = get_task_timestamp(item)
        entry = {"task": task_text, "date": final_date}
        if note_text:
            entry["note"] = note_text
        if created_at:
            entry["created_at"] = created_at
        self.long_term_tasks.append(entry)
        self._save_json_now()
        verb = "Reverted" if saved_date else "Moved"
        return self._state(f"{verb} to long-term [{final_date}]: {task_text}", "#f59e0b")

    def delete_active_task(self, idx: int) -> dict[str, Any]:
        if not (0 <= idx < len(self.pending_tasks)):
            return self._state()
        removed = self.pending_tasks.pop(idx)
        self._save_json_now()
        return self._state(f"Deleted task: {get_task_text(removed)}", "#ef4444")

    def revert_completed_to_active(self, idx: int) -> dict[str, Any]:
        if not (0 <= idx < len(self.completed_tasks)):
            return self._state()
        item = self.completed_tasks.pop(idx)
        self.pending_tasks.append(without_task_completed(item))
        self._save_json_now()
        return self._state(f"Reverted to active: {get_task_text(item)}", "#3b82f6")

    def delete_completed_task(self, idx: int) -> dict[str, Any]:
        if not (0 <= idx < len(self.completed_tasks)):
            return self._state()
        removed = self.completed_tasks.pop(idx)
        self._save_json_now()
        return self._state(f"Deleted completed task: {get_task_text(removed)}", "#ef4444")

    def add_long_term_task(self, text: str, date_str: str, note: str = "") -> dict[str, Any]:
        clean = text.strip()
        if not clean:
            return self._state()
        clean_note = self._clean_note(note)
        error = self._validate_lengths(clean, clean_note)
        if error:
            return self._state(error, "#ef4444")
        final_date = date_str.strip() or "TBD"
        date_error = self._validate_long_term_date(final_date)
        if date_error:
            return self._state(date_error, "#ef4444")
        entry = {"task": clean, "date": final_date, "created_at": get_current_timestamp()}
        if clean_note:
            entry["note"] = clean_note
        self.long_term_tasks.append(entry)
        self._save_json_now()
        return self._state(f"Added long-term task [{final_date}]: {clean}", "#f59e0b")

    def complete_long_term_task(self, idx: int) -> dict[str, Any]:
        if not (0 <= idx < len(self.long_term_tasks)):
            return self._state()
        entry = self.long_term_tasks.pop(idx)
        task_text = entry.get("task", "")
        task_date = entry.get("date", "TBD")
        note_text = get_task_note(entry)
        created_at = get_task_timestamp(entry)
        if task_text:
            self.completed_tasks.append(
                make_task_item(
                    task_text,
                    date_str=task_date,
                    note=note_text,
                    created_at=created_at,
                    completed_at=get_current_timestamp(),
                )
            )
        self._save_json_now()
        return self._state(f"Completed long-term task: {task_text}", "#22c55e")

    def move_long_term_to_active(self, idx: int) -> dict[str, Any]:
        if not (0 <= idx < len(self.long_term_tasks)):
            return self._state()
        entry = self.long_term_tasks.pop(idx)
        task_text = entry.get("task", "")
        task_date = entry.get("date", "TBD")
        note_text = get_task_note(entry)
        created_at = get_task_timestamp(entry)
        if task_text:
            self.pending_tasks.append(
                make_task_item(task_text, date_str=task_date, note=note_text, created_at=created_at)
            )
        self._save_json_now()
        return self._state(f"Moved to active (date kept in JSON): {task_text}", "#3b82f6")

    def edit_long_term_task(
        self,
        idx: int,
        new_text: str,
        new_date: str,
        new_note: str | None = None,
    ) -> dict[str, Any]:
        clean = new_text.strip()
        if not clean or not (0 <= idx < len(self.long_term_tasks)):
            return self._state()
        existing = self.long_term_tasks[idx]
        final_note = get_task_note(existing) or "" if new_note is None else self._clean_note(new_note)
        error = self._validate_lengths(clean, final_note)
        if error:
            return self._state(error, "#ef4444")
        final_date = new_date.strip() or "TBD"
        if final_date != existing.get("date", "TBD"):
            date_error = self._validate_long_term_date(final_date)
            if date_error:
                return self._state(date_error, "#ef4444")
        created_at = get_task_timestamp(existing)
        updated = {"task": clean, "date": final_date}
        if final_note:
            updated["note"] = final_note
        if created_at:
            updated["created_at"] = created_at
        self.long_term_tasks[idx] = updated
        self._save_json_now()
        return self._state(f"Updated long-term task [{final_date}]: {clean}", "#f59e0b")

    def reorder_long_term_task(self, from_idx: int, to_idx: int) -> dict[str, Any]:
        src = int(from_idx)
        dst = int(to_idx)
        n = len(self.long_term_tasks)
        if not (0 <= src < n and 0 <= dst < n) or src == dst:
            return self._state()
        src_key = get_long_term_sort_key(self.long_term_tasks[src].get("date", "TBD"))
        lo, hi = (src, dst) if src < dst else (dst, src)
        if any(
            get_long_term_sort_key(self.long_term_tasks[i].get("date", "TBD")) != src_key
            for i in range(lo, hi + 1)
        ):
            return self._state()
        item = self.long_term_tasks.pop(src)
        self.long_term_tasks.insert(dst, item)
        self._save_json_now()
        return self._state(f"Reordered long-term: {item.get('task', '')}", "#f59e0b")

    def delete_long_term_task(self, idx: int) -> dict[str, Any]:
        if not (0 <= idx < len(self.long_term_tasks)):
            return self._state()
        removed = self.long_term_tasks.pop(idx)
        self._save_json_now()
        return self._state(f"Deleted long-term task: {removed.get('task', '')}", "#ef4444")


def main() -> None:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("artok.todo.wallpaper.app")
    except Exception:
        pass

    global isTesting
    isTesting = _resolve_is_testing(isTesting)
    api = TodoApi(is_testing=isTesting)
    icon_path = _ensure_icon_path()

    window = webview.create_window(
        APP_TITLE,
        html=_load_ui_html(),
        js_api=api,
        width=1240,
        height=760,
        min_size=(980, 620),
        background_color="#0b0d11",
    )
    if window is None:
        return
    api._attach_window(window)
    window.events.shown += lambda: _apply_window_chrome(window, icon_path)

    webview.start(icon=str(icon_path) if icon_path.exists() else None)


if __name__ == "__main__":
    main()
