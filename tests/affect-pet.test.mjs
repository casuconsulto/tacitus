// affect pet readout (track-1 slice c, shadow only): stub dom +
// fetch, run src/app.js, assert shadow label, percentages/evidence,
// stale labeling, and fetch-failure = neutral + state unavailable.
// run: node --test tests/affect-pet.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const src = readFileSync(
  join(dirname(fileURLToPath(import.meta.url)), "..", "src", "app.js"),
  "utf8");

class El {
  constructor(tag) {
    this.tagName = tag; this.children = []; this.style = {};
    this.className = ""; this.hidden = false; this.attrs = {};
    this.handlers = {}; this._text = ""; this.dataset = {};
  }
  set textContent(v) { this._text = v; if (v === "") this.children = []; }
  get textContent() {
    return this._text + this.children.map((c) => c.textContent).join(" ");
  }
  appendChild(c) { this.children.push(c); return c; }
  setAttribute(k, v) { this.attrs[k] = v; }
  addEventListener(k, fn) { (this.handlers[k] ||= []).push(fn); }
  getBoundingClientRect() { return { left: 0, top: 0, width: 96, height: 96 }; }
}

function run(fetchImpl, reduced = false) {
  const els = {};
  for (const id of ["affect-tag", "affect-readout", "affect-body",
                    "since-wakeup"])
    els[id] = new El("div");
  els["since-wakeup"].dataset.since = new Date().toISOString();
  const pet = new El("canvas");
  pet.width = 96; pet.height = 96;
  const drawn = { glyphs: [], rects: 0 };
  pet.getContext = () => ({
    clearRect() {}, fillRect() { drawn.rects++; },
    fillText(g) { drawn.glyphs.push(g); },
    set fillStyle(v) {}, set font(v) {},
    set globalCompositeOperation(v) {},
  });
  els.pet = pet;
  let raf = null;
  const document = {
    hidden: false,
    getElementById: (id) => els[id] || null,
    createElement: (t) => new El(t),
    addEventListener() {},
  };
  const window = { matchMedia: () => ({ matches: reduced }),
                   addEventListener() {} };
  const fn = new Function("document", "window", "fetch", "localStorage",
    "requestAnimationFrame", "setInterval", src);
  fn(document, window, fetchImpl,
     { getItem: () => null, setItem() {} },
     (cb) => { raf = cb; }, () => 0);
  return { els, pet, drawn, frame: () => raf && raf() };
}

const readout = (generatedAt) => ({
  shadow: true, generated_at: generatedAt, stale_after_seconds: 3600,
  percentages: { uncertainty: 70, friction: 20, staleness: 45,
                 load: 50, momentum: 65, unexamined_agreement: 35 },
  dimensions: Object.fromEntries(
    ["uncertainty", "friction", "staleness", "load", "momentum",
     "unexamined_agreement"].map((n) => [n, {
       percent: { uncertainty: 70, friction: 20, staleness: 45,
                  load: 50, momentum: 65, unexamined_agreement: 35 }[n],
       evidence: 3, confidence: "low" }])),
  rules_in_force: ["uncertainty>=60%: verify visibly"],
});
const okFetch = (data) => () =>
  Promise.resolve({ ok: true, json: () => Promise.resolve(data) });
const tick = () => new Promise((r) => setImmediate(r));

test("fresh readout: shadow label, percentages+evidence, load glyphs", async () => {
  const { els, drawn, frame } = run(okFetch(readout(new Date().toISOString())));
  await tick(); await tick();
  assert.match(els["affect-tag"].textContent, /shadow/);
  assert.doesNotMatch(els["affect-tag"].textContent, /stale|unavailable/);
  const body = els["affect-body"].textContent;
  for (const s of ["uncertainty", "70%", "unexamined agreement", "35%",
                   "evidence 3", "confidence low", "generated",
                   "rules in force"])
    assert.ok(body.includes(s), `missing ${s}: ${body}`);
  frame(); // load 50% -> 4 carried "o" glyphs; momentum -> ">" stream
  assert.equal(drawn.glyphs.filter((g) => g === "o").length, 4);
  assert.ok(drawn.glyphs.filter((g) => g === ">").length >= 1);
});

test("stale readout is labeled stale, numbers still shown", async () => {
  const old = new Date(Date.now() - 7200_000).toISOString();
  const { els } = run(okFetch(readout(old)));
  await tick(); await tick();
  assert.match(els["affect-tag"].textContent, /stale/);
  assert.match(els["affect-body"].textContent, /stale \(past 3600s/);
  assert.ok(els["affect-body"].textContent.includes("70%"));
});

test("fetch failure: neutral pet, state unavailable, no fake numbers", async () => {
  const { els, drawn, frame } = run(() => Promise.reject(new Error("404")));
  await tick(); await tick();
  assert.match(els["affect-tag"].textContent, /state unavailable \(stale\)/);
  assert.match(els["affect-body"].textContent, /state unavailable/);
  assert.doesNotMatch(els["affect-body"].textContent, /\d+%/);
  frame();
  assert.equal(drawn.glyphs.length, 0); // neutral: no load/momentum glyphs
});

test("click pins readout open, hover reveals", async () => {
  const { els, pet } = run(okFetch(readout(new Date().toISOString())));
  await tick(); await tick();
  pet.handlers.mouseenter[0]();
  assert.equal(els["affect-readout"].hidden, false);
  pet.handlers.mouseleave[0]();
  assert.equal(els["affect-readout"].hidden, true);
  pet.handlers.click[0]();
  assert.equal(els["affect-readout"].hidden, false);
  assert.equal(pet.attrs["aria-expanded"], "true");
  pet.handlers.mouseleave[0](); // pinned: stays
  assert.equal(els["affect-readout"].hidden, false);
});
