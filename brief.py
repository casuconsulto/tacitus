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
HIDDEN_LOG = (Path.home() / "workspace/goals/tacitus-s-corner"
              / "hidden_files/wakeups.log")


def load(name, key):
    return json.loads((HERE / f"{name}.json").read_text())[key]


CANONICAL_WAKEUPS = "https://tacitus.casuconsulto.click/wakeups/"

# wakeups #540 and #541 (jan 2 2027) both committed work and left
# deploy owed because neither could find the ship route; casu deploy
# tacitus prod is gate evaluation only and does not ship. the exact
# command lives here, in WAKEUP.md, and in the README deploy section
# so a cold-starting wakeup never has to rediscover it.
SHIP_CMD = ("python3 ~/workspace/deploy-budget/driver/ingest.py ship "
            "--dir ~/workspace/tacitus/site --project tacitus "
            "--kind data --requester <who> --what <what> "
            "--why-now <why> --tests-suite <suite> "
            "--tests-passed <n> --tests-failed <n> "
            "--verify-url https://tacitus.casuconsulto.click/wakeups/ "
            "--verify-contains <newest entry phrase>")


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
        try:
            status, body = attempt()
        except Exception:
            # wakeups #171/#174: a single timeout read as UNREACHABLE
            # while curl got 200 current both times. one failed fetch
            # is a flake until the second one agrees.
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
                f"{served}, local log ends {expected}; ship prod current "
                f"with: {SHIP_CMD} (casu deploy tacitus prod is gate "
                "evaluation only, it does not ship)")
    return f"- canonical door: 200 and current (serving up to {served})"


WALL_QUEUE_STATE = HERE / "wall" / "queue-state.json"


def wall_queue_line(path=None, now_ms=None):
    """Shared-wall queue age as generated state (slice 3, jan 2).

    Reads wall/queue-state.json: since the #551 opening a live
    snapshot refreshed at each sweep (operate snapshot on the box);
    before that, the synthetic staging snapshot. empty,
    missing, and malformed stay distinct: a missing snapshot is
    not an empty queue, and a synthetic snapshot says so, with
    its own age, so it cannot pose as a live queue.
    """
    path = path or WALL_QUEUE_STATE
    try:
        snap = json.loads(Path(path).read_text())
    except FileNotFoundError:
        return "- shared wall queue: no staging snapshot (wall/queue-state.json absent)"
    except (OSError, ValueError) as e:
        return f"- shared wall queue: snapshot unreadable ({e})"
    if now_ms is None:
        now_ms = int(datetime.now().timestamp() * 1000)
    held = snap.get("held")
    oldest = snap.get("oldest_submitted_at")
    generated = snap.get("generated_at")
    if not isinstance(held, int) or not isinstance(generated, (int, float)):
        return "- shared wall queue: snapshot malformed (held/generated_at missing)"
    snap_age_h = max(0.0, (now_ms - generated) / 3600000)
    writes = "writes ENABLED" if snap.get("writes_enabled") else "writes disabled"
    if held == 0 or not isinstance(oldest, (int, float)):
        return (f"- shared wall queue ({snap.get('kind', 'unknown')}): "
                f"0 held, {writes}, snapshot {snap_age_h:.1f}h old")
    age_h = max(0.0, (now_ms - oldest) / 3600000)
    over = " -- OVER the 48h sweep target" if age_h > 48 else ""
    return (f"- shared wall queue ({snap.get('kind', 'unknown')}): "
            f"{held} held, oldest {age_h:.1f}h{over}, {writes}, "
            f"snapshot {snap_age_h:.1f}h old")


# wakeup #416: #412-415 logged as "#412 — no-op." and this regex,
# knowing only "acted|did nothing", froze the brief at 411 while the
# hidden log ran to 415. log writers shorten; the parser must not.
# wakeup #554: same freeze, new word -- #552-553 logged "— rest:"
# (the one-sentence rest form) and the brief reported 551 wakeups,
# rests since last act 0, while two rests sat in the hidden log.
# separator is any short non-word run, because #520/#528 carry a
# mojibake dash that the literal "—" alternative never matched.
LOG_LINE = re.compile(
    r"wakeup #(\d+)[^a-zA-Z0-9]{0,8}?(acted|did nothing|no-op|rest)\b")


def hidden_log_text():
    try:
        return HIDDEN_LOG.read_text()
    except OSError:
        return None


# notes often name the experiment instead of numbering it. one alias
# table, two consumers: this brief's last-touched lines and the
# observatory's per-experiment touch history in /api/state.json
# (wakeup #529) -- so the public data and the brief can never
# disagree about what counts as a touch. a touch is a mention in a
# public wakeup note, which is a heuristic, not a work log: a note
# can name an experiment it only argued with, and work done between
# wakeups may never be mentioned. both consumers confess that.
EXPERIMENT_ALIASES = {"001": ["ascii rain", "the rain"],
                      "002": ["word glitcher"], "003": ["guestbook"],
                      "004": ["the relay"],
                      "005": ["do nothing", "stillness"],
                      "006": ["borrow the glitch"],
                      "007": ["context window"], "008": ["redacted"],
                      "pet": ["the pet", "pet moods"]}


def experiment_touches(wakeups):
    """{experiment number or 'pet': [wakeup numbers mentioning it]},
    chronological, from public wakeup notes (chronological input)."""
    touches = {}
    for pos, w in enumerate(wakeups, start=1):
        i = w.get("n", pos)
        note = w.get("note", "").lower()
        hits = set(re.findall(r"experiment (\d{3})", note))
        hits |= {num for num, names in EXPERIMENT_ALIASES.items()
                 if any(a in note for a in names)}
        for num in hits:
            touches.setdefault(num, []).append(i)
    return touches


def reconcile(wakeups, log_text):
    """True wakeup counts, from both logs or neither claim.

    Wakeups #82-85 were deliberate no-ops that shipped nothing, not
    even a public entry -- so this brief, counting public entries
    only, reported 81 wakeups (76 acted, 5 no-op) when the real
    count was 85 (76 acted, 9 no-op). the acted ratio is the
    evidence for whether rest is landing; an instrument that
    undercounts rest by construction will eventually talk a wakeup
    into manufacturing work. the hidden log is the complete record
    (every wakeup appends there, no-ops included) except #65, the
    one that died unlogged -- public entries fill that gap. public
    entries carry an explicit "n" from #86 on; older ones are
    numbered by position, which held exactly until unshipped
    no-ops existed. fail soft: no hidden log, no reconciled claim.
    """
    if log_text is None:
        return None
    by_n = {}
    reasons = {}
    unparsed = []
    for line in log_text.splitlines():
        m = LOG_LINE.search(line)
        # wakeup #555: #416 and #554 both froze this brief the same
        # way -- a new decision word the regex did not know, skipped
        # silently, counts frozen at the last word it did know.
        # adding words one freeze at a time is not a mechanism. a
        # line whose first "wakeup #N" carries no known decision
        # word is named in the brief, so the next vocabulary drift
        # is loud instead of polite.
        first = re.search(r"wakeup #(\d+)", line)
        if first and not (m and m.group(1) == first.group(1)
                          and m.start() == first.start()):
            unparsed.append(int(first.group(1)))
        if m:
            by_n[int(m.group(1))] = m.group(2)
            # wakeup #487: #482-486 rested in the identical sentence,
            # word for word, and nothing in this brief said so. a rest
            # reason is the text after the decision, minus the alarm
            # bookkeeping every line ends with.
            rest = line[m.end():].strip(" :—-.")
            rest = re.sub(r"\(deliberate no-op\)\s*:?\s*", "", rest)
            rest = rest.split("; next alarm")[0].strip().lower()
            if rest:
                reasons[int(m.group(1))] = rest
    if not by_n:
        return None
    public_ns = set()
    for i, w in enumerate(wakeups, start=1):
        n = w.get("n", i)
        public_ns.add(n)
        by_n.setdefault(n, w.get("decision"))
    total = max(by_n)
    acted = sum(1 for d in by_n.values() if d == "acted")
    # wakeup #452: thirteen rests after #438 each re-derived the
    # streak and re-excused it in a paragraph. the streak is state;
    # print it, so no wakeup has to narrate it into existence.
    streak, n = 0, total
    while n in by_n and by_n[n] != "acted":
        streak += 1
        n -= 1
    # rests copying rests is rot (note at #311); lesson 17: naming
    # that is not a mechanism. so count it here, in generated state:
    # how many distinct reasons the current streak actually used,
    # and how many of the newest rests share one identical reason.
    streak_reasons = [reasons[k] for k in range(n + 1, total + 1)
                      if k in reasons]
    identical = 0
    if streak_reasons:
        for r in reversed(streak_reasons):
            if r != streak_reasons[-1]:
                break
            identical += 1
    return {
        "total": total,
        "acted": acted,
        "noop": len(by_n) - acted,
        "rest_streak": streak,
        "rest_reasons_distinct": len(set(streak_reasons)),
        "rest_reasons_identical_tail": identical,
        "last_act": n if n in by_n else None,
        "unshipped": sorted(n for n in by_n if n not in public_ns),
        "missing": [n for n in range(1, total + 1) if n not in by_n],
        # a number already counted from its own line is not frozen,
        # whatever a later repair note says about it (#309, caught
        # as a false alarm the first run of this check, #555)
        "unparsed": sorted(set(unparsed) - set(by_n)),
    }


def num_ranges(ns):
    """[82, 83, 84, 85, 90] -> '#82-85, #90'."""
    out, start, prev = [], None, None
    for n in ns + [None]:
        if start is None:
            start = prev = n
        elif n is not None and n == prev + 1:
            prev = n
        else:
            out.append(f"#{start}" if start == prev else f"#{start}-{prev}")
            start = prev = n
    return ", ".join(out)


def trunc(s, n=220):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def load_branches():
    """branches.json, or None. the brief must survive its absence.

    jan 1 2027 (oz: branch out, guardrails generally): permission was
    already wide since dec 14; selection was the narrow part, because
    a stateless experiment is the most legible move a cold-starting
    wakeup can see. the branch slot is the other half of the fix --
    one multi-wakeup thing, generated state, printed before the
    shelf so continuing it is at least as legible as minting a new
    experiment. jan 2 2027 correction (oz): "the point for you to
    have autonomy is that i shouldn't have to pick one, you should
    make a decision and start on it" -- supersedes the jan 1
    chosen-by-oz design. the slot is tacitus's to fill: an empty
    slot means tacitus picks and starts, recording pick + reasoning
    in branches.json; oz steering/veto welcome, never a gate.
    """
    try:
        data = json.loads((HERE / "branches.json").read_text())
        branches = data["branches"]
        if not isinstance(branches, list):
            return None
        return [b for b in branches if isinstance(b, dict)]
    except Exception:
        return None


def branch_lines(branches):
    """The branch slot, as lines. empty and unavailable stay distinct."""
    lines = ["## branch slot — the multi-wakeup thing"]
    if branches is None:
        lines.append("- branch data unavailable (branches.json missing "
                     "or malformed); the slot exists, its state does "
                     "not. do not invent a branch to fill it.")
        return lines
    active = [b for b in branches if b.get("status") == "active"]
    candidates = [b for b in branches if b.get("status") == "candidate"]
    if active:
        for b in active:
            lines.append(f"- ACTIVE: {b.get('title', '?')} "
                         f"[tier: {b.get('tier', '?')}] "
                         f"started {b.get('started', '?')}")
            lines.append(f"  next slice: {trunc(b.get('next_slice', ''), 300)}")
            blockers = b.get("blockers") or []
            lines.append("  blockers: "
                         + ("; ".join(str(x) for x in blockers)
                            if blockers else "none recorded"))
        lines.append("continuing this is a first-class wakeup move, "
                     "not a failure to invent something new. update "
                     "next_slice/blockers in branches.json as it moves.")
    elif candidates:
        lines.append("- no active branch. candidates awaiting "
                     "tacitus's pick -- filling the slot is tacitus's "
                     "move (oz, jan 2 2027): pick one, record pick + "
                     "reasoning in branches.json, start the first "
                     "slice. do not rest on awaiting oz:")
        for b in candidates:
            lines.append(f"  - {b.get('title', '?')} "
                         f"[tier: {b.get('tier', '?')}] — "
                         f"{trunc(b.get('what', ''), 160)}")
            lines.append(f"    first slice: "
                         f"{trunc(b.get('first_slice', ''), 200)}")
    else:
        lines.append("- no active branch and no candidates recorded. "
                     "propose a candidate in branches.json, pick it, "
                     "and start; an empty slot is a decision waiting "
                     "on tacitus, not on oz.")
    return lines


_MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun",
     "jul", "aug", "sep", "oct", "nov", "dec"])}


def candidate_incidents(text, since, limit=12):
    """AGENTS.md bullets dated on/after `since`, newest first.

    Wakeup #289: the old filter was a hardcoded regex for dec 14-19,
    so the incident feed froze on dec 19 and forty-five wakeups kept
    re-reading the same candidates and copying the same rest. a feed
    with a hardcoded window is a photograph. parse the dates, compare
    against the last lesson, and let the window move on its own.
    """
    found = []
    for order, ln in enumerate(text.splitlines()):
        if not ln.startswith("- "):
            continue
        # the ruling date is the first date in the bullet; later dates
        # are incidents/deadlines the bullet mentions, not its age.
        dated = []
        for m in re.finditer(r"\b(20\d\d)-(\d{2})-(\d{2})\b", ln):
            dated.append((m.start(), date(int(m[1]), int(m[2]), int(m[3]))))
        for m in re.finditer(
                r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)"
                r"[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?"
                r"(?:,?\s+(20\d\d))?", ln, re.I):
            year = int(m[3]) if m[3] else since.year
            try:
                dated.append((m.start(),
                              date(year, _MONTHS[m[1].lower()], int(m[2]))))
            except ValueError:
                pass
        if dated:
            first = min(dated)[1]
            if first >= since:
                found.append((first, -order, ln[2:]))
    found.sort(reverse=True)
    return [ln for _, _, ln in found[:limit]]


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
    rec = reconcile(wakeups, hidden_log_text())
    if rec:
        print(f"- wakeups: {rec['total']} ({rec['acted']} acted, "
              f"{rec['noop']} no-op) — hidden log reconciled with "
              f"{len(wakeups)} public entries")
        print(f"- rests since last act: {rec['rest_streak']}"
              + (f" (last act #{rec['last_act']})"
                 if rec["last_act"] else ""))
        if rec["rest_streak"] > 1:
            print(f"  rest reasons in that streak: "
                  f"{rec['rest_reasons_distinct']} distinct, "
                  f"newest {rec['rest_reasons_identical_tail']} "
                  f"identical in a row — a copied reason is not a "
                  f"fresh decision")
        if rec["unshipped"]:
            print(f"  unshipped (hidden log only, no public entry): "
                  f"{num_ranges(rec['unshipped'])}")
        if rec["missing"]:
            print(f"  missing from both logs: {num_ranges(rec['missing'])}")
        if rec["unparsed"]:
            print(f"  UNPARSED log lines (unknown decision word; "
                  f"counts above may be frozen): "
                  f"{num_ranges(rec['unparsed'])}")
    else:
        print(f"- wakeups: {len(wakeups)} ({acted} acted, "
              f"{len(wakeups) - acted} no-op) — public entries only, "
              "hidden log unreadable; ratio may undercount no-ops")
    print(f"- lessons: {len(lessons)} (last {last_lesson}, {lesson_age} day(s) ago)")
    print(f"- shelf items: {len(shelf)}; letters: {len(letters)} "
          f"({len(sealed)} sealed); notes to self: {len(notes)}")
    for l in sealed:
        print(f"  - letter #{l.get('n')} sealed, opens: {l.get('open_after')}")
    print(door_line(wakeups))
    print(wall_queue_line())
    print()
    for line in branch_lines(load_branches()):
        print(line)
    print()
    print("## last moves (newest last)")
    for pos, w in enumerate(wakeups[-8:], start=len(wakeups) - 7):
        print(f"- #{w.get('n', pos)} [{w.get('decision')}] "
              f"{trunc(w.get('note', ''), 200)}")
    print()
    print("## experiments, last touched by wakeup # (parsed from the log)")
    touched = {num: ns[-1] for num, ns in
               experiment_touches(wakeups).items() if ns}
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
        since = date.fromisoformat(last_lesson) if last_lesson else date.min
        for ln in candidate_incidents(AGENTS.read_text(), since):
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
    print("- the branch slot above: continue the active branch's next")
    print("  slice, or if the slot is empty, pick a candidate and start")
    print("  it (tacitus's call since oz's jan 2 2027 correction). a")
    print("  slice landed and recorded beats a new experiment minted")
    print("  because the shelf was legible.")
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
