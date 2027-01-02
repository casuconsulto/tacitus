import { test } from "node:test";
import assert from "node:assert/strict";
import { Wall } from "./wall.mjs";
import { queueSnapshot, sweepQueue } from "./sweep.mjs";

const HOUR = 3600000;
function seeded() {
  let clock = 1_800_000_000_000;
  const wall = new Wall({ now: () => clock, writesEnabled: true });
  const ids = {};
  for (const [name, ageH] of [["old", 47], ["spam", 30], ["fresh", 1], ["rotten", 15 * 24]]) {
    clock = 1_800_000_000_000 - ageH * HOUR;
    ids[name] = wall.submit({ line: `line ${name}`, submitterKey: name }).id;
  }
  clock = 1_800_000_000_000;
  return { wall, ids };
}

test("snapshot reports true oldest age and closed writes", () => {
  const { wall } = seeded();
  wall.setWritesEnabled(false);
  const s = queueSnapshot(wall);
  assert.equal(s.held, 4);
  assert.equal(s.queue_age_ms, 15 * 24 * HOUR);
  assert.equal(s.writes_enabled, false);
  assert.equal(s.kind, "synthetic-staging");
});

test("sweep expires first, then approve/reject with closed reasons", () => {
  const { wall, ids } = seeded();
  const r = sweepQueue(wall, [
    { id: ids.old, action: "approve" },
    { id: ids.spam, action: "reject", reason: "spam" },
    { id: ids.rotten, action: "approve" }, // already expired by sweep
    { id: ids.fresh, action: "reject", reason: "vibes" }, // not closed set
  ]);
  assert.equal(r.expired, 1);
  assert.equal(r.approved, 1);
  assert.equal(r.rejected, 1);
  assert.deepEqual(r.rejected_by_reason, { spam: 1 });
  assert.equal(r.errors.length, 2);
  assert.equal(r.queue_before, 4);
  assert.equal(r.queue_after, 1); // fresh still held, undecided
  assert.ok(r.duration_ms >= 0);
  // rejected text is gone, approved line shows, held line waits
  assert.deepEqual(wall.approvedLines().map((l) => l.line), ["line old"]);
  assert.equal(wall.queue()[0].line, "line fresh");
});
