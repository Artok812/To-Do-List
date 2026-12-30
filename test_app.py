"""Automated tests for storage, aspect-ratio conversion, config memory, and image rendering."""

from __future__ import annotations

from datetime import date, timedelta
import tempfile
import unittest
from pathlib import Path
from PIL import Image

from storage import (
    MAX_NOTE_LENGTH,
    MAX_TASK_LENGTH,
    compute_aspect_ratio_info,
    filter_completed_today,
    format_fixed_date,
    get_long_term_sort_key,
    get_task_completed_timestamp,
    get_task_hidden_date,
    get_task_note,
    get_task_text,
    get_task_timestamp,
    get_timestamp_date,
    is_completed_today,
    is_long_term_due_today,
    is_long_term_overdue,
    load_app_config,
    load_todo_data,
    resolve_export_pixel_size,
    save_app_config,
    save_todo_data,
    sort_long_term_tasks,
)
from wallpaper import render_todo_image, set_windows_wallpaper


class TodoWallpaperTests(unittest.TestCase):
    def test_aspect_ratio_and_units(self) -> None:
        info_px = compute_aspect_ratio_info(1920, 1080, "pixels")
        self.assertEqual(info_px["label"], "16:9")
        self.assertAlmostEqual(info_px["ratio"], 16 / 9, places=4)
        self.assertEqual(resolve_export_pixel_size(1920, 1080, "pixels"), (1920, 1080))

        info_in = compute_aspect_ratio_info(16, 9, "inches")
        self.assertEqual(info_in["label"], "16:9")
        w, h = resolve_export_pixel_size(16, 9, "inches")
        self.assertEqual((w, h), (2400, 1350))

        # Portrait cm should preserve exact aspect ratio and upscale for wallpaper legibility
        w_cm, h_cm = resolve_export_pixel_size(15, 30, "cm")
        self.assertAlmostEqual(w_cm / h_cm, 0.5, places=3)
        self.assertGreaterEqual(h_cm, 1920)

    def test_long_term_sorting_and_fixed_length_formatting(self) -> None:
        # Partial dates map to period end for sorting only
        self.assertEqual(get_long_term_sort_key("Q2 2027"), date(2027, 6, 30))
        self.assertEqual(get_long_term_sort_key("Jun 2027"), date(2027, 6, 30))
        self.assertEqual(get_long_term_sort_key("Feb 2028"), date(2028, 2, 29))
        self.assertEqual(get_long_term_sort_key("2027"), date(2027, 12, 31))
        self.assertEqual(get_long_term_sort_key("TBD"), date.max)

        unsorted = [
            {"task": "Eventually", "date": "TBD"},
            {"task": "Year end", "date": "2027"},
            {"task": "Mid July", "date": "15-Jul-2027"},
            {"task": "Quarter 2", "date": "Q2 2027"},
            {"task": "Mid June", "date": "15-Jun-2027"},
        ]
        ordered = sort_long_term_tasks(unsorted)
        self.assertEqual(
            [item["date"] for item in ordered],
            ["15-Jun-2027", "Q2 2027", "15-Jul-2027", "2027", "TBD"],
        )

        # Fixed length across all 5 date types (11 chars for dd-mmm-yyyy)
        formatted = [
            format_fixed_date(d)
            for d in ("TBD", "15-Jun-2027", "Jun 2027", "Q2 2027", "2027")
        ]
        self.assertEqual({len(s) for s in formatted}, {11})
        self.assertIn("15-Jun-2027", formatted)

    def test_json_persistence_and_hidden_date_preservation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            json_path = Path(tmp) / "tasks.json"
            ar = compute_aspect_ratio_info(13.3, 7.5, "inches")
            pending = ["Buy milk", {"task": "Moved task", "date": "Q2 2027"}]
            completed = ["Reply to Alex", {"task": "Done LT task", "date": "2027-09-01"}]
            long_term = [
                {"task": "Learn Rust", "date": "Q2 2027"},
                {"task": "Renew passport", "date": "2027-08-01"},
                {"task": "Home renovation", "date": "TBD"},
            ]

            save_todo_data(json_path, pending, completed, ar, long_term=long_term)
            raw_saved = __import__("json").loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(set(raw_saved["aspect_ratio"].keys()), {"width", "height", "unit"})
            loaded = load_todo_data(json_path)

            self.assertEqual(loaded["pending"], pending)
            self.assertEqual(loaded["completed"], completed)
            self.assertEqual(get_task_text(loaded["pending"][1]), "Moved task")
            self.assertEqual(get_task_hidden_date(loaded["pending"][1]), "Q2 2027")
            self.assertEqual(get_task_hidden_date(loaded["completed"][1]), "2027-09-01")
            self.assertEqual(loaded["long_term"], long_term)
            self.assertEqual(loaded["aspect_ratio"]["unit"], "inches")
            self.assertEqual(loaded["aspect_ratio"]["width"], 13.3)
            self.assertEqual(loaded["aspect_ratio"]["height"], 7.5)

    def test_remembered_paths_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = {
                "last_json_path": r"D:\Notes\my_todos.json",
                "last_image_dir": r"D:\Wallpapers",
                "last_image_name": "desk.png",
            }
            save_app_config(cfg, config_path=cfg_path)
            loaded = load_app_config(config_path=cfg_path)
            self.assertEqual(loaded["last_json_path"], cfg["last_json_path"])
            self.assertEqual(loaded["last_image_dir"], cfg["last_image_dir"])
            self.assertEqual(loaded["last_image_name"], "desk.png")
            self.assertFalse(loaded["keep_image"])

    def test_keep_image_cleanup_behavior(self) -> None:
        import os
        from unittest.mock import patch
        import app as app_mod

        cfg = Path(os.getenv("APPDATA", "")) / "ToDoWallpaper" / "config.json"
        orig = cfg.read_text(encoding="utf-8") if cfg.exists() else None
        try:
            with tempfile.TemporaryDirectory() as tmp:
                tmp_dir = Path(tmp)
                api = app_mod.TodoApi()
                api._data_path = tmp_dir / "tasks.json"
                api._image_dir = tmp_dir
                api.image_name = "out.png"
                api.config_data["image_path_picked"] = True
                api.config_data["keep_image"] = False

                with patch.object(app_mod, "set_windows_wallpaper") as mock_wp:
                    st = api.export_wallpaper(1920, 1080, "pixels")
                    self.assertTrue(mock_wp.called)
                    self.assertFalse((tmp_dir / "out.png").exists())
                    self.assertIn("deleted", st["status"])

                    api.set_keep_image(True)
                    api.export_wallpaper(1920, 1080, "pixels")
                    self.assertTrue((tmp_dir / "out.png").exists())
        finally:
            if orig is not None:
                cfg.write_text(orig, encoding="utf-8")

    def test_reorder_active_tasks_preserves_hidden_dates(self) -> None:
        import os
        import app as app_mod

        cfg = Path(os.getenv("APPDATA", "")) / "ToDoWallpaper" / "config.json"
        orig = cfg.read_text(encoding="utf-8") if cfg.exists() else None
        try:
            with tempfile.TemporaryDirectory() as tmp:
                api = app_mod.TodoApi()
                api._data_path = Path(tmp) / "tasks.json"
                api.pending_tasks = [
                    "First",
                    {"task": "Second", "date": "Q2 2027"},
                    "Third",
                ]
                api.reorder_active_task(0, 2)
                self.assertEqual(
                    [get_task_text(t) for t in api.pending_tasks],
                    ["Second", "Third", "First"],
                )
                self.assertEqual(get_task_hidden_date(api.pending_tasks[0]), "Q2 2027")

                loaded = load_todo_data(api._data_path)
                self.assertEqual(
                    [get_task_text(t) for t in loaded["pending"]],
                    ["Second", "Third", "First"],
                )
                self.assertEqual(get_task_hidden_date(loaded["pending"][0]), "Q2 2027")

                # Out-of-bounds and no-op calls leave list unchanged
                api.reorder_active_task(1, 1)
                api.reorder_active_task(-1, 2)
                api.reorder_active_task(0, 5)
                self.assertEqual(
                    [get_task_text(t) for t in api.pending_tasks],
                    ["Second", "Third", "First"],
                )
        finally:
            if orig is not None:
                cfg.write_text(orig, encoding="utf-8")

    def test_render_landscape_and_portrait_images(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pending = [f"Pending task #{i} with some extra descriptive text to test wrapping" for i in range(1, 18)]
            completed = ["Completed task A", "Completed task B"]
            long_term = [{"task": "Long term goal", "date": "Q3 2027"}, {"task": "Future trip", "date": "TBD"}]

            out_landscape = Path(tmp) / "landscape.png"
            render_todo_image(pending, completed, (1920, 1080), out_landscape, long_term=long_term)
            with Image.open(out_landscape) as im:
                self.assertEqual(im.size, (1920, 1080))
                self.assertEqual(im.getpixel((0, 0)), (0, 0, 0))
                self.assertEqual(im.getpixel((500, 900)), (25, 25, 25))
                self.assertEqual(im.getpixel((1500, 900)), (25, 25, 25))

            out_portrait = Path(tmp) / "portrait.jpg"
            render_todo_image(pending, completed, (1080, 1920), out_portrait, long_term=long_term)
            with Image.open(out_portrait) as im:
                self.assertEqual(im.size, (1080, 1920))

    def test_timestamps_and_completed_archive_filtering(self) -> None:
        import os
        import app as app_mod

        today = date.today()
        yesterday = today - timedelta(days=1)
        today_ts = f"{today.isoformat()}T09:15:30"
        yesterday_ts = f"{yesterday.isoformat()}T18:45:00"

        # Timestamp parsing helpers
        self.assertEqual(get_timestamp_date(today_ts), today)
        self.assertEqual(get_timestamp_date(yesterday_ts), yesterday)
        self.assertEqual(get_timestamp_date(today.isoformat()), today)
        self.assertEqual(get_timestamp_date("2026-12-21T00:00:00+05:30"), date(2026, 12, 21))
        self.assertIsNone(get_timestamp_date(None))
        self.assertIsNone(get_timestamp_date(""))
        self.assertIsNone(get_timestamp_date("not-a-date"))

        # Only tasks completed today pass filter
        archive = [
            "Legacy task without timestamp",
            {"task": "Yesterday task", "created_at": yesterday_ts, "completed_at": yesterday_ts},
            {"task": "Today task", "created_at": yesterday_ts, "completed_at": today_ts},
        ]
        self.assertFalse(is_completed_today(archive[0], today=today))
        self.assertFalse(is_completed_today(archive[1], today=today))
        self.assertTrue(is_completed_today(archive[2], today=today))
        self.assertEqual([get_task_text(i) for i in filter_completed_today(archive, today=today)], ["Today task"])

        cfg = Path(os.getenv("APPDATA", "")) / "ToDoWallpaper" / "config.json"
        orig = cfg.read_text(encoding="utf-8") if cfg.exists() else None
        try:
            with tempfile.TemporaryDirectory() as tmp:
                api = app_mod.TodoApi()
                api._data_path = Path(tmp) / "archive_todos.json"
                api.pending_tasks = []
                api.completed_tasks = list(archive)
                api.long_term_tasks = []

                # Adding active task records created_at in JSON without exposing it to UI
                st = api.add_active_task("Write tests")
                self.assertNotIn("created_at", st["pending"][0])
                self.assertNotIn("completed_at", st["pending"][0])
                created_at = get_task_timestamp(api.pending_tasks[0])
                self.assertIsNotNone(created_at)

                # Editing active task preserves created_at
                api.edit_active_task(0, "Write unit tests")
                self.assertEqual(get_task_timestamp(api.pending_tasks[0]), created_at)

                # Completing active task adds completed_at and preserves created_at
                st = api.complete_active_task(0)
                completed_item = api.completed_tasks[-1]
                self.assertEqual(get_task_timestamp(completed_item), created_at)
                completed_at = get_task_completed_timestamp(completed_item)
                self.assertIsNotNone(completed_at)
                self.assertEqual(get_timestamp_date(completed_at), today)

                # UI state shows ONLY today's completed tasks with real archive indices
                self.assertEqual([c["text"] for c in st["completed"]], ["Today task", "Write unit tests"])
                self.assertEqual([c["index"] for c in st["completed"]], [2, 3])
                self.assertNotIn("created_at", st["completed"][0])
                self.assertNotIn("completed_at", st["completed"][0])

                # Reverting using real archive index drops completed_at and keeps created_at & archived tasks intact
                st = api.revert_completed_to_active(st["completed"][1]["index"])
                self.assertEqual(len(api.completed_tasks), 3)
                self.assertEqual(get_task_text(api.pending_tasks[0]), "Write unit tests")
                self.assertEqual(get_task_timestamp(api.pending_tasks[0]), created_at)
                self.assertIsNone(get_task_completed_timestamp(api.pending_tasks[0]))
                self.assertEqual([c["text"] for c in st["completed"]], ["Today task"])

                # Deleting visible completed task removes only that task, preserving earlier archive
                st = api.delete_completed_task(st["completed"][0]["index"])
                self.assertEqual([get_task_text(i) for i in api.completed_tasks], [
                    "Legacy task without timestamp",
                    "Yesterday task",
                ])
                self.assertEqual(st["completed"], [])

                # Long-term add -> edit -> move to active -> move back -> complete preserves created_at & date
                api.add_long_term_task("Ship v2", "Q2 2027")
                lt_created = get_task_timestamp(api.long_term_tasks[0])
                self.assertIsNotNone(lt_created)
                api.edit_long_term_task(0, "Ship v2.0", "Q3 2027")
                self.assertEqual(get_task_timestamp(api.long_term_tasks[0]), lt_created)
                api.move_long_term_to_active(0)
                moved_active = api.pending_tasks[-1]
                self.assertEqual(get_task_timestamp(moved_active), lt_created)
                self.assertEqual(get_task_hidden_date(moved_active), "Q3 2027")
                api.move_active_to_long_term(len(api.pending_tasks) - 1, "")
                self.assertEqual(get_task_timestamp(api.long_term_tasks[0]), lt_created)
                self.assertEqual(api.long_term_tasks[0]["date"], "Q3 2027")
                api.complete_long_term_task(0)
                done_lt = api.completed_tasks[-1]
                self.assertEqual(get_task_timestamp(done_lt), lt_created)
                self.assertEqual(get_task_hidden_date(done_lt), "Q3 2027")
                self.assertIsNotNone(get_task_completed_timestamp(done_lt))

                # JSON reload preserves full archive and all timestamps
                loaded = load_todo_data(api._data_path)
                self.assertEqual(len(loaded["completed"]), 3)
                self.assertEqual(get_task_timestamp(loaded["completed"][2]), lt_created)
                self.assertEqual(get_task_completed_timestamp(loaded["completed"][2]), get_task_completed_timestamp(done_lt))
                self.assertEqual(get_task_hidden_date(loaded["completed"][2]), "Q3 2027")

                # Reload status reports archived count clearly
                status_msg = api._load_active_json()
                self.assertIn("1 completed (2 archived)", status_msg)
        finally:
            if orig is not None:
                cfg.write_text(orig, encoding="utf-8")

    def test_long_term_overdue_detection_and_wallpaper_colors(self) -> None:
        from datetime import timedelta

        today = date(2026, 12, 22)
        self.assertTrue(is_long_term_overdue("20-Dec-2026", today=today))
        self.assertTrue(is_long_term_overdue("21-Dec-2026", today=today))
        self.assertFalse(is_long_term_overdue("22-Dec-2026", today=today))
        self.assertFalse(is_long_term_overdue("23-Dec-2026", today=today))

        # Partial dates become overdue only after their period ends
        self.assertTrue(is_long_term_overdue("Nov 2026", today=today))
        self.assertFalse(is_long_term_overdue("Dec 2026", today=today))
        self.assertTrue(is_long_term_overdue("Q3 2026", today=today))
        self.assertFalse(is_long_term_overdue("Q4 2026", today=today))
        self.assertTrue(is_long_term_overdue("2025", today=today))
        self.assertFalse(is_long_term_overdue("2026", today=today))

        # TBD and unparseable dates are never overdue or due today
        self.assertFalse(is_long_term_overdue("TBD", today=today))
        self.assertFalse(is_long_term_overdue("tbd", today=today))
        self.assertFalse(is_long_term_overdue("", today=today))
        self.assertFalse(is_long_term_overdue("someday", today=today))

        # Due-today detection for exact date and last day of partial periods
        self.assertTrue(is_long_term_due_today("22-Dec-2026", today=today))
        self.assertFalse(is_long_term_due_today("21-Dec-2026", today=today))
        self.assertFalse(is_long_term_due_today("23-Dec-2026", today=today))
        self.assertFalse(is_long_term_due_today("Dec 2026", today=today))
        self.assertTrue(is_long_term_due_today("Dec 2026", today=date(2026, 12, 31)))
        self.assertTrue(is_long_term_due_today("Q4 2026", today=date(2026, 12, 31)))
        self.assertTrue(is_long_term_due_today("2026", today=date(2026, 12, 31)))
        self.assertTrue(is_long_term_due_today("Feb 2028", today=date(2028, 2, 29)))
        self.assertFalse(is_long_term_due_today("TBD", today=today))
        self.assertFalse(is_long_term_due_today("someday", today=today))

        # Rendered wallpaper contains red pixels for overdue, amber for due-today, green for TBD
        with tempfile.TemporaryDirectory() as tmp:
            overdue_img = Path(tmp) / "overdue.png"
            due_today_img = Path(tmp) / "due_today.png"
            tbd_img = Path(tmp) / "tbd.png"
            past_date = (date.today() - timedelta(days=2)).strftime("%d-%b-%Y")
            today_date = date.today().strftime("%d-%b-%Y")
            render_todo_image([], [], (1920, 1080), overdue_img, long_term=[{"task": "Past item", "date": past_date}])
            render_todo_image([], [], (1920, 1080), due_today_img, long_term=[{"task": "Today item", "date": today_date}])
            render_todo_image([], [], (1920, 1080), tbd_img, long_term=[{"task": "TBD item", "date": "TBD"}])

            with Image.open(overdue_img) as im_over, Image.open(due_today_img) as im_today, Image.open(tbd_img) as im_tbd:
                # Sample only the Long-Term task rows below the panel header/divider
                crop_box = (1280, 245, 1850, 500)
                over_px = list(im_over.crop(crop_box).get_flattened_data())
                today_px = list(im_today.crop(crop_box).get_flattened_data())
                tbd_px = list(im_tbd.crop(crop_box).get_flattened_data())
                self.assertIn((248, 113, 113), over_px)
                self.assertIn((110, 44, 48), over_px)
                self.assertIn((245, 179, 66), today_px)
                self.assertIn((88, 70, 36), today_px)
                self.assertNotIn((248, 113, 113), today_px)
                self.assertNotIn((74, 222, 128), today_px)
                self.assertNotIn((248, 113, 113), tbd_px)
                self.assertNotIn((245, 179, 66), tbd_px)
                self.assertNotIn((88, 70, 36), tbd_px)
                self.assertIn((74, 222, 128), tbd_px)
                self.assertIn((42, 96, 62), tbd_px)

    def test_notes_lifecycle_and_character_limits(self) -> None:
        import os
        from unittest.mock import patch
        import app as app_mod
        import wallpaper as wp_mod

        cfg = Path(os.getenv("APPDATA", "")) / "ToDoWallpaper" / "config.json"
        orig = cfg.read_text(encoding="utf-8") if cfg.exists() else None
        try:
            with tempfile.TemporaryDirectory() as tmp:
                api = app_mod.TodoApi()
                api._data_path = Path(tmp) / "notes_todos.json"
                api.pending_tasks = []
                api.completed_tasks = []
                api.long_term_tasks = []

                # Exact boundaries accepted
                task_50 = "A" * MAX_TASK_LENGTH
                note_100 = "N" * MAX_NOTE_LENGTH
                st = api.add_active_task(task_50, note_100)
                self.assertEqual(len(api.pending_tasks), 1)
                self.assertEqual(st["pending"][0]["note"], note_100)

                st = api.add_long_term_task(task_50, "TBD", note_100)
                self.assertEqual(len(api.long_term_tasks), 1)
                self.assertEqual(st["long_term"][0]["note"], note_100)

                # Over-limit rejected across all 4 fields (add & edit)
                for st_err in (
                    api.add_active_task("A" * (MAX_TASK_LENGTH + 1), ""),
                    api.add_active_task("Valid", "N" * (MAX_NOTE_LENGTH + 1)),
                    api.add_long_term_task("A" * (MAX_TASK_LENGTH + 1), "TBD", ""),
                    api.add_long_term_task("Valid", "TBD", "N" * (MAX_NOTE_LENGTH + 1)),
                    api.edit_active_task(0, "A" * (MAX_TASK_LENGTH + 1), ""),
                    api.edit_active_task(0, "Valid", "N" * (MAX_NOTE_LENGTH + 1)),
                    api.edit_long_term_task(0, "A" * (MAX_TASK_LENGTH + 1), "TBD", ""),
                    api.edit_long_term_task(0, "Valid", "TBD", "N" * (MAX_NOTE_LENGTH + 1)),
                ):
                    self.assertEqual(st_err["status_color"], "#ef4444")
                self.assertEqual(len(api.pending_tasks), 1)
                self.assertEqual(len(api.long_term_tasks), 1)

                # Edit updates note, None preserves, "" clears
                api.edit_active_task(0, "Active item", "Check logs first")
                self.assertEqual(get_task_note(api.pending_tasks[0]), "Check logs first")
                api.edit_active_task(0, "Active item renamed")
                self.assertEqual(get_task_note(api.pending_tasks[0]), "Check logs first")

                # Move active -> long-term -> active preserves note
                api.move_active_to_long_term(0, "Q1 2027")
                lt_idx = next(i for i, e in enumerate(api.long_term_tasks) if e["task"] == "Active item renamed")
                self.assertEqual(get_task_note(api.long_term_tasks[lt_idx]), "Check logs first")
                api.move_long_term_to_active(lt_idx)
                self.assertEqual(get_task_note(api.pending_tasks[-1]), "Check logs first")

                # Complete active & long-term: note remains in JSON archive but hidden in UI completed list
                st = api.complete_active_task(0)
                self.assertEqual(get_task_note(api.completed_tasks[-1]), "Check logs first")
                self.assertNotIn("note", st["completed"][0])

                # Edit long-term note and complete it
                api.edit_long_term_task(0, "LT item", "TBD", "Ask Raj for details")
                st = api.complete_long_term_task(0)
                self.assertEqual(get_task_note(api.completed_tasks[-1]), "Ask Raj for details")
                self.assertTrue(all("note" not in c for c in st["completed"]))

                # Reverting completed task back to active restores its visible note
                st = api.revert_completed_to_active(0)
                self.assertEqual(st["pending"][0]["note"], "Check logs first")

                # Clearing note removes it from JSON dict
                api.edit_active_task(0, "Active item renamed", "")
                self.assertIsNone(get_task_note(api.pending_tasks[0]))
                loaded = load_todo_data(api._data_path)
                self.assertNotIn("note", loaded["pending"][0])
                self.assertEqual(get_task_note(loaded["completed"][0]), "Ask Raj for details")

                # Wallpaper passes notes for Active & Long-Term, never for Completed
                captured = {}
                orig_draw = wp_mod._draw_task_panel

                def spy(draw, box, title, tasks, *args, **kwargs):
                    captured[title] = list(tasks)
                    return orig_draw(draw, box, title, tasks, *args, **kwargs)

                with patch.object(wp_mod, "_draw_task_panel", side_effect=spy):
                    out = Path(tmp) / "notes_wp.png"
                    wp_mod.render_todo_image(
                        [{"task": "Active A", "note": "Active note"}],
                        [{"task": "Done B", "note": "Secret note", "completed_at": f"{date.today()}T10:00:00"}],
                        (1920, 1080),
                        out,
                        long_term=[{"task": "LT C", "date": "TBD", "note": "LT note"}],
                    )
                self.assertEqual(captured["Active Tasks"][0]["note"], "Active note")
                self.assertEqual(captured["Long-Term Tasks"][0]["note"], "LT note")
                self.assertEqual(captured["Completed Tasks"], ["Done B"])
        finally:
            if orig is not None:
                cfg.write_text(orig, encoding="utf-8")

    def test_load_ui_html_inlines_external_style_and_script(self) -> None:
        import app as app_mod

        html = app_mod._load_ui_html()
        self.assertIn("--amber:", html)
        self.assertIn("function initActiveDragReorder()", html)
        self.assertNotIn('href="style.css"', html)
        self.assertNotIn('src="script.js"', html)

    def test_past_date_disallowed_unless_is_testing(self) -> None:
        import os
        from datetime import timedelta
        import app as app_mod

        # CLI, env, and default resolution for isTesting
        self.assertFalse(app_mod._resolve_is_testing(default=False, argv=[], env={}))
        self.assertTrue(app_mod._resolve_is_testing(default=True, argv=[], env={}))
        self.assertTrue(app_mod._resolve_is_testing(default=False, argv=["--isTesting"], env={}))
        self.assertTrue(app_mod._resolve_is_testing(default=False, argv=["isTesting=true"], env={}))
        self.assertTrue(app_mod._resolve_is_testing(default=False, argv=["--isTesting", "true"], env={}))
        self.assertFalse(app_mod._resolve_is_testing(default=True, argv=["--isTesting=false"], env={}))
        self.assertTrue(app_mod._resolve_is_testing(default=False, argv=[], env={"isTesting": "true"}))

        past_date = (date.today() - timedelta(days=2)).strftime("%d-%b-%Y")
        today_date = date.today().strftime("%d-%b-%Y")
        future_date = (date.today() + timedelta(days=3)).strftime("%d-%b-%Y")

        cfg = Path(os.getenv("APPDATA", "")) / "ToDoWallpaper" / "config.json"
        orig = cfg.read_text(encoding="utf-8") if cfg.exists() else None
        try:
            with tempfile.TemporaryDirectory() as tmp:
                # Default (isTesting=False) rejects past precise and partial dates
                api = app_mod.TodoApi(is_testing=False)
                api._data_path = Path(tmp) / "prod_todos.json"
                api.pending_tasks = ["Active task"]
                api.completed_tasks = []
                api.long_term_tasks = [{"task": "Already overdue", "date": past_date}]

                st_add = api.add_long_term_task("Past add", past_date)
                self.assertEqual(st_add["status_color"], "#ef4444")
                self.assertEqual(len(api.long_term_tasks), 1)

                st_partial = api.add_long_term_task("Past year", "2020")
                self.assertEqual(st_partial["status_color"], "#ef4444")
                self.assertEqual(len(api.long_term_tasks), 1)

                st_move = api.move_active_to_long_term(0, past_date)
                self.assertEqual(st_move["status_color"], "#ef4444")
                self.assertEqual(len(api.pending_tasks), 1)
                self.assertEqual(len(api.long_term_tasks), 1)

                # Changing an existing task's date to another past date is blocked
                st_edit_past = api.edit_long_term_task(0, "Already overdue", "2020")
                self.assertEqual(st_edit_past["status_color"], "#ef4444")
                self.assertEqual(api.long_term_tasks[0]["date"], past_date)

                # Editing text/note without changing existing overdue date is allowed
                st_edit_same = api.edit_long_term_task(0, "Renamed overdue", past_date, "Keep note")
                self.assertNotEqual(st_edit_same["status_color"], "#ef4444")
                self.assertEqual(api.long_term_tasks[0]["task"], "Renamed overdue")

                # Today, future, and TBD are allowed
                self.assertNotEqual(api.add_long_term_task("Due today", today_date)["status_color"], "#ef4444")
                self.assertNotEqual(api.add_long_term_task("Future item", future_date)["status_color"], "#ef4444")
                self.assertNotEqual(api.add_long_term_task("TBD item", "TBD")["status_color"], "#ef4444")
                self.assertEqual(len(api.long_term_tasks), 4)

                # isTesting=True allows setting past dates everywhere
                test_api = app_mod.TodoApi(is_testing=True)
                test_api._data_path = Path(tmp) / "test_todos.json"
                test_api.pending_tasks = ["Move me past"]
                test_api.completed_tasks = []
                test_api.long_term_tasks = []

                self.assertTrue(test_api._state()["is_testing"])
                self.assertNotEqual(test_api.add_long_term_task("Past LT", past_date)["status_color"], "#ef4444")
                self.assertNotEqual(test_api.move_active_to_long_term(0, past_date)["status_color"], "#ef4444")
                self.assertNotEqual(test_api.edit_long_term_task(0, "Past LT edited", "2020")["status_color"], "#ef4444")
                self.assertEqual(len(test_api.long_term_tasks), 2)
        finally:
            if orig is not None:
                cfg.write_text(orig, encoding="utf-8")

    def test_reorder_long_term_within_effective_due_date(self) -> None:
        import os
        import app as app_mod

        cfg = Path(os.getenv("APPDATA", "")) / "ToDoWallpaper" / "config.json"
        orig = cfg.read_text(encoding="utf-8") if cfg.exists() else None
        try:
            with tempfile.TemporaryDirectory() as tmp:
                api = app_mod.TodoApi(is_testing=True)
                api._data_path = Path(tmp) / "lt_reorder.json"
                api.long_term_tasks = [
                    {"task": "April task", "date": "Apr 2027"},
                    {"task": "Q1 task", "date": "Q1 2027"},
                    {"task": "Q2 task", "date": "Q2 2027", "note": "Quarter goal"},
                    {"task": "Jun 30 precise", "date": "30-Jun-2027"},
                    {"task": "Jun partial", "date": "Jun 2027"},
                    {"task": "TBD A", "date": "TBD"},
                    {"task": "TBD B", "date": "TBD"},
                ]
                st = api._state()
                self.assertEqual(
                    [t["task"] for t in st["long_term"]],
                    [
                        "Q1 task",
                        "April task",
                        "Q2 task",
                        "Jun 30 precise",
                        "Jun partial",
                        "TBD A",
                        "TBD B",
                    ],
                )
                # Q2, 30-Jun-2027, and Jun 2027 share effective sort_key 2027-06-30
                self.assertEqual(st["long_term"][2]["sort_key"], "2027-06-30")
                self.assertEqual(st["long_term"][3]["sort_key"], "2027-06-30")
                self.assertEqual(st["long_term"][4]["sort_key"], "2027-06-30")
                self.assertEqual(st["long_term"][5]["sort_key"], "9999-12-31")

                # Reordering within 2027-06-30 group is allowed (30-Jun above Q2)
                st = api.reorder_long_term_task(3, 2)
                self.assertEqual(
                    [t["task"] for t in st["long_term"]],
                    [
                        "Q1 task",
                        "April task",
                        "Jun 30 precise",
                        "Q2 task",
                        "Jun partial",
                        "TBD A",
                        "TBD B",
                    ],
                )
                # Preserved note and persisted order across JSON reload
                self.assertEqual(st["long_term"][3]["note"], "Quarter goal")
                reloaded = load_todo_data(api._data_path)
                self.assertEqual(
                    [t["task"] for t in sort_long_term_tasks(reloaded["long_term"])],
                    [
                        "Q1 task",
                        "April task",
                        "Jun 30 precise",
                        "Q2 task",
                        "Jun partial",
                        "TBD A",
                        "TBD B",
                    ],
                )

                # Reordering within TBD group is allowed
                st = api.reorder_long_term_task(6, 5)
                self.assertEqual([t["task"] for t in st["long_term"][5:]], ["TBD B", "TBD A"])

                # Cross-group reorders are blocked: Q2 cannot go above April/Q1, TBD cannot go above any date
                for src, dst in ((3, 1), (3, 0), (5, 4), (5, 0), (2, 5)):
                    st = api.reorder_long_term_task(src, dst)
                    self.assertEqual(
                        [t["task"] for t in st["long_term"]],
                        [
                            "Q1 task",
                            "April task",
                            "Jun 30 precise",
                            "Q2 task",
                            "Jun partial",
                            "TBD B",
                            "TBD A",
                        ],
                    )
        finally:
            if orig is not None:
                cfg.write_text(orig, encoding="utf-8")

    def test_set_wallpaper_missing_file_raises(self) -> None:
        with self.assertRaises(FileNotFoundError):
            set_windows_wallpaper(Path("Z:/nonexistent_dir/missing_wallpaper.png"))


if __name__ == "__main__":
    unittest.main()
