// Battles: a line-by-line port of git_monster/battle.py (tests/parity.py checks both give the same fights).
// Pure logic: no page, no clock, no storage. The numbers all come from D.battle (= git_monster/battle_config.py).
import { D } from "./data.js";
import { makeGenome, makeName, titleFor } from "./genome.js";
import { seededRng, sha256Hex, pyRound, trunc } from "./pyrandom.js";
import { clamp } from "./rules.js";

export const STATS = ["hp", "atk", "def", "spd"];
const CODE_PREFIX = "GM1";
const cfg = () => D.battle;

// ---- what a monster is ---------------------------------------------------------------------------
export function elementOf(g) {
  const h = ((g.hue % 360) + 360) % 360;
  const B = cfg();
  for (const name of B.ELEMENTS) {
    const [lo, hi] = B.HUE_RANGES[name];
    if (lo < hi ? (h >= lo && h < hi) : (h >= lo || h < hi)) return name;
  }
  return B.ELEMENTS[0];
}

export function weights(g) {
  const B = cfg();
  let w = { hp: 1.0, atk: 1.0, def: 1.0, spd: 1.0 };
  for (const axis of Object.keys(B.TRAIT_WEIGHTS).sort()) {
    const d = B.TRAIT_WEIGHTS[axis][g[axis]];
    for (const stat of Object.keys(d)) w[stat] += d[stat];
  }
  for (const [key, stat, factor, centre] of B.PROPORTION_WEIGHTS) {
    let val = 1.0;
    for (const part of key.split("*")) val *= g[part];
    w[stat] += factor * (val - centre);
  }
  for (const k of STATS) w[k] = 1.0 + (w[k] - 1.0) * B.WEIGHT_SCALE;
  for (const k of STATS) w[k] = Math.max(B.WEIGHT_MIN, Math.min(B.WEIGHT_MAX, w[k]));
  const geo = Math.sqrt(Math.sqrt(w.hp * w.atk * w.def * w.spd));
  for (const k of STATS) w[k] = w[k] / geo;
  return w;
}

export function hasGlow(g) {
  return (g.horn_tone === "glow" && g.top !== "none") || g.top === "halo" || g.top === "antennae"
    || g.tail === "flame" || g.eye_style === "visor" || g.eye_n === 4;
}

export function moveCandidates(g) {
  const out = [];
  for (const [key, values, move] of cfg().MOVE_RULES) {
    const ok = key === "glow" ? hasGlow(g) : values.includes(g[key]);
    if (ok && !out.includes(move)) out.push(move);
  }
  return out;
}

export function movesFor(g, element) {
  const B = cfg();
  let names = moveCandidates(g);
  const rng = seededRng(g.seed, "moves");
  for (let i = names.length - 1; i > 0; i--) {
    const j = rng.randrange(i + 1);
    [names[i], names[j]] = [names[j], names[i]];
  }
  names = names.slice(0, B.MAX_MOVES);
  for (const extra of B.FALLBACK_MOVES) {
    if (names.length >= B.MIN_MOVES) break;
    if (!names.includes(extra)) names.push(extra);
  }
  return names.map((n) => {
    const m = B.MOVES[n];
    return { name: n, power: m.power, acc: m.acc, pierce: m.pierce || 0, drain: m.drain || 0, slow: m.slow || 0, element: m.element || element };
  });
}

export function careScore(hunger, cleanliness, happiness, recHappiness, pace) {
  const W = cfg().CARE_WEIGHTS;
  return W.happiness * happiness / 100 + W.cleanliness * cleanliness / 100 + W.fullness * (100 - hunger) / 100
    + W.recorded_happiness * recHappiness / 100 + W.pace * pace / 100;
}

export function makeFighter(snap) {
  const B = cfg();
  const g = makeGenome(snap.u);
  const element = elementOf(g);
  const care = careScore(snap.hu, snap.cl, snap.ha, snap.rh, snap.rp);
  const cm = B.CARE_MULT_MIN + (B.CARE_MULT_MAX - B.CARE_MULT_MIN) * care;
  const cmSpd = 1 + (cm - 1) * B.CARE_SPD_SHARE;
  const w = weights(g);
  const stats = {};
  for (const k of STATS) {
    const mult = k === "spd" ? cmSpd : cm;
    stats[k] = Math.max(1, pyRound(B.BASE[k] * w[k] * B.STAGE_MULT[String(snap.s)] * mult));
  }
  return { seed: snap.u, name: snap.n || makeName(snap.u), stage: snap.s, element, stats, moves: movesFor(g, element), care,
           title: titleFor(snap.u, snap.s, snap.rh / 100), genome: g };
}

// ---- snapshots and battle codes -------------------------------------------------------------------------
const cleanName = (n) => String(n || "").replace(/[\u0000-\u001f\u007f]/g, "").slice(0, 20);

export function snapshotOfState(state) {
  const stage = state.stage;
  const ev = stage > 0 && stage <= state.evolutions.length ? state.evolutions[stage - 1] : { happiness: 0.6, pace: 0.6 };
  const s = state.stats;
  return { v: 1, u: state.seed, n: cleanName(state.name), s: stage, hu: pyRound(s.hunger), cl: pyRound(s.cleanliness), ha: pyRound(s.happiness),
           rh: pyRound(ev.happiness * 100), rp: pyRound(ev.pace * 100) };
}

export function wildSnapshot(username, stage) {
  const B = cfg();
  const seed = username.trim().replace(/^@+/, "").toLowerCase().slice(0, 39);
  const W = B.WILD_STATS, R = B.WILD_RECORDED;
  return { v: 1, u: seed, n: makeName(seed), s: stage, hu: W.hunger, cl: W.cleanliness, ha: W.happiness, rh: R.happiness, rp: R.pace };
}

function snapJson(snap) {
  const o = {};
  for (const k of ["cl", "ha", "hu", "n", "rh", "rp", "s", "u", "v"]) o[k] = snap[k];     // sorted keys, compact: the same text as Python
  return JSON.stringify(o);
}
const checksum = (text) => sha256Hex("gm1|" + text).slice(0, 8);
const toB64Url = (text) => {
  let bin = "";
  for (const b of new TextEncoder().encode(text)) bin += String.fromCharCode(b);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
};
const fromB64Url = (b64) => {
  const std = b64.replace(/-/g, "+").replace(/_/g, "/");
  const bin = atob(std + "=".repeat((4 - (std.length % 4)) % 4));
  const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
  return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
};

/** GM1-<base64url of compact JSON>-<8 hex checksum>. The checksum only catches typos. It is NOT anti-cheat. */
export function encode(snap) {
  const text = snapJson(snap);
  return `${CODE_PREFIX}-${toB64Url(text)}-${checksum(text)}`;
}

export function findCode(text) {
  const m = /GM1-[A-Za-z0-9_-]+-[0-9a-f]{8}/.exec(text || "");
  return m ? m[0] : null;
}

export function decode(input) {
  const code = findCode(input);
  if (!code) throw new Error("That does not look like a battle code (it starts with GM1-).");
  const body = code.slice(CODE_PREFIX.length + 1);
  const cut = body.lastIndexOf("-");
  const b64 = body.slice(0, cut), chk = body.slice(cut + 1);
  let text, snap;
  try { text = fromB64Url(b64); snap = JSON.parse(text); } catch (e) { throw new Error("This battle code is damaged. Ask for it again."); }
  if (checksum(text) !== chk) throw new Error("The checksum does not match: the code was changed or cut short.");
  const isInt = (x) => Number.isInteger(x) && x >= 0 && x <= 100;
  const ok = snap && typeof snap === "object" && !Array.isArray(snap) && snap.v === 1 && typeof snap.u === "string"
    && snap.u.length >= 1 && snap.u.length <= 39 && typeof snap.n === "string" && snap.n.length <= 20 && [1, 2, 3].includes(snap.s)
    && ["hu", "cl", "ha", "rh", "rp"].every((k) => isInt(snap[k]));
  if (!ok) throw new Error("This battle code has values the game does not understand.");
  return snap;
}

// ---- the fight ------------------------------------------------------------------------------------------
export function typeMult(attackEl, defenderEl) {
  const B = cfg();
  if (B.BEATS[attackEl] === defenderEl) return B.SUPER_MULT;
  if (B.BEATS[defenderEl] === attackEl) return B.RESIST_MULT;
  return 1.0;
}
const effOf = (m) => (m > 1 ? 1 : (m < 1 ? -1 : 0));
const expected = (mv, t) => mv.power * mv.acc / 100 * typeMult(mv.element, t.element) / (1 - mv.pierce);

export function fight(fa, fb, rng) {
  const B = cfg();
  const F = { a: fa, b: fb };
  const hp = { a: fa.stats.hp, b: fb.stats.hp };
  const slow = { a: 1.0, b: 1.0 };
  const slowed = { a: false, b: false };
  const events = [];
  let rounds = 0;
  for (let rnd = 1; rnd <= B.MAX_ROUNDS; rnd++) {
    rounds = rnd;
    const sa = fa.stats.spd * slow.a, sb = fb.stats.spd * slow.b;
    let order;
    if (sa > sb) order = ["a", "b"];
    else if (sb > sa) order = ["b", "a"];
    else order = rng.random() < 0.5 ? ["a", "b"] : ["b", "a"];
    for (const who of order) {
      if (hp.a <= 0 || hp.b <= 0) break;
      const tgt = who === "a" ? "b" : "a";
      const f = F[who], t = F[tgt];
      const moves = f.moves;
      let mv;
      if (rng.random() < B.EXPLORE) {
        mv = moves[rng.randrange(moves.length)];
      } else {
        mv = moves[0];
        let best = expected(mv, t);
        for (const m of moves.slice(1)) { const e = expected(m, t); if (e > best) { best = e; mv = m; } }      // first best wins ties
      }
      const hit = rng.random() * 100 < mv.acc;
      let dmg = 0, crit = false, eff = 0, heal = 0, slowedNow = false;
      if (hit) {
        crit = rng.random() < B.CRIT_CHANCE;
        const v = rng.uniform(B.VARIANCE[0], B.VARIANCE[1]);
        const mult = typeMult(mv.element, t.element);
        eff = effOf(mult);
        dmg = trunc(mv.power * (f.stats.atk / (t.stats.def * (1 - mv.pierce))) * B.DAMAGE_K * mult * (crit ? B.CRIT_MULT : 1) * v);
        dmg = Math.max(1, dmg);
        dmg = Math.min(dmg, hp[tgt]);
        hp[tgt] -= dmg;
        if (mv.drain) {
          heal = Math.min(trunc(dmg * mv.drain), F[who].stats.hp - hp[who]);
          hp[who] += heal;
        }
        if (mv.slow && !slowed[tgt]) {
          slowed[tgt] = true;
          slow[tgt] = 1 - mv.slow;
          slowedNow = true;
        }
      }
      events.push({ round: rnd, by: who, to: tgt, move: mv.name, hit, dmg, crit, eff, heal, slow: slowedNow, hp_a: hp.a, hp_b: hp.b });
    }
    if (hp.a <= 0 || hp.b <= 0) break;
  }
  const timeout = hp.a > 0 && hp.b > 0;
  let winner;
  if (hp.a <= 0) winner = "b";
  else if (hp.b <= 0) winner = "a";
  else winner = hp.a / fa.stats.hp >= hp.b / fb.stats.hp ? "a" : "b";
  return { winner, rounds, timeout, events };
}

export const battleSeed = (ca, cb, nonce) => `${ca}~${cb}~${nonce}`;

export function battle(snapA, snapB, nonce = 0) {
  const ca = encode(snapA), cb = encode(snapB);
  const fa = makeFighter(snapA), fb = makeFighter(snapB);
  const res = fight(fa, fb, seededRng(battleSeed(ca, cb, nonce), "battle"));
  return Object.assign(res, { a: fa, b: fb, code_a: ca, code_b: cb, nonce });
}

// ---- what a result does to the pet -----------------------------------------------------------------------
export function applyResult(state, won) {
  const B = cfg();
  if (!state.battles) state.battles = { wins: 0, losses: 0 };
  const rec = state.battles, s = state.stats;
  const winsToday = state.day.battle_wins || 0;
  const out = { won, rewarded: false, joy: 0, xp: 0.0, wins_today: winsToday };
  if (won) {
    rec.wins += 1;
    if (winsToday < B.REWARDED_WINS_PER_DAY) {
      state.day.battle_wins = winsToday + 1;
      s.happiness = clamp(s.happiness + B.WIN_JOY);
      state.growth += B.WIN_XP;
      Object.assign(out, { rewarded: true, joy: B.WIN_JOY, xp: B.WIN_XP, wins_today: winsToday + 1 });
    }
  } else {
    rec.losses += 1;
    s.happiness = clamp(s.happiness - B.LOSS_SADNESS);
    out.joy = -B.LOSS_SADNESS;
  }
  return out;
}
