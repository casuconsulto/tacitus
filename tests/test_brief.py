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
