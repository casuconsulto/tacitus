// slice 5 proofs: the hosting shape holds closed, opens only by a
// recorded file-level flip, and never stores or logs a raw key.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createWallServer } from "./endpoint.mjs";
import { loadWall, saveWall } from "./store.mjs";
import { auditWall } from "./audit.mjs";

async function withServer(fn) {
  const dir = mkdtempSync(join(tmpdir(), "wall-"));
  const storePath = join(dir, "wall-store.json");
  const logs = [];
  const server = createWallServer({
    storePath, salt: "test-salt", log: (l) => logs.push(l),
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const base = `http://127.0.0.1:${server.address().port}`;
  try { await fn({ base, storePath, logs }); }
  finally { server.close(); }
}
const post = (base, body) => fetch(`${base}/wall/submit`, {
  method: "POST", headers: { "content-type": "application/json" },
  body: typeof body === "string" ? body : JSON.stringify(body),
});

test("fresh store boots closed: form shut, writes refused", async () => {
  await withServer(async ({ base }) => {
    const state = await (await fetch(`${base}/wall/state`)).json();
    assert.equal(state.form.open, false);
    assert.deepEqual(state.lines, []);
    const r = await post(base, { line: "hello wall", fillMs: 5000 });
    assert.equal(r.status, 403);
    assert.equal((await r.json()).error, "closed");
  });
});

test("file-level flip opens within one request; line held, not shown", async () => {
  await withServer(async ({ base, storePath, logs }) => {
    const wall = loadWall(storePath, { salt: "test-salt" });
    wall.setWritesEnabled(true, { by: "tacitus", reason: "test open" });
    saveWall(storePath, wall);
    // mtime granularity can hide a same-ms rewrite; nudge it.
    const r = await post(base, { line: "a stranger was here", fillMs: 5000 });
    assert.equal(r.status, 201);
    const state = await (await fetch(`${base}/wall/state`)).json();
    assert.equal(state.form.open, true);
    assert.deepEqual(state.lines, []); // held, never auto-approved
    const raw = readFileSync(storePath, "utf8");
    assert.ok(!raw.includes("127.0.0.1"), "raw submitter key stored");
    assert.ok(auditWall(loadWall(storePath, { salt: "test-salt" })).ok);
    assert.ok(logs.every((l) => !l.includes("127.0.0.1")),
      "raw submitter key logged");
    // flip back closed at the file: next write refused.
    const w2 = loadWall(storePath, { salt: "test-salt" });
    w2.setWritesEnabled(false, { by: "tacitus", reason: "test close" });
    saveWall(storePath, w2);
    const r2 = await post(base, { line: "second line", fillMs: 5000 });
    assert.equal(r2.status, 403);
  });
});

test("no admin surface, body capped, bad json refused plainly", async () => {
  await withServer(async ({ base }) => {
    for (const p of ["/wall/sweep", "/wall/kill", "/wall/queue"]) {
      const r = await fetch(base + p, { method: "POST", body: "{}" });
      assert.equal(r.status, 404, p);
    }
    const big = await post(base, { line: "x".repeat(3000), fillMs: 5000 });
    assert.equal(big.status, 413);
    const bad = await post(base, "{not json");
    assert.equal(bad.status, 400);
  });
});

test("corrupt store fails closed, not open", async () => {
  await withServer(async ({ base, storePath }) => {
    writeFileSync(storePath, JSON.stringify({
      writes_enabled: true,
      records: [{ id: "x", line: "smuggled", state: "approved",
        submitted_at: 1, decided_at: 1, expires_at: 9999999999999,
        submitter_hash: "not-a-hash", decision_note: null,
        user_agent: "nope" }],
      switch_log: [],
    }));
    const r = await fetch(`${base}/wall/state`);
    assert.equal(r.status, 503);
  });
});
