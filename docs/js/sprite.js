// A tiny pixel-art sprite engine: paint masks, auto-outline, auto-shade. Port of git_monster/sprite.py.
//
//  1. Parts (body, head, horns, wings...) are drawn as masks and PAINTED with a material.
//  2. Painting a part also draws a 1-pixel dark OUTLINE around it.
//  3. shade() picks light / base / dark for every pixel: light on top-left edges, dark on
//     bottom-right edges and underneath (dithered), like pixel artists do.
//  4. Glow pixels (eyes, runes, energy) are never shaded: they stay bright.
import { D } from "./data.js";
import { key, parse } from "./shapes.js";
import { mod } from "./pyrandom.js";

export const [BODY, PLATE, HORN, MEM, GLOW, ACC, HI, OUT, FAR, GHOST] =
  ["BODY", "PLATE", "HORN", "MEM", "GLOW", "ACC", "HI", "OUT", "FAR", "GHOST"];
const SHADED = new Set([BODY, PLATE, HORN, MEM, FAR]);

/** material -> [light, base, dark] palette keys */
export function ramps(g) {
  return { ...D.ramps.RAMPS, [HORN]: D.ramps.HORN_RAMPS[g.horn_tone] };
}

export class Sprite {
  constructor(W, H) {
    this.W = W;
    this.H = H || W;
    this.px = new Map();       // "x,y" -> [material, part id]
    this.parts = new Map();    // part id -> [x0, y0, x1, y1, tag]
    this.eyes = new Set();     // pixels that blink
    this._pid = 0;
  }

  inb(x, y) { return x >= 0 && x < this.W && y >= 0 && y < this.H; }

  /** Paint a mask with a material, with an optional dark outline ring around it. */
  paint(mask, mat, outline = true, tag = "body") {
    const pts = [];
    for (const k of mask) { const p = parse(k); if (this.inb(p[0], p[1])) pts.push(p); }
    if (!pts.length) return;
    const inMask = new Set(pts.map((p) => key(p[0], p[1])));
    if (outline) {
      const ring = new Set();
      for (const [x, y] of pts) {
        for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
          const q = key(x + dx, y + dy);
          if (!inMask.has(q) && this.inb(x + dx, y + dy)) ring.add(q);
        }
      }
      for (const q of ring) this.px.set(q, [OUT, -1]);
    }
    this._pid += 1;
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    this.parts.set(this._pid, [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys), tag]);
    for (const k of inMask) this.px.set(k, [mat, this._pid]);
  }

  /** Unshaded bright pixels (eyes, runes, gems). Not outlined. */
  glow(mask, mat = GLOW) {
    for (const k of mask) { const [x, y] = parse(k); if (this.inb(x, y)) this.px.set(k, [mat, -2]); }
  }

  eyePixels(mask) {
    for (const k of mask) {
      const [x, y] = parse(k);
      if (this.inb(x, y)) { this.px.set(k, [GLOW, -2]); this.eyes.add(k); }
    }
  }

  _solid(x, y) {
    const v = this.px.get(key(x, y));
    return v !== undefined && v[0] !== OUT;
  }

  /** {"x,y": palette key}. Light from the top-left, shadow bottom-right and underneath. */
  shade(g) {
    const R = ramps(g);
    const out = new Map();
    for (const [k, [mat, pid]] of this.px) {
      const [x, y] = parse(k);
      if (SHADED.has(mat)) {
        const [L, M, Dk] = R[mat];
        const up = this._solid(x, y - 1), left = this._solid(x - 1, y);
        const down = this._solid(x, y + 1), right = this._solid(x + 1, y);
        const a = !up || !left;             // lit edge (top / left)
        const b = !down || !right;          // shadowed edge (bottom / right)
        if (mat === FAR) { out.set(k, M); continue; }
        const part = this.parts.get(pid);
        let h = 0, t = 0.5, u = 0.5;
        if (part) {
          const [x0, y0, x1, y1] = part;
          h = y1 - y0 + 1;
          const w = x1 - x0 + 1;
          t = (y - y0 + 0.5) / h;
          u = (x - x0 + 0.5) / w;
        }
        let c;
        if (a && !b) c = L;
        else if (b && !a) c = Dk;
        else if (h >= 5 && (t > 0.78 || (t > 0.62 && mod(x + y, 2) === 0))) c = Dk;   // underside, dithered
        else if (h >= 5 && t < 0.3 && u < 0.5 && !(a && b)) c = L;                    // soft highlight, top-left
        else c = M;
        out.set(k, c);
      } else if (mat === GHOST) {
        out.set(k, "ACC_D");
      } else {
        out.set(k, ["OUT", "GLOW", "ACC", "HI"].includes(mat) ? mat : "OUT");
      }
    }
    return out;
  }
}
