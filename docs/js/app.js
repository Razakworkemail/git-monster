// The git-monster web game: screens, buttons, animation and saving. Plain JavaScript, no frameworks.
//
// Where things live:
//   data.js / ../data.json   shared numbers + trait tables (exported from the Python package)
//   pyrandom.js              same random numbers as Python (so the same name = the same monster)
//   genome.js, creature.js, face.js, sprite.js, shapes.js, effects.js, art.js   the monster generator
//   battle.js, battleui.js   battles: stats, moves, codes, the fight (logic) and the arena (screen)
//   draw.js                  paints a monster's pixels onto a canvas
//   rules.js                 hunger, cleanliness, happiness, growth, evolution (same rules as the CLI)
//   github.js                "Feed with my commits" (GitHub's public API)
//   app.js                   this file: wires it all to the page
import { D, setData } from "./data.js";
import { compose } from "./art.js";
import { paintCanvas } from "./draw.js";
import * as battleUi from "./battleui.js";
import { findCode } from "./battle.js";
import { makeName, titleFor } from "./genome.js";
import * as rules from "./rules.js";
import { fetchCommits, looksLikeGitHubUser, FIRST_LOOKBACK_H } from "./github.js";

const $ = (id) => document.getElementById(id);
const REDUCED = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const sleep = (ms) => new Promise((r) => setTimeout(r, REDUCED ? ms / 4 : ms));
const STAGE_NAMES = ["Egg", "Baby", "Teen", "Adult"];

// ------------------------------------------------------------------ saving (localStorage, with a memory fallback)
const PREFIX = "git-monster:v1:";
const LAST_KEY = "git-monster:last";
const memory = new Map();
function storeGet(k) { try { return localStorage.getItem(k); } catch (e) { return memory.has(k) ? memory.get(k) : null; } }
function storeSet(k, v) { try { localStorage.setItem(k, v); } catch (e) { memory.set(k, v); } }
function storeDel(k) { try { localStorage.removeItem(k); } catch (e) { memory.delete(k); } }
function storeKeys() {
  try { return Object.keys(localStorage); } catch (e) { return [...memory.keys()]; }
}
function loadState(seed) {
  const raw = storeGet(PREFIX + seed);
  if (!raw) return null;
  try { const s = JSON.parse(raw); return s && s.seed === seed && s.stats ? s : null; } catch (e) { return null; }
}
const saveState = () => { if (state) storeSet(PREFIX + state.seed, JSON.stringify(state)); };
const savedSeeds = () => storeKeys().filter((k) => k.startsWith(PREFIX)).map((k) => k.slice(PREFIX.length)).sort();

// ------------------------------------------------------------------ state
let state = null;            // the monster being played (same fields as the CLI's state.json, plus .web)
let busy = false;            // an animation sequence is running
let frozen = false;          // the idle loop pauses while a sequence draws by itself
let frameN = 0;
let preview = null;          // {seed, name, stage}
const now = () => Date.now() + (state && state.web ? state.web.offset : 0);   // "monster time" (real time + any DEMO skip)

function normalizeSeed(text) {
  let s = String(text || "").replace(/[\u0000-\u001f]/g, "").trim();
  s = s.replace(/^https?:\/\/github\.com\//i, "").replace(/^@/, "").replace(/[/?#].*$/, "");
  return s.toLowerCase().slice(0, 39);
}

function newMonster(seed, name) {
  const t = Date.now();
  const st = rules.newState(seed, name, t, makeName);
  // The browser version hatches straight away: the egg gets its growth up front (the CLI keeps it as an egg for a while).
  st.growth = D.config.GROWTH_AT[1];
  rules.maybeEvolve(st, t);
  st.log = [{ at: rules.iso(t), text: "An egg appeared!" }, { at: rules.iso(t), text: `Hatched into a baby: ${rules.titleOf(st)}!` }];
  st.web = { offset: 0, last_sync: null, created: t };
  return st;
}

// ------------------------------------------------------------------ drawing
const paint = (canvasId, pixelMap, stage, white = false) => paintCanvas($(canvasId), pixelMap, stage, white, fit);
const draw = (st, frame, white = false) => paint("sprite", compose(st, frame).canvas, st.stage, white);

function fit() {                                   // whole-number zoom keeps the pixels crisp
  const screen = $(preview && !state ? "pscreen" : "screen");
  const avail = Math.max(192, Math.min(screen.parentElement.clientWidth || 360, 460) - 24);
  for (const id of ["sprite", "psprite", "hsprite"]) {
    const c = $(id);
    const V = c.width;
    const scale = Math.max(3, Math.min(id === "hsprite" ? 6 : 9, Math.floor(avail / V)));
    c.style.width = c.style.height = `${V * scale}px`;
    c.dataset.scale = String(scale);
  }
  const sc = Number($("sprite").dataset.scale), V = $("sprite").width;
  const fx = $("fx");
  fx.width = fx.height = V * sc;
  fx.style.width = fx.style.height = `${V * sc}px`;
  fx.dataset.scale = String(sc);
}

// small pixel particle bursts on the overlay canvas
let particles = [], fxRunning = false;
function burst(kind) {
  const scale = Number($("fx").dataset.scale || 5);
  const W = $("fx").width, cx = W / 2, cy = W * 0.62;
  const rainbow = ["#ff4fd8", "#00e5ff", "#7cff6b", "#ffb84d", "#ffffff", "#ffe14d"];
  const add = (p) => particles.push({ life: 1, decay: 0.012 + Math.random() * 0.012, size: scale * (Math.random() < 0.3 ? 2 : 1), ...p });
  if (kind === "feed") {
    for (let i = 0; i < 16; i++) add({ x: cx + (Math.random() - 0.5) * W * 0.3, y: W * 0.12 + Math.random() * 10, vx: (Math.random() - 0.5) * 0.6, vy: 1.2 + Math.random() * 1.2,
      g: 0.05, c: ["#ffb84d", "#ff8a3d", "#ffe14d", "#ff5d73"][i % 4] });
  } else if (kind === "clean") {
    for (let i = 0; i < 26; i++) add({ x: cx + (Math.random() - 0.5) * W * 0.6, y: W * 0.9 - Math.random() * W * 0.2, vx: (Math.random() - 0.5) * 0.5, vy: -(0.8 + Math.random() * 1.4),
      g: -0.005, c: ["#8fd3ff", "#ffffff", "#00e5ff"][i % 3], decay: 0.008 + Math.random() * 0.01 });
  } else {
    for (let i = 0; i < 80; i++) {
      const a = Math.random() * Math.PI * 2, sp = 1 + Math.random() * 3.6;
      add({ x: cx, y: cy, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, g: 0.03, c: rainbow[i % rainbow.length], decay: 0.008 + Math.random() * 0.01 });
    }
  }
  if (!fxRunning) { fxRunning = true; requestAnimationFrame(stepFx); }
}
function stepFx() {
  const c = $("fx"), ctx = c.getContext("2d");
  const scale = Number(c.dataset.scale || 5);
  ctx.clearRect(0, 0, c.width, c.height);
  particles = particles.filter((p) => p.life > 0);
  for (const p of particles) {
    p.x += p.vx; p.y += p.vy; p.vy += p.g; p.life -= p.decay;
    ctx.globalAlpha = Math.max(0, Math.min(1, p.life * 1.4));
    ctx.fillStyle = p.c;
    ctx.fillRect(Math.round(p.x / scale) * scale, Math.round(p.y / scale) * scale, p.size, p.size);   // snap to the pixel grid
  }
  ctx.globalAlpha = 1;
  if (particles.length) requestAnimationFrame(stepFx); else { fxRunning = false; ctx.clearRect(0, 0, c.width, c.height); }
}

function restartClass(el, cls, ms) {
  el.classList.remove(cls);
  void el.offsetWidth;                       // restart the CSS animation
  el.classList.add(cls);
  setTimeout(() => el.classList.remove(cls), ms);
}
function showBanner(text) {
  const b = $("banner");
  b.textContent = text;
  b.hidden = false;
  b.style.animation = "none"; void b.offsetWidth; b.style.animation = "";
  setTimeout(() => { b.hidden = true; }, 3000);
}
function popText(text, cls = "") {
  const p = $("pop");
  p.textContent = text;
  p.className = "pop " + cls;
  p.hidden = false;
  p.style.animation = "none"; void p.offsetWidth; p.style.animation = "";
  setTimeout(() => { p.hidden = true; }, 1600);
}
const setMsg = (t) => { $("msg").textContent = t; };

// ------------------------------------------------------------------ screens
function show(view) {
  for (const id of ["hatch-view", "play-view", "battle-view", "preview-view"]) $(id).hidden = id !== view;
  fit();
}

function showHatch(prefill = "") {
  state = null; preview = null;
  show("hatch-view");
  $("in-user").value = prefill;
  drawHatchEgg();
  const seeds = savedSeeds();
  $("saved-list").hidden = !seeds.length;
  const holder = $("saved-chips");
  holder.textContent = "";
  for (const s of seeds) {
    const b = document.createElement("button");
    b.type = "button"; b.className = "chip"; b.textContent = s;
    b.addEventListener("click", () => { openSaved(s); });
    holder.appendChild(b);
  }
  history.replaceState(null, "", location.pathname);
  document.title = "git-monster: hatch a pixel monster from your GitHub username";
}

function shareUrl() {
  const u = new URL(location.href);
  u.search = ""; u.hash = "";
  u.searchParams.set("u", state.seed);
  u.searchParams.set("name", state.name);
  return u.toString();
}

function openPlay(st) {
  state = st; preview = null;
  show("play-view");
  storeSet(LAST_KEY, st.seed);
  history.replaceState(null, "", shareUrl().replace(location.origin, ""));
  document.title = `${st.name} | git-monster`;
  $("share-box").hidden = true;
  setMsg("");
  updateUI();
  draw(state, frameN);
}

function openSaved(seed) {
  const st = loadState(seed);
  if (!st) return false;
  catchUp(st);
  openPlay(st);
  setMsg(`Welcome back! ${st.name} missed you.`);
  afterOpen();
  return true;
}

// ------------------------------------------------------------------ battles
/** A ?b= challenge link was waiting: open the arena as soon as there is a monster to fight with. */
function afterOpen() {
  const code = battleUi.takePending();
  if (code) battleUi.openBattle({ code });
}

/** Back from the arena: show the pet again (and play the evolution if the fight's growth bonus caused one). */
async function leaveBattle(before) {
  openPlay(state);
  setMsg("");
  if (before && state.stage > before.stage) await playEvolution(before);
  updateUI();
}

// ------------------------------------------------------------------ the monster panel
function fmtDuration(ms) {
  const h = Math.max(0, Math.floor(ms / 3600000));
  const d = Math.floor(h / 24);
  return d ? `${d}d ${h % 24}h` : `${h}h`;
}
function fmtWhen(iso) {
  return new Date(iso).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}
const setBar = (id, pct) => { $(id).style.width = `${Math.max(0, Math.min(100, pct))}%`; };

function updateUI() {
  if (!state) return;
  const C = D.config, s = state.stats;
  $("mon-name").textContent = state.name;
  $("mon-title").textContent = `${rules.titleOf(state)} \u00b7 ${STAGE_NAMES[state.stage]}`;
  const t = state.totals;
  $("mon-meta").textContent = `Age ${fmtDuration(now() - rules.parseIso(state.born))} \u00b7 seed: ${state.seed} \u00b7 ${t.feeds} feeds \u00b7 ${t.cleans} cleans \u00b7 ${t.commits} commits`;
  setBar("bar-hunger", s.hunger); $("val-hunger").textContent = String(Math.round(s.hunger));
  setBar("bar-clean", s.cleanliness); $("val-clean").textContent = String(Math.round(s.cleanliness));
  setBar("bar-happy", s.happiness); $("val-happy").textContent = String(Math.round(s.happiness));
  if (state.stage < 3) {
    const lo = C.GROWTH_AT[state.stage], hi = C.GROWTH_AT[state.stage + 1];
    setBar("bar-growth", (state.growth - lo) / (hi - lo) * 100);
    $("val-growth").textContent = `${state.growth.toFixed(1)}/${hi}`;
  } else {
    setBar("bar-growth", 100); $("val-growth").textContent = "grown";
  }
  const md = rules.mood(state);
  const needs = [];
  if (md.hungry) needs.push("hungry (press Feed)");
  if (md.dirty) needs.push("dirty (press Clean)");
  if (md.sad) needs.push("sad");
  $("needs").textContent = needs.length ? `${state.name} is ${needs.join(" and ")}!` : (md.happy ? `${state.name} is happy and glowing.` : "");
  const off = state.web.offset;
  $("demo-badge").hidden = off < 60000;
  if (off >= 60000) $("demo-badge").textContent = `DEMO: pretend clock is ${fmtDuration(off)} ahead of real time`;
  const ol = $("log");
  ol.textContent = "";
  for (const e of state.log.slice(-8).reverse()) {
    const li = document.createElement("li");
    const tm = document.createElement("time");
    tm.textContent = fmtWhen(e.at);
    li.append(tm, document.createTextNode(e.text));
    ol.appendChild(li);
  }
  $("cli-seed").textContent = state.seed;
}

// ------------------------------------------------------------------ time passing
function catchUp(st) {
  const prev = state;
  state = st;
  try { rules.tick(st, [], now()); } finally { state = prev; }
}

/** Run `fn`, and if the monster evolved because of it, play the evolution moment. */
async function withEvolution(fn) {
  const before = JSON.parse(JSON.stringify(state));
  const result = fn();
  saveState();
  if (state.stage > before.stage) await playEvolution(before);
  updateUI();
  return result;
}

function liveTick() {
  if (!state || busy) return;
  withEvolution(() => rules.tick(state, [], now()));
}

async function playEvolution(old) {
  busy = true; frozen = true;
  try {
    const flips = REDUCED ? 2 : 10;
    for (let i = 0; i < flips; i++) {                        // white silhouettes flicker old <-> new
      draw(i % 2 ? state : old, 0, true);
      await sleep(80 + i * 14);
    }
    const screen = $("screen");
    restartClass(screen, "flash", 900);
    burst("evolve");
    draw(state, 0);
    restartClass($("sprite"), "bounce", 600);
    showBanner(`\u2728 Evolved! ${rules.titleOf(state)} \u2728`);
    setMsg(`${state.name} evolved into a ${STAGE_NAMES[state.stage].toLowerCase()}: ${rules.titleOf(state)}!`);
    await sleep(900);
  } finally { busy = false; frozen = false; }
}

async function playHatch(st) {
  busy = true; frozen = true;
  const sprite = $("sprite");
  const egg = (frac) => ({ seed: st.seed, stage: 0, growth: frac * D.config.GROWTH_AT[1], stats: { ...D.config.START_STATS }, evolutions: [] });
  try {
    $("mon-title").textContent = "Runic Egg";
    setMsg("Something is moving inside the egg...");
    sprite.classList.add("wobble");
    for (let i = 0; i < 5; i++) { draw(egg(0.2), i % 2); await sleep(300); }
    sprite.classList.replace("wobble", "shake");
    setMsg("It is cracking!");
    for (let i = 0; i < 5; i++) { draw(egg(0.7), i % 2); await sleep(240); }
    sprite.classList.remove("shake");
    for (let i = 0; i < (REDUCED ? 2 : 6); i++) { draw(i % 2 ? st : egg(0.7), 0, true); await sleep(110); }
    restartClass($("screen"), "flash", 900);
    burst("evolve");
    draw(st, 0);
    restartClass(sprite, "bounce", 600);
    showBanner("\u2728 It hatched! \u2728");
    setMsg(`${st.name} hatched: ${rules.titleOf(st)}.`);
    await sleep(700);
  } finally {
    sprite.classList.remove("wobble", "shake");
    busy = false; frozen = false;
  }
  updateUI();
}

// ------------------------------------------------------------------ buttons
async function doFeed() {
  if (busy || !state) return;
  const before = state.totals.feeds;
  let msg;
  await withEvolution(() => { rules.tick(state, [], now()); msg = rules.feed(state, now()); });
  if (state.totals.feeds > before) {
    setMsg(`${msg} Eating is messy: it got a little dirtier.`);
    popText("Nom nom nom!");
    burst("feed");
    restartClass($("sprite"), "bounce", 600);
  } else {
    setMsg(msg);
  }
  saveState(); updateUI();
}

async function doClean() {
  if (busy || !state) return;
  const before = state.totals.cleans;
  let msg;
  await withEvolution(() => { rules.tick(state, [], now()); msg = rules.clean(state, now()); });
  if (state.totals.cleans > before) {
    setMsg(msg);
    popText("Splish splash!", "clean");
    burst("clean");
    restartClass($("sprite"), "bounce", 600);
  } else {
    setMsg(msg);
  }
  saveState(); updateUI();
}

let lastSyncClick = 0;
async function doCommits() {
  if (busy || !state) return;
  if (!looksLikeGitHubUser(state.seed)) { setMsg(`"${state.seed}" is not a GitHub username, so there are no commits to read. (Any word still makes a monster!)`); return; }
  if (Date.now() - lastSyncClick < 20000) { setMsg("Easy there: GitHub only allows 60 requests an hour. Wait a few seconds."); return; }
  lastSyncClick = Date.now();
  const btn = $("btn-commits");
  btn.disabled = true;
  setMsg("Asking GitHub for your latest public pushes...");
  try {
    const since = state.web.last_sync || (Date.now() - FIRST_LOOKBACK_H * 3600000);
    const res = await fetchCommits(state.seed, since);
    let tidy = 0;
    await withEvolution(() => {
      rules.tick(state, [], now());
      for (const [, subject] of res.commits) { rules.applyCommit(state, subject); if (rules.isScrub(subject)) tidy += 1; }
      rules.maybeEvolve(state, now());
      if (res.commits.length) rules.addLog(state, now(), `Fed with ${res.commits.length} commit${res.commits.length === 1 ? "" : "s"} from GitHub.`);
    });
    const newest = res.commits.length ? Math.max(...res.commits.map((c) => c[0])) : 0;
    state.web.last_sync = res.pushes ? Math.max(newest, since) : Math.max(since, Date.now() - 6 * 60000);   // (GitHub shows new pushes after a few minutes)
    saveState();
    if (res.commits.length) {
      const exact = res.looked ? "" : " (counted one per push: GitHub does not list commits in the push list)";
      setMsg(`Fed with ${res.commits.length} commit${res.commits.length === 1 ? "" : "s"} from ${res.pushes} push${res.pushes === 1 ? "" : "es"}.` +
        (tidy ? ` ${tidy} tidy one${tidy === 1 ? "" : "s"} (fix, test, docs...) scrubbed it clean.` : "") + exact);
      popText("Yum, commits!");
      burst("feed");
      restartClass($("sprite"), "bounce", 600);
    } else {
      const since24 = state.web.last_sync && since === state.web.last_sync;
      setMsg(since24 ? "No new public pushes since last time. Push some code and try again (GitHub can take a few minutes to show them)."
        : `No public pushes in the last ${FIRST_LOOKBACK_H} hours.`);
    }
    if (res.remaining !== null && Number(res.remaining) < 10) setMsg($("msg").textContent + ` (GitHub requests left this hour: ${res.remaining})`);
  } catch (e) {
    setMsg(e && e.kind ? e.message : "Something went wrong talking to GitHub. Nothing was lost; try again later.");
  } finally {
    btn.disabled = false;
    updateUI();
  }
}

async function shareLink() {
  if (!state) return;
  const url = shareUrl();
  $("share-box").hidden = false;
  const input = $("share-url");
  input.value = url;
  input.focus(); input.select();
  let copied = false;
  try { await navigator.clipboard.writeText(url); copied = true; } catch (e) { /* the box above lets them copy by hand */ }
  setMsg(copied ? "Link copied! Anyone who opens it sees a preview of this monster." : "Select the link above and copy it.");
}

function downloadCard() {
  if (!state) return;
  const c = document.createElement("canvas");
  c.width = 560; c.height = 300;
  const x = c.getContext("2d");
  const g = x.createLinearGradient(0, 0, 0, 300);
  g.addColorStop(0, "#1e1c47"); g.addColorStop(1, "#12113a");
  x.fillStyle = g; x.fillRect(0, 0, 560, 300);
  x.strokeStyle = "#00e5ff"; x.lineWidth = 3; x.strokeRect(6, 6, 548, 288);
  x.fillStyle = "#2a2852"; x.fillRect(22, 22, 256, 256);
  x.strokeStyle = "#ff4fd8"; x.lineWidth = 2; x.strokeRect(22, 22, 256, 256);
  for (const [k, col] of compose(state, 0).canvas) {
    const [px, py] = k.split(",").map(Number);
    if (px < 0 || px > 63 || py < 0 || py > 63) continue;
    x.fillStyle = col; x.fillRect(22 + px * 4, 22 + py * 4, 4, 4);
  }
  const mono = 'ui-monospace, Menlo, Consolas, "Courier New", monospace';
  x.fillStyle = "#ffffff"; x.font = `bold 26px ${mono}`; x.fillText(state.name.slice(0, 18), 300, 54);
  x.fillStyle = "#7cff6b"; x.font = `bold 15px ${mono}`; x.fillText(rules.titleOf(state), 300, 80);
  x.fillStyle = "#a3a1d6"; x.font = `13px ${mono}`; x.fillText(`${STAGE_NAMES[state.stage]} \u00b7 seed ${state.seed.slice(0, 20)}`, 300, 100);
  const s = state.stats;
  const bars = [["Hunger", s.hunger, "#ffb84d"], ["Clean", s.cleanliness, "#00e5ff"], ["Happy", s.happiness, "#ff4fd8"]];
  bars.forEach(([label, v, col], i) => {
    const y = 128 + i * 32;
    x.fillStyle = "#a3a1d6"; x.font = `13px ${mono}`; x.fillText(label, 300, y + 12);
    x.fillStyle = "#0f0e28"; x.fillRect(372, y, 160, 16);
    x.fillStyle = col; x.fillRect(372, y, Math.round(1.6 * Math.max(0, Math.min(100, v))), 16);
    x.strokeStyle = "#3b3a7a"; x.lineWidth = 1; x.strokeRect(372.5, y + 0.5, 160, 16);
  });
  x.fillStyle = "#a3a1d6"; x.font = `12px ${mono}`;
  x.fillText(`${state.totals.feeds} feeds \u00b7 ${state.totals.cleans} cleans \u00b7 ${state.totals.commits} commits`, 300, 244);
  x.fillStyle = "#00e5ff"; x.font = `bold 13px ${mono}`; x.fillText("git-monster", 300, 270);
  x.fillStyle = "#6d6bb0"; x.font = `11px ${mono}`; x.fillText("razakworkemail.github.io/git-monster", 388, 270);
  c.toBlob((blob) => {
    if (!blob) return;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${state.name.replace(/[^a-z0-9]+/gi, "-").toLowerCase() || "monster"}-git-monster.png`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    setMsg("Card saved as a PNG. Share it anywhere!");
  }, "image/png");
}

// ------------------------------------------------------------------ DEMO: pretend the clock moves
async function skip(hours, label) {
  if (busy || !state) return;
  await withEvolution(() => {
    state.web.offset += hours * 3600000;
    rules.tick(state, [], now());
    rules.addLog(state, now(), `DEMO: the clock jumped ${label}.`);
  });
  setMsg(`DEMO: ${label} passed. Watch the bars: it gets hungry and dirty if you don't care for it!`);
  saveState(); updateUI();
}

/** Skip forward in 6-hour steps with a perfect caretaker (feeds and cleans when needed) until the next evolution. */
async function growUp() {
  if (busy || !state) return;
  if (state.stage >= D.config.STAGES.length - 1) { setMsg("Already fully grown! Use the +1 day buttons to watch it live on."); return; }
  const startStage = state.stage;
  await withEvolution(() => {
    let steps = 0;
    while (state.stage === startStage && steps < 1200) {
      state.web.offset += D.config.STEP_HOURS * 3600000;
      rules.tick(state, [], now());
      if (state.stage !== startStage) break;
      if (state.stats.hunger >= 45) rules.feed(state, now());
      if (state.stats.cleanliness < 55) rules.clean(state, now());
      steps += 1;
    }
    rules.addLog(state, now(), `DEMO: fast-forwarded ${Math.round(steps * D.config.STEP_HOURS / 24)} days with perfect care.`);
  });
  saveState(); updateUI();
}

// ------------------------------------------------------------------ shared link preview
function previewState(seed, stage) {
  const evolutions = [];
  for (let i = 0; i < stage; i++) evolutions.push({ happiness: 0.7, pace: 0.5 });
  return { seed, stage, growth: stage === 0 ? 6 : D.config.GROWTH_AT[stage], stats: { ...D.config.START_STATS }, evolutions };
}
function showPreview(seed, name, stage = 3) {
  state = null;
  preview = { seed, name: name || makeName(seed), stage };
  show("preview-view");
  document.title = `${preview.name} | git-monster`;
  $("pname").textContent = preview.name;
  $("pseed").textContent = seed;
  $("cli-seed").textContent = seed;
  $("ptitle").textContent = preview.stage === 0 ? "Runic Egg" : `${titleFor(seed, preview.stage, 0.7)} \u00b7 ${STAGE_NAMES[preview.stage]}`;
  const tabs = $("ptabs");
  tabs.textContent = "";
  STAGE_NAMES.forEach((label, i) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "tab"; b.setAttribute("role", "tab"); b.textContent = label;
    b.setAttribute("aria-selected", String(i === preview.stage));
    b.addEventListener("click", () => showPreview(seed, name, i));
    tabs.appendChild(b);
  });
  paint("psprite", compose(previewState(seed, preview.stage), frameN).canvas, preview.stage);
}

// ------------------------------------------------------------------ start + wiring
async function startHatch(seed, name) {
  const st = newMonster(seed, name);
  openPlay(st);
  saveState();
  await playHatch(st);
  saveState();
  afterOpen();
}

function onHatchSubmit(ev) {
  ev.preventDefault();
  const seed = normalizeSeed($("in-user").value);
  if (!seed) { $("in-user").focus(); return; }
  if (openSaved(seed)) return;
  const name = $("in-name").value.replace(/[\u0000-\u001f<>]/g, "").trim().slice(0, 20);
  startHatch(seed, name);
}

/** The egg on the hatch screen: its runes come from whatever name is typed in. */
function drawHatchEgg() {
  const seed = normalizeSeed($("in-user").value) || "octocat";
  const egg = { seed, stage: 0, growth: 3, stats: { ...D.config.START_STATS }, evolutions: [] };
  paint("hsprite", compose(egg, frameN).canvas, 0);
}

function tickAnimation() {
  frameN = (frameN + 1) % 4;
  if (!$("hatch-view").hidden) drawHatchEgg();
  if (!$("battle-view").hidden) battleUi.tickBattle(frameN);
  if (frozen) return;
  if (state) draw(state, frameN);
  else if (preview) paint("psprite", compose(previewState(preview.seed, preview.stage), frameN).canvas, preview.stage);
}

function route() {
  const q = new URLSearchParams(location.search);
  const challenge = findCode(q.get("b") || "");
  if (challenge) battleUi.setPending(challenge);
  const u = normalizeSeed(q.get("u") || "");
  const name = (q.get("name") || "").replace(/[\u0000-\u001f<>]/g, "").trim().slice(0, 20);
  if (u) {
    if (!openSaved(u)) showPreview(u, name);
    return;
  }
  const last = storeGet(LAST_KEY);
  if (last && openSaved(last)) return;
  showHatch();
  if (challenge) {
    const note = $("hatch-note");
    note.hidden = false;
    note.textContent = "Someone challenged you to a monster battle! Hatch your egg first, then the fight is waiting for you.";
  }
}

async function boot() {
  const res = await fetch("data.json");
  setData(await res.json());
  $("hatch-form").addEventListener("submit", onHatchSubmit);
  $("in-user").addEventListener("input", drawHatchEgg);
  for (const b of document.querySelectorAll(".chip[data-user]")) b.addEventListener("click", () => { $("in-user").value = b.dataset.user; $("in-user").focus(); });
  $("btn-feed").addEventListener("click", doFeed);
  $("btn-clean").addEventListener("click", doClean);
  $("btn-commits").addEventListener("click", doCommits);
  $("btn-share").addEventListener("click", shareLink);
  $("btn-battle").addEventListener("click", () => { if (!busy && state) battleUi.openBattle(); });
  battleUi.initBattle({
    getState: () => state, save: saveState, show, setMsg, withEvolution, now, sleep, frame: () => frameN,
    setBusy: (v) => { busy = v; },
    leave: leaveBattle,
  });
  $("btn-card").addEventListener("click", downloadCard);
  $("btn-switch").addEventListener("click", () => showHatch());
  $("demo-6h").addEventListener("click", () => skip(6, "6 hours"));
  $("demo-1d").addEventListener("click", () => skip(24, "1 day"));
  $("demo-1w").addEventListener("click", () => skip(168, "1 week"));
  $("demo-evolve").addEventListener("click", growUp);
  $("btn-adopt").addEventListener("click", () => { if (preview) startHatch(preview.seed, preview.name); });
  $("btn-own").addEventListener("click", () => showHatch());
  window.addEventListener("resize", fit);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) liveTick(); });
  setInterval(tickAnimation, 300);
  setInterval(liveTick, 20000);
  route();
}

boot().catch((e) => {
  console.error(e);
  const p = document.createElement("p");
  p.className = "note";
  p.textContent = "Sorry, the monster data could not be loaded. Please reload the page.";
  document.querySelector("main").prepend(p);
});
