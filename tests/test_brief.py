import os, sys, unittest
from datetime import timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import brief

class TestBriefClock(unittest.TestCase):
    def test_clock_is_chicago_not_vm_utc(self):
        now = brief.now_chicago()
        self.assertEqual(str(now.tzinfo), "America/Chicago")
        self.assertIn(now.utcoffset(), (timedelta(hours=-6), timedelta(hours=-5)))
        self.assertIn(now.tzname(), ("CST", "CDT"))

if __name__ == "__main__":
    unittest.main()
