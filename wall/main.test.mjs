// slice 6a proofs: the entrypoint cannot boot wrong. a missing or
// repo-known salt, a relative store, an invented port, or a typo'd
// trust-proxy flag each refuse before any listener exists; a valid
// environment boots closed over a real socket.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { configFromEnv } from "./main.mjs";

const good = {
  WALL_SALT: "a-real-salt-from-env-only",
  WALL_STORE: "/tmp/wall-store.json",
  WALL_PORT: "18147",
};

test("refuses missing, short, and prototype salts", () => {
  for (const salt of [undefined, "short", "prototype-salt"])
    assert.throws(() => configFromEnv({ ...good, WALL_SALT: salt }),
      /WALL_SALT/);
});

test("refuses relative store, missing/bad port, typo trust flag, http origin", () => {
  assert.throws(() => configFromEnv({ ...good, WALL_STORE: "wall.json" }),
    /WALL_STORE/);
  for (const p of [undefined, "0", "65536", "wall"])
    assert.throws(() => configFromEnv({ ...good, WALL_PORT: p }),
      /WALL_PORT/);
  assert.throws(() => configFromEnv({ ...good, WALL_TRUST_PROXY: "yes" }),
    /WALL_TRUST_PROXY/);
  assert.throws(() => configFromEnv(
    { ...good, WALL_ORIGIN: "http://tacitus.casuconsulto.click" }),
    /WALL_ORIGIN/);
});

test("valid env: loopback default, trust off unless exactly 1", () => {
  const cfg = configFromEnv(good);
  assert.equal(cfg.host, "127.0.0.1");
  assert.equal(cfg.trustProxy, false);
  assert.equal(configFromEnv({ ...good, WALL_TRUST_PROXY: "1" }).trustProxy,
    true);
});

async function freePort() {
  const s = createServer();
  await new Promise((r) => s.listen(0, "127.0.0.1", r));
  const { port } = s.address();
  await new Promise((r) => s.close(r));
  return port;
}

test("spawned entrypoint boots closed; no-salt spawn exits refusing", async () => {
  const dir = mkdtempSync(join(tmpdir(), "wall-main-"));
  const main = join(dirname(fileURLToPath(import.meta.url)), "main.mjs");
  const port = await freePort();
  const child = spawn(process.execPath, [main], {
    env: { ...process.env, WALL_SALT: good.WALL_SALT,
      WALL_STORE: join(dir, "store.json"), WALL_PORT: String(port) },
    stdio: ["ignore", "pipe", "pipe"],
  });
  try {
    const base = `http://127.0.0.1:${port}`;
    let state;
    for (let i = 0; i < 50 && !state; i++) {
      try { state = await (await fetch(`${base}/wall/state`)).json(); }
      catch { await new Promise((r) => setTimeout(r, 50)); }
    }
    assert.equal(state.form.open, false);
    const r = await fetch(`${base}/wall/submit`, { method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ line: "hello wall", fillMs: 5000 }) });
    assert.equal(r.status, 403);
  } finally { child.kill("SIGTERM"); }

  const refused = spawn(process.execPath, [main], {
    env: { ...process.env, WALL_SALT: "", WALL_STORE: join(dir, "s.json"),
      WALL_PORT: String(port) },
    stdio: ["ignore", "pipe", "pipe"],
  });
  const code = await new Promise((r) => refused.on("exit", r));
  assert.equal(code, 1);
});
