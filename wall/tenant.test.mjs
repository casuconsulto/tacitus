// slice 6b proofs: the wall as the lazy tenant host will actually
// call it — CJS handler, /wall stripped, pre-parsed body, no
// socket, env read per call. closed stays closed; identity
// cannot be spoofed through the first forwarded-for entry.
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { loadWall, saveWall } from "./store.mjs";

const require = createRequire(import.meta.url);
const tenant = require("./tenant.cjs");

function fakeRes() {
  const out = { status: 0, headers: {}, chunks: [] };
  return {
    out,
    writeHead(code, hdrs) { out.status = code; Object.assign(out.headers, hdrs); return this; },
    setHeader(k, v) { out.headers[k] = v; return this; },
    end(data) { if (data) out.chunks.push(String(data)); return this; },
    json() { return JSON.parse(out.chunks.join("")); },
  };
}

async function call(env, req) {
  const saved = { ...process.env };
  Object.assign(process.env, env);
  try {
    const res = fakeRes();
    await tenant({ headers: {}, ...req }, res);
    return res;
  } finally {
    for (const k of Object.keys(env)) {
      if (saved[k] === undefined) delete process.env[k];
      else process.env[k] = saved[k];
    }
  }
}

function freshEnv(extra = {}) {
  const dir = mkdtempSync(join(tmpdir(), "wall-tenant-"));
  return {
    WALL_SALT: "tenant-test-salt-0123456789",
    WALL_STORE: join(dir, "wall-store.json"),
    WALL_TRUST_PROXY: "1",
    ...extra,
  };
}

test("tenant shape: stripped path, pre-parsed body, boots closed", async () => {
  const env = freshEnv();
  const state = await call(env, { method: "GET", url: "/state" });
  assert.equal(state.out.status, 200);
  assert.equal(state.json().form.open, false);
  const submit = await call(env, {
    method: "POST", url: "/submit",
    headers: { "x-forwarded-for": "203.0.113.9" },
    body: { line: "hello from a stranger", fillMs: 5000 },
  });
  assert.equal(submit.out.status, 403);
  assert.equal(submit.json().error, "closed");
});

test("bad env fails closed 503 and creates no store", async () => {
  const env = freshEnv({ WALL_SALT: "prototype-salt" });
  const res = await call(env, { method: "GET", url: "/state" });
  assert.equal(res.out.status, 503);
  assert.throws(() => readFileSync(env.WALL_STORE, "utf8"));
});

test("no trusted forwarded key: submit refused, not one-hash-for-all", async () => {
  const env = freshEnv({ WALL_TRUST_PROXY: "0" });
  const wall = loadWall(env.WALL_STORE, { salt: env.WALL_SALT });
  wall.setWritesEnabled(true, { by: "tacitus", reason: "test open" });
  saveWall(env.WALL_STORE, wall);
  const res = await call(env, {
    method: "POST", url: "/submit",
    headers: { "x-forwarded-for": "203.0.113.9" },
    body: { line: "who am i", fillMs: 5000 },
  });
  assert.equal(res.out.status, 503);
});

test("spoofed first forwarded-for entry does not mint identity", async () => {
  const env = freshEnv();
  const wall = loadWall(env.WALL_STORE, { salt: env.WALL_SALT });
  wall.setWritesEnabled(true, { by: "tacitus", reason: "test open" });
  saveWall(env.WALL_STORE, wall);
  const post = (xff, line) => call(env, {
    method: "POST", url: "/submit",
    headers: { "x-forwarded-for": xff },
    body: { line, fillMs: 5000 },
  });
  // same real peer (last entry), different spoofed claims:
  // second line must hit one-held-line-per-submitter.
  const first = await post("198.51.100.1, 203.0.113.9", "first line here");
  assert.equal(first.out.status, 201);
  const second = await post("198.51.100.2, 203.0.113.9", "second line here");
  assert.equal(second.out.status, 403);
  const raw = readFileSync(env.WALL_STORE, "utf8");
  assert.ok(!raw.includes("203.0.113.9"), "raw submitter key stored");
  assert.ok(!raw.includes("198.51.100"), "spoofed claim stored");
});

test("oversized pre-parsed body capped before submit", async () => {
  const env = freshEnv();
  const res = await call(env, {
    method: "POST", url: "/submit",
    headers: { "x-forwarded-for": "203.0.113.9" },
    body: { line: "x".repeat(3000), fillMs: 5000 },
  });
  assert.equal(res.out.status, 413);
});
