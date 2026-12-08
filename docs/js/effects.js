// Pixel effects drawn around and over the sprite: aura, particles, grime, flies, speech bubble.
// Port of git_monster/effects.py. Everything is returned as a Map "x,y" -> "#rrggbb" on the 64x64 canvas.
import { D } from "./data.js";
import { key, parse, sortedPts } from "./shapes.js";
import { seededRng, trunc, mod } from "./pyrandom.js";

const hex = (c, i) => parseInt(c.slice(i, i + 2), 16);
export function mixc(a, b, t) {
  const out = [1, 3, 5].map((i) => trunc(hex(a, i) + (hex(b, i) - hex(a, i)) * t));
  return "#" + out.map((v) => v.toString(16).padStart(2, "0")).join("");
}

/** Pixels whose distance (in king's moves) from the sprite is exactly lo..hi, minus the sprite itself. */
function silhouetteRing(solid, lo, hi) {
  const ring = new Set();
  for (const k of solid) {
    const [x, y] = parse(k);
    for (let dx = -hi; dx <= hi; dx++) {
      for (let dy = -hi; dy <= hi; dy++) {
        const d = Math.max(Math.abs(dx), Math.abs(dy));
        if (lo <= d && d <= hi) ring.add(key(x + dx, y + dy));
      }
    }
  }
  for (const k of solid) ring.delete(k);
  return ring;
}

/** A subtle glow hugging the outline (only when happy) plus a few particles. */
export function aura(g, pal, solid, powered, shine, frame, stage, size = 64) {
  const E = D.effects;
  const out = new Map();
  if (!powered || stage === 0) return out;
  const strength = 0.5 + 0.35 * shine;
  const c1 = mixc(pal.GLOW, E.BG, 1 - 0.27 * strength);
  const c2 = mixc(pal.GLOW, E.BG, 1 - 0.15 * strength);
  const inside = (x, y) => x >= 0 && x < size && y >= 0 && y < size;
  for (const k of silhouetteRing(solid, 2, 2)) {
    const [x, y] = parse(k);
    if (inside(x, y)) out.set(k, c1);
  }
  if (frame === 1 || frame === 3) {
    for (const k of silhouetteRing(solid, 3, 3)) {
      const [x, y] = parse(k);
      if (inside(x, y) && mod(x + y, 2) === 0 && !out.has(k)) out.set(k, c2);
    }
  }
  // a few particles (kind comes from the seed: sparkle, ember, bubble, mote or shard)
  const rng = seededRng(g.seed, "aura");
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const k of solid) { const [x, y] = parse(k); x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  const n = 2 + (shine > 0.5 ? 1 : 0);
  const kind = g.fx;
  const set = (x, y, c) => out.set(key(x, y), c);
  for (let i = 0; i < n; i++) {
    const side = rng.choice([-1, 1]);
    const px = side < 0 ? (x0 - 3 - rng.random() * 3) : (x1 + 3 + rng.random() * 3);
    const py = rng.uniform(y0 + (y1 - y0) * 0.05, y0 + (y1 - y0) * 0.75);
    const ph = (frame + i) % 4;
    const col = i % 2 ? pal.HI : pal.GLOW;
    if (kind === "sparkle") {
      if (ph !== 3) {
        const cx = trunc(px), cy = trunc(py);
        set(cx, cy, pal.HI);
        if (ph === 1) for (const [qx, qy] of [[cx - 1, cy], [cx + 1, cy], [cx, cy - 1], [cx, cy + 1]]) set(qx, qy, col);
      }
    } else if (kind === "ember") {
      set(trunc(px), trunc(py - ph * 2), col);
      set(trunc(px), trunc(py - ph * 2) - 1, pal.ACC);
    } else if (kind === "bubble") {
      const bx = trunc(px), by = trunc(py - ph * 2);
      for (const [qx, qy] of [[bx, by - 1], [bx - 1, by], [bx + 1, by], [bx, by + 1]]) set(qx, qy, mixc(col, E.BG, 0.35));
    } else if (kind === "mote") {
      const mx = trunc(px + Math.sin((frame + i) * 1.6) * 1.5);
      set(mx, trunc(py - ph), pal.ACC);
      set(mx + 1, trunc(py - ph), pal.ACC_D);
    } else {                                                        // shard: a tiny diamond
      const cx = trunc(px), cy = trunc(py - ph % 2);
      for (const [qx, qy] of [[cx, cy - 1], [cx - 1, cy], [cx, cy], [cx + 1, cy], [cx, cy + 1]]) {
        set(qx, qy, qx === cx && qy === cy ? col : pal.ACC_D);
      }
    }
  }
  const res = new Map();
  for (const [k, c] of out) {
    const [x, y] = parse(k);
    if (inside(x, y) && !solid.has(k)) res.set(k, c);
  }
  return res;
}

/** A dithered dark ellipse under the feet. */
export function shadow(cx, gy, rx, frame) {
  const out = new Map();
  for (let x = trunc(cx - rx); x < trunc(cx + rx) + 1; x++) {
    for (const dy of [0, 1]) {
      if (((x - cx) / rx) ** 2 + (dy / 1.6) ** 2 <= 1 && mod(x + dy, 2) === 0) out.set(key(x, gy + dy), "#05050c");
    }
  }
  return out;
}

/** Brown pixel splotches on the body. amount 0..1. */
export function grime(solid, amount, seed) {
  const E = D.effects;
  const out = new Map();
  if (amount <= 0) return out;
  const rng = seededRng(seed, "grime");
  const pts = sortedPts(solid);
  const k = trunc(6 + 16 * amount);
  for (let i = 0; i < k; i++) {
    const [x, y] = pts[rng.randrange(pts.length)];
    const col = E.GRIME[i % 2];
    const offs = i % 3 ? [[0, 0], [1, 0], [0, 1], [1, 1]] : [[0, 0], [1, 0], [1, 1], [2, 1], [2, 0]];
    for (const [dx, dy] of offs) if (solid.has(key(x + dx, y + dy))) out.set(key(x + dx, y + dy), col);
  }
  return out;
}

export function flies(cx, top, frame, amount, size = 64) {
  const E = D.effects;
  const out = new Map();
  if (amount <= 0) return out;
  const set = (x, y, c) => out.set(key(x, y), c);
  for (let i = 0; i < (amount < 0.6 ? 2 : 3); i++) {
    const a = (frame + i * 2) * Math.PI / 2;
    const x = trunc(cx + Math.cos(a + i) * (10 + i * 3));
    const y = trunc(top + 4 + Math.sin(a + i) * 4 + i * 6);
    for (const [dx, dy] of [[0, 0], [1, 0], [0, 1], [1, 1]]) set(x + dx, y + dy, E.FLY);       // 2x2 black body
    const wing = frame % 2 === 0 ? E.FLYWING : "#9aa0c8";
    set(x - 1, y - 1, wing);
    set(x + 2, y - 1, wing);
  }
  for (const k of [-3, 3]) {                                                                   // stink lines above the head
    for (let j = 0; j < 5; j++) set(trunc(cx + k + (mod(j + frame, 2) ? 1 : 0)), trunc(top - 3 - j), E.STINK);
  }
  const res = new Map();
  for (const [k, c] of out) { const [x, y] = parse(k); if (x >= 0 && x < size && y >= 0 && y < size) res.set(k, c); }
  return res;
}

/** Pixel speech bubble with '!' (bounces by 1px). */
export function hungryBubble(x, y, frame) {
  const E = D.effects;
  const out = new Map();
  const dy = frame % 2 ? 1 : 0;
  const cols = { o: "#10101c", w: E.WHITE, r: E.RED };
  E.BUBBLE.forEach((row, j) => {
    [...row].forEach((ch, i) => { if (cols[ch]) out.set(key(x + i, y + j + dy), cols[ch]); });
  });
  return out;
}

export function tears(eyePixels, frame) {
  const E = D.effects;
  const out = new Map();
  const pts = sortedPts(eyePixels);
  if (pts.length) {
    const [x, y] = pts[0];
    out.set(key(x, y + 2 + (frame % 2)), E.TEAR);
    out.set(key(x, y + 3 + (frame % 2)), E.TEAR);
  }
  return out;
}
