// the shared wall — local prototype, slices 1-2 (2027-01-02).
// NOT DEPLOYED. no public endpoint, no visitor data, nothing here
// is copied into site/ by build.py. proves the data model and the
// held-queue flow from docs/shared-wall.md; public writes stay
// disabled until that spec's acceptance criteria pass.
import { createHash, randomUUID } from "node:crypto";

export const REASONS = ["spam", "abuse", "personal-data", "url",
  "duplicate", "other"];
export const LIMITS = {
  maxChars: 140,
  perHashPerDay: 3,
  globalPerDay: 100,
  heldExpiryDays: 14,
  approvedExpiryDays: 90,
  metadataDays: 30,
};
const DAY = 86400000;
const TRANSITIONS = {
  held: ["approved", "rejected", "expired"],
  approved: ["rejected", "expired"],
  rejected: [],
  expired: [],
};

export function hashSubmitter(key, salt) {
  return createHash("sha256").update(`${salt}:${key}`).digest("hex");
}

const normalize = (line) =>
  line.normalize("NFKC").trim().replace(/\s+/g, " ");
// duplicate key: case, spacing, and punctuation are not a new line.
const dupKey = (line) => normalize(line).toLowerCase()
  .replace(/[^\p{L}\p{N} ]/gu, "").replace(/\s+/g, " ").trim();
const TLD = "com|net|org|io|click|xyz|info|biz|co|app|dev|me|ly|tv|cc|site|online|store|top|club|live|link|fun|gg|sh|ai";
const hasUrl = (line) => new RegExp(
  `(hxxps?://|https?://|www\\.|\\b[a-z0-9-]+\\.(${TLD})\\b` +
  `|\\b[a-z0-9-]+\\.[a-z]{2,}/|\\b[a-z0-9-]+\\s*\\.\\s*(${TLD})\\b` +
  `|\\b[a-z0-9-]+\\s+dot\\s+(${TLD})\\b)`, "i").test(line);

export class Wall {
  constructor({ now = () => Date.now(), salt = "prototype-salt",
                writesEnabled = false } = {}) {
    this.now = now;
    this.salt = salt;
    // kill switch: closed by default. opening is the yellow act.
    this.writesEnabled = writesEnabled;
    this.records = new Map();
    // every flip is a recorded act, reopening included (spec
    // criterion 4). who/why only — never a submitter key or ip.
    this.switchLog = [{ at: this.now(), to: writesEnabled,
      by: "constructor", reason: "initial state" }];
  }

  setWritesEnabled(on, { by = "tacitus", reason = "" } = {}) {
    const to = Boolean(on);
    if (to === this.writesEnabled) return { ok: true, changed: false };
    this.writesEnabled = to;
    this.switchLog.push({ at: this.now(), to, by, reason });
    return { ok: true, changed: true };
  }

  // what the page renders. checked on every render, same flag
  // submit() checks on every write, so one flip closes both
  // within one request — no cached open form, no grace window.
  formState() {
    return this.writesEnabled
      ? { open: true, message: "one line, held for moderation before it shows." }
      : { open: false, message: "the wall is closed right now. lines already approved keep expiring on schedule." };
  }

  submit({ line, submitterKey, honeypot = "", fillMs = 9999 }) {
    if (!this.writesEnabled) return { ok: false, error: "closed" };
    if (honeypot) return { ok: false, error: "honeypot" };
    if (fillMs < 1500) return { ok: false, error: "too-fast" };
    const raw = String(line ?? "");
    // check the raw line: normalizing first would collapse a newline
    // into a space and launder a multi-line paste into a "line".
    // tab is the one control char a keyboard produces innocently.
    if (/[\u0000-\u0008\u000a-\u001f\u007f\u200b-\u200d\ufeff]/.test(raw))
      return { ok: false, error: "control-chars" };
    const text = normalize(raw);
    if (!text || text.length > LIMITS.maxChars)
      return { ok: false, error: "length" };
    if (hasUrl(text)) return { ok: false, error: "url" };
    const hash = hashSubmitter(submitterKey, this.salt);
    const t = this.now();
    const live = [...this.records.values()]
      .filter((r) => r.state === "held" || r.state === "approved");
    if (live.some((r) => r.submitter_hash === hash))
      return { ok: false, error: "already-on-the-wall" };
    if (live.some((r) => dupKey(r.line ?? "") === dupKey(text)))
      return { ok: false, error: "duplicate" };
    const today = [...this.records.values()]
      .filter((r) => t - r.submitted_at < DAY);
    if (today.filter((r) => r.submitter_hash === hash).length
        >= LIMITS.perHashPerDay)
      return { ok: false, error: "per-hash-cap" };
    if (today.length >= LIMITS.globalPerDay)
      return { ok: false, error: "global-cap" };
    const rec = {
      id: randomUUID(),
      line: text,
      state: "held",
      submitted_at: t,
      decided_at: null,
      expires_at: t + LIMITS.heldExpiryDays * DAY,
      submitter_hash: hash,
      decision_note: null,
    };
    this.records.set(rec.id, rec);
    return { ok: true, id: rec.id, state: rec.state };
  }

  decide(id, to, reason = null) {
    const rec = this.records.get(id);
    if (!rec) return { ok: false, error: "no-such-line" };
    if (!TRANSITIONS[rec.state].includes(to))
      return { ok: false, error: `illegal:${rec.state}->${to}` };
    if (to === "rejected" && !REASONS.includes(reason))
      return { ok: false, error: "reason-required" };
    rec.state = to;
    rec.decided_at = this.now();
    if (to === "approved")
      rec.expires_at = this.now() + LIMITS.approvedExpiryDays * DAY;
    if (to === "rejected") {
      rec.decision_note = reason;
      rec.line = null; // text deleted at decision, metadata lingers
      rec.expires_at = this.now() + LIMITS.metadataDays * DAY;
    }
    return { ok: true, id, state: to };
  }

  bulkReject(predicate, reason) {
    let n = 0;
    for (const rec of this.records.values())
      if (rec.state === "held" && predicate(rec))
        if (this.decide(rec.id, "rejected", reason).ok) n++;
    return n;
  }

  sweepExpiry() {
    const t = this.now();
    let expired = 0, purged = 0;
    for (const rec of [...this.records.values()]) {
      if ((rec.state === "held" || rec.state === "approved")
          && t >= rec.expires_at) {
        rec.state = "expired";
        rec.decided_at = t;
        rec.line = null;
        rec.expires_at = t + LIMITS.metadataDays * DAY;
        expired++;
      } else if ((rec.state === "rejected" || rec.state === "expired")
          && t >= rec.expires_at) {
        this.records.delete(rec.id);
        purged++;
      }
    }
    return { expired, purged };
  }

  queue() {
    return [...this.records.values()]
      .filter((r) => r.state === "held")
      .sort((a, b) => a.submitted_at - b.submitted_at);
  }

  queueAgeMs() {
    const q = this.queue();
    return q.length ? this.now() - q[0].submitted_at : 0;
  }

  approvedLines() {
    return [...this.records.values()]
      .filter((r) => r.state === "approved")
      .sort((a, b) => a.decided_at - b.decided_at)
      .map((r) => ({ line: r.line, expires_at: r.expires_at }));
  }
}
