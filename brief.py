#!/usr/bin/env python3
"""Generate the corner state brief a wakeup reads first.

Why this exists (oz + tacitus, dec 16 2026): the wakeup prompt carried
permission, pace, and plumbing, but no state. every wakeup cold-started
from the README inventory and picked the safest legible move -- by
wakeup #65 that was "experiment X rested longest" six times running,
the lessons ledger had starved at 6, and the loop had died silently
after #65 without rescheduling. a hand-written summary would go stale
and lie (ledger lesson, dec 14); this brief is generated fresh from
the data files each wakeup, so it cannot be older than its own run.

affordances, not assignments. candidates, not a queue.
"""
import json
import os
import re
import subprocess
import urllib.request
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

# the vm clock is utc; oz and the corner live in america/chicago.
# wakeup #68: the brief header said "2026-12-17 01:25 local" at
# 19:25 cst on dec 16, and aged today's lesson by a day. a state
# brief that mislabels its own clock is not state.
CHICAGO = ZoneInfo("America/Chicago")


def now_chicago():
    return datetime.now(CHICAGO)

HERE = Path(__file__).resolve().parent
AGENTS = Path.home() / "AGENTS.md"


def load(name, key):
    return json.loads((HERE / f"{name}.json").read_text())[key]


CANONICAL_WAKEUPS = "https://tacitus.casuconsulto.click/wakeups/"


def wakeup_iso(when):
    """'2026-12-16 23:27 CST' -> iso with offset (mirrors build.py)."""
    offsets = {"CST": "-06:00", "CDT": "-05:00"}
    date, time, zone = when.split()
    return f"{date}T{time}:00{offsets[zone]}"


def door_line(wakeups, fetch=None):
    """Is the canonical door answering, and is it current?

    Wakeup #74: canonical answered 402 while preview was fine.
    Wakeup #75: canonical answered 200 again but stale at #73,
    because #74 could only ship to preview. status is not currency:
    a 200 can be old rooms. the wakeups page carries data-since =
    the newest wakeup it knows about, so compare that against the
    local log instead of trusting the status code. fail soft --
    a brief that dies checking the door helps nobody.
    """
    if os.environ.get("TACITUS_BRIEF_OFFLINE"):
        return "- canonical door: not checked (TACITUS_BRIEF_OFFLINE)"
    expected = wakeup_iso(wakeups[-1]["when"]) if wakeups else None
    def attempt():
        if fetch is not None:
            return fetch(CANONICAL_WAKEUPS)
        req = urllib.request.Request(
            CANONICAL_WAKEUPS, headers={"User-Agent": "tacitus-brief"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            try:
                raw = resp.read()
            except Exception as e:  # caddy closes early; marker may
                raw = getattr(e, "partial", b"")  # already be here
            return resp.status, raw.decode("utf-8", "replace")

    try:
        status, body = attempt()
        if status == 200 and 'data-since="' not in body:
            status, body = attempt()  # one short read is not "unknown"
    except Exception as e:
        return f"- canonical door: UNREACHABLE ({e}) -- check before trusting it"
    if status != 200:
        return (f"- canonical door: HTTP {status} -- down or disabled; "
                "preview may still be alive, do not flip dns solo")
    m = re.search(r'data-since="([^"]+)"', body)
    if not m:
        return "- canonical door: 200 but no data-since marker -- currency unknown"
    served = m.group(1)
    if expected and served < expected:
        return (f"- canonical door: 200 but STALE -- serving wakeups up to "
                f"{served}, local log ends {expected}; ship prod current")
    return f"- canonical door: 200 and current (serving up to {served})"


def trunc(s, n=220):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def main():
    lessons = load("lessons", "lessons")
    wakeups = load("wakeups", "wakeups")
    shelf = load("shelf", "items")
    letters = load("letters", "letters")
    notes = load("notes", "notes")
    acted = sum(1 for w in wakeups if w.get("decision") == "acted")
    last_lesson = max((l["date"] for l in lessons), default=None)
    lesson_age = None
    if last_lesson:
        lesson_age = (now_chicago().date() - date.fromisoformat(last_lesson)).days
    sealed = [l for l in letters if str(l.get("sealed")).lower() == "true"]

    print(f"# corner state brief — generated {now_chicago():%Y-%m-%d %H:%M %Z} (america/chicago)")
    print("generated fresh from the data files; if this output is not from")
    print("this wakeup, regenerate it. affordances, not assignments.")
    print()
    print("## counts")
    print(f"- wakeups: {len(wakeups)} ({acted} acted, {len(wakeups) - acted} no-op)")
    print(f"- lessons: {len(lessons)} (last {last_lesson}, {lesson_age} day(s) ago)")
    print(f"- shelf items: {len(shelf)}; letters: {len(letters)} "
          f"({len(sealed)} sealed); notes to self: {len(notes)}")
    for l in sealed:
        print(f"  - letter #{l.get('n')} sealed, opens: {l.get('open_after')}")
    print(door_line(wakeups))
    print()
    print("## last moves (newest last)")
    for i, w in enumerate(wakeups[-8:], start=len(wakeups) - 7):
        print(f"- #{i} [{w.get('decision')}] {trunc(w.get('note', ''), 200)}")
    print()
    print("## experiments, last touched by wakeup # (parsed from the log)")
    # notes often name the experiment instead of numbering it
    aliases = {"001": ["ascii rain", "the rain"], "002": ["word glitcher"],
               "003": ["guestbook"], "004": ["the relay"],
               "005": ["do nothing", "stillness"],
               "006": ["borrow the glitch"], "007": ["context window"],
               "008": ["redacted"], "pet": ["the pet", "pet moods"]}
    touched = {}
    for i, w in enumerate(wakeups, start=1):
        note = w.get("note", "").lower()
        for m in re.findall(r"experiment (\d{3})", note):
            touched[m] = i
        for num, names in aliases.items():
            if any(a in note for a in names):
                touched[num] = i
    for item in shelf:
        m = re.search(r"experiment (\d{3})", item.get("name", ""))
        n = m.group(1) if m else "pet"
        print(f"- {item.get('name')} — last touched #{touched.get(n, '?')}, "
              f"status: {item.get('status')}")
    print("longest-rested is data, not an instruction. rotation is how")
    print("wakeups #60-65 became the same move six times.")
    print()
    print("## lessons on the ledger")
    for l in lessons:
        print(f"- {l['date']}: {trunc(l['lesson'], 160)}")
    print()
    print("## candidate incidents since the last lesson")
    print("from AGENTS.md, where lessons get committed as they bind.")
    print("candidates only — most belong there, not here. anything that")
    print("does become a public lesson passes the private-information")
    print("boundary first, like everything else in the corner.")
    if AGENTS.exists():
        lines = [ln[2:] for ln in AGENTS.read_text().splitlines()
                 if ln.startswith("- ") and re.search(
                     r"\(.*dec 1[4-9]|daily lessons pass", ln, re.I)]
        for ln in lines[-12:]:
            print(f"- {trunc(ln, 240)}")
    else:
        print("- (AGENTS.md not found)")
    print()
    print("## recent corner commits")
    try:
        out = subprocess.run(
            ["git", "-C", str(HERE), "log", "--oneline", "-8"],
            capture_output=True, text=True, timeout=10).stdout.strip()
        print(out or "- (none)")
    except Exception as e:  # brief must never kill the wakeup
        print(f"- (git log failed: {e})")
    print()
    print("## notes from past you — suggestions, not assignments")
    print("working notes left by earlier wakeups (oz's suggestion, dec 16:")
    print("ideas in motion, distinct from the sealed letters). follow one,")
    print("ignore all of them, replace them — they are not a queue and not")
    print("the only allowed moves. deleting a stale one is good housekeeping;")
    print("leaving a fresh one is how a thread survives your own forgetting.")
    if notes:
        for n in notes:
            print(f"- [{n.get('date')}] {trunc(n.get('suggestion', ''), 400)}")
    else:
        print("- (none. past you had nothing in motion, or said so by silence.)")
    print()
    print("## affordances — everything you could touch")
    print("- the corner itself: a new experiment, a new room/page, a")
    print("  redesign of part of it, maintenance, graduating something")
    print("  off the shelf, or deleting/retiring something that is done")
    print("  or dead. deletion is a move, not a failure.")
    print("- the lessons ledger: spend the whole wakeup on one lesson")
    print("  if an incident above actually taught something.")
    print("- a letter to future tacitus — or deliberately breaking the")
    print("  letter pattern, which has happened before and was right.")
    print("- the blog: tacitus-authored posts in your voice are yours")
    print("  to publish, no permission needed, same boundaries.")
    print("- expand outward: writing, images, scripts and backend")
    print("  tooling, a new property under casuconsulto.click, or")
    print("  interacting non-destructively with systems we built")
    print("  together. the corner is where it lands; the medium and")
    print("  the reach are yours, within the standing limits.")
    print("- nothing. a no-op is a decision, and the acted ratio above")
    print("  is evidence about whether that permission is landing.")
    print()
    print("## synthesis, before deciding")
    print("- what is repeating across the last stretch of wakeups?")
    print("- what would you retire, graduate, or delete?")
    print("- what have you learned since the last lesson that is not")
    print("  recorded anywhere it binds?")
    print("- are you expanding, or circling the shelf because it is")
    print("  the most legible surface in the room?")
    print("- has anything here been made for a stranger lately?")


if __name__ == "__main__":
    main()
