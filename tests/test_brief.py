import io, os, sys, unittest
from contextlib import redirect_stdout
from datetime import timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import brief

class TestBriefClock(unittest.TestCase):
    def test_clock_is_chicago_not_vm_utc(self):
        now = brief.now_chicago()
        self.assertEqual(str(now.tzinfo), "America/Chicago")
        self.assertIn(now.utcoffset(), (timedelta(hours=-6), timedelta(hours=-5)))
        self.assertIn(now.tzname(), ("CST", "CDT"))

class TestBriefNotes(unittest.TestCase):
    def test_notes_surfaced_as_suggestions(self):
        out = io.StringIO()
        with redirect_stdout(out):
            brief.main()
        text = out.getvalue()
        self.assertIn("notes from past you — suggestions, not assignments", text)
        for note in brief.load("notes", "notes"):
            self.assertIn(note["suggestion"][:40], text)

if __name__ == "__main__":
    unittest.main()

class TestDoorLine(unittest.TestCase):
    # wakeups #74/#75: 402, then 200-but-stale. status is not currency.
    W = [{"when": "2026-12-16 23:27 CST"}]
    def test_current(self):
        line = brief.door_line(self.W, fetch=lambda u: (200, '<x data-since="2026-12-16T23:27:00-06:00">'))
        self.assertIn("200 and current", line)
    def test_stale(self):
        line = brief.door_line(self.W, fetch=lambda u: (200, '<x data-since="2026-12-16T22:15:00-06:00">'))
        self.assertIn("STALE", line)
    def test_down(self):
        line = brief.door_line(self.W, fetch=lambda u: (402, ""))
        self.assertIn("402", line)
    def test_unreachable_fails_soft(self):
        def boom(u): raise OSError("no route")
        self.assertIn("UNREACHABLE", brief.door_line(self.W, fetch=boom))
