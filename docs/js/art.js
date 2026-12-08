// Draws one animation frame of a monster on the 64x64 canvas. Port of compose() in git_monster/art.py.
//   compose(state, frame) -> { canvas: Map "x,y" -> "#rrggbb", ... }
import { D } from "./data.js";
import { applyMarkings, buildCreature, buildEgg, traitsFor } from "./creature.js";
import * as fx from "./effects.js";
import { makeGenome, palette } from "./genome.js";
import { mood } from "./rules.js";
import { key, parse } from "./shapes.js";
import { trunc } from "./pyrandom.js";

export const CANVAS = 64;
const cache = new Map();

export const hexToRgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
export const rgbHex = (c) => "#" + c.map((v) => Math.max(0, Math.min(255, trunc(v))).toString(16).padStart(2, "0")).join("");
export const mix = (a, b, t) => {
  const ra = hexToRgb(a), rb = hexToRgb(b);
  return rgbHex(ra.map((v, i) => v + (rb[i] - v) * t));
};

/** Low energy: everything duller and darker, the glow fades to an ember. */
export function moodPalette(pal, md) {
  const p = { ...pal };
  if (md.sad) {
    for (const k of Object.keys(p)) {
      const gray = hexToRgb(p[k]).reduce((a, b) => a + b, 0) / 3;
      p[k] = mix(p[k], rgbHex([gray, gray, gray * 1.05]), 0.5);
      p[k] = mix(p[k], "#101018", 0.15);
    }
    p.GLOW = mix(p.GLOW, p.B_D, 0.55);
    p.HI = mix(p.HI, p.B_D, 0.5);
  }
  return p;
}

const genomes = new Map();
export function genomeOf(state) {
  if (!genomes.has(state.seed)) genomes.set(state.seed, makeGenome(state.seed));
  return genomes.get(state.seed);
}

/** Happiness and pace recorded when it evolved into each stage. */
function history(state) {
  const out = {};
  (state.evolutions || []).forEach((e, i) => { out[i + 1] = { happiness: e.happiness, pace: e.pace }; });
  return out;
}

export function spritePixels(state, md) {
  const g = genomeOf(state);
  const stage = state.stage;
  if (stage === 0) {
    const sp = buildEgg(g, state.growth / D.config.GROWTH_AT[1]);
    return [sp, sp.shade(g), { stage: 0, neglect: 0.0, shine: 0.0, S: 24 }];
  }
  const hist = history(state)[stage] || { happiness: 0.6, pace: 0.6 };
  const ck = `${state.seed}|${stage}|${md.sad}|${hist.happiness}|${hist.pace}`;
  if (!cache.has(ck)) {
    const T = traitsFor(stage, hist, md);
    const sp = buildCreature(g, T);
    const col = sp.shade(g);
    applyMarkings(sp, col, g, T);
    cache.set(ck, [sp, col, T]);
    if (cache.size > 40) cache.delete(cache.keys().next().value);
  }
  return cache.get(ck);
}

export function clearCache() { cache.clear(); }

/** Draw one animation frame. `canvas` may contain pixels outside 0..63 (callers just skip them). */
export function compose(state, frame = 0) {
  const md = mood(state);
  const g = genomeOf(state);
  const stage = state.stage;
  const st = state.stats;
  const [sp, col, T] = spritePixels(state, md);
  const pal = moodPalette(palette(g, T.neglect, T.shine), md);
  const S = sp.W;
  const ox = Math.floor((CANVAS - S) / 2), oy = CANVAS - S - 2;
  const bob = frame === 1 || frame === 3 ? 1 : 0;
  const blink = frame === 3;
  const solid = new Set();
  for (const [k, c] of col) if (c !== "OUT") { const [x, y] = parse(k); solid.add(key(x + ox, y + oy + bob)); }
  const canvas = new Map();
  const floating = g.legs === "float" && stage > 0;
  const put = (m) => { for (const [k, c] of m) canvas.set(k, c); };
  put(fx.shadow(CANVAS / 2, CANVAS - 3, Math.max(5, S * (floating ? 0.2 : 0.3)), frame));
  const powered = md.happy && !(md.hungry || md.dirty) && !md.sad;
  put(fx.aura(g, pal, solid, powered, T.shine, frame, stage));
  for (const [k, kk] of col) {
    let c = pal[kk];
    if (blink && sp.eyes.has(k)) c = stage ? pal.B_D : c;
    const [x, y] = parse(k);
    canvas.set(key(x + ox, y + oy + bob), c);
  }
  let top = Infinity, sumX = 0;
  for (const k of solid) { const [x, y] = parse(k); top = Math.min(top, y); sumX += x; }
  const cxm = sumX / solid.size;
  if (md.dirty) {
    const amount = (35 - st.cleanliness) / 35 * 0.7 + 0.3;
    put(fx.grime(solid, amount, state.seed));
    put(fx.flies(cxm, top, frame, amount));
  }
  if (md.sad && stage > 0) {
    const eyes = new Set();
    for (const k of sp.eyes) { const [x, y] = parse(k); eyes.add(key(x + ox, y + oy + bob)); }
    put(fx.tears(eyes, frame));
  }
  if (md.hungry) {
    put(fx.hungryBubble(Math.min(CANVAS - 12, trunc(cxm + S * 0.22)), Math.max(0, stage ? top - 9 : top - 10), frame));
  }
  return { canvas, pal };
}
