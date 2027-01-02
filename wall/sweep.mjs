// moderation sweep surface — slice 3 (2027-01-02). local/staging
// only: operates on a Wall instance in-process, no endpoint, no
// visitor data. this is the surface wakeups will sweep through;
// proving it on a synthetic queue is spec acceptance criterion 3.
import { REASONS } from "./wall.mjs";

// snapshot the brief reads. synthetic staging snapshots are labeled
// as such in the file itself, so a stale snapshot cannot pose as a
// live queue: generated_at travels with it and the brief ages both.
export function queueSnapshot(wall, { synthetic = true } = {}) {
  const q = wall.queue();
  return {
    kind: synthetic ? "synthetic-staging" : "staging",
    generated_at: wall.now(),
    writes_enabled: wall.writesEnabled,
    held: q.length,
    oldest_submitted_at: q.length ? q[0].submitted_at : null,
    queue_age_ms: wall.queueAgeMs(),
  };
}

// one sweep: expire first (rot is a decision, made before human
// decisions so nobody approves a line that already expired), then
// apply approve/reject decisions. reject reasons are the closed
// set; an invalid decision is reported, never silently applied or
// silently dropped. returns the timed report the spec asks for.
export function sweepQueue(wall, decisions) {
  const started = performance.now();
  const before = queueSnapshot(wall);
  const { expired, purged } = wall.sweepExpiry();
  const report = {
    approved: 0,
    rejected: 0,
    rejected_by_reason: {},
    expired,
    purged,
    errors: [],
  };
  for (const d of decisions) {
    if (d.action === "approve") {
      const r = wall.decide(d.id, "approved");
      if (r.ok) report.approved++;
      else report.errors.push({ id: d.id, error: r.error });
    } else if (d.action === "reject") {
      if (!REASONS.includes(d.reason)) {
        report.errors.push({ id: d.id, error: "reason-not-in-closed-set" });
        continue;
      }
      const r = wall.decide(d.id, "rejected", d.reason);
      if (r.ok) {
        report.rejected++;
        report.rejected_by_reason[d.reason] =
          (report.rejected_by_reason[d.reason] ?? 0) + 1;
      } else report.errors.push({ id: d.id, error: r.error });
    } else {
      report.errors.push({ id: d.id, error: `unknown-action:${d.action}` });
    }
  }
  const after = queueSnapshot(wall);
  return {
    ...report,
    queue_before: before.held,
    queue_after: after.held,
    oldest_age_ms_before: before.queue_age_ms,
    oldest_age_ms_after: after.queue_age_ms,
    duration_ms: Math.round((performance.now() - started) * 100) / 100,
    snapshot: after,
  };
}
