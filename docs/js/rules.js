// The game rules: decay, growth, feeding, cleaning and evolution. Port of git_monster/rules.py.
// The numbers all come from data.json (exported from git_monster/config.py).
//
// Times in the state are ISO strings like "2026-12-08T04:00:00Z", exactly like the CLI's state.json.
// Functions that need "now" take it as milliseconds since 1970 (Date.now()).
import { D } from "./data.js";
import { titleFor } from "./genome.js";

export const iso = (ms) => new Date(ms).toISOString().slice(0, 19) + "Z";
export const parseIso = (s) => Date.parse(s);
export const clamp = (x, lo = 0.0, hi = 100.0) => Math.max(lo, Math.min(hi, x));

/** Python round(x, 3): halves go to the even neighbour (matters only for values like 0.0625). */
export function round3(x) {
  const t = x * 16;
  if (Number.isInteger(t) && t % 2 !== 0) {                    // an exact tie in binary
    const n = Math.floor(x * 1000);
    return (n % 2 === 0 ? n : n + 1) / 1000;
  }
  return Number(x.toFixed(3));
}

export function newState(seed, name, nowMs, makeName) {
  const C = D.config;
  return {
    version: 1, seed, name: name || makeName(seed),
    born: iso(nowMs), last_tick: iso(nowMs),
    stats: { ...C.START_STATS },
    growth: 0.0,
    stage: 0,
    stage_stats: { hours: 0.0, hap_hours: 0.0, xp_start: 0.0 },
    day: { date: iso(nowMs).slice(0, 10), food: 0, scrub: 0, xp: 0.0 },
    totals: { commits: 0, feeds: 0, cleans: 0 },
    evolutions: [],
    log: [{ at: iso(nowMs), text: "An egg appeared!" }],
  };
}

/** The random title for a stage, e.g. 'Gloom Stalker' (the care during that stage tints the adjective). */
export function titleAt(state, stage) {
  const ev = stage > 0 && stage <= state.evolutions.length ? state.evolutions[stage - 1] : { happiness: 0.6 };
  return titleFor(state.seed, stage, ev.happiness);
}
export const titleOf = (state) => titleAt(state, state.stage);

export function addLog(state, nowMs, text) {
  state.log.push({ at: iso(nowMs), text });
  if (state.log.length > 30) state.log.splice(0, state.log.length - 30);   // keep the last 30
}

// ---- Time passing ----
function decay(state, hours) {
  const C = D.config, s = state.stats;
  s.hunger = clamp(s.hunger + C.HUNGER_PER_HOUR * hours);
  s.cleanliness = clamp(s.cleanliness - C.DIRT_PER_HOUR * hours);
  // Happiness slowly relaxes toward "how well cared for it is right now".
  const target = 0.5 * (100 - s.hunger) + 0.5 * s.cleanliness;
  const k = 1 - Math.exp(-hours / C.HAPPY_TAU_HOURS);
  s.happiness = clamp(s.happiness + (target - s.happiness) * k);
}

function grow(state, hours) {
  const C = D.config, s = state.stats;
  let rate = C.GROWTH_PER_HOUR;
  if (s.hunger > C.GROWTH_HUNGER_LIMIT || s.cleanliness < C.GROWTH_DIRT_LIMIT) rate *= C.GROWTH_NEGLECT_FACTOR;
  rate *= 0.5 + s.happiness / 100;
  state.growth += rate * hours;
  const st = state.stage_stats;
  st.hours += hours;
  st.hap_hours += s.happiness * hours;
}

export const isScrub = (subject) => {
  const low = subject.toLowerCase();
  return D.config.SCRUB_WORDS.some((w) => low.includes(w));
};

/** One commit = food, a little joy, a little growth (and a scrub if it's a tidy commit). */
export function applyCommit(state, subject) {
  const C = D.config, s = state.stats, day = state.day;
  state.totals.commits += 1;
  const food = Math.min(C.COMMIT_FOOD, C.COMMIT_FOOD_DAILY_CAP - day.food);
  if (food > 0) {
    s.hunger = clamp(s.hunger - food);
    s.happiness = clamp(s.happiness + C.COMMIT_JOY);
    day.food += food;
  }
  const xp = Math.min(C.COMMIT_XP, C.COMMIT_XP_DAILY_CAP - day.xp);
  if (xp > 0) { state.growth += xp; day.xp += xp; }
  if (isScrub(subject)) {
    const scrub = Math.min(C.SCRUB_AMOUNT, C.SCRUB_DAILY_CAP - day.scrub);
    if (scrub > 0) { s.cleanliness = clamp(s.cleanliness + scrub); day.scrub += scrub; }
  }
}

/** Move the monster forward from state.last_tick to nowMs, in 6-hour steps.
 *  commits = [[ms, subject], ...] made in that window. Returns a list of event strings. */
export function tick(state, commits, nowMs) {
  const C = D.config;
  let t = parseIso(state.last_tick);
  if (nowMs <= t) return [];
  commits = [...commits].sort((a, b) => a[0] - b[0]);
  let events = [];
  while (t < nowMs) {
    const t2 = Math.min(nowMs, t + C.STEP_HOURS * 3600000);
    const hours = ((t2 - t) / 1000) / 3600;
    const date = iso(t2).slice(0, 10);
    if (state.day.date !== date) state.day = { date, food: 0, scrub: 0, xp: 0.0 };   // new day -> reset the daily caps
    decay(state, hours);
    for (const [ts, subject] of commits) if (t < ts && ts <= t2) applyCommit(state, subject);
    grow(state, hours);
    events = events.concat(maybeEvolve(state, t2));
    t = t2;
  }
  state.last_tick = iso(nowMs);
  return events;
}

// ---- Evolution ----
/** Average happiness (0..1) and growth pace (0..1) for the current stage. */
export function stageReport(state) {
  const st = state.stage_stats, s = state.stats;
  let happy, pace;
  if (st.hours > 0) {
    happy = st.hap_hours / st.hours / 100;
    pace = (state.growth - st.xp_start) / st.hours / D.config.PACE_REFERENCE;
  } else {
    happy = s.happiness / 100; pace = 0.5;
  }
  return [clamp(happy, 0, 1), clamp(pace, 0, 1)];
}

const pct = (x) => `${Math.round(x * 100)}%`;

export function maybeEvolve(state, nowMs) {
  const C = D.config;
  const events = [];
  while (state.stage < C.STAGES.length - 1 && state.growth >= C.GROWTH_AT[state.stage + 1]) {
    const [happy, pace] = stageReport(state);
    state.stage += 1;
    state.stage_stats = { hours: 0.0, hap_hours: 0.0, xp_start: state.growth };
    state.evolutions.push({ at: iso(nowMs), stage: C.STAGES[state.stage], happiness: round3(happy), pace: round3(pace) });
    const text = `Evolved into a ${C.STAGES[state.stage]}: ${titleOf(state)}! (care while growing: happiness ${pct(happy)}, pace ${pct(pace)})`;
    addLog(state, nowMs, text);
    events.push(text);
  }
  return events;
}

// ---- Player actions ----
export function feed(state, nowMs) {
  const C = D.config, s = state.stats;
  if (s.hunger < C.FEED_MIN_HUNGER) return "Not hungry right now. (Feed me later!)";
  s.hunger = clamp(s.hunger - C.FEED_AMOUNT);
  s.cleanliness = clamp(s.cleanliness - C.FEED_MESS);
  s.happiness = clamp(s.happiness + C.FEED_JOY);
  state.totals.feeds += 1;
  const msg = "Nom nom nom! Fed.";
  addLog(state, nowMs, msg);
  return msg;
}

export function clean(state, nowMs) {
  const C = D.config, s = state.stats;
  if (s.cleanliness >= C.CLEAN_MAX_DIRT) return "Already sparkling. No bath needed.";
  s.cleanliness = clamp(s.cleanliness + C.CLEAN_AMOUNT);
  s.happiness = clamp(s.happiness + C.CLEAN_JOY);
  state.totals.cleans += 1;
  const msg = "Splish splash! Squeaky clean.";
  addLog(state, nowMs, msg);
  return msg;
}

/** Summarise the stats into flags the artwork uses. */
export function mood(state) {
  const s = state.stats;
  return { happy: s.happiness >= 70, sad: s.happiness < 35, hungry: s.hunger >= 70, dirty: s.cleanliness <= 35 };
}
