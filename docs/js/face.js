// The face: big glowing eyes (dark sockets, brows, a highlight), mouths and nostrils. Port of git_monster/face.py.
import { ellipse, line, tube, polygon, key, parse, union } from "./shapes.js";
import { HORN, OUT } from "./sprite.js";
import { mod, pyRound, trunc } from "./pyrandom.js";

/** The pixel with the smallest (y, x), like Python's sorted(mask, key=lambda p: (p[1], p[0]))[0]. */
function topLeftMost(mask) {
  let best = null;
  for (const k of mask) {
    const [x, y] = parse(k);
    if (best === null || y < best[1] || (y === best[1] && x < best[0])) best = [x, y];
  }
  return best;
}

function _eye(sp, ex, ey, ew, eh, style, side, T) {
  ew = Math.max(3, ew); eh = Math.max(3, eh);
  sp.glow(ellipse(ex, ey, ew / 2 + 1.0, eh / 2 + 1.0), OUT);                  // dark socket
  let iris = ellipse(ex, ey, ew / 2, eh / 2);
  const lid = new Set();
  const sad = T.sad;
  const top = ey - eh / 2;
  for (const k of iris) {
    const [x, y] = parse(k);
    const u = ((x + 0.5 - ex) / (ew / 2)) * (-side);        // -1 outer ... +1 inner (toward the nose)
    let cut = 0.0;
    if (style === "angry") cut = (u + 1) / 2 * eh * 0.55;
    else if (style === "visor") cut = 0;
    if (sad) cut = Math.max(cut, (1 - u) / 2 * eh * 0.6);   // droopy: outer end falls, inner end up
    else if (T.lid > 0) cut = Math.max(cut, eh * T.lid * 0.6);
    if (y + 0.5 - top < cut) lid.add(k);
  }
  iris = new Set([...iris].filter((k) => !lid.has(k)));
  sp.eyePixels(iris);
  // pupil
  const px = ew >= 5 ? Math.floor(ex + (-side) * 0.5) : Math.floor(ex);
  let pup = new Set();
  const irisPts = [...iris].map(parse);
  if (style === "orb" || style === "angry") {
    for (const [x, y] of irisPts) if (x === px && y >= top + eh * 0.15) pup.add(key(x, y));
  } else if (style === "slit") {
    for (const [x, y] of irisPts) if (x === px) pup.add(key(x, y));
    if (ew >= 6) for (const [x, y] of irisPts) if (x === px) pup.add(key(px + 1, y));
  } else if (style === "round" && ew >= 4) {
    const cy = pyRound(ey);
    for (const p of [[px, cy], [px + 1, cy], [px, cy + 1], [px + 1, cy + 1]]) if (iris.has(key(p[0], p[1]))) pup.add(key(p[0], p[1]));
  }
  for (const p of pup) { sp.px.set(p, [OUT, -2]); sp.eyes.add(p); }
  if (style !== "hollow" && ew >= 4) {                       // highlight, top-left of the iris
    const cand = new Set([...iris].filter((k) => !pup.has(k)));
    const h = topLeftMost(cand);
    if (h) { const k = key(h[0], h[1]); sp.px.set(k, ["HI", -2]); sp.eyes.add(k); }
  }
  return iris;
}

/** Draw the eyes for head centre (cx, hy), half-height hh, half-width hw. */
export function eyes(sp, g, T, cx, hy, hh, hw, prof) {
  const n = g.eye_n, style = g.eye_style;
  const big = T.stage === 3 ? 1.0 : (T.stage === 2 ? 1.12 : 1.28);          // younger = bigger eyes
  const es = g.eye_s * big;
  const ey = hy - hh * 0.04;
  let slantStyle = style;
  if ((style === "angry" || style === "slit" || style === "visor") && T.spike < 0.0) slantStyle = "orb";
  const out = [];
  if (style === "visor" || n === 1) {
    const w = pyRound(Math.min(hw * 1.5, hw * (style === "visor" ? 1.75 : 1.0) * es));
    const h = Math.max(3, pyRound(w * (style === "visor" ? 0.38 : 0.85)));
    if (style === "visor") {
      const sock = new Set();
      for (let x = trunc(cx - w / 2) - 1; x < trunc(cx + w / 2) + 2; x++)
        for (let y = trunc(ey - h / 2) - 1; y < trunc(ey + h / 2) + 2; y++)
          if (Math.abs(x + 0.5 - cx) <= w / 2 + 1 && Math.abs(y + 0.5 - ey) <= h / 2 + 1) sock.add(key(x, y));
      sp.glow(sock, OUT);
      const band = new Set();
      for (let x = trunc(cx - w / 2); x < trunc(cx + w / 2) + 1; x++)
        for (let y = trunc(ey - h / 2); y < trunc(ey + h / 2) + 1; y++)
          if (Math.abs(x + 0.5 - cx) <= w / 2 && Math.abs(y + 0.5 - ey) <= h / 2) band.add(key(x, y));
      sp.eyePixels(band);
      const hi = topLeftMost(band);
      if (hi) { const k = key(hi[0], hi[1]); sp.px.set(k, ["HI", -2]); sp.eyes.add(k); }
      out.push([cx, ey, w, h, 1]);
    } else {
      _eye(sp, cx, ey, w, h, style === "hollow" ? "orb" : slantStyle, 1, T);
      out.push([cx, ey, w, h, 1]);
    }
  } else {
    const dx = hw * (n !== 4 ? 0.50 : 0.52);
    const ew = pyRound(hw * 0.56 * es);
    const eh = pyRound(ew * (style === "angry" || style === "slit" ? 0.78 : 0.95));
    for (const s of [-1, 1]) {
      _eye(sp, cx + s * dx, ey + (n === 4 ? hh * 0.06 : 0), ew, eh, slantStyle, s, T);
      out.push([cx + s * dx, ey, ew, eh, s]);
    }
    if (n === 3) {
      _eye(sp, cx, hy - hh * 0.58, Math.max(3, Math.floor(ew / 2)), Math.max(3, Math.floor(ew / 2)), "hollow", 1, T);
    } else if (n === 4) {
      for (const s of [-1, 1])
        _eye(sp, cx + s * dx * 0.95, hy - hh * 0.52, Math.max(3, Math.floor(ew / 2)), Math.max(3, Math.floor(ew / 2)), "hollow", s, T);
    }
  }
  return out;
}

/** A dark brow ridge over each eye: slanted down toward the nose (fierce) or drooping (sad). */
export function brows(sp, g, T, eyeList) {
  if (!g.brow || g.eye_style === "hollow" || g.eye_style === "visor" || g.eye_n === 1) return;
  for (const [ex, ey, ew, eh, side] of eyeList.slice(0, 2)) {
    const y = ey - eh / 2 - 1.8;
    const drop = T.sad ? -1.4 : 1.6;                         // inner end lower = fierce
    const outer = [ex + side * (ew / 2 + 1), y - drop / 2 * 0.0];
    const inner = [ex - side * (ew / 2 + 1), y + drop];
    sp.glow(line(outer, inner, 0.55), OUT);
  }
}

export function mouth(sp, g, T, cx, hy, hh, hw, prof) {
  const kind = g.mouth;
  if (kind === "none") return;
  const my = hy + hh * 0.62;
  const t = (my - (hy - hh)) / (2 * hh);
  const mhw = Math.max(2.0, Math.min(hw * 0.5, prof(t) * hw * 0.85));
  const ft = Math.max(2, pyRound(hh * 0.28));
  const S = (pts) => new Set(pts.map((p) => key(p[0], p[1])));
  if (kind === "fangs") {
    sp.glow(line([cx - mhw, my], [cx + mhw, my], 0.5), OUT);
    for (const s of [-1, 1]) {
      const x = trunc(cx + s * mhw * 0.62 - (s < 0 ? 1 : 0));
      const tooth = [];
      for (let j = 0; j < ft; j++) {
        for (let i = 0; i < (j < ft - 1 ? 2 : 1); i++) tooth.push([x + i, trunc(my) + 1 + j]);
      }
      let toothSet = S(tooth);
      if (ft >= 3) {
        const t2 = [];
        for (let j = 0; j < ft; j++) for (let i = 0; i < 2; i++) if (!(j === ft - 1 && i === 1)) t2.push([x + i, trunc(my) + 1 + j]);
        toothSet = S(t2);
      }
      sp.glow(toothSet, "HI");
    }
  } else if (kind === "grin") {
    const pts = [[cx - mhw, my - 1.2], [cx - mhw * 0.5, my + 0.6], [cx + mhw * 0.5, my + 0.6], [cx + mhw, my - 1.2]];
    sp.glow(union(line(pts[0], pts[1], 0.5), line(pts[1], pts[2], 0.5), line(pts[2], pts[3], 0.5)), OUT);
    const row = [];
    for (let i = 0; i < trunc(mhw); i++) if (i % 2 === 0) row.push([trunc(cx - mhw * 0.5) + i, trunc(my + 1.6)]);
    for (let i = 0; i < trunc(mhw); i++) if (i % 2 === 0) row.push([trunc(cx + mhw * 0.5) - i - 1, trunc(my + 1.6)]);
    sp.glow(S(row), "HI");
  } else if (kind === "maw") {
    const rx = mhw * 0.85, ry = Math.max(2.0, hh * 0.22);
    sp.glow(ellipse(cx, my + 1, rx + 1, ry + 1), OUT);
    const inner = ellipse(cx, my + 1, rx, ry);
    sp.glow(inner, "OUT");
    const teethY = trunc(my + 1 - ry + 0.6);
    const lowY = trunc(my + 1 + ry - 1.4);
    const top = new Set(), bottom = new Set();
    for (const k of inner) {
      const [x, y] = parse(k);
      if (y === teethY && mod(x + 1, 2) === 0) top.add(k);
      if (y >= lowY && Math.abs(x + 0.5 - cx) < rx * 0.5) bottom.add(k);
    }
    sp.glow(top, "HI");
    sp.glow(bottom, "ACC_D");
  } else if (kind === "beak") {
    const L = hh * 0.8, w = hw * 0.45;
    sp.paint(polygon([[cx - w, my - L * 0.55], [cx + w, my - L * 0.55], [cx + w * 0.35, my + L * 0.45], [cx, my + L * 0.62],
                      [cx - w * 0.35, my + L * 0.45]]), HORN, true, "beak");
    sp.glow(line([cx - w * 0.6, my - L * 0.02], [cx + w * 0.6, my - L * 0.02], 0.4), OUT);
  } else if (kind === "tusks") {
    sp.glow(line([cx - mhw * 0.8, my + 0.5], [cx + mhw * 0.8, my + 0.5], 0.5), OUT);
    for (const s of [-1, 1]) {
      const pts = [[cx + s * mhw * 0.85, my + 1.5], [cx + s * (mhw * 0.95 + 1), my - hh * 0.12], [cx + s * mhw * 0.7, my - hh * 0.38]];
      sp.paint(tube(pts, [1.6, 1.3, 0.4]), HORN, true, "tusk");
    }
  } else if (kind === "mandibles") {
    sp.glow(line([cx - mhw * 0.5, my], [cx + mhw * 0.5, my], 0.5), OUT);
    for (const s of [-1, 1]) {
      const pts = [[cx + s * mhw * 0.75, my - 0.5], [cx + s * (mhw * 0.95), my + hh * 0.35], [cx + s * mhw * 0.25, my + hh * 0.5]];
      sp.paint(tube(pts, [1.7, 1.3, 0.4]), HORN, true, "mand");
    }
  } else {                                                   // smirk
    sp.glow(union(line([cx - mhw * 0.6, my + 0.8], [cx + mhw * 0.2, my + 0.8], 0.5),
                  line([cx + mhw * 0.2, my + 0.8], [cx + mhw * 0.8, my - 0.6], 0.5)), OUT);
    sp.glow(S([[trunc(cx + mhw * 0.1), trunc(my + 1.8)]]), "HI");
  }
}

export function nostrils(sp, g, cx, hy, hh) {
  if (g.nostrils && g.mouth !== "beak") {
    const y = trunc(hy + hh * 0.30);
    sp.glow(new Set([key(trunc(cx) - 2, y), key(trunc(cx) + 1, y)]), OUT);
  }
}
