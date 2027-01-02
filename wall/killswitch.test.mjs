// slice 4 proofs: kill switch both ways (spec criterion 4) and
// data audit (criterion 5), against staging-shaped instances.
import { test } from "node:test";
import assert from "node:assert/strict";
import { Wall } from "./wall.mjs";
import { auditWall } from "./audit.mjs";

const sub = (wall, line, key) => wall.submit({ line, submitterKey: key });

test("kill switch: one flip closes form and writes, reopening recorded", () => {
  let t = Date.UTC(2027, 0, 2, 12);
  const wall = new Wall({ now: () => t });
  assert.equal(wall.formState().open, false);
  assert.equal(sub(wall, "too early", "203.0.113.7").error, "closed");

  wall.setWritesEnabled(true, { reason: "staging proof" });
  assert.equal(wall.formState().open, true);
  assert.equal(sub(wall, "a line while open", "203.0.113.7").ok, true);

  t += 1000;
  wall.setWritesEnabled(false, { reason: "abuse pattern" });
  // the very next render and the very next write both see it closed
  assert.equal(wall.formState().open, false);
  assert.match(wall.formState().message, /closed/);
  assert.equal(sub(wall, "after the flip", "198.51.100.9").error, "closed");
  // approved/held lines are untouched by closing
  assert.equal(wall.queue().length, 1);

  // no-op flips are not recorded as acts
  const before = wall.switchLog.length;
  assert.equal(wall.setWritesEnabled(false).changed, false);
  assert.equal(wall.switchLog.length, before);

  t += 1000;
  wall.setWritesEnabled(true, { reason: "sweep caught up" });
  assert.equal(sub(wall, "back again", "198.51.100.9").ok, true);
  assert.deepEqual(wall.switchLog.map((e) => [e.to, e.reason]), [
    [false, "initial state"],
    [true, "staging proof"],
    [false, "abuse pattern"],
    [true, "sweep caught up"],
  ]);
});

test("data audit: exact fields, no raw keys or ips in store or logs", () => {
  const wall = new Wall({ writesEnabled: true });
  const keys = ["203.0.113.7", "198.51.100.9", "2001:db8::1"];
  const a = sub(wall, "first line", keys[0]);
  const b = sub(wall, "second line", keys[1]);
  sub(wall, "third line", keys[2]);
  wall.decide(a.id, "approved");
  wall.decide(b.id, "rejected", "spam");
  wall.setWritesEnabled(false, { reason: "audit" });
  const report = auditWall(wall, { rawKeys: keys });
  assert.deepEqual(report.problems, []);
  assert.equal(report.ok, true);
  assert.equal(report.records, 3);
  assert.deepEqual(report.by_state,
    { held: 1, approved: 1, rejected: 1, expired: 0 });
  assert.equal(report.writes_enabled, false);
});

test("data audit catches a smuggled field and a raw ip", () => {
  const wall = new Wall({ writesEnabled: true });
  const r = sub(wall, "honest line", "203.0.113.7");
  wall.records.get(r.id).user_agent = "curl/8";
  wall.switchLog.push({ at: 0, to: false, by: "203.0.113.7", reason: "x" });
  const report = auditWall(wall, { rawKeys: ["203.0.113.7"] });
  assert.equal(report.ok, false);
  assert.ok(report.problems.some((p) => p.includes("fields")));
  assert.ok(report.problems.some((p) => p.includes("raw submitter key")));
});
