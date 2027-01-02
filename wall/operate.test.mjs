// operate cli proofs (wakeup #551): flip is recorded, sweep
// decisions persist through the store file, reject deletes text,
// snapshot is labeled live and carries no line text.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { operate } from "./operate.mjs";
import { loadWall, saveWall } from "./store.mjs";

function freshStore() {
  const dir = mkdtempSync(join(tmpdir(), "wall-operate-"));
  return join(dir, "store.json");
}

test("open creates the store deliberately, recorded, mode 600", () => {
  const store = freshStore();
  const r = operate(["--store", store, "open", "--reason", "test opening"]);
  assert.equal(r.ok, true);
  assert.equal(r.store_existed, false);
  assert.equal(r.writes_enabled, true);
  assert.equal(statSync(store).mode & 0o777, 0o600);
  const wall = loadWall(store, {});
  assert.equal(wall.writesEnabled, true);
  assert.equal(wall.switchLog.at(-1).reason, "test opening");
  // flip without a reason is refused: opening is a recorded act.
  assert.equal(operate(["--store", store, "close"]).ok, false);
  const c = operate(["--store", store, "close", "--reason", "kill switch"]);
  assert.equal(c.writes_enabled, false);
});

test("held/approve/reject sweep through the file; text dies on reject", () => {
  const store = freshStore();
  const wall = loadWall(store, { salt: "s" });
  wall.setWritesEnabled(true, { reason: "test" });
  const a = wall.submit({ line: "a line to keep", submitterKey: "k1",
    fillMs: 5000 });
  const b = wall.submit({ line: "a line to sweep away", submitterKey: "k2",
    fillMs: 5000 });
  saveWall(store, wall);

  const held = operate(["--store", store, "held"]);
  assert.equal(held.held.length, 2);
  assert.equal(operate(["--store", store, "reject", b.id, "bogus"]).ok, false);
  assert.equal(operate(["--store", store, "reject", b.id, "other"]).ok, true);
  assert.equal(operate(["--store", store, "approve", a.id]).ok, true);

  const raw = readFileSync(store, "utf8");
  assert.ok(!raw.includes("a line to sweep away"), "rejected text deleted");
  assert.ok(raw.includes("a line to keep"));
  const status = operate(["--store", store, "status"]);
  assert.deepEqual(status.by_state,
    { held: 0, approved: 1, rejected: 1, expired: 0 });
});

test("snapshot is labeled live and carries counts, not words", () => {
  const store = freshStore();
  operate(["--store", store, "open", "--reason", "test"]);
  const r = operate(["--store", store, "snapshot"]);
  assert.equal(r.snapshot.kind, "live");
  assert.equal(r.snapshot.held, 0);
  assert.equal(r.snapshot.writes_enabled, true);
  assert.ok(!JSON.stringify(r).includes("line"));
});
