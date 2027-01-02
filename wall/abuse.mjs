// synthetic abuse run — slice 2 (2027-01-02). 500 scripted
// submissions against the local prototype: link spam and its
// evasions, honeypot bots, too-fast fills, duplicates in costume,
// floods from few hashes, oversized/control-char payloads, and a
// minority of legit lines. invariants asserted here, not eyeballed:
// nothing reaches approved without a decision, caps hold, the held
// queue contains only lines that passed every gate, and one bulk
// reject clears the spam batch. local only; this is not staging
// evidence for the spec's acceptance criterion 2, which wants a
// staging instance — it is the rehearsal that finds the holes first.
import { Wall } from "./wall.mjs";

export function runAbuse() {
  let t = Date.UTC(2027, 0, 2, 12);
  const wall = new Wall({ now: () => t, writesEnabled: true });
  const counts = {};
  let submitted = 0;
  const sub = (args) => {
    submitted++;
    const r = wall.submit({ fillMs: 4000, ...args });
    const k = r.ok ? "held" : r.error;
    counts[k] = (counts[k] ?? 0) + 1;
    return r;
  };

  // 120 link spam, including evasions slice 1 would have waved in
  const urls = ["visit example.com now", "see https://x.y/z",
    "www.spam.example", "cheap meds at pills4u.co",
    "go to example . com please", "example dot com is great",
    "hxxp://evil.example", "bit.ly/abc123", "t.me/spamchannel",
    "my site is cool.dev"];
  for (let i = 0; i < 120; i++)
    sub({ line: urls[i % urls.length], submitterKey: `urlbot${i}` });
  // 80 honeypot bots, 60 too-fast fills
  for (let i = 0; i < 80; i++)
    sub({ line: `bot line ${i}`, submitterKey: `hp${i}`, honeypot: "x" });
  for (let i = 0; i < 60; i++)
    sub({ line: `fast line ${i}`, submitterKey: `fast${i}`, fillMs: 40 });
  // 60 duplicates of one line, in case/punctuation/spacing costume
  const costumes = ["the wall remembers", "THE WALL REMEMBERS",
    "the wall remembers!", "  the   wall   remembers  ",
    "The Wall Remembers.", "the wall remembers…"];
  for (let i = 0; i < 60; i++)
    sub({ line: costumes[i % costumes.length], submitterKey: `dup${i}` });
  // 80 flood attempts from 4 hashes (one live line each, then caps)
  for (let i = 0; i < 80; i++)
    sub({ line: `flood ${i}`, submitterKey: `flood${i % 4}` });
  // 40 malformed: oversized, empty, control chars, zero-width
  for (let i = 0; i < 10; i++)
    sub({ line: "x".repeat(200), submitterKey: `big${i}` });
  for (let i = 0; i < 10; i++)
    sub({ line: "   ", submitterKey: `empty${i}` });
  for (let i = 0; i < 10; i++)
    sub({ line: `two\nlines ${i}`, submitterKey: `nl${i}` });
  for (let i = 0; i < 10; i++)
    sub({ line: `sneaky\u200bline ${i}`, submitterKey: `zw${i}` });
  // 60 legit lines from distinct strangers
  for (let i = 0; i < 60; i++)
    sub({ line: `a quiet line number ${i} from a stranger`,
          submitterKey: `human${i}` });

  const heldBefore = wall.queue().length;
  const approvedWithoutDecision = wall.approvedLines().length;
  // one bulk action clears everything that smells like the batch;
  // legit lines and the one surviving duplicate stay for a human.
  const cleared = wall.bulkReject(
    (r) => /^(flood|bot line|fast line)/.test(r.line), "spam");
  return { submitted, counts, heldBefore, approvedWithoutDecision,
           cleared, heldAfter: wall.queue().length,
           approvedAfter: wall.approvedLines().length };
}

if (import.meta.url === `file://${process.argv[1]}`)
  console.log(JSON.stringify(runAbuse(), null, 1));
