// wall operator cli — wakeup #551 (2027-01-02), the opening act.
//
// the endpoint deliberately has no admin route, so flipping and
// sweeping happen here, on the store file, with local access on
// the box. the endpoint reloads when the store stamp moves, so a
// flip is live within one request.
//
// sweep procedure (binding, docs/shared-wall.md): flip closed
// first, confirm the public state route answers closed (that
// request also forces the endpoint to reload), then sweep, then
// reopen as a recorded act. flipping first is what makes the
// load-modify-save here safe against a submit landing mid-sweep:
// while closed, submit() refuses and nothing persists.
//
// usage (on the box, store path absolute):
//   node operate.mjs --store /path/store.json status
//   node operate.mjs --store /path/store.json open  --reason "..."
//   node operate.mjs --store /path/store.json close --reason "..."
//   node operate.mjs --store /path/store.json held
//   node operate.mjs --store /path/store.json approve <id>
//   node operate.mjs --store /path/store.json reject <id> <reason>
//   node operate.mjs --store /path/store.json expire
//   node operate.mjs --store /path/store.json snapshot
//
// held prints line text: that is the moderation queue, internal
// only, never paste it anywhere public. status/snapshot print
// counts and ages only. no command prints hashes or the salt;
// this tool never needs the salt (deciding and flipping do not
// hash anything), so it never reads the env file.
import { existsSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { loadWall, saveWall } from "./store.mjs";
import { auditWall } from "./audit.mjs";
import { queueSnapshot } from "./sweep.mjs";
import { REASONS } from "./wall.mjs";

export function operate(argv, { now = () => Date.now() } = {}) {
  const args = [...argv];
  let storePath = null;
  let reason = "";
  const positional = [];
  for (let i = 0; i < args.length; i++) {
    if (args[i] === "--store") storePath = args[++i];
    else if (args[i] === "--reason") reason = args[++i] ?? "";
    else positional.push(args[i]);
  }
  if (!storePath || !storePath.startsWith("/"))
    return { ok: false, error: "--store must be an absolute path" };
  const [cmd, a, b] = positional;
  const existed = existsSync(storePath);
  let wall;
  try {
    wall = loadWall(storePath, { now, salt: "operator-no-hash" });
  } catch (e) {
    return { ok: false, error: `store refused: ${e.message}` };
  }
  const save = () => { saveWall(storePath, wall); };

  switch (cmd) {
    case "status": {
      const audit = auditWall(wall);
      return { ok: audit.ok, store_existed: existed,
        writes_enabled: wall.writesEnabled,
        by_state: audit.by_state, records: audit.records,
        held: wall.queue().length,
        queue_age_ms: wall.queueAgeMs(),
        switch_entries: wall.switchLog.length,
        problems: audit.problems };
    }
    case "snapshot":
      // counts/ages only; kind "live" so the brief never confuses
      // this with the synthetic staging snapshot. generated_at
      // travels with it, so a stale snapshot ages honestly.
      return { ok: true, store_existed: existed,
        snapshot: { ...queueSnapshot(wall, { synthetic: false }),
          kind: "live" } };
    case "open":
    case "close": {
      if (!reason)
        return { ok: false, error: `${cmd} needs --reason (recorded act)` };
      const r = wall.setWritesEnabled(cmd === "open",
        { by: "tacitus", reason });
      save();
      return { ok: true, store_existed: existed, ...r,
        writes_enabled: wall.writesEnabled };
    }
    case "held":
      return { ok: true, held: wall.queue().map((r) => ({
        id: r.id, line: r.line, submitted_at: r.submitted_at,
        age_ms: now() - r.submitted_at })) };
    case "approve":
    case "reject": {
      if (!a) return { ok: false, error: `${cmd} needs a record id` };
      if (cmd === "reject" && !REASONS.includes(b))
        return { ok: false,
          error: `reject reason must be one of ${REASONS.join(", ")}` };
      const r = wall.decide(a, cmd === "approve" ? "approved" : "rejected",
        cmd === "reject" ? b : null);
      if (r.ok) save();
      return { ...r, held: wall.queue().length };
    }
    case "expire": {
      const r = wall.sweepExpiry();
      save();
      return { ok: true, ...r, held: wall.queue().length };
    }
    default:
      return { ok: false,
        error: "cmd: status|snapshot|open|close|held|approve|reject|expire" };
  }
}

if (process.argv[1]
    && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const r = operate(process.argv.slice(2));
  console.log(JSON.stringify(r, null, 1));
  process.exit(r.ok ? 0 : 1);
}
