// Drawing a monster's pixel map onto a <canvas>. Shared by the pet screen (app.js) and the battle arena (battleui.js).
import { CANVAS } from "./art.js";

// The 64x64 drawing area is mostly empty for a small monster, so each stage shows a window cut from the
// bottom-centre of it (the sprite is drawn the same, we just crop the empty space and zoom in more).
export const VIEW = [40, 44, 54, 64];

const colourCache = new Map();
export function packColour(hex) {                         // "#rrggbb" -> little-endian RGBA for a Uint32Array
  let v = colourCache.get(hex);
  if (v === undefined) {
    v = ((255 << 24) | (parseInt(hex.slice(5, 7), 16) << 16) | (parseInt(hex.slice(3, 5), 16) << 8) | parseInt(hex.slice(1, 3), 16)) >>> 0;
    colourCache.set(hex, v);
  }
  return v;
}

const surfaces = new WeakMap();                           // canvas -> its reusable pixel buffer
function surface(c) {
  let s = surfaces.get(c);
  if (!s) {
    const ctx = c.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    const img = ctx.createImageData(CANVAS, CANVAS);
    s = { ctx, img, buf: new Uint32Array(img.data.buffer) };
    surfaces.set(c, s);
  }
  return s;
}

/** Paint `pixelMap` (a Map of "x,y" -> "#rrggbb") into canvas `c`, cropped to the window for `stage`.
 *  `onResize` runs when the window size changed (the caller then re-fits the CSS size). */
export function paintCanvas(c, pixelMap, stage, white = false, onResize = null) {
  const { ctx, img, buf } = surface(c);
  const V = VIEW[stage];
  buf.fill(0);
  for (const [k, col] of pixelMap) {
    const i = k.indexOf(",");
    const x = Number(k.slice(0, i)), y = Number(k.slice(i + 1));
    if (x >= 0 && x < CANVAS && y >= 0 && y < CANVAS) buf[y * CANVAS + x] = white ? 0xffffffff : packColour(col);
  }
  if (c.width !== V) {                                    // (re)size the visible window; this also clears it
    c.width = c.height = V;
    ctx.imageSmoothingEnabled = false;
    if (onResize) onResize();
  }
  ctx.putImageData(img, -((CANVAS - V) >> 1), -(CANVAS - V));
}
