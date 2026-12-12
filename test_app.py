"""Automated tests for storage, aspect-ratio conversion, config memory, and image rendering."""

from __future__ import annotations

from datetime import date
import tempfile
import unittest
from pathlib import Path
from PIL import Image

from storage import (
    compute_aspect_ratio_info,
    format_fixed_date,
    get_long_term_sort_key,
    get_task_hidden_date,
    get_task_text,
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
                api.data_path = tmp_dir / "tasks.json"
                api.image_dir = tmp_dir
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
                api.data_path = Path(tmp) / "tasks.json"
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

                loaded = load_todo_data(api.data_path)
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

    def test_set_wallpaper_missing_file_raises(self) -> None:
        with self.assertRaises(FileNotFoundError):
            set_windows_wallpaper(Path("Z:/nonexistent_dir/missing_wallpaper.png"))


if __name__ == "__main__":
    unittest.main()
