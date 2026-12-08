// The battle screen: set up a fight (a friend's battle code, or a wild copy of any username's monster),
// then play it out as an animation. All the maths is in battle.js; this file only shows it.
import { D } from "./data.js";
import * as BT from "./battle.js";
import * as rules from "./rules.js";
import { compose } from "./art.js";
import { paintCanvas, VIEW } from "./draw.js";

const $ = (id) => document.getElementById(id);
const STAGE_NAMES = ["Egg", "Baby", "Teen", "Adult"];
let api = null;                    // hooks into app.js, see initBattle()
let S = null;                      // the current encounter
let token = 0;                     // changes whenever a fight is abandoned, so a running animation can stop
let pending = null;                // a challenge code from a ?b= link, waiting for a monster to fight with
let particles = [], fxRunning = false;

const clone = (o) => JSON.parse(JSON.stringify(o));
const cap = (t) => t.charAt(0).toUpperCase() + t.slice(1);

function normalizeUser(text) {
  return String(text || "").replace(/[\u0000-\u001f]/g, "").trim().replace(/^https?:\/\/github\.com\//i, "").replace(/^@+/, "")
    .replace(/[/?#].*$/, "").toLowerCase().slice(0, 39);
}

/** The look of a fighter known only from a snapshot (a friend's code or a wild copy). */
function lookState(snap) {
  const rec = { happiness: snap.rh / 100, pace: snap.rp / 100 };
  return { seed: snap.u, stage: snap.s, growth: D.config.GROWTH_AT[snap.s], stats: { hunger: snap.hu, cleanliness: snap.cl, happiness: snap.ha },
           evolutions: Array.from({ length: snap.s }, () => ({ ...rec })) };
}

const elClass = (e) => `el el-${e}`;
function setEl(node, element) { node.className = elClass(element); node.textContent = element; }

// ------------------------------------------------------------------ opening the screen
export function initBattle(hooks) {
  api = hooks;
  $("bt-back").addEventListener("click", leave);
  $("bt-code-form").addEventListener("submit", (e) => { e.preventDefault(); fightCode($("bt-code").value); });
  $("bt-wild-form").addEventListener("submit", (e) => { e.preventDefault(); fightWild($("bt-user").value); });
  $("bt-copy-code").addEventListener("click", () => copy(S && S.myCode, "bt-mycode", "Battle code copied."));
  $("bt-copy-link").addEventListener("click", () => copy(S && myLink(), "bt-mycode", "Battle link copied."));
  $("bt-skip").addEventListener("click", () => { if (S) S.skip = true; });
  $("bt-rematch").addEventListener("click", () => { if (S && !S.running) { S.nonce += 1; runFight(); } });
  $("bt-new").addEventListener("click", () => { if (S && !S.running) toSetup(); });
  $("bt-share").addEventListener("click", shareResult);
}

export function setPending(code) { pending = code; }
export const takePending = () => { const c = pending; pending = null; return c; };

const myLink = () => `${location.origin}${location.pathname}?b=${S.myCode}`;

export async function openBattle(opts = {}) {
  const state = api.getState();
  if (!state) return;
  if (state.stage < 1) { api.setMsg(`${state.name} is still an egg and cannot fight yet.`); return; }
  token += 1;
  await api.withEvolution(() => rules.tick(state, [], api.now()));      // up to date (also resets the daily reward count on a new day)
  const mySnap = BT.snapshotOfState(state);
  S = { before: clone(state), mySnap, myCode: BT.encode(mySnap), me: BT.makeFighter(mySnap), foe: null, nonce: 0, running: false, skip: false, kind: "" };
  api.show("battle-view");
  document.title = `Battle | ${state.name} | git-monster`;
  $("bt-log").textContent = "";
  $("bt-logbox").hidden = true;
  hide("bt-error");
  $("bt-sharebox").hidden = true;
  renderSetup();
  toSetup();
  if (opts.code) {
    $("bt-code").value = opts.code;
    try {
      const c = BT.decode(opts.code);
      const el = $("bt-challenge");
      el.hidden = false;
      el.textContent = `${c.n} (${cap(rules_stage(c.s))}, from @${c.u}) challenges you! Press Fight to accept. (Battle codes are for fun, not anti-cheat.)`;
    } catch (e) { showError(e.message); }
    $("bt-code-form").querySelector("button").focus();
  } else {
    $("bt-challenge").hidden = true;
  }
}
const rules_stage = (s) => STAGE_NAMES[s].toLowerCase();

function hide(id) { $(id).hidden = true; }
function showError(text) { const e = $("bt-error"); e.textContent = text; e.hidden = false; }

function toSetup() {
  S.skip = true;
  $("bt-arena").hidden = true;
  $("bt-setup").hidden = false;
  renderRecord();
  paintCard();
}

function renderRecord() {
  const st = api.getState();
  const r = st.battles || { wins: 0, losses: 0 };
  const left = Math.max(0, D.battle.REWARDED_WINS_PER_DAY - (st.day.battle_wins || 0));
  $("bt-record").textContent = `Record: ${r.wins} win${r.wins === 1 ? "" : "s"}, ${r.losses} loss${r.losses === 1 ? "" : "es"}. `
    + `Bonus wins left today: ${left} of ${D.battle.REWARDED_WINS_PER_DAY} (a win gives +${D.battle.WIN_JOY} happiness and a little growth; more wins still count in your record).`;
}

function statRow(label, value, pct) {
  const row = document.createElement("div");
  row.className = "bt-stat";
  const l = document.createElement("span"); l.className = "lbl"; l.textContent = label;
  const bar = document.createElement("div"); bar.className = "bar";
  const fill = document.createElement("div"); fill.className = "fill bt-statfill"; fill.style.width = `${Math.max(4, Math.min(100, pct))}%`;
  bar.appendChild(fill);
  const v = document.createElement("span"); v.className = "val"; v.textContent = String(value);
  row.append(l, bar, v);
  return row;
}

function renderSetup() {
  const f = S.me, st = api.getState();
  $("bt-c-name").textContent = f.name;
  $("bt-c-title").textContent = `${f.title} \u00b7 ${STAGE_NAMES[f.stage]}`;
  const el = $("bt-c-el");
  setEl(el, f.element);
  el.title = `${f.element} beats ${D.battle.BEATS[f.element]} and is weak to ${Object.keys(D.battle.BEATS).find((k) => D.battle.BEATS[k] === f.element)}`;
  el.textContent = `${f.element}: beats ${D.battle.BEATS[f.element]}, weak to ${Object.keys(D.battle.BEATS).find((k) => D.battle.BEATS[k] === f.element)}`;
  const box = $("bt-c-stats");
  box.textContent = "";
  box.append(statRow("HP", f.stats.hp, f.stats.hp / 1.8), statRow("Attack", f.stats.atk, f.stats.atk / 0.8),
             statRow("Defense", f.stats.def, f.stats.def / 0.8), statRow("Speed", f.stats.spd, f.stats.spd / 0.8));
  const mv = $("bt-c-moves");
  mv.textContent = "";
  for (const m of f.moves) {
    const c = document.createElement("span");
    c.className = "chip move";
    c.textContent = `${m.name} \u00b7 ${m.power}`;
    c.title = `${m.element} move, power ${m.power}, accuracy ${m.acc}%` + (m.pierce ? `, ignores ${Math.round(m.pierce * 100)}% of defense` : "")
      + (m.drain ? `, heals ${Math.round(m.drain * 100)}% of the damage` : "") + (m.slow ? ", slows the target once" : "");
    mv.appendChild(c);
  }
  $("bt-mycode").value = S.myCode;
  paintCard();
  void st;
}

function paintCard() {
  const c = $("bt-card-sprite");
  const look = S.before;
  paintCanvas(c, compose(look, api.frame()).canvas, look.stage, false);
  const scale = [4, 4, 3, 3][look.stage];
  c.style.width = c.style.height = `${c.width * scale}px`;
}

async function copy(text, inputId, doneMsg) {
  if (!text) return;
  let ok = false;
  try { await navigator.clipboard.writeText(text); ok = true; } catch (e) { ok = false; }
  if (!ok) {                                   // older browsers / blocked clipboard: select the text so Ctrl+C works
    const inp = $(inputId);
    inp.value = text; inp.focus(); inp.select();
    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
  }
  hide("bt-error");
  api.setMsg(ok ? doneMsg : "Press Ctrl+C to copy the selected text.");
  const note = $("bt-challenge");
  note.hidden = false;
  note.textContent = ok ? doneMsg : "Copy it by hand: the text is selected for you (Ctrl+C).";
}

// ------------------------------------------------------------------ choosing an opponent
function fightCode(text) {
  if (!S || S.running) return;
  hide("bt-error");
  let snap;
  try { snap = BT.decode(text); } catch (e) { showError(e.message); return; }
  S.kind = "code";
  S.foeSnap = snap;
  S.foeLabel = `${snap.n} (@${snap.u})`;
  S.nonce = 0;
  runFight();
}

function fightWild(text) {
  if (!S || S.running) return;
  hide("bt-error");
  const user = normalizeUser(text);
  if (!user) { showError("Type a GitHub username (or any word) to fight a wild copy of its monster."); return; }
  S.kind = "wild";
  S.foeSnap = BT.wildSnapshot(user, S.mySnap.s);
  S.foeLabel = `wild ${S.foeSnap.n} (@${S.foeSnap.u})`;
  S.nonce = 0;
  runFight();
}

// ------------------------------------------------------------------ the fight
const sideName = (side) => (side === "a" ? S.res.a.name : S.res.b.name);

function actionText(ev) {
  const who = sideName(ev.by), to = sideName(ev.to);
  if (!ev.hit) return `${who} used ${ev.move}... and missed!`;
  let t = `${who} used ${ev.move}: ${ev.dmg} damage.`;
  if (ev.crit) t += " Critical hit!";
  if (ev.eff > 0) t += " It's super effective!";
  if (ev.eff < 0) t += " It's not very effective.";
  if (ev.heal) t += ` ${who} healed ${ev.heal}.`;
  if (ev.slow) t += ` ${to} is slowed!`;
  return t;
}

function addLog(text, cls = "") {
  const li = document.createElement("li");
  if (cls) li.className = cls;
  li.textContent = text;
  const ol = $("bt-log");
  ol.insertBefore(li, ol.firstChild);
  $("bt-logbox").hidden = false;
}

function setHp(side, hp, max) {
  const pct = Math.max(0, hp / max * 100);
  const fill = $(`bt-fill-${side}`);
  fill.style.width = `${pct}%`;
  fill.className = "bt-fill " + (pct > 50 ? "ok" : pct > 25 ? "warn" : "low");
  $(`bt-hpt-${side}`).textContent = `${Math.max(0, hp)} / ${max}`;
}

function layoutArena() {
  const w = $("bt-field").clientWidth || 340;
  const widths = VIEW[S.lookA.stage] + VIEW[S.lookB.stage];            // the two canvases side by side (a little overlap is fine: they have empty margins)
  const scale = Math.max(2, Math.min(5, Math.floor(w * 1.05 / widths)));
  for (const [id, look] of [["bt-ca", S.lookA], ["bt-cb", S.lookB]]) {
    const c = $(id);
    paintCanvas(c, compose(look, 0).canvas, look.stage, false);
    c.style.width = c.style.height = `${c.width * scale}px`;
  }
  const field = $("bt-field");
  field.style.minHeight = `${Math.max(VIEW[S.lookA.stage], VIEW[S.lookB.stage]) * scale + 76}px`;       // room above for move names and the winner banner
  const fx = $("bt-fx");
  fx.width = field.clientWidth; fx.height = field.clientHeight;
}

/** Called by app.js's animation timer: keeps both monsters breathing. */
export function tickBattle(frame) {
  if (!S || !S.lookA || $("battle-view").hidden) return;
  if (!$("bt-setup").hidden) { paintCard(); return; }
  for (const [id, look] of [["bt-ca", S.lookA], ["bt-cb", S.lookB]]) paintCanvas($(id), compose(look, frame).canvas, look.stage, false);
}

function restart(el, cls, ms) {
  el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls);
  setTimeout(() => el.classList.remove(cls), ms);
}
function pop(id, text, cls, ms) {
  const el = $(id);
  el.textContent = text;
  el.className = el.className.split(" ")[0] + (cls ? " " + cls : "");
  el.hidden = false;
  el.style.animation = "none"; void el.offsetWidth; el.style.animation = "";
  setTimeout(() => { if (el.textContent === text) el.hidden = true; }, ms);
}

async function runFight() {
  const state = api.getState();
  const my = token;
  S.running = true; S.skip = false;
  hide("bt-error"); hide("bt-challenge");
  api.setBusy(true);
  try {
    const res = BT.battle(S.mySnap, S.foeSnap, S.nonce);
    S.res = res;
    S.lookA = S.before;
    S.lookB = lookState(S.foeSnap);
    // The result is settled now (it is deterministic), so leaving mid-fight cannot dodge a loss.
    const won = res.winner === "a";
    const out = BT.applyResult(state, won);
    rules.maybeEvolve(state, api.now());
    rules.addLog(state, api.now(), `Battle vs ${S.foeLabel}: ${won ? "won" : "lost"} in ${res.rounds} rounds`
      + (won ? (out.rewarded ? ` (+${out.joy} happiness, +${out.xp} growth).` : " (no bonus: daily limit reached).") : ` (${out.joy} happiness).`));
    api.save();
    S.out = out;

    // ---- arena
    $("bt-setup").hidden = true;
    $("bt-arena").hidden = false;
    for (const id of ["bt-rematch", "bt-share", "bt-new", "bt-winner", "bt-move", "bt-sharebox"]) $(id).hidden = true;
    $("bt-skip").hidden = false;
    for (const s of ["fa", "fb"]) $(`bt-${s}`).classList.remove("ko", "hit", "lunge");
    const [fa, fb] = [res.a, res.b];
    $("bt-name-a").textContent = fa.name; $("bt-name-b").textContent = fb.name;
    setEl($("bt-el-a"), fa.element); setEl($("bt-el-b"), fb.element);
    $("bt-sub-a").textContent = `${STAGE_NAMES[fa.stage]} \u00b7 you`;
    $("bt-sub-b").textContent = `${STAGE_NAMES[fb.stage]} \u00b7 ${S.kind === "wild" ? "wild" : "friend"}`;
    setHp("a", fa.stats.hp, fa.stats.hp); setHp("b", fb.stats.hp, fb.stats.hp);
    layoutArena();
    $("bt-ca").setAttribute("aria-label", `${fa.name}, your monster`);
    $("bt-cb").setAttribute("aria-label", `${fb.name}, the opponent`);
    $("bt-field").scrollIntoView({ block: "nearest", behavior: "smooth" });
    addLog(`${fa.name} (${fa.element}) vs ${fb.name} (${fb.element}). Fight!${S.nonce ? ` (rematch ${S.nonce})` : ""}`, "head");
    $("bt-say").textContent = `${fa.name} vs ${fb.name}!`;
    const wait = (ms) => (S.skip ? Promise.resolve() : api.sleep(ms));
    await wait(700);

    for (const ev of res.events) {
      if (my !== token) return;
      const A = ev.by, T = ev.to;
      $("bt-say").textContent = `${sideName(A)} used ${ev.move}!`;
      pop("bt-move", `${ev.move}!`, A === "a" ? "mine" : "theirs", 900);
      restart($(`bt-f${A}`), "lunge", 380);
      await wait(300);
      if (my !== token) return;
      if (ev.hit) {
        restart($(`bt-f${T}`), "hit", 420);
        pop(`bt-dmg-${T}`, `-${ev.dmg}`, ev.crit ? "crit" : (ev.eff > 0 ? "super" : ""), 1000);
        setHp("a", ev.hp_a, fa.stats.hp); setHp("b", ev.hp_b, fb.stats.hp);
        if (ev.heal) pop(`bt-dmg-${A}`, `+${ev.heal}`, "heal", 1000);
        const tags = [];
        if (ev.crit) tags.push("Critical hit!");
        if (ev.eff > 0) tags.push("It's super effective!");
        if (ev.eff < 0) tags.push("It's not very effective...");
        if (ev.slow) tags.push(`${sideName(T)} is slowed!`);
        $("bt-say").textContent = `${sideName(A)} used ${ev.move}! ${tags.join(" ")}`.trim();
      } else {
        pop(`bt-dmg-${T}`, "miss", "miss", 900);
        $("bt-say").textContent = `${sideName(A)} used ${ev.move}... and missed!`;
      }
      addLog(actionText(ev), ev.crit ? "crit" : (ev.eff > 0 ? "super" : ""));
      await wait(640);
    }
    if (my !== token) return;

    // ---- the end
    const loser = won ? "b" : "a";
    $(`bt-f${loser}`).classList.add("ko");
    await wait(450);
    const winnerF = won ? fa : fb;
    const text = won ? "VICTORY!" : "DEFEAT";
    const wn = $("bt-winner");
    wn.className = "bt-winner " + (won ? "win" : "lose");
    wn.textContent = "";
    const big = document.createElement("div"); big.className = "big"; big.textContent = text;
    const small = document.createElement("div"); small.className = "small"; small.textContent = `${winnerF.name} wins in ${res.rounds} rounds`;
    wn.append(big, small);
    wn.hidden = false;
    if (won) { restart($("bt-fa"), "cheer", 700); burst(won ? "a" : "b"); }
    else { restart($("bt-fb"), "cheer", 700); }
    const reward = won ? (out.rewarded ? ` ${fa.name} feels proud: +${out.joy} happiness, +${out.xp} growth.` : " (Bonus limit reached for today, but it counts in your record.)")
      : ` ${fa.name} is a little sad (${out.joy} happiness). Care for it and try again!`;
    $("bt-say").textContent = `${winnerF.name} wins!${reward}`;
    addLog(`${winnerF.name} wins after ${res.rounds} rounds!${reward}`, "head");
    S.over = true;
  } finally {
    if (my === token) {
      S.running = false;
      for (const id of ["bt-rematch", "bt-share", "bt-new"]) $(id).hidden = false;
      $("bt-skip").hidden = true;
      renderRecord();
    }
    api.setBusy(false);
  }
}

// ------------------------------------------------------------------ share + leave
async function shareResult() {
  if (!S || !S.res) return;
  const r = S.res, won = r.winner === "a";
  const text = `${r.a.name} (${r.a.element} ${STAGE_NAMES[r.a.stage].toLowerCase()}) ${won ? "beat" : "lost to"} ${r.b.name} (${r.b.element}) in ${r.rounds} rounds in git-monster! `
    + `Think your monster can take mine? ${myLink()}`;
  const box = $("bt-sharebox");
  box.hidden = false;
  $("bt-shareurl").value = text;
  let ok = false;
  try { await navigator.clipboard.writeText(text); ok = true; } catch (e) { $("bt-shareurl").select(); }
  $("bt-say").textContent = ok ? "Result copied. Paste it anywhere!" : "Copy the selected text (Ctrl+C) and paste it anywhere.";
}

function leave() {
  token += 1;
  if (S) { S.skip = true; S.running = false; }
  api.setBusy(false);
  const before = S ? S.before : null;
  S = null;
  api.leave(before);
}

// ------------------------------------------------------------------ particles
function burst(side) {
  const field = $("bt-field"), fx = $("bt-fx");
  const r = $(`bt-f${side}`).getBoundingClientRect(), fr = field.getBoundingClientRect();
  const cx = r.left - fr.left + r.width / 2, cy = r.top - fr.top + r.height * 0.45;
  const colours = ["#ff4fd8", "#00e5ff", "#7cff6b", "#ffb84d", "#ffffff", "#ffe14d"];
  for (let i = 0; i < 70; i++) {
    const a = Math.random() * Math.PI * 2, sp = 1 + Math.random() * 3.4;
    particles.push({ x: cx, y: cy, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp - 1, g: 0.06, life: 1, decay: 0.01 + Math.random() * 0.012,
      size: 4 + Math.floor(Math.random() * 2) * 4, c: colours[i % colours.length] });
  }
  if (!fxRunning) { fxRunning = true; requestAnimationFrame(stepFx); }
  void fx;
}
function stepFx() {
  const c = $("bt-fx"), ctx = c.getContext("2d");
  ctx.clearRect(0, 0, c.width, c.height);
  particles = particles.filter((p) => p.life > 0);
  for (const p of particles) {
    p.x += p.vx; p.y += p.vy; p.vy += p.g; p.life -= p.decay;
    ctx.globalAlpha = Math.max(0, Math.min(1, p.life * 1.4));
    ctx.fillStyle = p.c;
    ctx.fillRect(Math.round(p.x / 4) * 4, Math.round(p.y / 4) * 4, p.size, p.size);
  }
  ctx.globalAlpha = 1;
  if (particles.length) requestAnimationFrame(stepFx); else { fxRunning = false; ctx.clearRect(0, 0, c.width, c.height); }
}
