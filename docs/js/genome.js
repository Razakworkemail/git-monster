// The monster's DNA: everything about its look that comes from the SEED. Port of git_monster/genome.py.
//
// There are no hand-designed monsters. The seed (a GitHub username) rolls a long list of independent
// traits and creature.js assembles whatever comes out. The ORDER of the random calls below matters:
// it is the same order as in Python, which is what makes both versions give the same monster.
import { D } from "./data.js";
import { mod, pyRound, seededRng } from "./pyrandom.js";

// Python's colorsys.hls_to_rgb, copied.
const ONE_THIRD = 1.0 / 3.0, ONE_SIXTH = 1.0 / 6.0, TWO_THIRD = 2.0 / 3.0;
function hlsV(m1, m2, hue) {
  hue = mod(hue, 1.0);
  if (hue < ONE_SIXTH) return m1 + (m2 - m1) * hue * 6.0;
  if (hue < 0.5) return m2;
  if (hue < TWO_THIRD) return m1 + (m2 - m1) * (TWO_THIRD - hue) * 6.0;
  return m1;
}
function hlsToRgb(h, l, s) {
  if (s === 0.0) return [l, l, l];
  const m2 = l <= 0.5 ? l * (1.0 + s) : l + s - (l * s);
  const m1 = 2.0 * l - m2;
  return [hlsV(m1, m2, h + ONE_THIRD), hlsV(m1, m2, h), hlsV(m1, m2, h - ONE_THIRD)];
}
const hex2 = (v) => v.toString(16).padStart(2, "0");

export function hlsHex(h, l, s) {
  const [r, g, b] = hlsToRgb(mod(h, 360) / 360, Math.max(0, Math.min(1, l)), Math.max(0, Math.min(1, s)));
  return "#" + hex2(pyRound(r * 255)) + hex2(pyRound(g * 255)) + hex2(pyRound(b * 255));
}

export function makeName(seed) {
  const rng = seededRng(seed, "monster-name");
  const N = D.names;
  return rng.choice(N.N_START) + rng.choice(N.N_MID) + rng.choice(N.N_END);
}

/** 'Gloom Stalker', 'Radiant Sovereign'... random from the seed + stage, tinted by care. */
export function titleFor(seed, stage, happiness = 0.6) {
  if (stage <= 0) return "Runic Egg";
  const band = happiness >= 0.65 ? "high" : (happiness >= 0.4 ? "mid" : "low");
  const rng = seededRng(seed, `title${stage}`);
  const adj = rng.choice(D.names.T_ADJ[band]);
  const noun = rng.choice(D.names.T_NOUN[String(stage)]);
  return `${adj} ${noun}`;
}

/** Roll every axis for a seed. Pure function: same seed, same result. */
export function makeGenome(seed) {
  const r = seededRng(seed, "genome");
  const P = D.pools;
  const hue = r.random() * 360;
  const harmony = r.choice(P.HARMONIES);
  // (Python builds this dict eagerly, so ALL five choices consume random numbers. Same here.)
  const offs = { analogous: r.choice([-45, 45, 60]), complement: 180 + r.choice([-15, 0, 15]),
                 triad: r.choice([120, 240]), split: r.choice([150, 210]), mono: r.choice([-20, 20]) };
  const off = offs[harmony];
  const g = {};
  g.seed = seed;
  g.name = makeName(seed);
  // --- colour ---
  g.hue = hue; g.harmony = harmony; g.accent_hue = mod(hue + off, 360);
  g.glow_hue = mod(hue + r.choice([off, off + 60, 180, 90, 270]), 360);
  g.sat = r.uniform(0.38, 0.72); g.light = r.uniform(-0.04, 0.05);
  g.horn_tone = r.choice(P.HORN_TONES);
  // --- body ---
  g.torso = r.choice(P.TORSOS); g.torso_h = r.uniform(0.9, 1.3); g.torso_w = r.uniform(0.82, 1.18);
  g.head = r.choice(P.HEADS); g.head_s = r.uniform(0.8, 1.1); g.head_ar = r.uniform(0.9, 1.25);
  g.neck = r.choice([0.15, 0.25, 0.35]);
  // --- face ---
  g.eye_n = r.choice(P.EYE_COUNTS); g.eye_style = r.choice(P.EYE_STYLES); g.eye_s = r.uniform(0.9, 1.15);
  g.brow = r.choice([true, true, false]); g.mouth = r.choice(P.MOUTHS); g.nostrils = r.choice([true, false]);
  // --- extras ---
  g.top = r.choice(P.TOPS); g.top_s = r.uniform(0.8, 1.3); g.side = r.choice(P.SIDES);
  g.arms = r.choice(P.ARMS); g.arm_s = r.uniform(0.85, 1.25); g.arm_pose = r.uniform(0.2, 1.0);
  g.legs = r.choice(P.LEGS); g.leg_s = r.uniform(0.9, 1.35);
  g.wings = r.choice(P.WINGS); g.wing_s = r.uniform(0.8, 1.15); g.wing_tilt = r.uniform(0.5, 1.1);
  g.tail = r.choice(P.TAILS); g.tail_side = r.choice([-1, 1]); g.tail_s = r.uniform(0.8, 1.2);
  g.armour = r.choice(P.ARMOURS); g.marking = r.choice(P.MARKINGS);
  g.fx = r.choice(P.FX);
  g.egg_runes = [];
  const nGlyphs = r.choice([2, 3, 3, 4]);
  for (let i = 0; i < nGlyphs; i++) {
    const glyph = [];
    const nPts = r.choice([3, 4, 5]);
    for (let j = 0; j < nPts; j++) glyph.push([r.uniform(-1, 1), r.uniform(-1, 1)]);
    g.egg_runes.push(glyph);
  }
  return g;
}

/** The monster's colours. Care pushes them: neglect (`dull` 0..1) = washed-out and dark, `shine` = vivid and bright. */
export function palette(g, dull = 0.0, shine = 0.0) {
  const h = g.hue, ah = g.accent_hue, gh = g.glow_hue;
  const s = g.sat * (1 - 0.6 * dull) * (1 + 0.18 * shine);
  const dl = g.light - 0.05 * dull + 0.04 * shine;
  const sa = 0.8 - 0.35 * dull;
  return {
    OUT: hlsHex(h + 12, 0.07, 0.40),
    B_D: hlsHex(h - 16, 0.24 + dl, s * 0.9),
    B_M: hlsHex(h, 0.40 + dl, s),
    B_L: hlsHex(h + 16, 0.62 + dl, s * 1.05),
    ACC: hlsHex(ah, 0.74 + dl, sa),
    ACC_D: hlsHex(ah, 0.42 + dl, sa * 0.8),
    GLOW: hlsHex(gh, 0.58 + 0.04 * shine - 0.06 * dull, 1.0 - 0.3 * dull),
    HI: hlsHex(gh, 0.93, 0.9),
  };
}
