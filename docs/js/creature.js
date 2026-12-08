// Builds a random pixel-art creature from the genome (seed) plus care traits. Port of git_monster/creature.py.
//
//    genome (from the seed: which parts)  +  traits T (stage + care: how big / fierce / bright)  ->  Sprite
//
// Nothing here is a hand-designed monster. A creature is a front-facing, left-right symmetric stack of
// randomly chosen parts: legs, torso, arms, a head with a face, horns or ears, wings, a tail and armour.
// Draw order: wings -> tail -> legs -> torso -> armour -> arms -> head decorations -> head -> face.
import { D } from "./data.js";
import { arcPoints, dither, disk, ellipse, line, mirror, polygon, tube, key, parse, union, minus } from "./shapes.js";
import { ACC, BODY, GHOST, GLOW, HORN, MEM, PLATE, Sprite } from "./sprite.js";
import * as F from "./face.js";
import { mod, pyRound, sha256Hex, trunc } from "./pyrandom.js";

const PI = Math.PI;
const S_ = (pts) => new Set(pts.map((p) => key(p[0], p[1])));

/** Half-width fraction at relative position t along a profile [[t, w], ...] (smoothstep-blended). */
export function profW(pts, t) {
  t = Math.max(0.0, Math.min(1.0, t));
  for (let i = 0; i < pts.length - 1; i++) {
    const [t0, w0] = pts[i], [t1, w1] = pts[i + 1];
    if (t <= t1) {
      let f = (t - t0) / (t1 - t0 + 1e-9);
      f = 0.5 * f + 0.5 * f * f * (3 - 2 * f);
      return w0 + (w1 - w0) * f;
    }
  }
  return pts[pts.length - 1][1];
}

function bodyMask(cx, y0, h, hw, pts) {
  const m = new Set();
  for (let y = pyRound(y0); y < pyRound(y0 + h); y++) {
    const w = profW(pts, (y + 0.5 - y0) / Math.max(h, 1)) * hw;
    for (let x = trunc(cx - w) - 1; x < trunc(cx + w) + 2; x++) if (Math.abs(x + 0.5 - cx) <= w) m.add(key(x, y));
  }
  return m;
}

/** A tapered tube from p0 to p1 that bows sideways by `bend` pixels in the middle. */
function limb(p0, p1, w0, w1, bend = 0.0, wm = null) {
  const mx = (p0[0] + p1[0]) / 2, my = (p0[1] + p1[1]) / 2;
  const dx = p1[0] - p0[0], dy = p1[1] - p0[1];
  const d = Math.hypot(dx, dy) || 1;
  const mid = [mx - dy / d * bend, my + dx / d * bend];
  return tube([p0, mid, p1], [Math.max(0.7, w0), Math.max(0.7, wm !== null ? wm : (w0 + w1) / 2), Math.max(0.45, w1)]);
}

/** All the positions for one creature (pixels on the stage grid). */
function layout(g, T) {
  const C = D.creature;
  const S = T.S, u = S / 56.0;
  const L = {};
  L.S = S; L.cx = Math.floor(S / 2);
  let headH = 19 * g.head_s * T.head;
  const headW = headH * g.head_ar * C.HEAD_AR[g.head];
  if (g.head === "toad") headH *= 0.82;
  const torsoH = 19 * g.torso_h * T.torso * (1 - 0.12 * T.hunch);
  const torsoW = 22 * g.torso_w * T.bulk * T.torso_w;
  const legH = C.LEG_H[g.legs] * g.leg_s * T.limb;
  const neckOv = (g.neck + 0.4 * T.hunch) * headH;
  const topH = C.TOP_H[g.top] * g.top_s * T.horn;
  const total = 0.9 * topH + headH + torsoH - neckOv + legH;
  const width = Math.max(torsoW, headW);
  const s = Math.min(u * T.fill * 1.15, (S - 6) / total, (S - 5) / width);
  L.s = s;
  const gy = S - 2;
  L.gy = gy;
  L.leg_px = legH * s;
  L.ty1 = gy - L.leg_px + 2.0;
  L.th = torsoH * s;
  L.ty0 = L.ty1 - L.th;
  L.tw = torsoW * s;
  L.hh = headH * s;
  L.hw = headW * s / 2;
  L.hy0 = L.ty0 + neckOv * s - L.hh;
  L.hyc = L.hy0 + L.hh / 2;
  L.tprof = C.TORSO_PROF[g.torso];
  L.hprof = C.HEAD_PROF[g.head];
  L.top_px = topH * s;
  return L;
}

/** Half-width of the torso at relative height t (0 top .. 1 bottom). */
const thalf = (L, t) => profW(L.tprof, t) * L.tw / 2;

/** Paint a mask, and (sym) its mirror image too. */
function put(sp, S, mask, mat, { sym = true, outline = true, tag = "body" } = {}) {
  sp.paint(mask, mat, outline, tag);
  if (sym) sp.paint(mirror(mask, S), mat, outline, tag);
}

// ============================================================================ WINGS
function wings(sp, g, T, L) {
  const kind = g.wings;
  if (kind === "none" || T.wing <= 0.05) return;
  const S = L.S, s = L.s, cx = L.cx;
  const rx = cx + thalf(L, 0.2) * 0.45, ry = L.ty0 + L.th * 0.2;
  const tilt = g.wing_tilt * (1 - 0.45 * T.hunch);
  let W = 26 * s * g.wing_s * T.wing;
  W = Math.min(W, S / 2 - 2 - (rx - cx));
  W = (kind === "bat" || kind === "blade") ? Math.min(W, (ry - 1) / (0.95 * tilt + 0.01)) : Math.min(W, ry * 1.2);
  if (W < 4) return;
  if (kind === "bat") {
    const tips = [[rx + W * 0.42, ry - W * 0.95 * tilt], [rx + W * 1.0, ry - W * 0.45 * tilt], [rx + W * 0.92, ry + W * 0.18]];
    const pts = [[rx, ry + W * 0.12], tips[0]];
    for (let i = 0; i < 2; i++) {
      const a = tips[i], b = tips[i + 1];
      pts.push([(a[0] + b[0]) / 2 - W * 0.12, (a[1] + b[1]) / 2 + W * 0.12], b);
    }
    pts.push([rx + W * 0.35, ry + W * 0.42]);
    put(sp, S, polygon(pts), MEM, { tag: "wing" });
    for (const tp of tips) {
      put(sp, S, tube([[rx, ry], [(rx + tp[0]) / 2, (ry + tp[1]) / 2 - 1], tp], [1.5, 1.1, 0.6]), PLATE, { outline: false, tag: "wing" });
    }
  } else if (kind === "blade") {
    const n = T.stage === 3 ? 4 : 3;
    const ms = [];
    for (let k = 0; k < n; k++) {
      const ang = -PI / 2 + (0.35 + 0.34 * k) * (tilt > 0.6 ? 1.0 : 1.3) - 0.1;
      const Ll = W * (1.0 - 0.1 * k);
      const pts = arcPoints(rx, ry + k * 0.8, ang - 0.15 * (1 - tilt), Ll, -0.25, 5);
      ms.push(tube(pts, [1.2, 2.5 * s + 0.9, 2.2 * s + 0.6, 1.3, 0.3, 0.3]));
    }
    put(sp, S, union(...ms), MEM, { tag: "wing" });
    for (const m of ms) put(sp, S, m, PLATE, { outline: false, tag: "wing" });
  } else if (kind === "butterfly") {
    const a = ellipse(rx + W * 0.5, ry - W * 0.42 * tilt, W * 0.5, W * 0.42);
    const b = ellipse(rx + W * 0.38, ry + W * 0.2, W * 0.34, W * 0.28);
    put(sp, S, union(a, b), MEM, { tag: "wing" });
    if (W > 8) {
      for (const ang of [-0.2, -0.7, -1.2]) {                       // veins
        put(sp, S, line([rx + 1, ry - 1], [rx + Math.cos(ang) * W * 0.95, ry - W * 0.42 * tilt * 0 + Math.sin(ang) * W * 0.75]), PLATE, { outline: false, tag: "wing" });
      }
      sp.glow(S_([[trunc(rx + W * 0.55), trunc(ry - W * 0.45 * tilt)], [trunc(rx + W * 0.55) + 1, trunc(ry - W * 0.45 * tilt)]]), GLOW);
      sp.glow(S_([[trunc(cx * 2) - 1 - trunc(rx + W * 0.55), trunc(ry - W * 0.45 * tilt)],
                  [trunc(cx * 2) - 2 - trunc(rx + W * 0.55), trunc(ry - W * 0.45 * tilt)]]), GLOW);
    }
  } else if (kind === "ghost") {
    const m = ellipse(rx + W * 0.42, ry - W * 0.45 * tilt, W * 0.42, W * 0.85 * Math.min(1, tilt + 0.2));
    put(sp, S, dither(m), GHOST, { outline: false, tag: "wing" });
    const inner = ellipse(rx + W * 0.42, ry - W * 0.45 * tilt, W * 0.3, W * 0.6);
    const keep = new Set();
    for (const k of m) { const [x, y] = parse(k); if (mod(x + y, 2) === 0 && inner.has(k)) keep.add(k); }
    put(sp, S, keep, ACC, { outline: false, tag: "wing" });
  } else {                                                          // fins: two small leaves
    put(sp, S, tube([[rx, ry + 1], [rx + W * 0.45, ry - W * 0.15], [rx + W * 0.75, ry - W * 0.45 * tilt]], [1.3, 3.0 * s + 0.8, 0.3]), MEM, { tag: "wing" });
    put(sp, S, tube([[rx, ry + 3], [rx + W * 0.4, ry + W * 0.2], [rx + W * 0.62, ry + W * 0.08]], [1.0, 2.2 * s + 0.6, 0.3]), MEM, { tag: "wing" });
  }
}

// ============================================================================ TAIL (one side only)
function tail(sp, g, T, L) {
  const kind = g.tail;
  if (kind === "none" || T.tail <= 0.05 || ["coil", "float", "tentacles"].includes(g.legs)) return;
  const s = L.s, cx = L.cx;
  const d = g.tail_side;
  const x0 = cx + d * thalf(L, 0.85) * 0.7, y0 = L.ty1 - 3;
  const Ln = 22 * s * g.tail_s * T.tail;
  const ang = Math.atan2(0.1, d);                                   // out sideways, then it curves up
  const pts = arcPoints(x0, y0, ang, Ln, -d * (kind === "scorpion" ? 3.4 : 1.9), 8);
  const w0 = Math.max(1.3, 3.2 * s * T.bulk);
  const ws = [];
  for (let i = 0; i < 9; i++) ws.push(w0 * (1 - i / 8) ** 0.8 + 0.5);
  sp.paint(tube(pts, ws), BODY, true, "limb");
  const [tx, ty] = pts[pts.length - 1];
  const pa = Math.atan2(pts[pts.length - 1][1] - pts[pts.length - 2][1], pts[pts.length - 1][0] - pts[pts.length - 2][0]);
  const k = Math.max(0.8, s);
  if (kind === "spade") {
    sp.paint(polygon([[tx, ty], [tx + Math.cos(pa - 1.1) * 5 * k, ty + Math.sin(pa - 1.1) * 5 * k],
                      [tx + Math.cos(pa) * 8 * k, ty + Math.sin(pa) * 8 * k],
                      [tx + Math.cos(pa + 1.1) * 5 * k, ty + Math.sin(pa + 1.1) * 5 * k]]), PLATE, true, "tailtip");
  } else if (kind === "flame") {
    sp.paint(tube(arcPoints(tx, ty, pa - d * 0.2, 11 * k, -d * 0.5, 5), [1, 3.2 * k, 2.6 * k, 1.4, 0.6, 0]), GLOW, false, "flame");
  } else if (kind === "club") {
    sp.paint(disk(tx, ty, 3.3 * k), PLATE, true, "tailtip");
  } else if (kind === "fan") {
    for (const j of [-1, 0, 1]) {
      sp.paint(tube(arcPoints(tx, ty, pa + j * 0.65, 9 * k, j * 0.2, 4), [1, 2 * k + 0.4, 1.6 * k, 0.7, 0]), PLATE, true, "tailtip");
    }
  } else if (kind === "scorpion") {
    sp.paint(tube(arcPoints(tx, ty, pa, 6 * k, -d * 0.5, 3), [1.5, 1.2, 0.5, 0]), HORN, true, "tailtip");
  }
}

// ============================================================================ LEGS
function legs(sp, g, T, L) {
  const kind = g.legs;
  const S = L.S, s = L.s, cx = L.cx, gy = L.gy;
  const hipY = L.ty1 - 3;
  const base = thalf(L, 0.9);
  let lw = Math.max(1.5, 3.0 * s * T.bulk);
  if (kind === "stub2" || kind === "long2" || kind === "digit2") {
    const off = Math.max(base * 0.55, 3.5 * s);
    lw = lw * (kind === "stub2" ? 1.25 : 0.9);
    const footY = gy - 1.4;
    let m;
    if (kind === "digit2") {
      const pts = [[cx + off, hipY], [cx + off + 4.5 * s, (hipY + footY) / 2 - 1], [cx + off + 1.5 * s, footY - 1]];
      m = tube(pts, [lw, lw * 0.85, lw * 0.75]);
    } else {
      m = limb([cx + off, hipY], [cx + off + 1.5 * s, footY - 1], lw, lw * 0.8, 1.5 * s);
    }
    const fx = cx + off + 1.5 * s;
    m = union(m, ellipse(fx + 1, footY, lw + 2.2 * s, 1.7));
    put(sp, S, m, BODY, { tag: "limb" });
    for (const sgn of [-1, 1]) {                                     // claws
      if (s >= 0.6) sp.glow(S_([[trunc(cx + sgn * (fx + lw + 2.0) - (sgn < 0 ? 1 : 0)), trunc(footY) + 1]]), "ACC");
    }
  } else if (kind === "spider4") {
    [[0.5, 1.0], [0.88, 1.3]].forEach(([hf, kd], k) => {
      const hx = cx + base * hf * 0.9, hy = hipY - 2 + k * 3;
      const knee = [hx + 7 * s * kd, hy - 4 * s];
      const foot = [hx + 10 * s * kd, gy - 1.5];
      put(sp, S, tube([[hx, hy], knee, foot], [1.7 * s + 0.5, 1.3, 0.8]), BODY, { tag: "limb" });
    });
  } else if (kind === "tentacles") {
    const n = 5;
    const ph = parseInt(sha256Hex(String(g.seed)).slice(0, 4), 16) / 65535 * 6.28;
    for (let i = 0; i < n; i++) {
      const f = (i - (n - 1) / 2) / ((n - 1) / 2);
      const x0 = cx + f * base * 0.8;
      const Lh = L.leg_px * (0.95 - 0.12 * Math.abs(f));
      const pts = [[x0, L.ty1 - 3]];
      for (let j = 1; j < 5; j++) pts.push([x0 + f * j * 1.3 * s + Math.sin(ph + i * 1.3 + j * 1.2) * 2.2 * s, L.ty1 - 3 + Lh * j / 4]);
      sp.paint(tube(pts, [2.0 * s * T.bulk + 0.5, 1.6 * s + 0.3, 1.1, 0.8, 0.5]), BODY, true, "limb");
    }
  } else if (kind === "coil") {
    const d = g.tail_side, h = L.leg_px;
    const pts = [[cx, L.ty1 - 3], [cx + d * base * 0.9, L.ty1 + h * 0.25], [cx - d * base * 0.4, L.ty1 + h * 0.62],
                 [cx + d * base * 0.95, gy - 2.2], [cx + d * base * 1.45, gy - 5.5]];
    sp.paint(tube(pts, [Math.max(3, base * 0.6), Math.max(3.2, base * 0.55), 2.6 * s + 0.5, 1.8 * s + 0.3, 0.8]), BODY, true, "limb");
  } else if (kind === "float") {
    const d = g.tail_side, h = L.leg_px;
    const pts = [[cx, L.ty1 - 3], [cx + d * 2.5 * s, L.ty1 + h * 0.4], [cx - d * 1.5 * s, gy - 4]];
    sp.paint(tube(pts, [Math.max(2.5, base * 0.55), Math.max(1.8, base * 0.3), 0.8]), BODY, true, "limb");
    sp.paint(tube([[cx - d * 1.5 * s, gy - 4], [cx - d * 2 * s, gy - 2.5]], [1.2, 0.5]), GLOW, false, "flame");
  } else {                                                          // golem: floating blocks
    const off = Math.max(base * 0.5, 4 * s);
    for (const sgn of [-1, 1]) {
      const bx = cx + sgn * off;
      const m = new Set();
      for (let x = trunc(bx - 3 * s - 1); x < trunc(bx + 3 * s + 1); x++)
        for (let y = trunc(gy - 6 * s - 1); y < trunc(gy - 1); y++)
          if (Math.abs(x + 0.5 - bx) <= 3 * s + 1) m.add(key(x, y));
      put(sp, S, m, PLATE, { sym: false, tag: "limb" });
    }
  }
}

// ============================================================================ ARMS
function arms(sp, g, T, L) {
  const kind = g.arms;
  if (kind === "none") return;
  const S = L.S, s = L.s, cx = L.cx;
  const sx = cx + thalf(L, 0.22) * 0.92;
  const sy = L.ty0 + L.th * 0.22;
  const A = 11 * s * g.arm_s * T.limb * T.bulk ** 0.3;
  const pose = g.arm_pose * (1 - 0.6 * T.hunch);
  const th = 0.15 + pose * 0.95;
  const w = Math.max(1.4, 2.4 * s * T.bulk);
  let ex = sx + Math.sin(th) * A, ey = sy + Math.cos(th) * A;
  const sin = Math.sin, cos = Math.cos;
  if (kind === "stub") {
    put(sp, S, union(limb([sx, sy], [ex, ey], w * 1.2, w, 1.0), disk(ex, ey, w * 1.1)), BODY, { tag: "limb" });
  } else if (kind === "claw") {
    put(sp, S, limb([sx, sy], [ex, ey], w * 1.1, w * 0.8, 2 * s), BODY, { tag: "limb" });
    for (const j of [-1, 0, 1]) {
      const a = th + j * 0.5;
      put(sp, S, tube([[ex, ey], [ex + sin(a) * 4 * s, ey + cos(a) * 4 * s + 0.5]], [1.0, 0.3]), HORN, { outline: false, tag: "claw" });
    }
  } else if (kind === "blade") {
    put(sp, S, limb([sx, sy], [sx + sin(th) * A * 0.55, sy + cos(th) * A * 0.55], w, w * 0.9), BODY, { tag: "limb" });
    const bx = sx + sin(th) * A * 0.5, by = sy + cos(th) * A * 0.5;
    put(sp, S, tube([[bx, by], [bx + sin(th) * A * 0.55, by + cos(th) * A * 0.55], [bx + sin(th) * A * 1.05, by + cos(th) * A * 1.05 + 1]],
                    [w * 0.8, w * 1.5, 0.3]), PLATE, { tag: "blade" });
  } else if (kind === "fist") {
    put(sp, S, union(limb([sx, sy], [ex, ey], w * 1.7, w * 1.4, 1.5 * s), disk(ex, ey + 1, w * 1.9)), BODY, { tag: "limb" });
    put(sp, S, disk(ex, ey + 1, w * 1.4), PLATE, { tag: "gauntlet" });
  } else if (kind === "tentacle") {
    let sum = 0;
    for (const ch of String(g.seed)) sum += ch.codePointAt(0);       // Python: sum(map(ord, seed))
    const ph = sum % 6;
    const pts = [[sx, sy], [sx + 4 * s, sy + 3 * s], [sx + 3 * s + sin(ph) * 3, sy + 7 * s], [sx + 7 * s, sy + 10 * s + 2], [sx + 5 * s, sy + 14 * s + 2]];
    put(sp, S, tube(pts, [w * 1.1, w, w * 0.8, w * 0.5, 0.4]), BODY, { tag: "limb" });
  } else if (kind === "four") {
    for (const [dy, k] of [[0, 1.0], [L.th * 0.28, 0.8]]) {
      const sx2 = cx + thalf(L, 0.22 + dy / Math.max(L.th, 1)) * 0.92;
      const ex2 = sx2 + sin(th + 0.1) * A * k, ey2 = sy + dy + cos(th + 0.1) * A * k;
      put(sp, S, union(limb([sx2, sy + dy], [ex2, ey2], w * k, w * 0.7 * k, 1.2), disk(ex2, ey2, w * 0.9 * k)), BODY, { tag: "limb" });
    }
  } else {                                                          // raised: arms up like a roar
    ex = sx + A * 0.75; ey = sy - A * 0.35;
    put(sp, S, tube([[sx, sy], [sx + A * 0.55, sy + A * 0.25], [ex, ey]], [w * 1.1, w, w * 0.8]), BODY, { tag: "limb" });
    for (const j of [-1, 0, 1]) {
      put(sp, S, tube([[ex, ey], [ex + (j * 1.5 + 1) * s, ey - 4 * s]], [1.0, 0.3]), HORN, { outline: false, tag: "claw" });
    }
  }
}

// ============================================================================ HEAD DECORATIONS
function headTop(sp, g, T, L) {
  const kind = g.top;
  if (kind === "none" || L.top_px < 2.0) return;
  const S = L.S, s = L.s, cx = L.cx;
  const hy0 = L.hy0, hw = L.hw, hh = L.hh;
  const Ln = L.top_px * (1 + 0.5 * T.spike * 0.0);
  const w = Math.max(1.0, 2.1 * s * (0.85 + 0.3 * T.bulk) * (0.8 + 0.4 * T.spike));
  const up = -PI / 2;
  const horn = (bx, by, ang, curve, ln, wd, mat = HORN) => {
    const pts = arcPoints(bx, by, ang, ln, curve, 7);
    const ws = [];
    for (let i = 0; i < 8; i++) ws.push(wd * (1 - i / 7) ** 0.6);
    put(sp, S, tube(pts, ws), mat, { sym: false, tag: "horn" });
  };
  if (kind === "horns") {
    for (const sg of [-1, 1]) horn(cx + sg * hw * 0.5, hy0 + hh * 0.18, up + sg * 0.55, -sg * 1.0, Ln * 1.2, w);
  } else if (kind === "ram") {
    for (const sg of [-1, 1]) horn(cx + sg * hw * 0.55, hy0 + hh * 0.22, up + sg * 0.9, sg * 3.6, Ln * 1.35, w * 1.3);
  } else if (kind === "antlers") {
    for (const sg of [-1, 1]) {
      const bx = cx + sg * hw * 0.4, by = hy0 + hh * 0.15;
      horn(bx, by, up + sg * 0.25, -sg * 0.35, Ln * 1.15, w);
      horn(bx + sg * 1.5, by - Ln * 0.5, up + sg * 1.0, -sg * 0.35, Ln * 0.55, w * 0.65);
      horn(bx + sg * 0.5, by - Ln * 0.85, up + sg * 0.5, -sg * 0.3, Ln * 0.4, w * 0.5);
    }
  } else if (kind === "unicorn") {
    horn(cx, hy0 + hh * 0.12, up, 0, Ln * 1.35, w * 1.3);
    sp.glow(S_([[cx, trunc(hy0 - Ln * 1.2)]]), "HI");
  } else if (kind === "cat_ears") {
    for (const sg of [-1, 1]) {
      const ex = cx + sg * hw * 0.62;
      sp.paint(polygon([[ex - sg * hw * 0.45, hy0 + hh * 0.32], [ex + sg * hw * 0.15, hy0 - Ln * 0.85], [ex + sg * hw * 0.6, hy0 + hh * 0.38]]), BODY, true, "ear");
      sp.glow(polygon([[ex - sg * hw * 0.2, hy0 + hh * 0.3], [ex + sg * hw * 0.12, hy0 - Ln * 0.35], [ex + sg * hw * 0.38, hy0 + hh * 0.34]]), "ACC_D");
    }
  } else if (kind === "long_ears") {
    for (const sg of [-1, 1]) {
      const bx = cx + sg * hw * 0.5, by = hy0 + hh * 0.2;
      sp.paint(tube(arcPoints(bx, by, up + sg * 0.45, Ln * 1.2, -sg * 0.6, 6), [w * 1.6, w * 2.2, w * 2.0, w * 1.3, w * 0.6, 0.4, 0.3]), BODY, true, "ear");
    }
  } else if (kind === "frill") {
    for (let k = 0; k < 7; k++) {
      const a = -PI + 0.35 + k * (PI - 0.7) / 6;
      const ln = Ln * (1.25 - 0.4 * Math.abs(k - 3) / 3);
      const bx = cx + Math.cos(a) * hw * 0.75, by = hy0 + hh * 0.55 + Math.sin(a) * hh * 0.45;
      sp.paint(tube(arcPoints(bx, by, a, ln, 0, 3), [w * 1.2, w * 0.9, 0.4, 0.3]), MEM, true, "frill");
    }
  } else if (kind === "mohawk") {
    for (const [k, hgt] of [[0, 1.2], [-1, 0.8], [1, 0.8]]) {
      sp.paint(polygon([[cx + k * w * 2.2 - w * 1.2, hy0 + hh * 0.2], [cx + k * w * 2.2, hy0 - Ln * hgt * 0.8], [cx + k * w * 2.2 + w * 1.2, hy0 + hh * 0.2]]), PLATE, true, "crest");
    }
  } else if (kind === "antennae") {
    for (const sg of [-1, 1]) {
      const pts = arcPoints(cx + sg * hw * 0.35, hy0 + hh * 0.12, up + sg * 0.45, Ln, -sg * 0.7, 6);
      sp.paint(tube(pts, [0.9, 0.8, 0.7, 0.7, 0.7, 0.6, 0.5]), PLATE, false, "horn");
      sp.glow(disk(pts[pts.length - 1][0], pts[pts.length - 1][1], Math.max(1.2, 1.6 * s + 0.4)), GLOW);
    }
  } else if (kind === "crown") {
    const n = 5;
    for (let k = 0; k < n; k++) {
      const f = (k - (n - 1) / 2) / ((n - 1) / 2);
      const xk = cx + f * hw * 0.8;
      const ht = Ln * (1.1 - 0.35 * Math.abs(f));
      sp.paint(polygon([[xk - hw * 0.2, hy0 + hh * 0.22], [xk, hy0 - ht * 0.8], [xk + hw * 0.2, hy0 + hh * 0.22]]), PLATE, true, "crest");
    }
  } else if (kind === "halo") {
    const ry = Math.max(1.6, 2.1 * s);
    const rx = hw * 0.62;
    const yy = hy0 - Ln * 0.5;
    sp.glow(minus(ellipse(cx, yy, rx, ry), ellipse(cx, yy, rx - 1.6, ry - 1.1)), GLOW);
  }
}

function headSide(sp, g, T, L) {
  const kind = g.side;
  if (kind === "none") return;
  const s = L.s, cx = L.cx;
  const hw = L.hw, hh = L.hh, hyc = L.hyc;
  const w = Math.max(1.0, 2.0 * s);
  for (const sg of [-1, 1]) {
    const x0 = cx + sg * hw * 0.92;
    if (kind === "ear_fins") {
      sp.paint(tube([[x0, hyc - hh * 0.15], [x0 + sg * hw * 0.5, hyc - hh * 0.22], [x0 + sg * hw * 0.8, hyc - hh * 0.5]], [w * 1.2, w * 1.9, 0.4]), MEM, true, "ear");
      sp.paint(tube([[x0, hyc + hh * 0.02], [x0 + sg * hw * 0.45, hyc + hh * 0.1], [x0 + sg * hw * 0.65, hyc - hh * 0.05]], [w, w * 1.3, 0.4]), MEM, true, "ear");
    } else if (kind === "cheek_spikes") {
      sp.paint(tube([[x0, hyc + hh * 0.3], [x0 + sg * hw * 0.5, hyc + hh * 0.42], [x0 + sg * hw * 0.75, hyc + hh * 0.7]], [w * 1.2, w * 0.9, 0.3]), HORN, true, "horn");
    } else {                                                        // side_horns
      sp.paint(tube(arcPoints(x0, hyc - hh * 0.3, sg > 0 ? 0 : PI, hw * 0.9 * (0.8 + 0.4 * T.spike), -sg * 0.5, 5),
                    [w * 1.3, w, w * 0.7, 0.5, 0.3, 0.3]), HORN, true, "horn");
    }
  }
}

// ============================================================================ ARMOUR / BODY DECORATION
function armour(sp, g, T, L, stagePass) {
  const kind = g.armour;
  if (kind === "none" || T.armor < 0.5) return;
  const s = L.s, cx = L.cx;
  if (stagePass === "body") {
    if (kind === "belly") {
      sp.paint(ellipse(cx, L.ty0 + L.th * 0.66, thalf(L, 0.66) * 0.62, L.th * 0.3), PLATE, false, "belly");
    } else if (kind === "ribs") {
      for (let k = 0; k < 3; k++) {
        const t = 0.38 + 0.17 * k;
        const ww = thalf(L, t) * 0.85;
        const m = new Set();
        for (let x = trunc(cx - ww); x < trunc(cx + ww) + 1; x++) if (Math.abs(x + 0.5 - cx) <= ww) m.add(key(x, trunc(L.ty0 + L.th * t)));
        sp.paint(m, PLATE, false, "belly");
      }
    } else if (kind === "chest_gem") {
      const gy = L.ty0 + L.th * 0.42;
      const r = Math.max(2.0, 3.2 * s);
      sp.paint(polygon([[cx, gy - r], [cx + r * 0.8, gy], [cx, gy + r], [cx - r * 0.8, gy]]), PLATE, true, "gem");
      sp.glow(polygon([[cx, gy - r * 0.6], [cx + r * 0.45, gy], [cx, gy + r * 0.6], [cx - r * 0.45, gy]]), GLOW);
    }
  } else if (stagePass === "shoulders" && kind === "pauldrons") {
    const sx = cx + thalf(L, 0.2) * 0.95, sy = L.ty0 + L.th * 0.2;
    const r = Math.max(2.2, 4.2 * s);
    for (const sg of [-1, 1]) {
      sp.paint(disk(cx + sg * (sx - cx), sy, r), PLATE, true, "pauld");
      sp.paint(tube([[cx + sg * (sx - cx), sy - r * 0.6], [cx + sg * (sx - cx + r * 0.5), sy - r * (1.4 + 0.8 * T.spike)],
                     [cx + sg * (sx - cx + r * 0.7), sy - r * (2.0 + 1.0 * T.spike)]], [r * 0.5, r * 0.35, 0.3]), HORN, true, "horn");
    }
  }
}

// ============================================================================ THE CREATURE
/** Stage + care history + live mood -> traits T that size and sharpen the parts.
 *  hist: {happiness: 0..1, pace: 0..1} recorded when it evolved into this stage. */
export function traitsFor(stage, hist, mood) {
  const base = D.creature.STAGE_BASE[String(stage)];
  const care = hist.happiness, pace = hist.pace;
  const T = { ...base };
  T.stage = stage;
  T.neglect = Math.max(0.0, Math.min(1.0, (0.5 - care) / 0.5));
  T.shine = Math.max(0.0, Math.min(1.0, (care - 0.55) / 0.45));
  T.hunch = T.neglect * 0.9;
  T.bulk = 0.8 + 0.45 * pace;
  T.spike = 0.15 + 0.85 * pace;
  T.fill = base.fill * (0.8 + 0.2 * pace);
  T.horn = base.horn * (0.65 + 0.7 * T.spike) * (1 - 0.2 * T.hunch);
  T.sad = !!mood.sad;
  T.lid = (mood.sad || T.neglect > 0.6) ? 0.45 : (T.neglect > 0.25 ? 0.2 : 0.0);
  return T;
}

export function buildCreature(g, T) {
  const L = layout(g, T);
  const sp = new Sprite(L.S);
  wings(sp, g, T, L);
  tail(sp, g, T, L);
  legs(sp, g, T, L);
  sp.paint(bodyMask(L.cx, L.ty0, L.th, L.tw / 2, L.tprof), BODY, true, "body");   // torso
  armour(sp, g, T, L, "body");
  arms(sp, g, T, L);
  armour(sp, g, T, L, "shoulders");
  headTop(sp, g, T, L);
  const hm = bodyMask(L.cx, L.hy0, L.hh, L.hw, L.hprof);                          // head
  headSide(sp, g, T, L);
  sp.paint(hm, BODY, true, "head");
  const prof = (t) => profW(L.hprof, t);
  const el = F.eyes(sp, g, T, L.cx, L.hyc, L.hh / 2, L.hw, prof);
  F.brows(sp, g, T, el);
  F.mouth(sp, g, T, L.cx, L.hyc, L.hh / 2, L.hw, prof);
  F.nostrils(sp, g, L.cx, L.hyc, L.hh / 2);
  return sp;
}

/** A runic egg. Seeded rune glyphs glow on the shell and cracks appear as it nears hatching. */
export function buildEgg(g, growthFrac, S = 24) {
  const sp = new Sprite(S);
  const cx = S / 2, cy = S * 0.55;
  const m = union(ellipse(cx, cy + S * 0.08, S * 0.36, S * 0.38), ellipse(cx, cy - S * 0.12, S * 0.29, S * 0.34));   // wider bottom, narrower top
  sp.paint(m, BODY, true, "egg");
  g.egg_runes.slice(0, 3).forEach((glyph, gi) => {
    const gx = cx + (gi - 1) * S * 0.17, gy = cy + (-0.12 + 0.14 * (gi % 2)) * S;
    const pts = glyph.slice(0, 4).map(([x, y]) => [gx + x * S * 0.06, gy + y * S * 0.09]);
    for (let i = 0; i < pts.length - 1; i++) sp.glow(line(pts[i], pts[i + 1], 0.45), GLOW);
  });
  if (growthFrac > 0.55) {                                // cracks: dark zig-zag with a glowing seam
    const zz = [[cx - 1, cy - S * 0.42], [cx + 1.5, cy - S * 0.32], [cx - 0.5, cy - S * 0.22], [cx + 2, cy - S * 0.12]];
    for (let i = 0; i < 3; i++) sp.glow(line(zz[i], zz[i + 1], 0.3), "OUT");
    sp.glow(S_(zz.slice(0, 3).map(([x, y]) => [trunc(x + 1), trunc(y)])), GLOW);
  }
  return sp;
}

// ============================================================================ MARKINGS (after shading)
/** Pattern painted over the torso: stripes, spots, runes, chevrons, scales, circuit lines or freckles. `col` is a Map key -> palette key. */
export function applyMarkings(sp, col, g, T) {
  const style = g.marking;
  if (style === "none") return;
  const body = [];
  for (const [k, [m, pid]] of sp.px) {
    if (m !== BODY) continue;
    const part = sp.parts.get(pid);
    const tag = part ? part[4] : "";
    if (tag === "body" || tag === "head") body.push(parse(k));
  }
  if (!body.length || T.S < 40) return;
  const bset = new Set(body.map((p) => key(p[0], p[1])));
  const cxm = (Math.min(...body.map((p) => p[0])) + Math.max(...body.map((p) => p[0]))) / 2;
  const icx = trunc(cxm);
  for (const [x, y] of body) {
    if (![[1, 0], [-1, 0], [0, 1], [0, -1]].every(([dx, dy]) => bset.has(key(x + dx, y + dy)))) continue;   // keep the outer rim clean
    const c = col.get(key(x, y));
    if (c !== "B_L" && c !== "B_M" && c !== "B_D") continue;
    const k = key(x, y);
    const fl = Math.floor;
    if (style === "stripes" && [0, 1].includes(mod(x - icx + fl(y / 2), 6))) col.set(k, "B_D");
    else if (style === "chevrons" && mod(y + Math.abs(x - icx), 6) === 0) col.set(k, "ACC_D");
    else if (style === "scales" && mod(x + fl(y / 2) * 3, 4) === 0 && mod(y, 2) === 0) col.set(k, "B_L");
    else if (style === "circuit") {
      if ((mod(x, 6) === 0 && mod(fl(y / 3), 2) === 0) || (mod(y, 7) === 0 && mod(fl(x / 4), 2) === 1)) col.set(k, "GLOW");
    } else if (style === "runes") {
      if (mod(x * 7 + y * 13, 29) === 0) {
        col.set(k, "GLOW");
        if (bset.has(key(x + 1, y)) && mod(x * y, 2) === 0) col.set(key(x + 1, y), "GLOW");
      }
    } else if (style === "spots") {
      if (mod(fl(x / 3) * 5 + fl(y / 3) * 7, 11) === 0 && mod(x, 3) !== 2 && mod(y, 3) !== 2) col.set(k, "ACC_D");
    } else if (style === "freckles") {
      if (mod(x * 13 + y * 7, 17) === 0) col.set(k, "ACC");
    }
  }
}
