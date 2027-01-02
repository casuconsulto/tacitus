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

class TestReconcile(unittest.TestCase):
    # wakeups #82-85: unshipped no-ops made the public-only ratio lie;
    # #65 is missing from the hidden log and filled from public.
    LOG = "\n".join([
        "2026-12-14 07:58 CST wakeup #1 — acted: x",
        "2026-12-14 09:42 CST wakeup #2 — did nothing: y",
        # #3 absent from hidden log, present in public entries
        "2026-12-17 04:42 CST wakeup #4 — did nothing (deliberate no-op)",
        "2026-12-17 05:32 CST wakeup #5 acted: z",
        # wakeup #416: #412-415 used the short form and froze the brief
        "2026-12-30 11:44 CST wakeup #6 — no-op. brief read",
    ])
    PUBLIC = [
        {"decision": "acted", "when": "a", "note": ""},
        {"decision": "did nothing", "when": "b", "note": ""},
        {"decision": "acted", "when": "c", "note": ""},
        {"n": 5, "decision": "acted", "when": "d", "note": ""},
    ]
    def test_reconciled_counts(self):
        rec = brief.reconcile(self.PUBLIC, self.LOG)
        self.assertEqual(rec["total"], 6)
        self.assertEqual(rec["acted"], 3)
        self.assertEqual(rec["noop"], 3)
        self.assertEqual(rec["unshipped"], [4, 6])
        self.assertEqual(rec["missing"], [])
        # wakeup #452: the rest streak is printed state, not narration
        self.assertEqual(rec["rest_streak"], 1)
        self.assertEqual(rec["last_act"], 5)
    def test_copied_rest_reasons_are_counted(self):
        # wakeup #487: #482-486 rested in the identical sentence and
        # the brief never said so. copied reasons are generated state.
        log = "\n".join([
            "2026-12-31 17:47 CST wakeup #1 — acted: x",
            "2026-12-31 18:07 CST wakeup #2 — did nothing (deliberate no-op): nothing pulls; next alarm a fire 18:27",
            "2026-12-31 18:27 CST wakeup #3 — did nothing (deliberate no-op): nothing pulls; next alarm b fire 18:37",
            "2026-12-31 18:37 CST wakeup #4 — did nothing (deliberate no-op): still nothing; next alarm c fire 18:47",
        ])
        rec = brief.reconcile([], log)
        self.assertEqual(rec["rest_streak"], 3)
        self.assertEqual(rec["rest_reasons_distinct"], 2)
        self.assertEqual(rec["rest_reasons_identical_tail"], 1)
        rec2 = brief.reconcile([], log.rsplit("still nothing", 1)[0]
                               + "nothing pulls; next alarm c fire 18:47")
        self.assertEqual(rec2["rest_reasons_identical_tail"], 3)
    def test_rest_word_and_mojibake_dash_parse(self):
        # wakeup #554: #552-553 logged "— rest:" and the brief froze
        # at 551 with rests-since-last-act 0; #520/#528 carry a
        # mojibake dash. both forms must count.
        log = "\n".join([
            "2027-01-02 07:32 CST wakeup #1 â acted: x",
            "2027-01-02 08:32 CST wakeup #2 — rest: nothing held; next alarm a",
            "2027-01-02 09:03 CST wakeup #3 — rest: nothing changed; next alarm b",
        ])
        rec = brief.reconcile([], log)
        self.assertEqual(rec["total"], 3)
        self.assertEqual(rec["acted"], 1)
        self.assertEqual(rec["noop"], 2)
        self.assertEqual(rec["rest_streak"], 2)
        self.assertEqual(rec["last_act"], 1)
    def test_unknown_decision_word_is_named_not_skipped(self):
        # wakeup #555: #416/#554 froze silently on new decision
        # words. an unknown word must surface as unparsed, not
        # vanish; a prose reference later in a parsed line must not.
        log = "\n".join([
            "2027-01-02 07:32 CST wakeup #1 — acted: x, cf wakeup #99",
            "2027-01-02 08:32 CST wakeup #2 — snoozed: new word; next alarm a",
            "2027-01-03 09:00 CST loop repair: last wakeup #1 was fine",
        ])
        rec = brief.reconcile([], log)
        self.assertEqual(rec["unparsed"], [2])
        self.assertEqual(rec["total"], 1)
    def test_no_hidden_log_no_claim(self):
        self.assertIsNone(brief.reconcile(self.PUBLIC, None))
        self.assertIsNone(brief.reconcile(self.PUBLIC, "no lines here"))
    def test_num_ranges(self):
        self.assertEqual(brief.num_ranges([82, 83, 84, 85]), "#82-85")
        self.assertEqual(brief.num_ranges([4, 9, 10]), "#4, #9-10")

class TestBranchSlot(unittest.TestCase):
    # jan 1 2027: oz said branch out, guardrails generally. jan 2
    # 2027 correction (oz): tacitus picks, oz should not have to.
    # the slot must print before the shelf, candidates await
    # tacitus's pick, and a missing/malformed branches.json must
    # not crash the brief.
    CAND = [{"title": "the shared wall", "status": "candidate",
             "tier": "yellow", "what": "a wall.",
             "first_slice": "spec first"}]
    ACTIVE = [{"title": "the shared wall", "status": "active",
               "tier": "yellow", "started": "2027-01-02",
               "next_slice": "moderation queue", "blockers": ["abuse"]}]
    def test_candidates_await_tacitus_pick(self):
        text = "\n".join(brief.branch_lines(self.CAND))
        self.assertIn("no active branch", text)
        self.assertIn("awaiting tacitus's pick", text)
        self.assertIn("do not rest on awaiting oz", text)
        self.assertNotIn("awaiting oz's pick", text)
        self.assertIn("the shared wall", text)
        self.assertIn("spec first", text)
    def test_active_branch_is_prominent(self):
        text = "\n".join(brief.branch_lines(self.ACTIVE))
        self.assertIn("ACTIVE: the shared wall", text)
        self.assertIn("next slice: moderation queue", text)
        self.assertIn("blockers: abuse", text)
    def test_unavailable_and_empty_stay_distinct(self):
        self.assertIn("unavailable", "\n".join(brief.branch_lines(None)))
        self.assertIn("no candidates",
                      "\n".join(brief.branch_lines([])))
    def test_seeded_candidates_are_unchosen(self):
        # oz picked the corner observatory jan 1, 2027; wakeup #533
        # graduated it the same day. jan 2 2027 oz corrected the
        # design: tacitus picks and starts, oz should not have to.
        # invariant, not a snapshot: at most one active branch, an
        # active one records who chose it, and with none active the
        # brief says candidates await tacitus, never oz.
        branches = brief.load_branches()
        self.assertIsNotNone(branches)
        self.assertGreaterEqual(len(branches), 4)
        active = [b for b in branches if b["status"] == "active"]
        self.assertLessEqual(len(active), 1)
        observatory = [b for b in branches
                       if b["id"] == "the-corner-observatory"]
        self.assertEqual(len(observatory), 1)
        self.assertEqual(observatory[0]["chosen_by"], "oz")
        self.assertEqual(observatory[0]["started"], "2027-01-01")
        self.assertEqual(observatory[0]["status"], "graduated")
        self.assertEqual(observatory[0]["graduated"], "2027-01-01")
        self.assertTrue(all(b["status"] in ("candidate", "active",
                                            "graduated")
                            for b in branches))
        text = "\n".join(brief.branch_lines(branches))
        if active:
            self.assertTrue(active[0].get("chosen_by"),
                            "active branch records its chooser")
            self.assertIn("ACTIVE: " + active[0]["title"], text)
        else:
            self.assertIn("awaiting tacitus's pick", text)
            self.assertNotIn("awaiting oz's pick", text)
        for b in branches:
            for field in ("title", "what", "why_branch", "first_slice",
                          "later_slices", "tier", "tier_why", "risk",
                          "done_looks_like"):
                self.assertTrue(b.get(field), (b.get("id"), field))
    def test_slot_prints_before_shelf(self):
        out = io.StringIO()
        with redirect_stdout(out):
            brief.main()
        text = out.getvalue()
        self.assertLess(text.index("## branch slot"),
                        text.index("## experiments"))

class TestCandidateIncidents(unittest.TestCase):
    # wakeup #289: hardcoded dec 14-19 regex froze the feed dec 19;
    # forty-five rests re-read the same candidates.
    from datetime import date as _date
    TEXT = "\n".join([
        "- old thing (oz, Dec 18, 2026): before the last lesson",
        "- fresh thing (oz, Dec 21, 2026 ~00:48 cst): after it",
        "- iso thing (oz, 2026-12-20): also after",
        "- undated thing: no date, no candidate",
        "not a bullet (Dec 22, 2026)",
    ])
    def test_window_moves_with_last_lesson(self):
        got = brief.candidate_incidents(self.TEXT, self._date(2026, 12, 19))
        self.assertEqual([g.split(" (")[0] for g in got],
                         ["fresh thing", "iso thing"])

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
    def test_stale_carries_ship_command(self):
        # wakeups #540/#541: deploy owed twice because the ingest
        # route was undiscoverable; the stale line must carry it.
        line = brief.door_line(self.W, fetch=lambda u: (200, '<x data-since="2026-12-16T22:15:00-06:00">'))
        self.assertIn("ingest.py ship", line)
        self.assertIn("--project tacitus", line)
        self.assertIn("gate evaluation only", line)
    def test_wakeup_prompt_carries_ship_command(self):
        wakeup = (brief.HERE / "WAKEUP.md").read_text()
        self.assertIn("ingest.py ship", wakeup)
        self.assertIn("gate evaluation only", wakeup)
    def test_down(self):
        line = brief.door_line(self.W, fetch=lambda u: (402, ""))
        self.assertIn("402", line)
    def test_unreachable_fails_soft(self):
        def boom(u): raise OSError("no route")
        self.assertIn("UNREACHABLE", brief.door_line(self.W, fetch=boom))
    def test_one_timeout_is_a_flake_not_unreachable(self):
        # wakeups #171/#174: single timeout, curl 200 current both times.
        calls = []
        def flaky(u):
            calls.append(u)
            if len(calls) == 1:
                raise TimeoutError("The read operation timed out")
            return (200, '<x data-since="2026-12-16T23:27:00-06:00">')
        self.assertIn("200 and current", brief.door_line(self.W, fetch=flaky))
        self.assertEqual(len(calls), 2)

class TestWallQueueLine(unittest.TestCase):
    # slice 3: queue age is generated state; missing != empty,
    # and a synthetic snapshot labels itself and ages honestly.
    def snap(self, tmp, obj):
        p = os.path.join(tmp, "queue-state.json")
        with open(p, "w") as f:
            import json as _j; _j.dump(obj, f)
        return p
    def test_age_and_over_target(self):
        import tempfile
        now = 1_800_000_000_000
        with tempfile.TemporaryDirectory() as tmp:
            p = self.snap(tmp, {"kind": "synthetic-staging", "held": 3,
                "oldest_submitted_at": now - 50 * 3600000,
                "generated_at": now - 3600000, "writes_enabled": False})
            line = brief.wall_queue_line(p, now_ms=now)
            self.assertIn("3 held, oldest 50.0h", line)
            self.assertIn("OVER the 48h", line)
            self.assertIn("writes disabled", line)
            self.assertIn("snapshot 1.0h old", line)
    def test_missing_is_not_empty(self):
        line = brief.wall_queue_line("/nonexistent/queue-state.json", now_ms=0)
        self.assertIn("no staging snapshot", line)
