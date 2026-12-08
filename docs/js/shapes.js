// Pixel helpers: turn simple geometry into sets of pixels ("masks"). Port of git_monster/shapes.py.
//
// A mask is a Set of "x,y" strings (so it can be a Set in JavaScript). Pixel (i, j) covers
// [i, i+1) x [j, j+1) and is "on" when its centre is inside the shape.
import { trunc } from "./pyrandom.js";

export const key = (x, y) => `${x},${y}`;
export function parse(k) {
  const i = k.indexOf(",");
  return [Number(k.slice(0, i)), Number(k.slice(i + 1))];
}

/** Sorted [x, y] pairs of a mask: Python's sorted(mask) (by x, then y). */
export function sortedPts(mask) {
  return Array.from(mask, parse).sort((a, b) => a[0] - b[0] || a[1] - b[1]);
}

export const union = (...masks) => { const m = new Set(); for (const s of masks) for (const k of s) m.add(k); return m; };
export const minus = (a, b) => { const m = new Set(); for (const k of a) if (!b.has(k)) m.add(k); return m; };

// ---- curves ----
export function curveThrough(pts, per = 8) {
  if (pts.length < 3) {
    const a = pts[0], b = pts[pts.length - 1];
    const out = [];
    for (let k = 0; k <= per; k++) out.push([a[0] + (b[0] - a[0]) * k / per, a[1] + (b[1] - a[1]) * k / per]);
    return out;
  }
  const out = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[Math.max(i - 1, 0)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(i + 2, pts.length - 1)];
    for (let k = 0; k < per; k++) {
      const t = k / per, t2 = t * t, t3 = t * t * t;
      const pt = [0, 1].map((j) => 0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t +
        (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3));
      out.push(pt);
    }
  }
  out.push(pts[pts.length - 1]);
  return out;
}

/** Points along an arc: start (x,y) heading `angle` (radians, 0 = right, -pi/2 = up), bending `curve` in total. */
export function arcPoints(x, y, angle, length, curve, steps = 6) {
  const pts = [[x, y]];
  const step = length / steps;
  let a = angle;
  for (let i = 0; i < steps; i++) {
    a += curve / steps;
    x += Math.cos(a) * step;
    y += Math.sin(a) * step;
    pts.push([x, y]);
  }
  return pts;
}

// ---- masks ----
export function disk(cx, cy, r) {
  r = Math.max(r, 0.55);
  const m = new Set();
  for (let y = trunc(cy - r) - 1; y < trunc(cy + r) + 2; y++) {
    for (let x = trunc(cx - r) - 1; x < trunc(cx + r) + 2; x++) {
      if ((x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= r * r) m.add(key(x, y));
    }
  }
  return m;
}

export function ellipse(cx, cy, rx, ry) {
  const m = new Set();
  for (let y = trunc(cy - ry) - 1; y < trunc(cy + ry) + 2; y++) {
    for (let x = trunc(cx - rx) - 1; x < trunc(cx + rx) + 2; x++) {
      if (((x + 0.5 - cx) / Math.max(rx, 0.5)) ** 2 + ((y + 0.5 - cy) / Math.max(ry, 0.5)) ** 2 <= 1) m.add(key(x, y));
    }
  }
  return m;
}

/** Filled polygon (even-odd rule, sampled at pixel centres). */
export function polygon(pts) {
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  const m = new Set();
  const N = pts.length;
  for (let y = trunc(Math.min(...ys)) - 1; y < trunc(Math.max(...ys)) + 2; y++) {
    for (let x = trunc(Math.min(...xs)) - 1; x < trunc(Math.max(...xs)) + 2; x++) {
      const px = x + 0.5, py = y + 0.5;
      let inside = false;
      let j = N - 1;
      for (let i = 0; i < N; i++) {
        const xi = pts[i][0], yi = pts[i][1], xj = pts[j][0], yj = pts[j][1];
        if ((yi > py) !== (yj > py) && px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi) inside = !inside;
        j = i;
      }
      if (inside) m.add(key(x, y));
    }
  }
  return m;
}

/** A tapered tube along a centre-line: limbs, tails, horns. widths = HALF-widths in pixels. */
export function tube(pts, widths, per = 8) {
  const ln = curveThrough(pts, per);
  const m = new Set();
  const cnt = ln.length;
  for (let i = 0; i < cnt; i++) {
    const [x, y] = ln[i];
    const t = i / (cnt - 1) * (widths.length - 1);
    const a = Math.min(trunc(t), widths.length - 2);
    const f = t - a;
    for (const k of disk(x, y, widths[a] * (1 - f) + widths[a + 1] * f)) m.add(k);
  }
  return m;
}

export function line(p0, p1, r = 0.5) {
  return tube([p0, p1], [r, r], Math.max(2, trunc(Math.hypot(p1[0] - p0[0], p1[1] - p0[1]) * 2)));
}

/** Mirror a mask left<->right inside a sprite of width W. */
export function mirror(mask, W) {
  const m = new Set();
  for (const k of mask) { const [x, y] = parse(k); m.add(key(W - 1 - x, y)); }
  return m;
}

/** Keep every other pixel (checkerboard): the classic pixel-art 'see-through' look. */
export function dither(mask, phase = 0) {
  const m = new Set();
  for (const k of mask) { const [x, y] = parse(k); if ((x + y + phase) % 2 === 0) m.add(k); }
  return m;
}
