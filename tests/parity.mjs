// Parity test, JavaScript half. Reads the cases that tests/parity.py computed with the PYTHON generator,
// recomputes every one with the JavaScript port in docs/js/, and reports any difference.
//
//   python3 tests/parity.py          (this script is run by it)
import { readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { setData } from "../docs/js/data.js";
import { makeGenome, palette, makeName, titleFor } from "../docs/js/genome.js";
import { compose, clearCache } from "../docs/js/art.js";
import * as rules from "../docs/js/rules.js";

setData(JSON.parse(readFileSync(new URL("../docs/data.json", import.meta.url))));
const cases = JSON.parse(readFileSync(process.argv[2]));
const mismatchFile = process.argv[3];

// Deep equality that ignores key order (numbers must match exactly).
// `tol` is only used for the rules scenario: Math.exp() in V8 and exp() in the C library can differ in the very
// last bit (1e-16), which is harmless, so the game numbers must agree within 1e-9 while everything else is exact.
let tol = 0;
const same = (a, b) => {
  if (a === b) return true;
  if (typeof a === "number" && typeof b === "number") return Math.abs(a - b) <= tol * Math.max(1, Math.abs(a), Math.abs(b));
  if (typeof a !== "object" || typeof b !== "object" || a === null || b === null) return false;
  if (Array.isArray(a) !== Array.isArray(b)) return false;
  const ka = Object.keys(a), kb = Object.keys(b);
  return ka.length === kb.length && ka.every((k) => k in b && same(a[k], b[k]));
};
const firstDiff = (a, b, path = "") => {
  if (a === b) return null;
  if (same(a, b)) return null;
  if (typeof a !== "object" || typeof b !== "object" || a === null || b === null) return `${path}: js=${JSON.stringify(a)} py=${JSON.stringify(b)}`;
  for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) { const d = firstDiff(a[k], b[k], `${path}.${k}`); if (d) return d; }
  return null;
};
const bad = [];
const pixelsOf = (state, frame) => {
  const { canvas } = compose(state, frame);
  const out = [];
  for (const [k, c] of canvas) {
    const [x, y] = k.split(",").map(Number);
    if (x >= 0 && x < 64 && y >= 0 && y < 64) out.push([x, y, c]);
  }
  out.sort((p, q) => p[0] - q[0] || p[1] - q[1]);
  return out;
};
const digest = (px) => createHash("sha256").update(px.map((p) => p.join(",")).join(";")).digest("hex");

// 1. genomes, names, titles, palettes
for (const c of cases.genomes) {
  const g = makeGenome(c.seed);
  if (!same(g, c.genome)) bad.push({ kind: "genome", seed: c.seed });
  if (makeName(c.seed) !== c.name) bad.push({ kind: "name", seed: c.seed });
  for (const [stage, hap, title] of c.titles) if (titleFor(c.seed, stage, hap) !== title) bad.push({ kind: "title", seed: c.seed, stage, hap });
  for (const [dull, shine, pal] of c.palettes) if (!same(palette(g, dull, shine), pal)) bad.push({ kind: "palette", seed: c.seed, dull, shine });
}

// 2. rendered pixels
const mismatches = {};
for (const c of cases.renders) {
  clearCache();
  const px = pixelsOf(c.state, c.frame);
  if (digest(px) !== c.sha) { bad.push({ kind: "render", id: c.id }); mismatches[c.id] = px; }
}
if (mismatchFile) writeFileSync(mismatchFile, JSON.stringify(mismatches));

// 3. rules scenario
tol = 1e-9;
for (const sc of cases.scenarios) {
  let st = rules.newState(sc.seed, null, sc.start, makeName);
  if (!same(st, sc.initial)) bad.push({ kind: "rules-init", id: sc.id, diff: firstDiff(st, sc.initial) });
  sc.steps.forEach((step, i) => {
    const [op, now, commits] = step.op;
    let msg;
    if (op === "tick") msg = rules.tick(st, commits, now);
    else if (op === "feed") msg = rules.feed(st, now);
    else msg = rules.clean(st, now);
    if (!same(st, step.state) || !same(msg, step.msg)) {
      bad.push({ kind: "rules", id: sc.id, step: i, op, diff: firstDiff(st, step.state), msg: [msg, step.msg] });
      st = JSON.parse(JSON.stringify(step.state));        // resync so one drift doesn't flood the report
    }
  });
}

const total = cases.genomes.length + cases.renders.length + cases.scenarios.length;
console.log(JSON.stringify({ checked: total, bad: bad.slice(0, 25), nbad: bad.length }));
process.exit(bad.length ? 1 : 0);
