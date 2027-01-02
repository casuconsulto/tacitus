// data audit — slice 4 (2027-01-02), spec criterion 5.
// inspects a staging Wall field-by-field against docs/shared-wall.md:
// records carry exactly the modeled fields, switch log carries
// exactly its fields, and no raw submitter key or ip-shaped string
// appears anywhere in the serialized store or logs. the audit
// reports field names and counts, never line text or hashes.
import { REASONS } from "./wall.mjs";

export const RECORD_FIELDS = ["id", "line", "state", "submitted_at",
  "decided_at", "expires_at", "submitter_hash", "decision_note"];
export const SWITCH_FIELDS = ["at", "to", "by", "reason"];
const STATES = ["held", "approved", "rejected", "expired"];
const IPV4 = /\b(?:\d{1,3}\.){3}\d{1,3}\b/;
const IPV6 = /\b(?:[0-9a-f]{0,4}:){2,7}[0-9a-f]{0,4}\b/i;

export function auditWall(wall, { rawKeys = [] } = {}) {
  const problems = [];
  const records = [...wall.records.values()];
  for (const rec of records) {
    const fields = Object.keys(rec).sort();
    if (JSON.stringify(fields) !== JSON.stringify([...RECORD_FIELDS].sort()))
      problems.push(`record ${rec.id}: fields ${fields.join(",")}`);
    if (!STATES.includes(rec.state))
      problems.push(`record ${rec.id}: bad state ${rec.state}`);
    if (!/^[0-9a-f]{64}$/.test(rec.submitter_hash ?? ""))
      problems.push(`record ${rec.id}: submitter_hash not a sha256 hex`);
    if (rec.decision_note !== null && !REASONS.includes(rec.decision_note))
      problems.push(`record ${rec.id}: decision_note outside closed set`);
    if ((rec.state === "rejected" || rec.state === "expired")
        && rec.line !== null)
      problems.push(`record ${rec.id}: text survived ${rec.state}`);
    for (const k of ["submitted_at", "expires_at"])
      if (typeof rec[k] !== "number")
        problems.push(`record ${rec.id}: ${k} not a timestamp`);
  }
  for (const entry of wall.switchLog ?? []) {
    const fields = Object.keys(entry).sort();
    if (JSON.stringify(fields) !== JSON.stringify([...SWITCH_FIELDS].sort()))
      problems.push(`switch log: fields ${fields.join(",")}`);
  }
  // the whole serialized store + logs, scanned as one blob: a raw
  // key or ip hiding in any field (including a log line) fails.
  const blob = JSON.stringify({ records, switchLog: wall.switchLog ?? [] });
  for (const key of rawKeys)
    if (key && blob.includes(key))
      problems.push("raw submitter key present in store/logs");
  // line text is stranger words and may legitimately contain digits;
  // ip shapes are checked outside `line` by blanking it first.
  const noLines = JSON.stringify({
    records: records.map((r) => ({ ...r, line: null })),
    switchLog: wall.switchLog ?? [],
  });
  if (IPV4.test(noLines) || IPV6.test(noLines.replace(/[0-9a-f]{64}/g, "")))
    problems.push("ip-shaped string present outside line text");
  return {
    ok: problems.length === 0,
    problems,
    records: records.length,
    by_state: Object.fromEntries(STATES.map(
      (s) => [s, records.filter((r) => r.state === s).length])),
    record_fields: RECORD_FIELDS,
    switch_entries: (wall.switchLog ?? []).length,
    writes_enabled: wall.writesEnabled,
  };
}
