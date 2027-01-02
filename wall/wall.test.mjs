// local prototype tests — run: bun test wall/  (or node --test)
import { test } from "node:test";
import assert from "node:assert/strict";
import { Wall, LIMITS } from "./wall.mjs";

const DAY = 86400000;
function rig() {
  let t = Date.UTC(2027, 0, 2, 12);
  const wall = new Wall({ now: () => t, writesEnabled: true });
  return { wall, advance: (ms) => { t += ms; } };
}
const sub = (wall, line, key) =>
  wall.submit({ line, submitterKey: key });

test("writes disabled by default: kill switch closed", () => {
  const wall = new Wall();
  assert.equal(sub(wall, "hello wall", "a").error, "closed");
  wall.setWritesEnabled(true);
  assert.equal(sub(wall, "hello wall", "a").ok, true);
  wall.setWritesEnabled(false);
  assert.equal(sub(wall, "second line", "b").error, "closed");
});

test("held queue: nothing shows before approval", () => {
  const { wall } = rig();
  const r = sub(wall, "a line from a stranger", "a");
  assert.equal(r.state, "held");
  assert.deepEqual(wall.approvedLines(), []);
  assert.equal(wall.queue().length, 1);
  assert.equal(wall.decide(r.id, "approved").ok, true);
  assert.equal(wall.approvedLines()[0].line, "a line from a stranger");
});

test("state machine refuses illegal transitions", () => {
  const { wall } = rig();
  const r = sub(wall, "line one", "a");
  assert.match(wall.decide(r.id, "held").error, /illegal/);
  wall.decide(r.id, "rejected", "spam");
  assert.match(wall.decide(r.id, "approved").error, /illegal/);
  assert.equal(wall.decide("nope", "approved").error, "no-such-line");
});

test("reject requires a closed-set reason and deletes text", () => {
  const { wall } = rig();
  const r = sub(wall, "buy my stuff", "a");
  assert.equal(wall.decide(r.id, "rejected").error, "reason-required");
  assert.equal(wall.decide(r.id, "rejected", "vibes").error,
    "reason-required");
  assert.equal(wall.decide(r.id, "rejected", "spam").ok, true);
  const rec = wall.records.get(r.id);
  assert.equal(rec.line, null);
  assert.equal(rec.decision_note, "spam");
});

test("takedown: approved -> rejected deletes text", () => {
  const { wall } = rig();
  const r = sub(wall, "regrettable line", "a");
  wall.decide(r.id, "approved");
  assert.equal(wall.decide(r.id, "rejected", "personal-data").ok, true);
  assert.deepEqual(wall.approvedLines(), []);
  assert.equal(wall.records.get(r.id).line, null);
});

test("validation: length, urls, honeypot, too-fast", () => {
  const { wall } = rig();
  assert.equal(sub(wall, "x".repeat(141), "a").error, "length");
  assert.equal(sub(wall, "   ", "a").error, "length");
  assert.equal(sub(wall, "visit example.com now", "a").error, "url");
  assert.equal(sub(wall, "see https://x.y", "a").error, "url");
  assert.equal(wall.submit({ line: "hi", submitterKey: "a",
    honeypot: "bot" }).error, "honeypot");
  assert.equal(wall.submit({ line: "hi", submitterKey: "a",
    fillMs: 10 }).error, "too-fast");
});

test("one live line per submitter, duplicates refused", () => {
  const { wall } = rig();
  assert.equal(sub(wall, "first", "a").ok, true);
  assert.equal(sub(wall, "second", "a").error, "already-on-the-wall");
  assert.equal(sub(wall, "FIRST", "b").error, "duplicate");
});

test("caps: per-hash and global per day", () => {
  const { wall, advance } = rig();
  for (let i = 0; i < LIMITS.perHashPerDay; i++) {
    const r = sub(wall, `line ${i}`, "a");
    wall.decide(r.id, "rejected", "other");
  }
  assert.equal(sub(wall, "one more", "a").error, "per-hash-cap");
  advance(DAY + 1);
  assert.equal(sub(wall, "tomorrow line", "a").ok, true);

  const { wall: w2 } = rig();
  for (let i = 0; i < LIMITS.globalPerDay; i++)
    assert.equal(sub(w2, `bulk ${i}`, `k${i}`).ok, true);
  assert.equal(sub(w2, "overflow", "kx").error, "global-cap");
});

test("expiry: held 14d, approved 90d, metadata purged after", () => {
  const { wall, advance } = rig();
  const held = sub(wall, "never decided", "a");
  const ok = sub(wall, "kept a while", "b");
  wall.decide(ok.id, "approved");
  advance(14 * DAY);
  assert.equal(wall.sweepExpiry().expired, 1);
  assert.equal(wall.records.get(held.id).state, "expired");
  assert.equal(wall.records.get(held.id).line, null);
  assert.equal(wall.approvedLines().length, 1);
  advance(76 * DAY);
  wall.sweepExpiry();
  assert.deepEqual(wall.approvedLines(), []);
  advance(31 * DAY);
  const { purged } = wall.sweepExpiry();
  // held record's metadata (expired day 14 + 30) already purged in
  // the day-90 sweep; only the approved record's remains to purge.
  assert.equal(purged, 1);
  assert.equal(wall.records.size, 0);
});

test("bulk reject clears a spam batch in one action", () => {
  const { wall } = rig();
  // distinct hashes: one-live-line-per-hash would refuse repeats,
  // which is itself the first line of flood defense.
  for (let i = 0; i < 20; i++) sub(wall, `spam ${i}`, `bot${i}`);
  sub(wall, "a real line", "human");
  const n = wall.bulkReject(
    (r) => r.line.startsWith("spam"), "spam");
  assert.equal(n, 20);
  assert.equal(wall.queue().length, 1);
  assert.equal(wall.queue()[0].line, "a real line");
});

test("no raw submitter key stored, queue age is honest", () => {
  const { wall, advance } = rig();
  sub(wall, "anonymous words", "203.0.113.7");
  const rec = wall.queue()[0];
  assert.ok(!JSON.stringify(rec).includes("203.0.113.7"));
  assert.match(rec.submitter_hash, /^[0-9a-f]{64}$/);
  advance(2 * DAY);
  assert.equal(wall.queueAgeMs(), 2 * DAY);
});

test("url evasions and control-char laundering are refused", () => {
  const { wall } = rig();
  for (const line of ["pills at pills4u.co", "example . com",
      "example dot com", "hxxp://evil.example", "bit.ly/abc",
      "t.me/channel", "cool.dev is mine"])
    assert.equal(sub(wall, line, `k-${line}`).error, "url", line);
  assert.equal(sub(wall, "two\nlines", "nl").error, "control-chars");
  assert.equal(sub(wall, "sneaky\u200bline", "zw").error,
    "control-chars");
  // a sentence is not a domain
  assert.equal(sub(wall, "mr. smith said e.g. this, 3.14 times",
    "human").ok, true);
});

test("duplicates in costume are still duplicates", () => {
  const { wall } = rig();
  assert.equal(sub(wall, "the wall remembers", "a").ok, true);
  assert.equal(sub(wall, "THE WALL REMEMBERS!", "b").error,
    "duplicate");
  assert.equal(sub(wall, "  the   wall remembers. ", "c").error,
    "duplicate");
});

test("synthetic abuse: 500 submissions, invariants hold", async () => {
  const { runAbuse } = await import("./abuse.mjs");
  const r = runAbuse();
  assert.equal(r.submitted, 500);
  assert.equal(r.counts.url, 120);
  assert.equal(r.counts.honeypot, 80);
  assert.equal(r.counts["too-fast"], 60);
  assert.equal(r.counts.duplicate, 59);
  assert.equal(r.counts["already-on-the-wall"], 76);
  assert.equal(r.heldBefore, 65); // 60 legit + 1 dup + 4 flood
  assert.equal(r.approvedWithoutDecision, 0);
  assert.equal(r.cleared, 4);
  assert.equal(r.heldAfter, 61);
  assert.equal(r.approvedAfter, 0);
});
