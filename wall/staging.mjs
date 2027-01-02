// staging instance + synthetic sweep proof — slice 3 (2027-01-02).
// builds a synthetic held queue at known ages, sweeps it through
// wall/sweep.mjs (the surface wakeups will use), writes the queue
// snapshot brief.py reads, and prints the timed report. no public
// endpoint exists; writes are enabled only inside this process,
// against invented lines, then the instance is discarded.
import { writeFileSync } from "node:fs";
import { Wall } from "./wall.mjs";
import { queueSnapshot, sweepQueue } from "./sweep.mjs";
import { auditWall } from "./audit.mjs";

const HOUR = 3600000;
let clock = Date.now();
const wall = new Wall({ now: () => clock, writesEnabled: true });

// synthetic queue: oldest 47h (inside the 48h target, barely),
// one already past the 14-day held expiry, the rest mixed.
const seed = [
  ["the river was loud this morning", 47, "approve"],
  ["spam spam spam", 30, "spam"],
  ["call me maybe at my number", 26, "personal-data"],
  ["a line that waited too long", 15 * 24, null], // expires in sweep
  ["first frost on the windshield", 5, "approve"],
  ["you are all terrible", 3, "abuse"],
  ["quiet is a kind of company", 1, null], // left held on purpose
];
const decisions = [];
for (const [line, ageHours, verdict] of seed) {
  clock = Date.now() - ageHours * HOUR;
  const r = wall.submit({ line, submitterKey: `synthetic-${line.length}-${ageHours}` });
  if (!r.ok) throw new Error(`seed refused: ${line} (${r.error})`);
  if (verdict === "approve") decisions.push({ id: r.id, action: "approve" });
  else if (verdict) decisions.push({ id: r.id, action: "reject", reason: verdict });
}
clock = Date.now();
const report = sweepQueue(wall, decisions);
// the snapshot must not claim writes are open: they were open only
// inside this process, against invented lines. close, then snap.
wall.setWritesEnabled(false, { reason: "staging sweep done" });
// criterion 5 on this staging store, raw synthetic keys included
// in the scan so a leak would actually be caught.
report.audit = auditWall(wall, {
  rawKeys: seed.map(([line, ageHours]) => `synthetic-${line.length}-${ageHours}`),
});
report.form = wall.formState();
report.snapshot = queueSnapshot(wall);
writeFileSync(new URL("./queue-state.json", import.meta.url),
  JSON.stringify(report.snapshot, null, 1) + "\n");
console.log(JSON.stringify(report, null, 1));
if (report.errors.length || !report.audit.ok) process.exit(1);
