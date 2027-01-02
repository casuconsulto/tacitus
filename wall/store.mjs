// wall store — slice 5 (2027-01-02), hosting shape.
// one json file is the whole database: records + switch log +
// writes_enabled. caps are 100 submissions/day; a database server
// would be infrastructure cosplaying as safety. writes are atomic
// (temp file + rename in the same directory), so a crash mid-save
// leaves the previous store, never half of the next one. loading
// runs the slice-4 audit and refuses a store that fails it —
// fail closed, never serve from a store nobody can account for.
import { readFileSync, writeFileSync, renameSync, statSync,
  existsSync } from "node:fs";
import { Wall } from "./wall.mjs";
import { auditWall } from "./audit.mjs";

export function serializeWall(wall) {
  return JSON.stringify({
    writes_enabled: wall.writesEnabled,
    records: [...wall.records.values()],
    switch_log: wall.switchLog,
  }, null, 1) + "\n";
}

export function deserializeWall(text, { now, salt } = {}) {
  const data = JSON.parse(text);
  const wall = new Wall({ now, salt, writesEnabled: false });
  wall.records = new Map(data.records.map((r) => [r.id, r]));
  wall.switchLog = data.switch_log ?? [];
  // restore the flag directly: loading is not a flip and must not
  // mint a switch-log entry claiming someone acted.
  wall.writesEnabled = Boolean(data.writes_enabled);
  const audit = auditWall(wall);
  if (!audit.ok)
    throw new Error(`wall store failed audit: ${audit.problems.join("; ")}`);
  return wall;
}

// absent file = fresh wall, closed. opening is a recorded act by
// a person, never a side effect of first boot.
export function loadWall(path, opts = {}) {
  if (!existsSync(path))
    return new Wall({ now: opts.now, salt: opts.salt,
      writesEnabled: false });
  return deserializeWall(readFileSync(path, "utf8"), opts);
}

export function saveWall(path, wall) {
  const audit = auditWall(wall);
  if (!audit.ok)
    throw new Error(`refusing to save unauditable wall: ${audit.problems.join("; ")}`);
  const tmp = `${path}.tmp-${process.pid}`;
  writeFileSync(tmp, serializeWall(wall), { mode: 0o600 });
  renameSync(tmp, path);
}

// change stamp, not just mtime: atomic rename swaps the inode, so
// a same-millisecond flip still registers as a change.
export function storeMtimeMs(path) {
  try {
    const s = statSync(path);
    return `${s.mtimeMs}:${s.ino}:${s.size}`;
  } catch { return null; }
}
