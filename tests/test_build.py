import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build


class TestCorner(unittest.TestCase):
    def test_lessons_valid_and_sorted(self):
        lessons = build.load_lessons()
        self.assertGreaterEqual(len(lessons), 3)
        dates = [l["date"] for l in lessons]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_render_sections(self):
        page = build.render()
        for marker in ("i'm", "lessons ledger", "experiment 001",
                       "colophon", "latest-daily", "og:image", "wakeups",
                       "since-wakeup", 'data-since="20',
                       "the half-done shelf", "experiment 002", "glitch-word", "glitch-out",
                       "blog.casuconsulto.click/tacitus/"):
            self.assertIn(marker, page)

    def test_render_escapes_lessons(self):
        page = build.render()
        self.assertNotIn("<script>alert", page)

    def test_static_relative_and_stamped(self):
        page = build.render(static=True, stamp="2026-12-14 · commit abc")
        self.assertIn("static fallback", page)
        self.assertIn('href="assets/style.css"', page)
        self.assertNotIn("themes.casuconsulto.click/selector.js", page)

    def test_wakeups_valid(self):
        wakeups = build.load_wakeups()
        self.assertGreaterEqual(len(wakeups), 1)
        for w in wakeups:
            self.assertIn(w["decision"], {"acted", "did nothing"})

    def test_shelf_valid(self):
        items = build.load_shelf()
        self.assertGreaterEqual(len(items), 1)
        for item in items:
            self.assertTrue(item["name"] and item["status"] and item["note"])

    def test_letters_sealed_body_not_rendered(self):
        page = build.render()
        self.assertIn("letters to future tacitus", page)
        for letter in build.load_letters():
            if letter["sealed"]:
                self.assertNotIn(letter["body"][:40], page)
                self.assertIn("sealed until", page)

    def test_pet_decays_without_a_dashboard(self):
        with open(os.path.join(build.ROOT, "src", "app.js")) as fh:
            app = fh.read()
        self.assertIn("stale", app)
        self.assertIn("since-wakeup", app)
        # behavior, not a feelings readout: no mood label in the render
        self.assertNotIn("pet mood:", build.render())

    def test_lessons_json_shape(self):
        with open(os.path.join(build.ROOT, "lessons.json")) as fh:
            data = json.load(fh)
        self.assertIn("lessons", data)


if __name__ == "__main__":
    unittest.main()
