// The interactive stage (PLAN-Interactive, slice D, scene version). One picture of Rosa's street shows the shared
// demo session: the sun is the heat and the time of day, the rings and the relay line show who has the check-in.
// Tapping a person opens their phone. Dana's phone is the same page a real phone opens (/app/). Nothing here decides what happens: every action goes to /api/demo/act
// or /api/demo/clock, and every sentence a person in the story receives comes back from the API.
import { h, pharmacy } from "/panels.js";
import { face as faceOf } from "/stage/people.js";

const $ = (id) => document.getElementById(id);
const BUILD = "2026-12-11b";   // the same word as STAGE_BUILD in scenario/data.py: they change together
const KEYS = {
  request: [["1", "I can go now"], ["2", "I can't go"]],
  callback: [["1", "Saw her, she's OK"], ["2", "She needs help"], ["3", "No one answered"]],
  walter: [["1", "I'm OK"], ["2", "AC isn't working"], ["3", "I need help"]],
};
const CONFIRMED_BY = { self: "✓ Walter confirmed he's OK", pharmacist: "✓ His pharmacist reached him. He's OK." };

let S = null;          // the fixed scenario
let D = null;          // the session's state
let view = "family";
let busy = false;
let storySeenRun = 0;  // the opening is shown once per run
let book = null;       // the paper theatre (WebGL); without it a short note says the demo needs 3D

async function call(path, options) {
  const r = await fetch(path, options);
  if (!r.ok) {
    let detail = `HTTP ${r.status}`;
    try { detail = (await r.json()).detail || detail; } catch { /* not JSON */ }
    throw new Error(detail);
  }
  return r.json();
}
const post = (path, body = {}) => call(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

function toast(text) {
  $("toast").textContent = text;
  $("toast").classList.add("on");
  setTimeout(() => $("toast").classList.remove("on"), 3200);
}

async function send(path, body) {
  if (busy || animating) return;
  busy = true;
  try {
    D = await post(path, body);
    render();
  } catch (err) {
    toast(err.message);
  } finally {
    busy = false;
  }
}
const act = (actor, action, payload = {}) => send("/api/demo/act", { actor, action, payload });
const clock = (body) => send("/api/demo/clock", body);

// -- sizes: Dana's phone keeps an iPhone's proportions; the scene takes the room beside it ----------------

const PHONE_W = 411;
// On a laptop-size window the whole phone, shrunk to fit the height, left its text 7 to 9 px tall. So the phone is
// made shorter before it is made smaller: its screen keeps at least PHONE_SHORT of its own 870 px in view (about a
// 16:9 phone; the app scrolls for the rest) and is drawn at up to PHONE_READ of full size.
const PHONE_READ = 0.85, PHONE_SHORT = 660, STAGE_SHORT = 620;      // STAGE_SHORT: Rosa's and Elena's phones on the stage
let danaZoom = 1, fitResized = false, danaSetupZoom = 0, danaSetupTall = 0;
let tuckT = 0;                     // tuckRelay()'s second look, see there
function fit(e) {
  fitResized = Boolean(e && e.type === "resize");
  const family = $("family");
  if (family.hidden) return;
  $("scenewrap").style.marginTop = "";                     // group() may have moved the stage down: measured from its own top
  if (family.classList.contains("docked")) {               // the phone is put away: a slim rail, the stage takes the rest
    const wrap = $("scenewrap"), colTop = wrap.getBoundingClientRect().top + window.scrollY;
    if (window.innerWidth > 1180) wrap.style.height = `${Math.max(320, window.innerHeight - $("bar").getBoundingClientRect().height - colTop - 14)}px`;
    $("col-dana").style.height = "";
    group(112 + 14);
    placeBook(); sizeDevice(); tuckRelay(); frameBook(); return;   // a person's phone on the stage follows a resized window too
  }
  $("col-dana").style.height = "";
  const wide = window.innerWidth > 1180;
  const phone = $("dana-phone"), tablet = $("rx-tablet");
  const dev = $("rx-side").hidden ? phone : tablet;          // the pharmacist's tablet stands where Dana's phone was
  dev.style.zoom = 1;
  dev.style.height = "";
  let z = 1;
  if (wide) {
    const setup = document.body.classList.contains("dana-first");
    const top = dev.getBoundingClientRect().top + window.scrollY;
    // while Dana sets up, the clock bar is put away and her phone reaches down to the bottom of the window
    const room = window.innerHeight - (setup ? 0 : $("bar").getBoundingClientRect().height) - top - 14 - (dev === tablet ? 56 : 0);   // 56: the tablet's stand
    const tall = dev.offsetHeight;                                         // its own height, not its box on the page: it is turned while it unfolds
    let cut = 0;                                                           // the device's own height when it is made shorter
    z = tall ? Math.min(1.2, Math.max(0.45, room / tall)) : danaZoom;
    if (tall && z < PHONE_READ) { z = Math.max(z, Math.min(PHONE_READ, room / PHONE_SHORT)); cut = Math.min(tall, Math.round(room / z)); }
    // (Dec 11) in setup her phone is read at the same size as in her later moments: testers found its text too small
    if (setup && tall) { const zs = Math.min(1.5, Math.max(z, (window.innerWidth * 0.32) / PHONE_W)); if (zs > z) { z = zs; cut = Math.min(tall, Math.round(room / z)); } }
    if (setup && danaSetupZoom && !fitResized) { z = danaSetupZoom; cut = danaSetupTall; }   // one size for all of setup
    danaSetupZoom = setup ? z : 0; danaSetupTall = setup ? cut : 0;
    if (cut && cut < tall) dev.style.height = `${cut}px`;
    family.style.setProperty("--pw", `${Math.round(PHONE_W * z)}px`);
    const wrap = $("scenewrap");
    const colTop = wrap.getBoundingClientRect().top + window.scrollY;
    wrap.style.height = `${Math.max(320, window.innerHeight - $("bar").getBoundingClientRect().height - colTop - 14)}px`;
    group(Math.round(PHONE_W * z) + 26);
  } else {
    family.style.removeProperty("--pw"); family.style.maxWidth = "";
    $("scenewrap").style.height = "";
    z = Math.min(1, Math.max(0.55, phone.closest(".col").getBoundingClientRect().width / PHONE_W));
  }
  dev.style.zoom = z;
  danaZoom = z;
  if (wide && dev === phone && document.body.classList.contains("dana-focus")) focusFit(phone, z);
  // how much Dana's phone can grow while she sets up: up to the bottom of the window (the clock bar is put away then).
  // Measured once per setup (and on a resize): her status line changes height from page to page, and a new measure
  // each time made the phone shrink and grow again at every page.
  if (!document.body.classList.contains("dana-first") || !document.body.style.getPropertyValue("--danaBig") || fitResized) {
    const col = $("col-dana"), top = col.getBoundingClientRect().top + window.scrollY;   // a scale from the top keeps the top
    document.body.style.setProperty("--danaBig", String(Math.max(1, Math.min(1.35, (window.innerHeight - top - 12) / Math.max(1, col.offsetHeight)))));
  }
  placeBook();
  sizeDevice(); tuckRelay();        // a person's phone on the stage follows a resized window too (it was only sized when it was drawn)
  frameBook();
}

// The phone (or its card) and the stage are one group in the middle of the window: the group is as wide as its left
// column plus the picture at the height it has, so a wide, low window has the same margin on both sides instead of a
// phone at the left edge and dark bands beside the picture (Dec 9).
// On a tall window the picture is as wide as the room beside the phone and cannot fill the height: the stage's box is
// then only as tall as the picture, in the middle of that height, so what is placed in the box (the choice card, the
// people's phones) stays on the picture and off the relay line's titles.
function group(left) {
  const family = $("family"), wrap = $("scenewrap");
  wrap.style.marginTop = "";
  if (window.innerWidth <= 1180) { family.style.maxWidth = ""; return; }
  let hgt = parseFloat(wrap.style.height) || wrap.clientHeight;
  const box = family.parentElement, cs = getComputedStyle(box);
  const pic = Math.floor((box.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - left) * 884 / 1420);
  if (pic >= 320 && pic < hgt - 2 && !document.body.classList.contains("dana-first")) {
    wrap.style.marginTop = `${Math.round((hgt - pic) / 2)}px`; wrap.style.height = `${pic}px`; hgt = pic;
  }
  family.style.maxWidth = `${Math.ceil(left + hgt * 1420 / 884)}px`;
}
// The paper theatre sits exactly over the drawn scene, above the relay line (viewBox 1420 x 884, relay from y 748).
function placeBook() {
  if (!book) return;
  const wrap = $("scenewrap"), w = wrap.clientWidth, hgt = wrap.clientHeight;
  const s = Math.min(w / 1420, hgt / 884), ox = (w - 1420 * s) / 2, oy = (hgt - 884 * s) / 2;
  Object.assign($("book").style, { left: `${ox}px`, top: `${oy}px`, width: `${1420 * s}px`, height: `${748 * s}px`, borderRadius: `${26 * s}px ${26 * s}px 0 0` });
  $("btn-turn").style.left = `${ox + 18 * s}px`;
  $("btn-turn").style.top = `${oy + 748 * s - 58}px`;
}
function turnLabel() { $("btn-turn").textContent = book.side === "rosa" ? "Walter's street ⟳" : "Rosa's street ⟳"; }

// -- the sun --------------------------------------------------------------------------------------------
// Its level is its colour, the shape of its rays (round, then petals, then spikes) and its face.
// Its place in the sky is the time of day. A new day is a sunset, a night and a sunrise.

const SVG = "http://www.w3.org/2000/svg";
const sv = (tag, attrs = {}) => { const n = document.createElementNS(SVG, tag); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); return n; };
const SUN = [{ c: "#ffe58a", r: "#ffd95a", ink: "#7a4a00" }, { c: "#ffd23f", r: "#ffbf2e", ink: "#7a4a00" }, { c: "#ff9a2e", r: "#ff7a1a", ink: "#5a2400" },
  { c: "#e5382b", r: "#c81f1f", ink: "#3a0808" }, { c: "#b3179b", r: "#7d0f8f", ink: "#2a0630" }];
const FULL = { Mon: "Monday", Tue: "Tuesday", Wed: "Wednesday", Thu: "Thursday", Fri: "Friday", Sat: "Saturday", Sun: "Sunday" };

function rays(level, R) {
  const { r } = SUN[level];
  const out = [];
  const N = 14;
  for (let i = 0; i < N; i++) {
    const a = (i / N) * Math.PI * 2;
    const len = [0.22, 0.3, 0.5, 0.78, 1.15][level] * R * (level >= 3 && i % 2 ? 0.62 : 1);
    const w = [0.2, 0.2, 0.19, 0.17, 0.15][level] * R;
    const cos = Math.cos(a), sin = Math.sin(a);
    const bx = cos * R * 1.12, by = sin * R * 1.12, tx = cos * (R * 1.12 + len), ty = sin * (R * 1.12 + len);
    const px = Math.cos(a + Math.PI / 2) * w, py = Math.sin(a + Math.PI / 2) * w;
    if (level <= 1) out.push(sv("circle", { cx: cos * R * 1.3, cy: sin * R * 1.3, r: R * 0.115, fill: r }));
    else if (level === 2) out.push(sv("path", { d: `M${bx - px},${by - py} Q${tx - px * 0.9},${ty - py * 0.9} ${tx},${ty} Q${tx + px * 0.9},${ty + py * 0.9} ${bx + px},${by + py} Z`, fill: r, stroke: r, "stroke-width": R * 0.06, "stroke-linejoin": "round" }));
    else out.push(sv("path", { d: `M${bx - px},${by - py} L${tx},${ty} L${bx + px},${by + py} Z`, fill: r }));
  }
  return out;
}

function face(level) {
  const ink = SUN[level].ink;
  const line = (d) => sv("path", { d, stroke: ink, "stroke-width": 5, "stroke-linecap": "round", fill: "none" });
  if (level <= 1) return [line("M-34,-2 q11,10 22,0"), line("M12,-2 q11,10 22,0")];                       // eyes closed: dozing
  const eyes = level === 4
    ? [sv("ellipse", { class: "eye", cx: -23, cy: 0, rx: 8, ry: 4.5, fill: ink }), sv("ellipse", { class: "eye", cx: 23, cy: 0, rx: 8, ry: 4.5, fill: ink })]
    : [sv("circle", { class: "eye", cx: -23, cy: -2, r: 6.5, fill: ink }), sv("circle", { class: "eye", cx: 23, cy: -2, r: 6.5, fill: ink })];
  if (level === 2) return eyes;                                                                           // awake
  const brows = level === 3 ? [line("M-38,-22 L-12,-14"), line("M38,-22 L12,-14")] : [line("M-40,-26 L-10,-10"), line("M40,-26 L10,-10")];
  return [...eyes, ...brows];                                                                             // staring, then glaring
}

function drawSun(level) {
  $("sun-rays").replaceChildren(...rays(level, 72));
  $("sun-face").replaceChildren(...face(level));
  $("sun-disc").setAttribute("fill", SUN[level].c);
  $("sun-glow1").setAttribute("fill", SUN[level].c);
  $("sun-glow2").setAttribute("fill", SUN[level].c);
}

const hourOf = (time) => Number(time.slice(0, 2)) + Number(time.slice(3)) / 60;
const isNight = (h) => h < 5.5 || h >= 19;
function sunPlace(h) {
  if (h < 6) return SUNRISE;
  if (h > 18.5) return SUNSET;
  const f = (h - 6) / 12.5;
  return [600 + f * 380, 318 - Math.sin(Math.PI * f) * 165];        // it comes up behind Rosa's roof and crosses the middle of the sky
}
const SUNRISE = [560, 780], SUNSET = [990, 780];
const putSun = ([x, y]) => { $("sun").style.transform = `translate(${x}px,${y}px)`; };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

let shown = null;            // the day index and level the sky shows now
let animating = false;       // a sunset and sunrise are playing: the controls wait
let skyAgain = false;

function lock(on) {
  animating = on;
  for (const b of document.querySelectorAll("#bar .ctl")) b.classList.toggle("wait", on);
}

const clock12 = (t) => { const hh = Number(t.slice(0, 2)), mm = t.slice(3); return `${hh % 12 || 12}:${mm} ${hh < 12 ? "AM" : "PM"}`; };
// the day chip in the top bar steps through a day the story skips (Dec 11: the passing days were not seen)
function tickDay(d) {
  if (!d) return;
  $("dc-day").textContent = d.day;
  $("dc-temp").textContent = `${d.high_f}°F`;                    // the whole chip is that day's: its heat and its dot, not the new day's
  $("dc-lv").textContent = `Level ${d.heat_risk}`; $("dc-lv").style.color = SUN[d.heat_risk].c;
  [...$("dc-dots").children].forEach((el, i) => el.classList.toggle("now", S.forecast[i] && S.forecast[i].day === d.day));
  $("daychip").classList.remove("arrive"); void $("daychip").offsetWidth; $("daychip").classList.add("arrive");
}
function showDayCard(day, sub, ms, settle = false) {
  $("daycard-day").textContent = FULL[day] || day;
  $("daycard-sub").textContent = sub;
  $("daycard").classList.remove("settle");
  $("daycard").classList.add("on");
  document.body.classList.add("carding");          // a passage card has the stage to itself: an open device and the guide wait behind it
  if (!settle) return wait(ms).then(() => { $("daycard").classList.remove("on"); document.body.classList.remove("carding"); });
  // a new day: the title shrinks up into the day chip in the top bar, which takes it over
  return wait(ms).then(() => {
    const c = $("daychip").getBoundingClientRect(), t = $("daycard-day").getBoundingClientRect();
    $("daycard").style.setProperty("--to-x", `${c.left + c.width / 2 - (t.left + t.width / 2)}px`);
    $("daycard").style.setProperty("--to-y", `${c.top + c.height / 2 - (t.top + t.height / 2)}px`);
    $("daycard").classList.add("settle");
    return wait(still() ? 0 : 560);
  }).then(() => {
    $("daycard").classList.remove("on", "settle"); document.body.classList.remove("carding");
    $("daychip").classList.remove("arrive"); void $("daychip").offsetWidth; $("daychip").classList.add("arrive");
  });
}
// The day chip in the top bar: the day, its heat, and the heat wave's days up to the peak (today's dot larger).
// When HeatCare has a new next step, it slides out of the chip for about three seconds, then folds back.
let chipNext = null, chipTimer = 0;
function drawChip() {
  const upto = S.forecast.findIndex((d) => d.day === S.last_day);
  // while the days are passing on the stage, the chip is still on the day that is ending (tickDay moves it on)
  const ahead = shown && S.forecast.findIndex((d) => d.day === D.day) > shown.idx, today = ahead ? S.forecast[shown.idx] : D.forecast_today, dayNow = ahead ? today.day : D.day;
  if (!ahead || !animating) {
    $("dc-day").textContent = dayNow;
    $("dc-temp").textContent = `${today.high_f}°F`;
    $("dc-lv").textContent = `Level ${today.heat_risk}`;
    $("dc-lv").style.color = SUN[today.heat_risk].c;
  }
  $("daychip").title = `${FULL[D.day] || D.day}: ${today.high_f}°F, HeatRisk Level ${today.heat_risk} · ${today.label} (forecast simulated, NWS HeatRisk scale 0 to 4)`;
  if (!ahead || !animating) $("dc-dots").replaceChildren(...S.forecast.slice(0, upto + 1).map((d) => h("i", { class: d.day === dayNow ? "now" : null, style: `background:${SUN[d.heat_risk].c}` })));
  // HeatCare's next scheduled step (not a person's: those are on the stage already)
  const nd = D.next_due.find((d) => !d.quiet && !d.ring) || null;
  const key = nd ? `${D.run}-${nd.day}-${nd.time}-${nd.label}` : null;
  if (key !== chipNext) {
    const first = chipNext === null;
    chipNext = key;
    if (nd && !first && !D.closing) {
      $("dc-next").replaceChildren(h("span", {}, "Next · "), h("b", {}, nd.time), ` ${nd.label}`);
      $("daychip").classList.add("open");
      clearTimeout(chipTimer); chipTimer = setTimeout(() => $("daychip").classList.remove("open"), 3200);
    }
  }
}

// Rosa's ending. When she is confirmed: (if her neighbor took her in, PRD 0.8.3) Elena walks her home and a scene card
// says what the neighbor chose; then the result card: who saw her, how long it took, what the other path would have
// been. "Try another path" goes back to Thursday 10:00; "Continue" goes on to Walter's street. Once per ending.
let endSeen, sceneHold = false;
// A beat: what Dana has just been told (her mom is confirmed OK, or the neighbor could not settle it) is shown on her
// phone, and the story waits for "Got it" before it moves on to the ending, or to the card that asks who is left.
// The server says what the beat is (D.beat); this page only remembers which ones the viewer has acknowledged.
const beatAck = new Set();
let beatBoot = false, beatShown = null;
// A person has just answered on their own device: it stays out for a moment, so what HeatCare says back (Rosa's
// auto-reply, the last sentence Elena hears) is seen before the story moves on. Nothing else starts meanwhile.
let linger = null;                // { who, until }
// Rosa has just replied 2 or 3: what HeatCare texts back to her at once stays on her phone until "Got it"
const autoAck = new Set();
const rosaAuto = () => {
  if (!D || view !== "family") return null;
  const i = D.feeds.rosa[D.feeds.rosa.length - 1];
  // only while nothing has happened since: once Dana acts (she asks Elena, or anything moves on), it lets go at once
  if (!i || !i.auto) return null;
  const quiet = D.episodes.rosa.state === "PRIMARY_ALERTED" && !D.pending.elena && !D.feeds.dana.some((x) => x.id > i.id && x.kind !== "alert");
  return i && i.auto && i.at === D.now && quiet && !autoAck.has(`${D.run}-${D.replay}-${i.id}`) ? i : null;
};
const lingering = () => (rosaAuto() ? "rosa" : linger && performance.now() < linger.until ? linger.who : null);
function stay(who, ms) { linger = { who, until: performance.now() + ms }; setTimeout(render, ms + 40); }
const beatOn = () => Boolean(D && D.beat && S && S.texts.beat_ok) && !beatAck.has(D.beat.key) && view === "family" && !lingering();
// Dana has places to call, or the summary for Mesa police, and has not acted on it yet (the server says so)
const needsDana = () => (!D ? null : D.referral && !D.referral.done ? "referral" : D.summary && !D.summary.done ? "summary" : null);
let refWait = false;              // the ending waits on her phone: the AC is still out, and she arranges help first
// Rosa's Thursday story is still being told, and the stage is on her street: Walter's street waits its turn
const ROSA_OPEN = ["AWAITING_ELDER", "PRIMARY_ALERTED", "NEEDS_PERSON", "BACKUP_CALLING", "BACKUP_CHECKING"];
const rosaFirst = () => Boolean(D) && (sceneHold || beatOn() || Boolean(lingering()) || Boolean(needsDana()) || (ROSA_OPEN.includes(D.episodes.rosa.state) && !D.outcome)) && (!book || book.side === "rosa");
function endCheck() {
  const out = D.outcome, key = out ? out.key : null;
  if (endSeen === undefined) { endSeen = key; return; }               // loaded with the ending already done: no replay
  if (key === endSeen) return;
  if (out && (beatOn() || lingering())) return;                        // first Dana is seen to know; the ending follows "Got it"
  endSeen = key;
  if (out) playEnding(out, D.scene);
}
// Waits for the paper stage's own clock (a slow computer draws fewer frames, and the walk takes longer there).
async function bookWait(sec) {
  if (!book) return wait(600);
  const from = window.__bookT || 0, until = performance.now() + sec * 3000;
  while ((window.__bookT || 0) - from < sec && performance.now() < until) await wait(120);
}
// A modal card that waits for one of its buttons; Esc counts as no choice ("").
function ask(dialog) {
  return new Promise((done) => {
    // the story waits for an answer, and Esc is not one: closed that way, the last screen left no way on
    dialog.oncancel = (e) => e.preventDefault();
    const closed = () => {
      const v = dialog.returnValue; dialog.returnValue = "";
      if (!v) { dialog.showModal(); return; }
      dialog.removeEventListener("close", closed); done(v);
    };
    dialog.addEventListener("close", closed);
    dialog.showModal();
  });
}
// The ending screen of a street: the picture (a placeholder until its file is in /stage/endings/), what happened,
// what HeatCare did, and the path the viewer played. Each picture found is remembered on this computer.
const FOUND_KEY = "heatcare-endings-found";
let keepFound = false;              // "Start over" on the last card keeps the endings found; the presenter's Reset clears them
function endingsFound(id) {
  let seen = [];
  try { seen = JSON.parse(localStorage.getItem(FOUND_KEY) || "[]"); } catch { seen = []; }
  if (id && !seen.includes(id)) { seen.push(id); try { localStorage.setItem(FOUND_KEY, JSON.stringify(seen)); } catch { /* private mode */ } }
  return seen.length;
}
function endingPicture(files, captions, fig = $("ending-pic")) {
  const L = S.texts.ending.labels;
  const frame = (file) => {
    const box = h("div", { class: "e-frame" });
    const holder = () => box.replaceChildren(h("div", { class: "e-ph" }, h("div", {}, h("b", {}, L.coming), h("span", {}, `${file}.jpg`))));
    const have = (S.texts.ending.files || {})[file];
    if (!have) { holder(); return box; }
    const img = h("img", { src: `/stage/endings/${have}`, alt: "" });
    img.addEventListener("error", holder);
    box.append(img);
    return box;
  };
  const frames = files.map(frame);
  frames.forEach((f, i) => f.classList.toggle("on", i === 0));
  const kids = [h("div", { class: "e-mat" }, ...frames)];
  if (files.length > 1) {                                             // two pictures (found, then recovering): real tabs
    const tabs = (captions || []).map((c, i) => h("button", { type: "button", class: `e-tab${i ? "" : " on"}`, onclick: () => show(i) }, c));
    const show = (i) => { frames.forEach((f, k) => f.classList.toggle("on", k === i)); tabs.forEach((t, k) => t.classList.toggle("on", k === i)); };
    kids.push(h("div", { class: "e-tabs" }, ...tabs));
    setTimeout(() => { if ($("outcome").open && frames[0].isConnected) show(1); }, 4200);
  }
  fig.replaceChildren(...kids);
}
// final: the last screen of the demo (both streets done): its buttons are Try another path and Start over.
// three: Walter's ending as the last screen, where his street alone can be played again:
// Start over (a quiet link) · Try another path for Rosa · Try another path for Walter
async function showEnding(out, goLabel, final = false, three = false) {
  const L = S.texts.ending.labels;
  const total = Object.keys(S.texts.ending.pictures).filter((k) => k !== "both_hospital").length, n = endingsFound(out.ending);
  $("ending-stamp").textContent = L.found;
  $("ending-count").textContent = L.count.replace("{n}", n).replace("{total}", total);
  $("ending-h-happened").textContent = L.happened; $("ending-h-did").textContent = L.did; $("ending-h-path").textContent = L.path;
  $("outcome-head").textContent = out.title || out.head;
  put($("outcome-rows"), ...(out.rows || []).map((r) => h("li", { class: r.main ? "main" : null },
    r.who === "police" || r.who === "heatcare" ? h("span", { class: `who-ic ${r.who}`, "aria-hidden": "true" }) : h("img", { class: "who-ic", src: faceOf(r.who), alt: "" }),
    h("p", {}, r.time ? h("time", {}, r.time) : null, h("b", {}, r.name), " ", r.text.charAt(0).toLowerCase() + r.text.slice(1)))));
  $("outcome-other").textContent = out.other || "";
  $("outcome-other").hidden = !out.other;
  put($("ending-did"), ...(out.did || []).map((d) => h("li", {}, d)));
  $("ending-without").textContent = out.without || "";
  $("ending-without").hidden = !out.without;
  put($("ending-flow"), ...(out.flow || []).map((f) => h("li", { class: `${f.who === "heatcare" ? "hcs" : ""}${f.last ? " last" : ""}` },
    h("span", { class: "h" }, f.who === "police" || f.who === "heatcare" ? h("span", { class: `who-ic ${f.who}`, "aria-hidden": "true" }) : h("img", { class: "who-ic", src: faceOf(f.who), alt: "" }), f.time || ""),
    f.text)));
  endingPicture(out.pictures || [], out.captions);
  $("ending-note").textContent = out.note || "";
  $("ending-note").hidden = !out.note;
  const C = S.texts.closing;
  three = three && final;
  $("outcome-retry").textContent = three ? C.again_rosa : S.texts.outcome.retry;
  $("outcome-go").textContent = three ? C.again_walter : final ? C.restart : goLabel;
  $("outcome-go").dataset.final = final ? "1" : "";
  $("outcome-over").textContent = C.restart;
  $("outcome-over").hidden = !three;
  const pick = await ask($("outcome"));
  if (three) return { go: "walter", over: "restart" }[pick] || pick;
  return final && pick === "go" ? "restart" : pick;
}
async function playEnding(out, sc) {
  sceneHold = true;
  render();                                                            // the line above the stage, and the bar, follow the scene
  if (sc) {
    await bookWait(sc.kind === "911" ? 4.6 : sc.kind === "stay" ? 1.2 : sc.kind === "police" ? 3.4 : 6.8);   // the walk to Elena's house, or the ambulance pulling up, in the stage's own time
    // a caption under the stage when the scene has one (it says only what the picture cannot)
    $("scenecard-text").textContent = sc.card ? sc.card.text : sc.text;
    $("scenecard-note").textContent = sc.card ? sc.card.note : sc.note;
    $("scenecard").classList.toggle("low", Boolean(sc.card));
    $("scenecard").classList.add("on");
    await wait(4200);
    $("scenecard").classList.remove("on");
    await wait(400);
  } else await wait(900);
  if (needsDana() === "referral") {                                    // her AC is still out: Dana arranges help on her phone first
    refWait = true; render();
    while (needsDana() === "referral") await wait(160);
    refWait = false; render();
    await wait(1500);                                                  // the line "You arranged help" is read
  }
  out = D.outcome || out;                                              // the same ending, now with what Dana arranged
  // the last screen when Walter's street is done and his ending has been seen; else Continue leads on to it
  const wo = D.walter_outcome, final = !out.bridge && (!wo || wo.key === walterEndSeen);
  const pick = await showEnding(out, out.bridge ? S.texts.outcome.go_walter : S.texts.outcome.go, final);
  if (pick === "retry") { sceneHold = false; await again(); return; }
  if (pick === "restart") { sceneHold = false; keepFound = true; $("btn-reset").click(); return; }
  if (out.bridge) {
    await showDayCard(out.bridge.line, out.bridge.sub, 2800);
    walterPicked = null;
    await act("demo", "walter_street");                                // his Thursday starts again: the clock goes back to 10:00
  }
  sceneHold = false;
  if (out.bridge && book && book.side !== "walter") { bridgeTurn = true; book.turnTo("walter"); }
  else if (out.bridge && S.texts.bridge_clock) showDayCard(S.texts.bridge_clock.line, S.texts.bridge_clock.sub, 2200);
  render();
}
// Back to Thursday 10:00 with the setup kept. The feeds restart from there, so what this page remembers by id is cleared.
let againTurn = false;            // the turn back to Rosa's street after "Try another path" is not a "Meanwhile"
let bridgeTurn = false;           // nor is the turn that follows the bridge card ("Across town, Walter…"): it has just been said
async function again() {
  againTurn = Boolean(book) && book.side !== "rosa";
  await act("demo", "replay");
  elenaAnswered = null; walterPicked = null; rxRosa = false; pinned.clear(); dismissed.clear(); danaKey = ""; closingSeen = null;
  callAsk = false; refWait = false; linger = null; rxToldUntil = 0; rxWhat = null;
  danaRead = D.feeds.dana.reduce((m, i) => Math.max(m, i.id), -1);
  if (book && book.side !== "rosa") book.turnTo("rosa");              // back to Rosa's street at once, not after the stage's own delay
  render();
}
// Walter's Thursday alone starts again from his first call (the clock goes back to 10:00); Rosa's story stays as it ended.
async function againWalter() {
  walterPicked = null; rxWhat = null; linger = null; pinned.clear(); dismissed.clear();
  await act("demo", "walter_street");
  closingSeen = null;
  if (book && book.side !== "walter") { bridgeTurn = true; book.turnTo("walter"); }
  else if (S.texts.bridge_clock) showDayCard(S.texts.bridge_clock.line, S.texts.bridge_clock.sub, 2200);
  render();
}
// The end: both streets are done. Walter's ending screen is the last screen
// (Try another path for Walter, Try another path for Rosa, Start over).
let closingSeen, closingDue = false, walterEndSeen = null;
function closingCheck() {
  const key = D.closing ? D.closing.key : null;
  if (closingSeen === undefined) { closingSeen = key; return; }
  if (!key) { closingSeen = null; return; }
  if (key === closingSeen || sceneHold || closingDue || beatOn() || lingering()) return;
  closingDue = true;
  setTimeout(async () => {
    closingDue = false;
    if (!D.closing || sceneHold || beatOn()) return;
    closingSeen = D.closing.key;
    const w = D.walter_outcome;
    if (w && w.key !== walterEndSeen) {                                 // Walter's ending screen is the last screen
      walterEndSeen = w.key;
      const pick = await showEnding(w, S.texts.ending.labels.go, true, true);
      if (pick === "retry") await again();
      else if (pick === "walter") await againWalter();
      else if (pick === "restart") { keepFound = true; $("btn-reset").click(); }
    }
    // (no summary card and no slogan card any more: the ending screens say who did what; the slogan opens the demo)
  }, 1800);
}
// Dana's choice: she asks the neighbor now, or she is in a meeting and nobody acts until the engine's own timer.
let passing = false;
// The same paper card serves two moments: Dana's choice, and (when the neighbor could not settle it) who is left.
let rxRosa = false;               // the pharmacist's tablet is out for Rosa, on her own street
let callAsk = false;              // "She calls her mom": the card asks how the call goes (nobody is really called)
function drawChoice() {
  const ch = S.texts.choice, c = D.dana_choice, last = !c && D.last_net && !rxRosa ? D.last_net : null;
  if (!D.last_net) rxRosa = false;
  if (!c) callAsk = false;
  const on = Boolean(c || last) && view === "family" && !danaFirst && !passing && !sceneHold && !beatOn() && !lingering();
  $("choice").hidden = !on;
  // the card has the stage to itself; so has the line beside Dana's phone, which would lie across the button
  $("btn-turn").classList.toggle("away", on || ((beatOn() || needsDana()) && !$("family").classList.contains("docked") && !rxOut()));
  // the street switch shows only once both streets' stories have ended: before that, a tap would turn the stage away
  // from the story being told (Rosa's ending leads on to Walter's street by itself), Dec 7
  $("btn-turn").classList.toggle("gone", !D.closing);
  // while a card or a "Got it" line is up, Dana's phone only shows: the story's choices are made on the stage
  // (read-only blocks taps inside her app, not scrolling: the card under the frame can always be read in full, Dec 7)
  const ro = on || beatOn() || Boolean(rosaAuto());
  $("dana-phone").classList.toggle("ro", ro);
  try {
    const root = $("dana-app").contentDocument.documentElement;
    root.classList.toggle("ro", ro);
    root.classList.toggle("beat", beatOn());              // a line about Mom is being read: the AC card above it folds to its title
  } catch { /* her app is still loading */ }
  if (!on) return;
  // each button carries what it does; when Rosa needs help, Dana's call comes first
  const set = (id, what, o, note, off = false) => { const b = $(id); b.dataset.act = what; b.hidden = false; b.disabled = off; b.querySelector("b").textContent = o.label; b.querySelector("small").textContent = note || o.note; };
  const lt = last && last.why === "help" ? ch.last_help : ch.last;
  $("choice-third").hidden = true;
  $("choice").classList.toggle("three", false);
  if (c && callAsk) {                                   // how does Dana's call go?
    $("choice-title").textContent = ch.calling.title; $("choice-sub").textContent = ch.calling.sub;
    set("choice-ask", "call_yes", ch.calling.yes); set("choice-busy", "call_no", ch.calling.no);
  } else if (c && c.alone) {                            // no neighbor on file: her own call, or nobody acts
    $("choice-title").textContent = ch.title; $("choice-sub").textContent = ch.why[D.episodes.rosa.reason] ? `${ch.why[D.episodes.rosa.reason]} ${ch.alone_note}` : ch.alone.sub;
    set("choice-ask", "call", ch.alone.call); set("choice-busy", "busy", ch.alone.busy, ch.alone.busy.note.replace("{timeout}", c.timeout));
  } else if (c) {
    $("choice-title").textContent = ch.title; $("choice-sub").textContent = ch.why[D.episodes.rosa.reason] || ch.sub;
    set("choice-ask", "ask", ch.ask); set("choice-busy", "busy", ch.busy, ch.busy.note.replace("{timeout}", c.timeout));
    // she can try her mom herself first; after one unanswered call the option stays, greyed, with when
    set("choice-third", "call", ch.call, c.called ? ch.call.used.replace("{time}", c.called) : ch.call.note, Boolean(c.called));
    $("choice").classList.toggle("three", true);
  } else {
    $("choice-title").textContent = lt.title; $("choice-sub").textContent = last.lead;
    if (last.why === "help") { set("choice-ask", "e911", lt.e911); set("choice-busy", "reach", lt.reach); }   // she is with Rosa: 911 first
    else { set("choice-ask", "rx", lt.rx); set("choice-busy", "reach", lt.reach); $("choice-busy").hidden = !last.can_reach; }
  }
  $("choice").classList.toggle("last", Boolean(last));
}
// What an answer on the card does.
async function choose(what) {
  if (what === "ask") return act("dana", "ask");
  if (what === "busy") return danaBusy();
  if (what === "call") { callAsk = true; return render(); }
  if (what === "call_yes") { callAsk = false; return act("dana", "call_mom", { answer: true }); }
  if (what === "call_no") {
    const c = D.dana_choice;
    callAsk = false;
    await act("dana", "call_mom", { answer: false });
    if (!c || !c.alone) return;                        // with a neighbor on file: back to the card, that option greyed
    passing = true; render();                          // nobody else to ask: the line is read, then time moves on
    await wait(2600);
    passing = false;
    return clock({ to: c.to });
  }
  if (!D.last_net) return;
  if (what === "e911") return act("elena", "call_911");   // Elena's own call, on the spot: no time passes
  await clock({ minutes: 5 });                       // a few minutes pass: the pharmacist gets to her name, or Dana gets through
  if (what === "reach") return act("dana", "reached");
  rxRosa = true; danaHand = "out"; render();         // the pharmacy's tablet comes out, with Rosa's name on top
}
// Rosa's pharmacy logs nothing: half an hour passes and HeatCare goes back to Dana (a choice of the person trying it)
async function rxSilent() {
  if (passing || !D.last_net) return;
  const p = S.texts.choice.rx_passing, t = D.dana_choice ? D.dana_choice.timeout : 30;
  passing = true; render();
  await showDayCard(p.line.replace("{timeout}", t), p.sub, 3000);
  passing = false;
  await clock({ minutes: t });
  await act("pharmacist", "silent", { person: "rosa" });
}
async function rosaSilent() {
  const c = D.rosa_silent;
  if (!c || passing) return;
  passing = true; render();
  const p = S.texts.choice.silent_passing;
  await showDayCard(p.line, p.sub, 2800);
  passing = false;
  await clock({ to: c.to });
}
async function danaBusy() {
  const c = D.dana_choice;
  if (!c || passing) return;
  passing = true; render();
  const p = S.texts.choice.passing;
  await showDayCard(p.line.replace("{timeout}", c.timeout), p.sub, 2800);
  passing = false;
  await clock({ to: c.to });
}

// the paper clock on the weather card: the hands sweep forward to the new time on each Next event (an hour or more:
// one extra turn of the minute hand; across a night: one turn of the hour hand too). Never backwards, except a reset.
let clockAt = null, clockRaf = 0, handH = 0, handM = 0;
function setClock() {
  const t = S.forecast.findIndex((d) => d.day === D.day) * 1440 + Math.round(hourOf(D.time) * 60);
  const toH = ((t % 720) / 720) * 360, toM = ((t % 60) / 60) * 360;
  const put = (a, b) => { $("hc-hour").setAttribute("transform", `rotate(${a})`); $("hc-min").setAttribute("transform", `rotate(${b})`); };
  if (clockAt === null || t < clockAt || still()) { cancelAnimationFrame(clockRaf); clockAt = t; handH = toH; handM = toM; put(toH, toM); return; }
  if (t === clockAt) return;
  const delta = t - clockAt; clockAt = t;
  const fromH = handH % 360, fromM = handM % 360;
  const endH = fromH + ((toH - fromH + 360) % 360) + (delta >= 720 ? 360 : 0);
  const endM = fromM + ((toM - fromM + 360) % 360) + (delta >= 60 ? 360 : 0);
  const t0 = performance.now(), dur = delta >= 720 ? 1600 : 1100;
  cancelAnimationFrame(clockRaf);
  const step = (now) => {
    const k = Math.min(1, (now - t0) / dur), e = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
    handH = fromH + (endH - fromH) * e; handM = fromM + (endM - fromM) * e; put(handH, handM);
    if (k < 1) clockRaf = requestAnimationFrame(step);
  };
  clockRaf = requestAnimationFrame(step);
}
function skyNow() {
  setClock();
  const today = D.forecast_today;
  const scene = $("scene");
  scene.dataset.level = today.heat_risk;
  scene.classList.toggle("night", isNight(hourOf(D.time)));
  $("temp").textContent = `${today.high_f}°`;
  $("lvl-text").textContent = `Level ${today.heat_risk} · ${today.label}`;                 // number and word, never colour alone
  $("lvl-text").setAttribute("fill", today.heat_risk <= 1 ? "#3a2a00" : "#fff");
  $("lvl-box").setAttribute("fill", SUN[today.heat_risk].c);
  $("when").textContent = `${FULL[D.day]} ${D.time} · Mesa, Arizona`;
}

async function sky() {
  if (animating) { skyAgain = true; return; }
  const idx = S.forecast.findIndex((d) => d.day === D.day);
  const level = D.forecast_today.heat_risk;
  if (shown === null || idx < shown.idx) {                    // first draw, or a reset: no ceremony
    $("sun").classList.add("jump");
    drawSun(level); skyNow(); putSun(sunPlace(hourOf(D.time)));
    void $("sun").getBoundingClientRect();
    $("sun").classList.remove("jump");
    shown = { idx, level };
    return;
  }
  if (idx > shown.idx) {                                      // a new day: the sun sets, the night passes, it rises changed
    lock(true);
    if (book) book.holdLook(shown.level, false);              // the stage keeps the old day's sky until the night has passed
    danaHand = null; render();                                // (Dec 11) her phone closes: the stage shows the days passing
    tickDay(S.forecast[shown.idx]);                           // the chip stays on the day that is ending until the night has passed
    document.body.classList.add("carding");                   // the guide and open devices wait while the night passes
    putSun(SUNSET);
    $("scene").classList.add("night");
    // the page dims, the night comes under the dim, the days pass in the dark, then the new day lights up
    $("book").classList.add("dusk");
    await wait(still() ? 0 : 600);
    if (book) book.holdLook(shown.level, true);
    // the days in between pass in the dark, one by one on the day chip (Tue, Wed, then Thu)
    for (let i = shown.idx + 1; i < idx && !still(); i++) { tickDay(S.forecast[i]); await wait(520); }
    await wait(still() ? 0 : 300);
    if (book) { book.holdLook(level, isNight(hourOf(D.time))); book.holdLook(null); }
    $("book").classList.remove("dusk");
    $("sun").classList.add("jump");
    putSun(SUNRISE);
    drawSun(level);
    void $("sun").getBoundingClientRect();
    $("sun").classList.remove("jump");
    shown = { idx, level };
    skyNow();
    putSun(sunPlace(hourOf(D.time)));
    tickDay(D.forecast_today);
    const T = S.texts.day_title;
    await showDayCard(T ? T.line.replace("{day}", FULL[D.day] || D.day).replace("{time}", clock12(D.time)) : D.day,
      T ? T.sub.replace("{f}", D.forecast_today.high_f).replace("{level}", level).replace("{label}", level >= 4 ? T.peak : D.forecast_today.label) : `${D.forecast_today.high_f}°F · Level ${level} · ${D.forecast_today.label}`,
      2600, true);
    lock(false);
    if (skyAgain) { skyAgain = false; sky(); }
    return;
  }
  skyNow();
  putSun(sunPlace(hourOf(D.time)));
}

// days after the story's last day (Thursday, the peak) are shown greyed: the forecast goes on, the story does not
const afterStory = (day) => S.forecast.findIndex((d) => d.day === day) > S.forecast.findIndex((d) => d.day === S.last_day);
function drawWeek7() {
  $("week7").replaceChildren(...S.forecast.map((d) => {
    const icon = sv("svg", { viewBox: "-16 -16 32 32", "aria-hidden": "true" });
    icon.append(...rays(d.heat_risk, 6.4), sv("circle", { r: 6.4, fill: SUN[d.heat_risk].c }));
    return h("div", { class: afterStory(d.day) ? "after" : null, "aria-current": d.day === D.day ? "true" : null, title: `${d.day}: ${d.high_f}°F, Level ${d.heat_risk} · ${d.label}` }, icon, `${d.day} · ${d.heat_risk}`);
  }));
}

// -- the relay and the rings: who has the check-in now ------------------------------------------------------
// idle, turn (waiting on this person), passed (handed on), help, ok (confirmed here), off (not taking part).

const SIGN = { turn: "…", help: "!", ok: "✓", passed: "→", idle: "", off: "" };
function mark(id, state) {
  const node = $(id);
  for (const c of [...node.classList]) if (c.startsWith("st-")) node.classList.remove(c);
  node.classList.add(`st-${state}`);
  const text = node.querySelector("text");
  if (text) text.textContent = SIGN[state];
  const badge = node.querySelector(".badge");
  if (badge) badge.style.display = SIGN[state] ? "" : "none";
}
function seg(id, state) { $(id).setAttribute("class", `seg keep ${state}`); }

function drawRelay() {
  const r = D.episodes.rosa, w = D.episodes.walter;
  const st = { rosa: "idle", dana: "idle", elena: D.setup.contact_declined ? "off" : "idle", rx: "idle" };
  let reach = 0, line = "lit";
  if (r.state === "AWAITING_ELDER") st.rosa = "turn";
  else if (r.state === "PRIMARY_ALERTED") { st.rosa = "help"; st.dana = "turn"; reach = 1; }
  else if (r.state === "BACKUP_CALLING" || r.state === "BACKUP_CHECKING") { st.rosa = "help"; st.dana = "passed"; st.elena = "turn"; reach = 2; }
  else if (r.state === "NEEDS_PERSON") {
    const told = Boolean(D.outcome);                                     // a person has made the last call: nobody is being asked now
    const rxDone = told || Boolean(D.summary) || Boolean(D.referral);    // the pharmacy has had its turn: it is with Dana again
    st.rosa = "help"; st.dana = told ? "passed" : "turn"; if (r.local_contact_asked) st.elena = "passed"; st.rx = rxDone ? "passed" : "turn"; reach = 3; line = "help";
  }
  else if (r.state === "CONFIRMED") {
    const order = ["rosa", "dana", "elena", "rx"];
    reach = order.indexOf({ self: "rosa", family: "dana", local_contact: "elena", pharmacist: "rx" }[r.closed_by]);
    order.forEach((who, k) => { if (k < reach && st[who] !== "off") st[who] = "passed"; });
    st[order[reach]] = "ok"; st.rosa = "ok"; line = "ok";
    if (r.local_contact_asked && st.elena === "idle") st.elena = "passed";                 // she was asked, whoever confirmed in the end
    // the good news reaches Dana whoever confirmed: her place on the line turns green too
    if (r.has_primary && D.feeds.dana.some((i) => i.kind === "status" && i.ok)) { st.dana = "ok"; reach = Math.max(reach, 1); }
  }
  for (const who of ["rosa", "dana", "elena", "rx"]) mark(`rl-${who}`, st[who]);
  [1, 2, 3].forEach((k) => seg(`seg-${k}`, reach >= k ? line : ""));
  // HeatCare is calling Elena on Dana's behalf: the stretch from Dana to Elena runs while it rings
  if (D.pending.elena && D.pending.elena.call === "request") $("seg-2").classList.add("flow");
  mark("ring-rosa", st.rosa); mark("ring-dana", st.dana); mark("ring-elena", st.elena);

  const ws = { walter: "idle", rx: "idle" };
  let wline = "";
  const hush = rosaFirst();                                              // Walter's lane waits (no blinking) while Rosa's story is told
  if (hush) { /* idle */ }
  else if (w.state === "AWAITING_ELDER") ws.walter = "turn";
  else if (w.state === "NEEDS_PERSON") { ws.walter = "help"; ws.rx = "turn"; wline = "help"; }
  else if (w.state === "CONFIRMED") { ws.walter = "ok"; if (w.closed_by === "pharmacist") { ws.rx = "ok"; wline = "ok"; } }
  mark("wl-walter", ws.walter); mark("wl-rx", ws.rx); seg("wseg", wline);
  mark("ring-walter", ws.walter);
  mark("ring-rx", st.rx === "turn" || ws.rx === "turn" ? "turn" : st.rx === "ok" || ws.rx === "ok" ? "ok" : "idle");
  $("hit-rosa").classList.toggle("hot", r.reason === "ac");
  // (the relay line shows people and their states only: HeatCare itself is the light on the stage, see orbFrame)
}

// -- HeatCare on the relay line: who HeatCare has just handed the check-in to ----------------------------------
// HeatCare has no body on the stage, so each time it hands the check-in to a person (texts Rosa, alerts Dana, calls
// Elena, flags the pharmacy, calls Walter) a small HeatCare disc shows it. Two layouts, ?hc=a or ?hc=b (default b):
//   a: the disc travels along the line, from the person who had the turn to the next one, and rests on that person
//   b: HeatCare is a node of its own at the head of each lane; a paper string arcs from it to the person it asked
const HC_MODE = new URLSearchParams(location.search).get("hc") === "a" ? "a" : "b";
// Recording mode: "?video" hides the presenter's helpers and moves on by itself; "?video=<line>" plays one line (video.js)
const VIDEO = new URLSearchParams(location.search).get("video");
if (VIDEO !== null) document.body.classList.add("video");
const HC_X = { rosa: 250, dana: 500, elena: 750, rx: 1000, walter: 1200, wrx: 1360 };
const HC_HUB = { rosa: 132, walter: 1112 };
const NS = "http://www.w3.org/2000/svg";
const svgEl = (tag, attrs) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); return e; };
let hcLayer = null;
const hcAt = { rosa: null, walter: null };
function hcBuild() {
  if (hcLayer) return;
  const host = $("seg-1").parentNode;
  hcLayer = svgEl("g", { class: `keep hc hc-${HC_MODE}`, "aria-hidden": "true" });
  host.insertBefore(hcLayer, host.querySelector(".relay-h"));     // the lane headings stay on top of the string
  for (const lane of ["rosa", "walter"]) {
    const g = svgEl("g", { class: "hc-lane", id: `hc-${lane}` });
    if (HC_MODE === "b") {
      const hub = svgEl("g", { class: "hc-hub", transform: `translate(${HC_HUB[lane]},822)` });
      hub.append(svgEl("circle", { class: "hc-paper", r: 21 }), svgEl("circle", { class: "hc-dot", r: 7 }));
      const t = svgEl("text", { class: "relay-n keep", x: HC_HUB[lane], y: 872, "text-anchor": "middle" }); t.textContent = "HeatCare";
      g.append(svgEl("path", { class: "hc-string", d: "" }), hub, t);
    }
    const disc = svgEl("g", { class: "hc-disc", opacity: "0" });
    disc.append(svgEl("circle", { class: "hc-paper", r: 16 }), svgEl("circle", { class: "hc-dot", r: 6 }));
    g.append(disc);
    hcLayer.append(g);
  }
}
function hcArc(x0, x1) { const mid = (x0 + x1) / 2; return `M${x0 + 16},808 Q${mid},770 ${x1 + 22},795`; }
function handoff(st, ws) {
  hcBuild();
  const pick = (order, states) => { for (let k = order.length - 1; k >= 0; k--) if (states[order[k]] === "turn") return order[k]; return null; };
  const lanes = { rosa: pick(["rosa", "dana", "elena", "rx"], st), walter: (({ walter, rx }) => rx === "turn" ? "wrx" : walter === "turn" ? "walter" : null)(ws) };
  for (const lane of ["rosa", "walter"]) {
    const to = lanes[lane], from = hcAt[lane];
    const g = $(`hc-${lane}`), disc = g.querySelector(".hc-disc"), str = g.querySelector(".hc-string");
    g.classList.toggle("on", Boolean(to));
    if (to === from) continue;
    hcAt[lane] = to;
    if (!to) { disc.setAttribute("opacity", "0"); if (str) str.setAttribute("d", ""); continue; }
    const x1 = HC_X[to];
    const x0 = HC_MODE === "b" ? HC_HUB[lane] : from ? HC_X[from] : x1;
    const path = HC_MODE === "b" ? hcArc(x0, x1) : `M${x0 + 22},795 L${x1 + 22},795`;
    if (str) { str.setAttribute("d", path); }
    const line = svgEl("path", { d: path }), len = line.getTotalLength ? (() => { hcLayer.append(line); const L = line.getTotalLength(); return L; })() : 0;
    const t0 = performance.now(), dur = still() || !len ? 0 : 1100;
    const step = (now) => {
      const k = dur ? Math.min(1, (now - t0) / dur) : 1, e = 1 - Math.pow(1 - k, 3);
      const p = len ? line.getPointAtLength(len * e) : { x: x1 + 22, y: 795 };
      disc.setAttribute("transform", `translate(${p.x},${p.y})`);
      disc.setAttribute("opacity", "1");
      if (str) str.style.strokeDashoffset = String(len * (1 - e));
      if (k < 1) requestAnimationFrame(step); else { line.remove(); disc.classList.add("rest"); }
    };
    disc.classList.remove("rest");
    if (str) { str.style.strokeDasharray = `${len}`; }
    requestAnimationFrame(step);
  }
}

// -- what opens when a person is tapped ------------------------------------------------------------------

const pinned = new Set();       // opened by hand
const dismissed = new Set();    // closed by hand, until the people who can act change
let focusKey = "";
const isOpen = (who) => pinned.has(who) || (D.focus.includes(who) && !dismissed.has(who));
const POP_OF = { rosa: "rosa-pop", elena: "blk-elena", walter: "blk-walter" };
// The person whose move it is keeps the phone open: with it shut there would be nothing left to press (each "nobody
// answers" path has its own button on the device). The × is hidden meanwhile, and a click on the person answers
// with the guide's hop instead of closing.
const mustAct = (w) => Boolean(D) && D.focus.includes(w) && !(rosaFirst() && w === "walter") && lingering() !== w;
function toggle(who) {
  // what is on screen decides: a device shown only because HeatCare's reply is still being read closes too (× = read)
  const shown = device === who && !$(POP_OF[who]).hidden;
  if (shown && mustAct(who)) { waitBump(); return; }
  if (shown || (isOpen(who) && device === who)) {
    if (lingering() === who) {
      const a = who === "rosa" && rosaAuto();
      if (a) autoAck.add(`${D.run}-${D.replay}-${a.id}`);
      if (linger && linger.who === who) linger = null;
    }
    pinned.delete(who); dismissed.add(who);
  } else { dismissed.delete(who); pinned.add(who); device = who; }
  render();
}

// One device at a time, in the slot on the right: the person who can act now first. Anyone else who is waiting is a
// small button above it, so nobody is lost and the picture is not crowded.
const DEVICES = { rosa: "Rosa's phone", elena: "Elena's phone", walter: "Walter's landline" };
const sideOf = (who) => (who === "walter" ? "walter" : "rosa");
let device = null;            // the device in the slot now
function waiting(who) {
  if (who === "rosa") return D.pending.optin === "rosa" ? "new text" : D.focus.includes("rosa") ? "new text" : "";
  if (who === "elena") return D.pending.elena ? "ringing" : D.pending.optin === "elena" ? "new text" : "";
  return D.pending.walter ? "ringing" : "";
}
function drawPops() {
  const key = D.focus.join();
  if (key !== focusKey) { dismissed.clear(); focusKey = key; device = null; }
  const open = Object.keys(DEVICES).filter(isOpen);
  // the device and the stage agree: by default, the person on the side the stage is showing
  // (after "Try another path" the stage is already on its way back to Rosa: Walter's phone stays shut meanwhile)
  const side = book ? (againTurn ? "rosa" : book.side) : "rosa";
  // a device on the other street never opens over this one: the turn button pings instead
  const here = (w) => !book || sideOf(w) === side;
  if (!open.includes(device) || !here(device)) device = open.find((w) => here(w) && D.focus.includes(w)) || open.find(here) || null;
  if (lingering() && here(lingering())) device = lingering();          // what HeatCare said back is still being read
  if (book) book.setSubject(device);
  // a passage card has the stage to itself; so has the choice card: a phone someone opened by clicking a person
  // waits until the choice is made (in the guided story no phone is open under that card)
  const alone = passing || !$("choice").hidden;
  $("rosa-pop").hidden = device !== "rosa" || alone;
  $("blk-elena").hidden = device !== "elena" || alone;
  $("blk-walter").hidden = device !== "walter" || alone;
  for (const w of Object.keys(POP_OF)) $(POP_OF[w]).classList.toggle("must", mustAct(w));
  const others = open.filter((w) => w !== device && sideOf(w) === side);      // the other street's people wait there
  const far = open.find((w) => sideOf(w) !== side && waiting(w));
  $("btn-turn").dataset.ping = far && !(rosaFirst() && sideOf(far) === "walter") ? waiting(far) : "";
  $("devswitch").hidden = !others.length;
  $("devswitch").replaceChildren(...others.map((w) => h("button", { type: "button", class: waiting(w) ? "wait" : "", onclick: () => { device = w; if (book) book.turnTo(sideOf(w)); render(); } },
    h("img", { class: "mini", src: faceOf(w), alt: "" }), DEVICES[w], waiting(w) ? h("small", {}, ` · ${waiting(w)}`) : null)));
  sizeDevice();
  tuckRelay();
  frameBook();
}
// Rosa's phone is drawn the same size as Dana's, as far as the slot's height allows.
function sizeDevice() {
  const dev = [...document.querySelectorAll(".pops .devphone, .pops .landline")].find((p) => !p.closest(".pop").hidden);
  if (!dev) return;
  if (dev.classList.contains("landline")) {                  // the desk phone: as large as the room allows, up to its own size
    dev.style.zoom = 1;
    const pic = $("scenewrap").clientHeight * (748 / 884) - 20 - 70 - ($("devswitch").hidden ? 0 : 50);
    dev.style.zoom = Math.max(0.5, Math.min(1.15, pic / Math.max(1, dev.getBoundingClientRect().height)));
    return;
  }
  // On a call, Elena's phone may come down over the relay line (the line has nothing to say while she listens):
  // the phone is drawn larger, up to a third more than Dana's, so what she hears can be read on a small screen.
  const call = dev.id === "elena-phone" && $("elena").classList.contains("call");
  // Rosa's and Elena's phones come down over the relay line too (Dec 9): what they have to read was about 10 px tall on
  // a laptop, and while a phone is open the line under it has nothing new to say. They stop above the clock bar.
  const pic = $("scenewrap").clientHeight;
  const room = pic - 20 - 70 - ($("devswitch").hidden ? 0 : 50);
  // As with Dana's phone, a phone that would be small is made shorter first (its thread scrolls), so the text she
  // has to read is not 7 px tall on a laptop: at least STAGE_SHORT of its own height stays in view. A call screen
  // is not cut: it does not scroll, its keys are at the bottom, and its words are large already.
  let z = Math.max(0.42, Math.min(danaZoom * (call ? 1.35 : 1), room / 888)), cut = 0;
  const zz = Math.min(PHONE_READ, room / STAGE_SHORT);
  if (!dev.querySelector(".devscreen.call") && z < PHONE_READ && zz > z) { z = zz; cut = Math.round(room / z); }
  dev.style.height = cut ? `${cut}px` : "";
  dev.style.zoom = z;
}
// A face or a name on the relay line that an open phone covers, or cuts in half, steps out until the phone is put
// away: half a circle beside the phone's edge reads as a mistake. The line itself runs on behind the phone.
function tuckRelay(again = true) {
  const dev = hand ? null : [...document.querySelectorAll(".pops .devphone, .pops .landline")].find((p) => !p.closest(".pop").hidden);
  const r = dev && dev.getBoundingClientRect();
  for (const el of document.querySelectorAll("#scene .node.keep, #scene .relay-n, #scene .relay-h")) {
    const b = r && el.getBoundingClientRect();
    el.classList.toggle("under", !!r && b.right > r.left - 8 && b.left < r.right + 8 && b.bottom > r.top && b.top < r.bottom);
  }
  clearTimeout(tuckT);
  if (again) tuckT = setTimeout(() => tuckRelay(false), 520);     // once more when the phone has finished coming in
}
// Tell the paper theatre how much of the picture the open cards leave free (its camera works around them).
function frameBook() {
  if (!book || $("family").hidden) return;
  // (in the handover's wide shot the whole street is seen: Rosa's hidden phone takes its room only as the camera goes in)
  const open = [...document.querySelectorAll(".pops .pop")].filter((p) => !p.hidden && !(hand && !hand.pushed && p.id === "rosa-pop"));
  const c = $("book").getBoundingClientRect();
  const left = open.length ? Math.min(...open.map((p) => p.getBoundingClientRect().left)) : c.right;
  book.setFrame((left - c.left - 12) / Math.max(1, c.width));
}

// -- pieces ---------------------------------------------------------------------------------------------

const head = (initial, name, sub, state) => h("div", { class: "call-h" },
  h("span", { class: "dot" }, initial), h("div", {}, name, h("small", {}, sub)), h("span", { class: "state" }, state));
// Inside a card that already carries the phone's name: only the last-contact line and the state, no second title.
const subhead = (sub, state) => h("div", { class: "call-h sub" }, h("div", {}, h("small", {}, sub)), h("span", { class: "state" }, state));
const wave = () => h("div", { class: "wave", "aria-hidden": "true" }, Array.from({ length: 14 }, () => h("i")));
const put = (node, ...kids) => node.replaceChildren(...kids.flat().filter((k) => k != null && k !== false));
// HeatCare's avatar on the phones: the round icon of the logo (a dark disc with the H mark). Its teal rings show the
// call: "ringing" (calm ripples going out), "speaking" (a voice pulse) or "idle" (texts: one still ring).
function hcAvatar(state) {
  return h("span", { class: "av hcav", "data-call-state": state, role: "img", "aria-label": "HeatCare" },
    h("i", { class: "hcav-ring r1", "aria-hidden": "true" }), h("i", { class: "hcav-ring r2", "aria-hidden": "true" }), h("i", { class: "hcav-frame", "aria-hidden": "true" }),
    h("span", { class: "hcav-disc" }, h("img", { src: "/assets/brand/logo-mark.svg", alt: "" })));
}
const keyButton = ([k, label], onclick) => h("button", { class: "key", type: "button", onclick }, k, h("small", {}, label));

// Elena: a phone. Her texts with HeatCare (the invitation at setup), or a call: first the incoming-call screen
// (answer, or don't pick up), then the call itself with what she hears as captions and the keys she can press.
let elenaAnswered = null;      // the call Elena picked up on this screen
let elenaHeard = 0;            // when she picked up (the page's clock): the captions follow the voice from there
// What she hears, as captions: the engine's script split into its sentences (the words are not changed). Each one
// appears when the voice gets to it; the one being said is bright, the ones already said grey. The question stands
// out; the "Press 1..." lines sit quieter above the keys. When the voice has finished, all of it reads normally.
const SPEAK = 95;              // milliseconds a word, for the captions (faster than speech: nobody waits for a demo)
function captions(text) {
  const cut = text.match(/[^.?!]+[.?!]+(\s+|$)/g);
  const parts = cut && cut.join("") === text ? cut.map((p) => p.trim()) : [text];
  const hasAsk = parts.some((p) => p.endsWith("?"));
  let at = 0;
  const lines = parts.map((p) => {
    const kind = p.endsWith("?") ? "ask" : hasAsk && /^Press \d/.test(p) ? "how" : "ctx";
    const node = h("span", { class: kind, "data-at": String(at) }, p);
    at += p.split(/\s+/).length * SPEAK;
    node.dataset.end = String(at);
    return node;
  });
  return { lines, total: at + 400 };
}
// The call goes on after the voice has finished: the timer keeps counting and the wave changes its shape
// (speaking: tall and moving; her turn: a thin line, slowly breathing). One ticker, so a redraw changes nothing.
let callTick = 0;
const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
function tickCall() {
  const scr = $("elena");
  if (!scr.classList.contains("live")) { clearInterval(callTick); callTick = 0; return; }
  const t = performance.now() - elenaHeard, total = Number(scr.dataset.total || 0);
  const speaking = t < total;
  scr.classList.toggle("speaking", speaking);
  const timer = scr.querySelector(".timer");
  if (timer) { const s = Math.floor(t / 1000); timer.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; }
  for (const line of scr.querySelectorAll(".caption span")) {
    const at = Number(line.dataset.at), end = Number(line.dataset.end);
    line.classList.toggle("wait", speaking && !still() && t < at);
    line.classList.toggle("now", speaking && t >= at && t < end);
    line.classList.toggle("past", speaking && t >= end);
  }
}
const hasKey = () => Boolean(D.setup.has_key && D.setup.contact_opted_in && S.texts.key);
function drawElena() {
  const screen = $("elena");
  $("elena-time").textContent = D.time;
  const feed = D.feeds.elena;
  const ring = D.pending.elena;
  if (ring) {
    const item = feed.find((i) => i.id === ring.feed_id);
    const answered = elenaAnswered === ring.feed_id;
    const said = answered ? captions(item.text) : null;
    const three = KEYS[ring.call].length > 2;
    const why = S.texts.incoming_for ? S.texts.incoming_for[ring.call === "callback" ? "callback" : D.episodes.rosa.ask_button_used ? "ask" : "auto"] : "";
    screen.className = `devscreen call${answered ? " live speaking" : ""}${three ? " three" : ""}`;
    screen.dataset.total = said ? String(said.total) : "0";
    // a call that comes again: her phone shows the one she missed, and says this is the second (it is not the same call)
    const again = !answered && ring.again ? ring.again : null;
    put(screen,
      again ? h("div", { class: "missed" }, h("i", { "aria-hidden": "true" }, "✆"), h("span", {}, again.missed)) : null,
      h("div", { class: "caller" }, hcAvatar(answered ? "speaking" : "ringing"), h("strong", {}, "HeatCare"),
        h("small", {}, answered ? `Automated call · ${item.day} ${item.time}` : "Incoming call…"),
        again ? h("span", { class: "again" }, again.line) : null,
        answered ? h("span", { class: "timer", "aria-label": "Call time" }, "0:00") : why ? h("span", { class: "for" }, why) : null),
      answered
        ? [h("div", { class: "heard" },
            h("div", { class: "voice", "aria-hidden": "true" }, Array.from({ length: 23 }, (_, k) => h("i", { style: `--k:${k}` }))),
            h("div", { class: "hears", id: "elena-hears" }, "Elena hears"), h("p", { class: "caption", "aria-labelledby": "elena-hears" }, said.lines)),
          h("div", { class: "pad" }, KEYS[ring.call].map(([k, label]) => {
            const off = ring.call === "callback" && k === "3" && hasKey();
            return h("button", { type: "button", class: `pkey${off ? " off" : ""}`, disabled: off, onclick: async () => { await act("elena", "key", { key: k }); stay("elena", ring.call === "callback" && k === "2" ? 4200 : 2800); render(); } },
              h("b", {}, k), h("small", {}, label, off ? h("em", {}, S.texts.key.greyed) : null));
          }))]
        : h("div", { class: "answer" },
          h("button", { type: "button", class: "decline", onclick: () => act("elena", "no_pickup") }, h("i", { "aria-hidden": "true" }, "✕"), h("small", {}, "Don't pick up")),
          h("button", { type: "button", class: "accept", onclick: () => { elenaAnswered = ring.feed_id; elenaHeard = performance.now(); render(); } }, h("i", { "aria-hidden": "true" }, "✆"), h("small", {}, "Answer"))));
    if (answered) { tickCall(); if (!callTick) callTick = setInterval(tickCall, 100); }
    return;
  }
  // she has just pressed a key: the call is still on, and what HeatCare says back (for "she needs help": call 911 now,
  // we're letting Dana know) is said on the call screen, as large as the question was, before the story moves on
  const last = feed[feed.length - 1];
  if (lingering() === "elena" && last && last.kind === "line") {
    screen.className = "devscreen call live";
    put(screen,
      h("div", { class: "caller" }, hcAvatar("speaking"), h("strong", {}, "HeatCare"), h("small", {}, `Automated call · ${last.day} ${last.time}`)),
      h("div", { class: "heard" },
        h("div", { class: "voice", "aria-hidden": "true" }, Array.from({ length: 23 }, (_, k) => h("i", { style: `--k:${k}` }))),
        h("div", { class: "hears", id: "elena-hears" }, "Elena hears"),
        h("p", { class: "caption", "aria-labelledby": "elena-hears" }, ...last.text.split(/(?<=[.?!])\s+/).map((p) => h("span", { class: "ask" }, p)))));
    return;
  }
  screen.className = "devscreen msgs";
  const asked = D.pending.optin === "elena";
  const thread = [];
  let stamp = "";
  for (const i of feed) {
    const when = `${i.day} ${i.time}`;
    if (when !== stamp) { thread.push(h("div", { class: "stamp" }, when)); stamp = when; }
    if (i.kind === "in") thread.push(h("div", { class: "bub" }, i.text));
    else if (i.kind === "out") thread.push(h("div", { class: "bub me" }, i.text), h("div", { class: "deliv" }, "Delivered"));
    else if (i.kind === "line") thread.push(h("div", { class: "stamp said" }, `HeatCare said: ${i.text}`));
    else thread.push(h("div", { class: "stamp" }, `Call from HeatCare · ${i.state}`));
  }
  if (!feed.length) thread.push(h("div", { class: "stamp said" }, "No messages. HeatCare contacts Elena only if she agrees, and only when Rosa may need someone at the door."));
  const box = h("div", { class: "thread", tabindex: "0", "aria-label": "Elena's text messages" }, ...thread);
  put(screen,
    h("div", { class: "msg-h" }, h("span", { class: "back", "aria-hidden": "true" }, "‹"), hcAvatar("idle"), h("strong", {}, "HeatCare"), h("small", {}, "Text Message · SMS")),
    box,
    asked ? h("div", { class: "composer" }, h("div", { class: "suggest", "aria-label": "Quick replies: each sends exactly what it shows" },
      [["YES", "I agree"], ["STOP", "No, thanks"]].map(([k, label]) => h("button", { type: "button", class: k === "YES" ? "yes" : k === "STOP" ? "stop" : "", "aria-label": `Send “${k}”: ${label}`, onclick: () => act("elena", "reply", { text: k }) }, h("b", {}, k), h("small", {}, label))))) : null);
  box.scrollTop = box.scrollHeight;
}

// Walter: a landline on his side table. When HeatCare calls, it rings: he picks up, or lets it ring. Once he has
// picked up, he hears the message and answers with a key (1, 2 or 3) or just says yes.
let walterPicked = null;       // the call Walter picked up on this screen
// Walter presses 9 (or says yes): a moment of "calling 911" on his phone, then the story records it (simulated)
let walterConnecting = false;
function connect911() {
  if (walterConnecting) return;
  walterConnecting = true; render();
  setTimeout(() => { act("walter", "connect_911").catch(() => {}).finally(() => { walterConnecting = false; render(); }); }, 2200);
}
function drawWalter() {
  const box = $("walter");
  const feed = D.feeds.walter;
  const ring = D.pending.walter;
  const episode = D.episodes.walter;
  const calls = feed.filter((i) => i.kind === "call" && i.state !== "ringing");
  const keys = (live) => h("div", { class: "ll-keys" }, ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"].map((k) => {
    const meaning = live && KEYS.walter.find(([n]) => n === k);
    return meaning
      ? h("button", { type: "button", class: "lit", "aria-label": `Press ${k}: ${meaning[1]}`, onclick: () => act("walter", "key", { key: k }) }, k, h("small", {}, meaning[1]))
      : h("button", { type: "button", disabled: true, tabindex: "-1", "aria-hidden": "true" }, k);
  }));
  if (ring) {
    const item = feed.find((i) => i.id === ring.feed_id);
    const up = walterPicked === ring.feed_id;
    box.className = `landline ${up ? "up" : "ring"}`;
    put(box,
      h("div", { class: "ll-body" }, h("div", { class: "ll-hand", "aria-hidden": "true" }),
        h("div", { class: "ll-lcd" }, up ? "On a call · HeatCare" : "☎ Incoming call", h("small", {}, up ? `Automated call · ${item.day} ${item.time}` : "HeatCare"),
          !up && ring.again ? h("small", { class: "again" }, ring.again.line) : null),      // the 12:00 call is not the 10:00 one again
        keys(up)),
      up ? h("p", { class: "ll-cap", "aria-label": "What Walter hears" }, item.text) : null,
      h("div", { class: "ll-acts" }, up
        ? h("button", { type: "button", class: "say", onclick: () => act("walter", "key", { key: "yes" }) }, "Say “yes”")
        : [h("button", { type: "button", class: "pick", onclick: () => { walterPicked = ring.feed_id; render(); } }, "Pick up"),
          h("button", { type: "button", class: "let", onclick: () => act("walter", "no_answer") }, "Let it ring")]));
    return;
  }
  // he said he needs help: still on the same call, HeatCare offers to put him through to 911; he chooses
  const W9 = S.texts.walter_911, said911 = [...feed].reverse().find((i) => i.kind === "line" && i.auto === "911");
  if (D.walter_offer || walterConnecting) {
    box.className = "landline up offer";
    const nine = h("div", { class: "ll-keys" }, ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"].map((k) => (k === "9" && !walterConnecting
      ? h("button", { type: "button", class: "lit", "aria-label": `Press 9: ${W9.key}`, onclick: connect911 }, k, h("small", {}, W9.key))
      : h("button", { type: "button", disabled: true, tabindex: "-1", "aria-hidden": "true" }, k))));
    put(box,
      h("div", { class: "ll-body" }, h("div", { class: "ll-hand", "aria-hidden": "true" }),
        h("div", { class: "ll-lcd" }, walterConnecting ? "Calling 911 · simulated" : "On a call · HeatCare", h("small", {}, walterConnecting ? "Put through by HeatCare" : "Automated call")),
        nine),
      h("p", { class: "ll-cap", "aria-label": "What Walter hears" }, walterConnecting ? W9.connecting : [said911 ? `${said911.text} ` : "", W9.offer].join("")),
      walterConnecting ? null : h("div", { class: "ll-acts" },
        h("button", { type: "button", class: "say", onclick: connect911 }, W9.say),
        h("button", { type: "button", class: "let", onclick: () => act("walter", "hang_up") }, W9.hang)));
    return;
  }
  box.className = "landline";
  const last = calls.slice(-2).map((i) => h("small", {}, `${i.day} ${i.time} · call, ${i.state}`));
  const status = episode.state === "NEEDS_PERSON"
    ? h("span", { class: "pill crit" }, "Needs a person · nobody on file to ask")
    : episode.state === "CONFIRMED" ? h("span", { class: "pill ok" }, CONFIRMED_BY[episode.closed_by] || "✓ Confirmed") : null;
  put(box,
    h("div", { class: "ll-body" }, h("div", { class: "ll-hand", "aria-hidden": "true" }),
      h("div", { class: "ll-lcd" }, calls.length ? "Recent calls" : "Ready", ...(last.length ? last : [h("small", {}, "Enrolled at the pharmacy counter")])),
      keys(false)),
    status ? h("div", { class: "ll-state" }, status, episode.state === "NEEDS_PERSON" ? h("span", { class: "sub" }, "His pharmacy sees this.") : null) : null);
}

// The pharmacy's counter tablet, shown in the left column while the stage shows Walter's street: the person who
// watches over Walter is his pharmacist. Walter's card comes first, with what the pharmacist can log after calling.
let rxToldUntil = 0;              // Rosa's pharmacist has just logged: the tablet says who takes over, then goes away
let rxWhat = null;                // what the pharmacist arranged for Walter (chosen, not yet logged)
const rxTold = () => performance.now() < rxToldUntil;
// Before the heat (Dec 7): HeatCare's draft heat notes wait on the pharmacist's tablet; one tap approves them for Dana
let rxApprovedUntil = 0;
const rxReviewOpen = () => Boolean(D && D.rx_review && D.rx_review.state === "open");
const rxReviewShown = () => rxReviewOpen() || performance.now() < rxApprovedUntil;
// The tablet is a reminder: who HeatCare has pinned, in its order, and one door into the pharmacy's own web page,
// where the pharmacist reads why and logs what happened. Nothing is logged on the tablet itself.
const PT = () => S.texts.portal;
const RX_ORDER = ["rosa", "walter", "Gloria T."];
const rxKey = (row) => (row.name === "Rosa" ? "rosa" : row.name.startsWith("Walter") ? "walter" : row.name);
const rxHer = (key) => (key === "walter" || key === "Joe V." ? { pro: "he", obj: "him", poss: "his" } : { pro: "she", obj: "her", poss: "her" });
const rxStreet = () => ((rxRosa || rxTold()) && (!book || book.side === "rosa") ? "rosa" : "walter");
// everyone on today's list, with HeatCare's pins first, in its order (Gloria T. has no family: the pharmacy is her net)
function rxPeople() {
  const frozen = portal ? portal.pinned : [];
  const all = D.roster.rows.map((row) => {
    const key = rxKey(row), ep = D.episodes[key] || null;
    const pinned = frozen.includes(key) || (ep ? ep.state === "NEEDS_PERSON" : key === "Gloria T." && row.status !== "confirmed");
    return { key, row, ep, pinned };
  });
  const pins = all.filter((p) => p.pinned).sort((a, b) => RX_ORDER.indexOf(a.key) - RX_ORDER.indexOf(b.key));
  pins.forEach((p, i) => { p.rank = i + 1; });
  return { all, pins };
}
const rxName = (p) => (p.key === "rosa" || p.key === "walter" ? S.people[p.key].full_name : p.row.name);
// why HeatCare put a person where it did: one sentence, a few labels, and the short line under the name in the list
function rxWhy(p) {
  const T = PT();
  if (p.key === "Gloria T.") return { why: T.gloria.why, chips: T.gloria.chips, line: T.gloria.line };
  const tl = p.row.timeline.join(" | "), reason = ["ac", "help"].includes(p.ep.reason) ? p.ep.reason : "no_reply";
  const rec = T.people[p.key], today = D.forecast_today;
  const meds = T.chips.meds.replace("{n}", rec.heat.length), lineMeds = T.line.meds.replace("{n}", rec.heat.length);
  const level = T.chips.level.replace("{level}", today.heat_risk).replace("{high}", today.high_f);
  const red = ["r", T.chips[reason]];
  if (p.key === "rosa") {
    const door = /no answer at the door/.test(tl), elena = /local contact/.test(tl);
    const W = T.why.rosa;
    return { why: W[reason] + (elena ? W.both : W.dana) + W.meds,
      chips: [door ? ["r", T.chips.door] : null, red, ["", level], ["", meds], ["", T.chips.alone]].filter(Boolean),
      line: [T.line[reason], door ? T.line.door : elena ? T.line.both : T.line.dana, lineMeds].join(", ") };
  }
  const said = (tl.match(/(\d\d:\d\d) replied [23]/) || [])[1] || "12:00";
  const W = T.why.walter;
  return { why: W[reason].replace("{time}", said) + W.alone,
    chips: [red, ["", T.chips.nobody], ["", level], ["", meds], ["", T.chips.alone_landline]],
    line: [T.line[reason], T.line.nobody, lineMeds].join(", ") };
}
// what HeatCare and people did, from the list's own timeline, in full sentences (HeatCare's steps marked in teal)
function rxSteps(p) {
  const T = PT().tl, f = rxHer(p.key), voice = p.ep ? p.ep.channel === "voice" : false;
  const name = p.key === "rosa" ? "Rosa" : p.key === "walter" ? "Walter" : p.row.name.split(" ")[0];
  const fill = (t, x = {}) => t.replace(/\{(\w+)\}/g, (_m, k) => (k in x ? x[k] : k === "name" ? name : f[k]));
  const out = [];
  for (const line of p.row.timeline) {
    const m = line.match(/^(\d\d:\d\d) (.*)$/);
    if (!m) continue;                                       // "no family on file": the header says it
    const [, at, x] = m;
    let hc = true, bad = false, text;
    const rep = x.match(/^replied ([123])$/);
    if (x === "text") text = fill(T.text);
    else if (x === "call") text = fill(T.call);
    else if (x === "call — no answer") { text = fill(T.call_no); bad = true; }
    else if (rep) { hc = false; text = fill(voice ? T.pressed : T.replied, { n: rep[1], reply: PT().replies[rep[1]] }); }
    else if (x === "unclear reply") { hc = false; text = fill(T.unclear); }
    else if (x === "auto-reply 211") text = fill(voice ? T.auto211_voice : T.auto211_text);
    else if (x === "auto-reply 911") text = fill(T.auto911);
    else if (x === "family notified") text = fill(p.key === "rosa" ? T.family_dana : T.family);
    else if (x === "local contact asked") text = fill(T.ask_elena);
    else if (x === "local contact called") text = fill(p.key === "rosa" ? T.knock_elena : T.knock);
    else if (x === "local contact called — no answer") { text = fill(T.knock_no); bad = true; }
    else if (x === "called again — no answer") { text = fill(T.again_no); bad = true; }
    else if (/^local contact saw/.test(x)) { hc = false; text = fill(T.saw); }
    else if (x === "local contact: needs help") { hc = false; bad = true; text = fill(T.needs_help); }
    else if (x === "local contact: no answer at the door") { hc = false; bad = true; text = fill(T.door); }
    else if (/^family reached/.test(x)) { hc = false; text = fill(T.reached); }
    else if (/^pharmacist logged: /.test(x)) { hc = false; text = fill(T.logged, { what: x.replace("pharmacist logged: ", "") }); }
    else { hc = false; text = x.charAt(0).toUpperCase() + x.slice(1); }
    out.push({ at, hc, bad, text });
  }
  return out;
}
function drawRxTablet() {
  if (rxReviewShown()) return drawRxReviewTablet();
  const T = PT(), r = D.roster, who = rxStreet();
  const { all, pins } = rxPeople();
  const mine = all.find((p) => p.key === who);
  const STATUS = { confirmed: "Confirmed", no_response: "No response", needs_help: "Needs help" };
  const face = (p) => (p.key === "rosa" || p.key === "walter" ? h("img", { src: faceOf(p.key), alt: "" }) : h("span", { class: "ini" }, p.row.name.split(" ").map((x) => x[0]).join("")));
  const row = (p, n) => h("div", { class: "rxr" }, n ? h("span", { class: "n" }, String(n)) : null, face(p), h("b", {}, rxName(p)),
    h("span", { class: `rxpill ${p.row.status}` }, STATUS[p.row.status]));
  const first = pins[0];
  const logged = mine ? mine.row.timeline.filter((l) => /pharmacist/.test(l)).pop() : null;
  const note = rxTold() && D.rx_told ? h("div", { class: "rxdone", role: "status" }, `✓ ${D.rx_told}`)
    : logged && !pins.some((p) => p.key === who) ? h("div", { class: "rxdone", role: "status" }, `✓ ${logged}`)
    : pins.length ? h("div", { class: "rxpin", role: "status" }, h("b", {}, pins.length === 1 ? T.pinned.one : T.pinned.many.replace("{n}", pins.length)),
      h("small", {}, T.first.replace("{name}", rxName(first).split(" ")[0]).replace("{why}", ((w) => (/^AC\b/.test(w) ? w : w.charAt(0).toLowerCase() + w.slice(1)))(rxWhy(first).line.split(", ").slice(0, 2).join(", "))))) : null;
  const waiting = all.filter((p) => !p.pinned && p.row.status !== "confirmed" && p.key !== "walter");
  const trying = all.filter((p) => !p.pinned && p.row.status !== "confirmed" && p.key === "walter");   // no family: HeatCare is still calling him
  put($("rxt"),
    h("div", { class: "pt-h" }, h("b", {}, `Heat check-ins · ${r.as_of}`), h("small", {}, `${r.pharmacy} · simulated`)),
    h("div", { class: "kp" }, h("span", {}, h("b", {}, r.enrolled), "Enrolled"), h("span", {}, h("b", {}, r.confirmed), "✓ OK"),
      h("span", {}, h("b", {}, r.no_response), "○ No reply"), h("span", {}, h("b", {}, r.needs_help), "! Help")),
    note,
    pins.length ? h("div", { class: "rxsec" }, T.groups.ranked) : null,
    pins.length ? h("div", { class: "rxrows" }, pins.map((p) => row(p, p.rank))) : null,
    h("button", { type: "button", class: "rxopen", id: "rx-open", onclick: () => openPortal() }, T.open),
    rxCanAct(who) ? h("div", { class: "rxhint" }, T.open_hint) : null,
    trying.length ? h("div", { class: "rxsec" }, T.groups.trying) : null,
    trying.length ? h("div", { class: "rxrows" }, trying.map((p) => row(p))) : null,
    waiting.length ? h("div", { class: "rxsec" }, T.groups.family) : null,
    waiting.length ? h("div", { class: "rxrows" }, waiting.map((p) => row(p))) : null);
}
function drawRxReviewTablet() {
  const R = S.texts.rx_review, rv = D.rx_review, open = rxReviewOpen();
  put($("rxt"),
    h("div", { class: "pt-h" }, h("b", {}, `Heat check-ins · ${D.day} ${D.time}`), h("small", {}, `${D.roster.pharmacy} · simulated`)),
    open ? h("div", { class: "rxpin", role: "status" }, h("b", {}, R.title), h("small", {}, R.ping))
      : h("div", { class: "rxdone", role: "status" }, `✓ ${R.approved.replace("{time}", (rv && rv.approved) || D.time)}`),
    open ? h("div", { class: "rxrows" }, h("div", { class: "rxr" }, h("img", { src: faceOf("rosa"), alt: "" }), h("b", {}, S.people.rosa.full_name),
      h("span", { class: "rxpill review" }, `${(rv.names || []).length} notes`))) : null,
    open ? h("button", { type: "button", class: "rxopen", id: "rx-open", onclick: () => openPortal("review") }, R.open) : null);
}
// whether the pharmacist has something to do for this street's person: log a call, or the step after it (Walter)
function rxCanAct(who) {
  if (D.closing) return false;                          // the story has ended: the page only shows what was logged
  if (who === "walter" && (D.walter_offer || D.walter_911)) return false;   // he chose 911, or is choosing: nothing to log
  if (who === "walter" && D.rx_step) return true;
  return D.can.pharmacist_log.includes(who) && !(who === "rosa" && (D.rx_told || !D.last_net)) && !(who === "walter" && D.rx_step);
}

// -- the pharmacy's own web page: opened from the tablet, it shows the whole list as the pharmacist's computer would.
// HeatCare's order and reasons are in teal; the pharmacist logs here, then the page goes back into the tablet.
let portal = null;                // { sel, pinned, flash, run } while the page is open
let portalRun = null;             // the run in which the page was opened (the light's quick breath is over)
const portalEl = h("div", { class: "rxportal", id: "portal", hidden: true, role: "dialog", "aria-label": "Pharmacist view: the pharmacy's web page" });
document.body.append(portalEl);
const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
function openPortal(mode = "list") {
  const { pins } = rxPeople();
  const who = mode === "review" ? "rosa" : rxStreet();
  portal = { sel: who, street: who, pinned: pins.map((p) => p.key), flash: null, run: D.run, side: book ? book.side : "rosa", mode, at: performance.now() };
  portalRun = D.run;
  render();
  // the page is read first, undimmed: the light rests on what HeatCare did, then on why, then on what to press; each
  // step waits for "Got it" (nothing moves on by itself: there was not time to read it, Dec 7)
  setTimeout(render, 40);
  const win = portalEl.querySelector(".pwin"), from = $("rx-tablet").getBoundingClientRect();
  if (win && !reduced() && from.width) {
    const to = win.getBoundingClientRect();
    win.animate([{ transform: `translate(${from.left - to.left}px,${from.top - to.top}px) scale(${from.width / to.width},${from.height / to.height})`, opacity: 0.3 },
      { transform: "none", opacity: 1 }], { duration: 340, easing: "cubic-bezier(.2,.8,.2,1)" });
    portalEl.querySelector(".pdim").animate([{ opacity: 0 }, { opacity: 1 }], { duration: 340 });
  }
}
function closePortal() {
  if (!portal) return;
  const win = portalEl.querySelector(".pwin"), to = $("rx-tablet").getBoundingClientRect();
  const done = () => { portal = null; render(); };
  if (win && !reduced() && to.width && vis($("rx-tablet"))) {
    const from = win.getBoundingClientRect();
    const a = win.animate([{ transform: "none", opacity: 1 }, { transform: `translate(${to.left - from.left}px,${to.top - from.top}px) scale(${to.width / from.width},${to.height / from.height})`, opacity: 0.2 }],
      { duration: 300, easing: "cubic-bezier(.4,0,.6,1)", fill: "forwards" });
    portalEl.querySelector(".pdim").animate([{ opacity: 1 }, { opacity: 0 }], { duration: 300, fill: "forwards" });
    a.onfinish = done;
  } else done();
}
// after a log entry: the page stays while the pharmacist still has a step for this person; otherwise it says what was
// logged, waits a moment, and goes back into the tablet
async function portalAct(action, payload) {
  const who = portal.sel;
  await act("pharmacist", action, payload);
  if (!portal) return;
  if (rxCanAct(who)) { render(); return; }
  const T = PT(), p = rxPeople().all.find((x) => x.key === who);
  const steps = p ? rxSteps(p) : [];
  const last = steps.length ? steps[steps.length - 1].text : "";
  portal.flash = { title: T.logged.replace("{time}", D.time).replace(" · {outcome}", ""), sub: who === "rosa" ? (D.rx_told || T.logged_sub) : last };
  if (who === "rosa" && D.rx_told) rxToldUntil = performance.now() + 1500 + 2800;
  render();
  setTimeout(() => { if (portal && portal.flash) closePortal(); }, 1500);
}
const readStep = () => (!portal ? 2 : portal.read || 0);
// a step of the page to read: framed, with "Got it" to go on to the next one
const readOn = (step) => ({ read: true, ok: S.texts.beat_ok, done: () => { if (portal) { portal.read = step + 1; render(); } } });
async function approveNotes() {
  rxApprovedUntil = performance.now() + 1500 + 1800;
  setTimeout(render, 1500 + 1800 + 60);                 // then the left column goes back to Dana, with her new card
  await act("pharmacist", "approve_notes", {});
  if (!portal) return;
  portal.flash = { title: S.texts.rx_review.approved.replace("{time}", D.time), sub: S.texts.rx_review.reviewed };
  render();
  setTimeout(() => { if (portal && portal.flash) closePortal(); }, 1500);
}
function drawPortal() {
  if (!portal) { portalEl.hidden = true; return; }
  // the page belongs to this run and this street
  if (portal.run !== D.run || (book && book.side !== portal.side) || !rxOut()) { portal = null; portalEl.hidden = true; return; }
  portalEl.hidden = false;
  if (portal.mode === "review") return drawReview();
  const T = PT(), r = D.roster, G = T.groups, street = rxStreet();
  const { all, pins } = rxPeople();
  const STATUS = { confirmed: "Confirmed", no_response: "No response", needs_help: "Needs help" };
  const pill = (p, urgent) => h("span", { class: `rxpill ${p.row.status}${urgent && p.row.status === "needs_help" ? " urgent" : ""}` },
    p.row.status === "confirmed" && p.row.confirmed_by === "pharmacist" ? "Confirmed by pharmacist" : STATUS[p.row.status]);
  const face = (p, big) => (p.key === "rosa" || p.key === "walter" ? h("img", { src: faceOf(p.key), alt: "" }) : h("span", { class: "ini" }, p.row.name.split(" ").map((x) => x[0]).join("")));
  const rec = (p) => T.people[p.key] || null;
  const lastOf = (p) => { const s = rxSteps(p); const l = s[s.length - 1]; return l ? [l.at, l.text] : ["", ""]; };
  const triedOf = (p) => {
    const tl = p.row.timeline.join(" | ");
    if (p.key === "walter") return [h("span", { class: "tr" }, T.no_contacts)];
    if (p.key === "rosa") return [h("span", { class: "tr x" }, "Dana"), /local contact/.test(tl) ? h("span", { class: `tr ${/saw/.test(tl) ? "" : "x"}` }, "Elena") : null];
    if (/family notified/.test(tl)) return [h("span", { class: "tr" }, T.family_notified)];
    if (/neighbor|local contact/.test(tl)) return [h("span", { class: "tr x" }, "Neighbor")];
    return [];
  };
  const called = (p) => (p.row.timeline.some((l) => /pharmacist/.test(l)) ? (p.row.timeline.find((l) => /pharmacist/.test(l)) || "").slice(0, 5) : T.not_yet);
  const C = T.cols;
  const cg = () => h("colgroup", {}, h("col", { style: "width:44px" }), h("col"), h("col", { style: "width:128px" }), h("col", { class: "c-sel", style: "width:170px" }),
    h("col", { class: "c-sel", style: "width:118px" }), h("col", { class: "c-wide", style: "width:86px" }), h("col", { class: "c-wide c-mid", style: "width:150px" }), h("col", { class: "c-wide c-mid", style: "width:90px" }));
  const tr = (p, ranked) => {
    const [at, what] = p.key === "Gloria T." ? T.gloria.last : lastOf(p);
    return h("tr", { class: portal.sel === p.key ? "on" : "", "data-key": p.key, onclick: () => { portal.sel = p.key; render(); } },
      h("td", { class: "rk" }, ranked ? h("span", {}, String(p.rank)) : null),
      h("td", {}, h("div", { class: "pwho" }, face(p), h("div", {}, h("b", {}, p.key === "rosa" || p.key === "walter" ? `${rxName(p)}, ${S.people[p.key].age}` : p.row.name),
        ranked ? h("div", { class: "why1" }, rxWhy(p).line) : null))),
      h("td", {}, pill(p, ranked)),
      h("td", { class: "last c-sel" }, h("b", {}, at), h("small", {}, what)),
      h("td", { class: "c-sel" }, h("div", { class: "tried" }, triedOf(p))),
      h("td", { class: "muted c-wide" }, called(p)),
      h("td", { class: "muted c-wide c-mid" }, rec(p) ? rec(p).street : "Mesa"),
      h("td", { class: "muted c-wide c-mid" }, rec(p) ? rec(p).channel : "Text"));
  };
  const head = () => h("thead", {}, h("tr", {}, h("th", {}, "#"), h("th", {}, C.patient), h("th", {}, C.checkin), h("th", { class: "c-sel" }, C.last),
    h("th", { class: "c-sel" }, C.tried), h("th", { class: "c-wide" }, C.pharmacy), h("th", { class: "c-wide c-mid" }, C.location), h("th", { class: "c-wide c-mid" }, C.enrolled)));
  const family = all.filter((p) => !p.pinned && p.row.status !== "confirmed" && p.key !== "walter");
  const trying = all.filter((p) => !p.pinned && p.row.status !== "confirmed" && p.key === "walter");
  const cb = r.confirmed_by || {};
  const list = h("div", { class: "plist" },
    pins.length ? [h("div", { class: "psec" }, h("h2", {}, G.pinned), h("span", { class: "ranked" }, h("span", { class: "spark" }), G.ranked), h("span", { class: "decides" }, G.decides)),
      h("table", {}, cg(), head(), h("tbody", {}, pins.map((p) => tr(p, true))))] : null,
    trying.length ? [h("div", { class: "psec" }, h("h2", {}, G.trying)), h("table", {}, cg(), h("tbody", {}, trying.map((p) => tr(p))))] : null,
    family.length ? [h("div", { class: "psec" }, h("h2", {}, G.family), h("span", { class: "decides" }, G.family_note)), h("table", {}, cg(), h("tbody", {}, family.map((p) => tr(p))))] : null,
    h("div", { class: "conf" }, h("span", { class: "rxpill confirmed" }, G.confirmed), h("b", {}, String(r.confirmed)),
      `${G.people} · by themselves ${cb.self || 0} · family ${cb.family || 0} · neighbor ${cb.local_contact || 0}${cb.pharmacist ? ` · pharmacist ${cb.pharmacist}` : ""}`),
    h("p", { class: "foot" }, T.footer));
  // the detail of the person selected
  const p = all.find((x) => x.key === portal.sel) || null;
  let det = null;
  if (p) {
    const f = rxHer(p.key), rc = rec(p), steps = rxSteps(p);
    const sub = rc ? [`${S.people[p.key].age} · ${S.people[p.key].address}`, `${rc.channel} ${rc.phone} · ${p.key === "rosa" && !D.setup.contact_opted_in ? rc.contacts_alone : rc.contacts}`] : [p.key === "Gloria T." ? "No family on file" : "Family on file"];
    const why = p.pinned ? rxWhy(p) : null;
    let foot = null;
    if (portal.flash) foot = h("div", { class: "done", role: "status" }, h("span", { class: "ck" }, "✓"), h("div", {}, h("b", {}, portal.flash.title), h("small", {}, portal.flash.sub)), h("span", { class: "back" }, T.back_in));
    else if (p.key === street) foot = portalActions(p);
    else if (p.key === "rosa" || p.key === "walter") foot = h("div", { class: "ro" }, h("span", { class: "ic" }, "i"), h("div", {}, T.other_street.replaceAll("{name}", p.key === "rosa" ? "Rosa" : "Walter")));
    else foot = h("div", { class: "ro" }, h("span", { class: "ic" }, "i"), h("div", {}, T.read_only));
    det = h("div", { class: "pdet" },
      h("div", { class: "dhead" }, face(p, true), h("div", {}, h("h3", {}, rxName(p)), sub.map((x) => h("p", {}, x))), pill(p, p.pinned)),
      h("div", { class: "dscroll" },
        why ? h("div", { class: "pwhy" }, h("h4", {}, h("span", { class: "spark" }), T.why_title.replace("{pronoun}", f.obj).replace("{rank}", T.ranks[p.rank - 1] || String(p.rank))),
          h("p", {}, why.why), h("div", { class: "pchips" }, why.chips.map(([k, t]) => h("span", { class: `pchip ${k}` }, t))), h("div", { class: "dec" }, G.decides)) : null,
        h("div", { class: rc ? "cols" : "" },
          h("div", { class: "blk" }, h("h4", {}, T.tried_title), h("ul", { class: "tl" }, steps.map((s) => h("li", {}, h("time", {}, s.at), h("i", { class: s.hc ? "hc" : s.bad ? "bad" : "" }),
            h("span", {}, s.hc ? [h("span", { class: "hcw" }, "HeatCare"), ` ${s.text}`] : s.text))))),
          rc ? h("div", { class: "blk" }, h("h4", {}, T.record), h("div", { class: "meds" }, rc.meds.map((m) => h("span", { class: `pmed${rc.heat.includes(m) ? " hr" : ""}` }, m))),
            h("div", { class: "allergy" }, T.allergies, h("span", { class: rc.allergies === "None known" ? "none" : "" }, rc.allergies)), h("div", { class: "src" }, T.record_note)) : null)),
      foot);
  }
  const lvl = D.forecast_today;
  put(portalEl,
    h("div", { class: "pdim" }),
    h("div", { class: "ptag" }, h("img", { src: faceOf("pharmacist"), alt: "" }), T.sign),
    h("div", { class: "pwin" },
      h("div", { class: "chrome" },
        h("div", { class: "tabs" }, h("div", { class: "dots", "aria-hidden": "true" }, h("i"), h("i"), h("i")), h("div", { class: "tab" }, h("span", { class: "fav" }), T.tab),
          h("button", { type: "button", class: "pback", id: "portal-back", onclick: closePortal }, T.back)),
        h("div", { class: "purl", "aria-hidden": "true" }, h("span", { class: "nav" }, "‹ › ↻"), h("div", { class: "ubar" }, h("span", { class: "lock" }), h("b", {}, T.url[0]), T.url[1]))),
      h("div", { class: "phead" }, h("div", { class: "logo" }), h("div", { class: "brand" }, r.pharmacy, h("small", {}, T.sub)), h("div", { class: "pview" }, T.view),
        h("div", { class: "me" }, h("img", { src: faceOf("pharmacist"), alt: "" }), h("div", {}, h("b", {}, T.pharmacist.name), h("small", {}, T.pharmacist.note)), h("span", { class: "psim" }, T.simulated))),
      h("div", { class: "pday" }, h("div", { class: "d" }, h("b", {}, `${{ Mon: "Monday", Tue: "Tuesday", Wed: "Wednesday", Thu: "Thursday", Fri: "Friday", Sat: "Saturday", Sun: "Sunday" }[D.day] || D.day}, July 9`),
        h("small", {}, T.updated.replace("{time}", D.time))),
        h("span", { class: `plv l${lvl.heat_risk}` }, `HeatRisk Level ${lvl.heat_risk} · ${lvl.high_f}°F`),
        h("div", { class: "pkpis" }, h("div", { class: "pkpi" }, h("b", {}, String(r.enrolled)), h("span", {}, "Enrolled")), h("div", { class: "pkpi c" }, h("b", {}, String(r.confirmed)), h("span", {}, "Confirmed")),
          h("div", { class: "pkpi n" }, h("b", {}, String(r.no_response)), h("span", {}, "No response")), h("div", { class: "pkpi h" }, h("b", {}, String(r.needs_help)), h("span", {}, "Needs help")))),
      h("div", { class: "pbody" }, list, det)));
  portalEl.classList.toggle("sel", Boolean(p));
}
// Before the heat: HeatCare's draft notes for Rosa's medicines, on the pharmacy's own page; the pharmacist approves them
function drawReview() {
  const T = PT(), R = S.texts.rx_review, r = D.roster, rv = D.rx_review || {}, rc = T.people.rosa, lvl = D.forecast_today;
  const peak = S.forecast.find((d) => d.day === S.last_day) || lvl;
  const foot = portal.flash
    ? h("div", { class: "done", role: "status" }, h("span", { class: "ck" }, "✓"), h("div", {}, h("b", {}, portal.flash.title), h("small", {}, portal.flash.sub)), h("span", { class: "back" }, T.back_in))
    : h("div", { class: "pact approve" }, h("button", { type: "button", class: "go", id: "rx-approve", disabled: !rxReviewOpen(), onclick: approveNotes }, R.approve));
  put(portalEl,
    h("div", { class: "pdim" }),
    h("div", { class: "ptag" }, h("img", { src: faceOf("pharmacist"), alt: "" }), T.sign),
    h("div", { class: "pwin" },
      h("div", { class: "chrome" },
        h("div", { class: "tabs" }, h("div", { class: "dots", "aria-hidden": "true" }, h("i"), h("i"), h("i")), h("div", { class: "tab" }, h("span", { class: "fav" }), T.tab),
          h("button", { type: "button", class: "pback", id: "portal-back", onclick: closePortal }, T.back)),
        h("div", { class: "purl", "aria-hidden": "true" }, h("span", { class: "nav" }, "‹ › ↻"), h("div", { class: "ubar" }, h("span", { class: "lock" }), h("b", {}, T.url[0]), "/heat-notes"))),
      h("div", { class: "phead" }, h("div", { class: "logo" }), h("div", { class: "brand" }, r.pharmacy, h("small", {}, T.sub)), h("div", { class: "pview" }, T.view),
        h("div", { class: "me" }, h("img", { src: faceOf("pharmacist"), alt: "" }), h("div", {}, h("b", {}, T.pharmacist.name), h("small", {}, T.pharmacist.note)), h("span", { class: "psim" }, T.simulated))),
      h("div", { class: "pday" }, h("div", { class: "d" }, h("b", {}, `${{ Mon: "Monday", Tue: "Tuesday", Wed: "Wednesday", Thu: "Thursday" }[D.day] || D.day}, July 7`),
        h("small", {}, T.updated.replace("{time}", D.time))),
        h("span", { class: `plv l${lvl.heat_risk}` }, `Today · Level ${lvl.heat_risk} · ${lvl.high_f}°F`),
        h("span", { class: `plv l${peak.heat_risk}` }, `${peak.day} · Level ${peak.heat_risk} · ${peak.high_f}°F`)),
      h("div", { class: "pbody review" },
        h("div", { class: "prev" },
          h("div", { class: "dhead" }, h("img", { src: faceOf("rosa"), alt: "" }), h("div", {}, h("h3", {}, S.people.rosa.full_name),
            h("p", {}, `${S.people.rosa.age} · ${S.people.rosa.address}`), h("div", { class: "meds" }, rc.meds.map((m) => h("span", { class: `pmed${rc.heat.includes(m) ? " hr" : ""}` }, m))))),
          h("div", { class: "pwhy notes" }, h("h4", {}, h("span", { class: "spark" }), R.title, h("span", { class: "rvbadge" }, R.badge)),
            h("p", {}, R.lead),
            h("div", { class: "nrows" }, (rv.names || []).map((n) => h("div", { class: "nrow" }, h("b", {}, n), h("span", {}, R.notes[n])))),
            h("p", { class: "always" }, R.always)),
          h("div", { class: "blk acts-sug" }, h("h4", {}, R.actions_title),
            h("ul", { class: "sug" }, R.actions.map((a) => h("li", {}, h("time", {}, a.when), h("span", {}, a.text)))))),
        foot)));
  portalEl.classList.remove("sel");
}
// the bottom of the detail, for the person on this street: the same outcomes the tablet had, then Walter's next step
function portalActions(p) {
  const who = p.key, T = PT();
  const step = who === "walter" ? D.rx_step : null;
  if (step && step.kind === "arrange") {
    if (!(rxWhat in step.options)) rxWhat = null;
    return h("div", { class: "pact" }, h("div", { class: "rxstep arrange" }, h("div", { class: "ask" }, step.title),
      h("div", { class: "picks" }, Object.entries(step.options).map(([k, label]) =>
        h("button", { type: "button", class: rxWhat === k ? "on" : "", "aria-pressed": String(rxWhat === k), onclick: () => { rxWhat = k; render(); } }, label))),
      h("button", { type: "button", class: "go", disabled: !rxWhat, onclick: () => portalAct("arrange", { person: who, what: rxWhat }) }, step.button)));
  }
  if (step && step.kind === "police") {
    return h("div", { class: "pact" }, h("div", { class: "rxstep police" }, h("div", { class: "ask" }, step.title), h("p", {}, step.lead),
      h("div", { class: "pnum" }, step.phone), h("ol", { class: "say" }, step.say.map((line) => h("li", {}, line))), h("small", { class: "share" }, step.note),
      h("div", { class: "acts2" },
        h("button", { type: "button", class: "p", onclick: () => portalAct("police", { person: who }) }, step.asked),
        h("button", { type: "button", disabled: !step.can_retry, onclick: () => portalAct("retry", { person: who }) }, step.retry))));
  }
  if (!rxCanAct(who)) return h("div", { class: "ro" }, h("span", { class: "ic" }, "i"), h("div", {}, T.read_only));
  const quiet = who === "walter" && p.ep.state !== "NEEDS_PERSON";
  const outcomes = Object.entries(S.texts.pharmacist_outcomes).filter(([k]) => who === "rosa" || !S.texts.pharmacist_outcomes_alone || S.texts.pharmacist_outcomes_alone.includes(k));
  const silent = who === "rosa" && S.texts.choice.rx_silent ? S.texts.choice.rx_silent : null;
  return h("div", { class: "pact logbox" },
    h("div", { class: `ask${quiet ? " quiet" : ""}` }, `After you call ${rxHer(who).obj}, log what happened:`,
      silent ? h("span", { class: "silent" }, "Demo only:", h("button", { type: "button", class: "silent-b", title: silent.note.replace("{timeout}", 30), onclick: () => { portal = null; render(); rxSilent(); } }, `${silent.label} (30 min pass)`)) : null),
    h("div", { class: `acts${outcomes.length === 3 ? " three" : ""}${quiet ? " quiet" : ""}` }, outcomes.map(([k, label]) =>
      h("button", { type: "button", class: k === "ok" && !quiet ? "p" : "", onclick: () => portalAct("log", { person: who, outcome: k }) }, label))));
}

// The left column shows who watches over the person on the stage: Dana for Rosa, the pharmacy for Walter.
const rxOut = () => (Boolean(book) && book.side === "walter") || (rxRosa && Boolean(D) && Boolean(D.last_net)) || rxTold() || rxReviewShown();
function drawLeft() {
  const rx = rxOut();
  $("dana-side").hidden = rx;
  $("rx-side").hidden = !rx;
  if (rx) drawRxTablet();                                    // fit() gives the tablet its size, as it does Dana's phone
  document.querySelector(".idstrip.dana:not(.rxid)").classList.toggle("on", D.focus.includes("dana"));
  document.querySelector(".idstrip.rxid").classList.toggle("on", D.focus.includes("pharmacy"));
}

// Rosa: her text thread, and what she can send back. Each quick reply says what it means.
const ROSA_REPLIES = [["1", "I'm OK"], ["2", "My AC isn't working"], ["3", "I need help"]];
function drawRosa() {
  const thread = $("rosa");
  const nodes = [];
  let stamp = "";
  for (const i of D.feeds.rosa) {
    const when = `${i.day} ${i.time}`;
    if (when !== stamp) { nodes.push(h("div", { class: "stamp" }, when)); stamp = when; }
    if (i.kind === "in" && i.auto) {
      nodes.push(h("div", { class: "bub hc" }, h("span", { class: "hc-lbl" }, S.texts.rosa_auto.label), i.text));
    }
    else if (i.kind === "in") nodes.push(h("div", { class: "bub" }, i.text));
    else if (i.kind === "out") nodes.push(h("div", { class: "bub me" }, i.text), h("div", { class: "deliv" }, "Delivered"));
    else nodes.push(h("div", { class: "stamp" }, "Call from HeatCare · not answered"));
  }
  const grew = nodes.length !== thread.childElementCount;
  thread.replaceChildren(...nodes);
  if (grew) thread.scrollTop = thread.scrollHeight;
  // her choices show only while a question waits for her answer; after she answers, "Replied ✓" until the next one
  const asking = D.pending.optin === "rosa" || D.episodes.rosa.state === "AWAITING_ELDER";
  const replied = !asking && D.feeds.rosa.some((i) => i.kind === "out");
  const quick = D.pending.optin === "rosa" ? [["YES", "I agree to join"]] : asking ? ROSA_REPLIES : [];
  if (replied) { $("rosa-quick").replaceChildren(h("span", { class: "replied" }, "Replied ✓")); $("rosa-quick").hidden = false; $("rosa-time").textContent = D.time; return; }
  const silent = asking && D.rosa_silent && D.pending.optin !== "rosa"
    ? h("button", { type: "button", class: "silent", "aria-label": "Rosa does not answer", onclick: rosaSilent }, h("b", {}, S.texts.choice.silent.label), h("small", {}, S.texts.choice.silent.note)) : null;
  const reply = async (k) => { const checkin = D.pending.optin !== "rosa"; await act("rosa", "reply", { text: k }); if (checkin && k !== "1") { stay("rosa", 2600); render(); } };
  $("rosa-quick").replaceChildren(...quick.map(([k, label]) => h("button", { type: "button", class: k === "YES" ? "yes" : k === "STOP" ? "stop" : "", "aria-label": `Send “${k}”: ${label}`, onclick: () => reply(k) }, h("b", {}, k), h("small", {}, label))), ...(silent ? [silent] : []));
  $("rosa-quick").hidden = !quick.length;
  $("rosa-time").textContent = D.time;
}

// What Next event goes to. While Rosa's story is being told it does not stop for the end of Walter's ring.
const nextDue = () => {
  const due = D.next_due.filter((d) => !d.quiet);
  return (rosaFirst() && due.find((d) => d.who !== "walter")) || due[0] || D.next_due[0];
};
let bumpT = 0;
function waitBump() {
  for (const n of [$("guide-tip"), $("guide-ring")]) { n.classList.remove("bump"); void n.offsetWidth; n.classList.add("bump"); }
  clearTimeout(bumpT); bumpT = setTimeout(() => { $("guide-tip").classList.remove("bump"); $("guide-ring").classList.remove("bump"); }, 900);
}
function drawBar() {
  $("clock").textContent = `${D.day} ${D.time}`;
  const due = D.next_due;
  // Next event says what comes next; it stays quiet while a person in the story still has something to do
  // with no neighbor to ask (Elena said no), the clock moving on is one of Dana's two ways forward: the button says so
  const lone = D.episodes.rosa.state === "PRIMARY_ALERTED" && !D.can.dana_ask && !D.dana_choice;
  const turn = lone ? null : D.focus.find((w) => !(rosaFirst() && (w === "walter" || w === "pharmacy")));
  const nd = nextDue();
  $("next-sub").textContent = turn ? `waiting for ${S.texts.names[rxRosa && D.last_net ? "pharmacy" : turn]}` : nd ? `${nd.day} ${nd.time} · ${nd.label}` : "Nothing more is scheduled";
  $("btn-next").classList.toggle("quiet", Boolean(turn));
  $("btn-next").setAttribute("aria-disabled", turn ? "true" : "false");
  $("due").replaceChildren(...(due.length
    ? due.slice(0, 2).map((d, k) => h("span", { class: k ? "" : "next" }, k ? "Then " : "Next: ", h("b", {}, `${d.day} ${d.time}`), ` · ${d.label}`))
    : [h("span", {}, "Nothing more is scheduled.")]));
  $("btn-next").disabled = !due.length || sceneHold || passing || beatOn() || Boolean(lingering()) || rxReviewOpen();
  $("btn-day").disabled = D.day === S.last_day || afterStory(D.day);
  $("btn-undo").disabled = !D.can_undo;
  // today, from 06:00 to midnight: what happened (grey), what is next (amber), and now
  const x = (t) => Math.min(100, Math.max(0, ((Number(t.slice(0, 2)) * 60 + Number(t.slice(3))) - 360) / (24 * 60 - 360) * 100));
  const firstDue = D.today.find((e) => !e.done);
  $("today").replaceChildren(
    ...D.today.map((e) => h("span", { class: `tk ${e.done ? "done" : e === firstDue ? "next" : ""}`, style: `left:${x(e.time)}%`, title: `${e.time} · ${e.label}` })),
    h("span", { class: "now", style: `left:${x(D.time)}%`, title: `Now · ${D.time}` }),
    ...["06:00", "12:00", "18:00", "24:00"].map((t) => h("span", { class: "lab", style: `left:${t === "24:00" ? 100 : x(t)}%` }, t.slice(0, 2))));
  drawWeek7(); drawChip();
}

// The opening. With the paper theatre it is played on the stage: Thursday first (a flash-forward), then Rosa, then
// Dana, one caption each, moving on by itself (a tap moves on sooner), then the pitch and Start. Without it, the same
// words on one page.
const BEAT_MS = 3400;
const HOLD = new URLSearchParams(location.search).has("hold");   // for screenshots: each beat waits for a tap
let intro = null;              // { beat, timer } while the opening plays
const CURTAIN_MS = 1450;        // every layer has left the screen at its edge before the curtain is taken away
let curtainUp = false;         // true once the curtain has started to part
let curtainTimers = [];
// Part the curtain once the stage has drawn a few frames (the camera has settled).
// The paper theatre cannot be seen behind the closed curtain under the title card, nor during Dana's setup (#scenewrap
// is transparent then): book.js stops painting it meanwhile (Dec 10, frame rate).
const stageCovered = () => document.body.classList.contains("dana-first") || (!curtainUp && !$("story").hidden);
function openCurtain() {
  const c = $("curtain"); if (!c || curtainUp) return;
  curtainUp = true;
  const go = () => {
    if (!curtainUp) return;
    c.classList.add("open");
    curtainTimers = [setTimeout(() => c.classList.add("fade"), CURTAIN_MS + 250),           // the stepped frame goes last
      setTimeout(() => c.classList.add("gone"), CURTAIN_MS + 800)]; };
  if (!book) return requestAnimationFrame(() => requestAnimationFrame(go));
  const t0 = performance.now();
  const wait = () => ((window.__bookT || 0) > 0.3 || performance.now() - t0 > 3000 ? go() : requestAnimationFrame(wait));
  wait();
}
function closeCurtain() {
  const c = $("curtain"); if (!c || !curtainUp) return false;
  curtainUp = false; curtainTimers.forEach(clearTimeout);
  c.classList.remove("gone", "fade"); void c.offsetWidth; c.classList.remove("open");
  return true;
}
// The opening (Dec 7). 1. The curtain is closed and the title card is on it. 2. "Start the story" parts the curtain on
// two paintings, Rosa in Mesa and Dana in Chicago, on one teal thread; they are held for a moment (a click moves on).
// 3. Rosa's painting drifts off, Dana's slides to its place beside her phone and grows, the thread gathers into
// HeatCare's light and the light lands on the phone: setup begins. (4. When setup is done the painting is lifted and
// the paper street is under it: CSS, .sp-card.) The quick setup parts the curtain on the street at once.
const PAIR_HOLD_MS = 3400;      // how long the two paintings are held once the curtain is open
const PAIR_OUT_MS = 2050;       // step 3, start to end
let pair = null;                // { timer, at } while the two paintings are shown
const calm = () => matchMedia("(prefers-reduced-motion:reduce)").matches;
function drawStory() {
  const fresh = !D.setup.permission && D.day === "Mon" && storySeenRun !== D.run;
  const s = $("story");
  if (fresh && s.hidden) {
    endPair(true);
    s.classList.add("cine", "pitch", "title");
    s.classList.toggle("late", closeCurtain());                // after a reset: the curtain closes, then the card comes
  }
  s.hidden = !fresh;
}
function beginPair() {
  storySeenRun = D.run;
  document.body.classList.add("pairing");
  render();                                                    // Dana's setup is laid out behind the two paintings
  openCurtain();
  pair = { at: performance.now(), timer: setTimeout(() => endPair(), CURTAIN_MS + PAIR_HOLD_MS) };
}
function endPair(cut = false) {
  const B = document.body.classList;
  if (cut) { if (pair) clearTimeout(pair.timer); pair = null; B.remove("pairing", "pair-out", "landed"); $("pair-orb").getAnimations().forEach((a) => a.cancel()); return; }
  if (!pair) return;
  clearTimeout(pair.timer); pair = null;
  if (calm() || !B.contains("dana-first")) { B.remove("pairing"); return; }    // no travel: the paintings give way to the setup
  flyOrb();
  spCorner(); B.add("sp-small");                               // Dana's painting goes straight to its corner (Dec 11)
  B.remove("pairing"); B.add("pair-out");
  setTimeout(() => { if (B.contains("pair-out")) B.add("landed"); }, 1400);
  // the travel is over: the paintings' layer goes at once (its fade is for the path without a travel; here it would show
  // Rosa's painting and the dark backdrop again for a few frames, as their end states are let go with the class)
  setTimeout(() => {
    B.add("pair-done"); B.remove("pair-out", "landed"); requestAnimationFrame(() => requestAnimationFrame(() => B.remove("pair-done")));
    // the stage's light takes over where the flying one is, in the same frame, and settles by her phone's corner
    const po = $("pair-orb").getBoundingClientRect();
    if (po.width) { orbAt = { x: po.left + po.width / 2, y: po.top + po.height / 2 }; orbHome = "setup"; }
    $("pair-orb").getAnimations().forEach((a) => a.cancel());
  }, PAIR_OUT_MS);
}
// When her setup is done the painting is lifted off the wall, from its bottom edge: the paper rolls up and over,
// shows its plain back, and is carried away upward, tapes and all. The feel (radius, direction, timing, light) was
// tuned by hand in the "Photo peel-off tuner" page on Dec 8; PEEL holds those values as they were pasted back, and
// the drawing below is the tuner's own model, so the two look the same.
// The lifted part is drawn as narrow strips of the same sheet, each laid where a roll of radius R would put it seen
// from straight above (the picture is squeezed along the bend; past a quarter turn the plain back shows).
const PEEL = { ease: "sine", radius: 80, startRadius: 40, stopAt: 100, direction: 85, back: 200, liftScale: 110, rotation: 11, carryDir: 78, carryAccel: 2.3,
  duration: 1200, pinch: 20, bendEnd: 80, carryStart: 58, shadow: 50, shadowDist: 34, shadowBlur: 26, light: -15, highlight: 8.5, shade: 58 };
const PEEL_EASE = { sine: (u) => (1 - Math.cos(Math.PI * u)) / 2, cubic: (u) => (u < 0.5 ? 4 * u * u * u : 1 - ((-2 * u + 2) ** 3) / 2),
  quad: (u) => (u < 0.5 ? 2 * u * u : 1 - ((-2 * u + 2) ** 2) / 2), out: (u) => 1 - (1 - u) ** 3, linear: (u) => u };
const PEEL_MS = PEEL.duration, PEEL_STRIPS = 14;   // the bands lie across the bend alone; what has turned right over is one piece (flatBk)
let peelHold = false;           // the street waits folded until the sheet is well up
// The handover at the end of setup (Dec 10): one thing moves at a time. The sheet is lifted and her phone folds to its
// card; HeatCare's light, which waited by her phone all through setup, lifts off and glides across the sky; under the
// last of the sheet Rosa's street rises (a wide shot: the whole street once), then the camera goes in on Rosa's house,
// her wall folds down, and the light comes down beside her. Only then does her phone open with HeatCare's text.
// Times are from the tap that sent the texts (ms). A tap on the stage on the way skips to the end.
const HAND = { street: 0.7, push: 2600, drop: 1100, open: 500 };
let hand = null;                // { t0, a, b, last, wait, landed } while the light carries her setup to Rosa
// where the light waits while Dana sets up: just outside her phone's top-right corner, with a gap (not a badge)
function setupCorner() {
  const p = $("dana-phone");
  if (!vis(p)) return null;
  const b = p.getBoundingClientRect();
  return { x: b.right + 14, y: b.top - 16 };
}
function startHand() {
  const a = orbAt && orbHome === "setup" ? { ...orbAt } : setupCorner();
  if (!a) return;
  hand = { t0: performance.now(), a, b: null, last: performance.now(), wait: 0, landed: 0 };
  orbFly = null; orbWho = "rosa"; orbHome = "hand"; orbAt = { ...a };
  if (D) orbEntered = D.run;                       // it never comes down from behind the backdrop after this
  document.body.classList.add("handing");
}
function endHand() {
  if (!hand) return;
  const done = hand.landed > 0;
  hand = null;
  document.body.classList.remove("handing");
  orb.classList.remove("flying");
  if (done || orbAt) { orbHome = "rosa"; orbWho = "rosa"; }
  render(); tuckRelay();
}
// a tap on the stage while the light is on its way: it lands, and her phone opens (only once the street is up)
document.addEventListener("click", (e) => {
  if (!hand || performance.now() - hand.t0 < PEEL_MS * HAND.street || !e.target.closest("main")) return;
  e.preventDefault(); e.stopPropagation();
  if (hand.b) { orbAt = { ...hand.b }; place(orbAt, 0); ripple(); }
  if (book && book.setActor) book.setActor("rosa");
  hand.landed = hand.landed || performance.now();
  endHand();
}, true);
function peelOff() {
  const P = PEEL, pic = $("setup-pic"), card = $("sp-card"), peel = $("sp-peel"), front = $("sp-front"), frontw = front.parentElement, tag = front.querySelector(".sp-tag");
  const w = card.offsetWidth, ht = card.offsetHeight;
  if (!w || pic.classList.contains("peeling")) return;
  const clamp = (u, a = 0, b = 1) => Math.max(a, Math.min(b, u));
  const kk = w / 800, phi = (P.direction * Math.PI) / 180, dx = Math.cos(phi), dy = -Math.sin(phi), M = 70 * kk;   // d: the way the lifting line travels
  const sOf = ([x, y]) => x * dx + (y - ht) * dy;                           // how far along d a point of the sheet is, from its lower left corner
  const cut = (pts, p, above) => {                                         // the part of a polygon on one side of the line "s = p"
    const out = [];
    pts.forEach((a, i) => {
      const b = pts[(i + 1) % pts.length], sa = sOf(a) - p, sb = sOf(b) - p, ia = above ? sa >= 0 : sa <= 0, ib = above ? sb >= 0 : sb <= 0;
      if (ia) out.push(a);
      if (ia !== ib) { const t = sa / (sa - sb); out.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]); }
    });
    return out;
  };
  const poly = (pts) => `polygon(${pts.map(([x, y]) => `${x.toFixed(1)}px ${y.toFixed(1)}px`).join(",")})`;
  const sheet = [[0, 0], [w, 0], [w, ht], [0, ht]], wide = [[-M, -M], [w + M, -M], [w + M, ht + M], [-M, ht + M]];   // wide: tapes and tags reach past the sheet
  const sMax = sOf([w, 0]), P0 = -(30 * kk * dx - 26 * kk * dy), P1 = Math.max(P0 + 1, (P.stopAt / 100) * sMax);       // the line starts beyond the tag that hangs over the corner
  const la = (P.light * Math.PI) / 180, lx = Math.sin(la), ly = -Math.cos(la), facing = (dx * lx + dy * ly) * 0.75, sdir = [-lx, -ly], dist = P.shadowDist / 100;
  const turn = (Math.atan2(dx, -dy) * 180) / Math.PI;                       // a CSS gradient along d: its px are s
  const radiusAt = (p) => { const r0 = P.startRadius / 100; return Math.max(8, P.radius * kk * (r0 + (1 - r0) * clamp((p - P0) / (P1 - P0)))); };
  const turnAt = (a, R) => { const q = (Math.PI / 2) * R; return a <= q ? a / R : Math.min(Math.PI, Math.PI / 2 + ((P.back / 100) * (a - q)) / R); };   // how far the paper has turned, a px from the line
  const shadeOf = (th) => { const ratio = Math.cos(th) + Math.sin(th) * facing; return [(P.shade / 100) * clamp(1 - Math.max(0, ratio) ** 0.8), clamp(ratio - 1) * 0.5]; };
  const glossOf = (th) => { const u = clamp(th / 0.5); return (P.highlight / 100) * u * u * (3 - 2 * u) * Math.exp(-(((th - 0.75) / 0.45) ** 2)); };   // comes in from nothing: no line where the bend begins
  const el = (cls, ...kids) => { const e = document.createElement(cls === "sp-sheen" || cls.startsWith("bk-") ? "i" : "div"); e.className = cls; e.append(...kids); return e; };
  // the strips: each is the sheet again (a copy), cut to one band; and its back, plain paper in the sheet's outline
  const SM = 300, shs = document.createElement("canvas"), strips = el("sp-strips"), parts = [];        // the shadow is one soft shape, drawn on a canvas under the sheet
  shs.className = "sp-shs"; shs.width = w + 2 * SM; shs.height = ht + 2 * SM; shs.style.cssText = `left:${-SM}px;top:${-SM}px;width:${w + 2 * SM}px;height:${ht + 2 * SM}px`;
  const ink = shs.getContext("2d");
  const bkTag = () => { const t = el("bk-tag"); t.style.cssText = `left:${tag.offsetLeft}px;top:${tag.offsetTop}px;width:${tag.offsetWidth}px;height:${tag.offsetHeight}px;rotate:${getComputedStyle(tag).rotate}`; return t; };
  for (let i = 0; i < PEEL_STRIPS; i += 1) {
    const copy = front.cloneNode(true); copy.removeAttribute("id"); copy.querySelectorAll("[id]").forEach((n) => n.removeAttribute("id"));
    const sheen = el("sp-sheen"), lit = el("bk-lit"), f = el("sp-strip", copy), b = el("sp-bk", el("bk-sheet"), bkTag());
    copy.querySelector(".sp-img").after(sheen); copy.querySelector(".sp-tag").append(lit);       // the light lies on the print, and on its tag
    strips.append(f, b); parts.push({ f, b, sheen, lit });
  }
  const flatBk = el("sp-bk", el("bk-sheet"), bkTag()); strips.append(flatBk);   // the back, once it lies flat: one piece, however large (it was a band each before, redrawn every frame)
  const dim = (n, v) => n.style.setProperty("--bk-dim", `rgba(0,0,0,${(1 - v).toFixed(3)})`);   // the back in shade: a tint in the paper itself, not a filter
  peel.prepend(shs); peel.append(strips);
  const hdr = document.querySelector("header.top").getBoundingClientRect().bottom - pic.getBoundingClientRect().top;
  pic.style.clipPath = `inset(${hdr.toFixed(0)}px -100vw -100vh -100vw)`;   // carried off, it passes behind the top bar, not over it
  pic.classList.add("peeling");
  const far = Math.hypot(innerWidth, innerHeight) * 0.72, ca = (P.carryDir * Math.PI) / 180;
  const t0 = performance.now();
  const frame = () => {
    const t = clamp((performance.now() - t0) / PEEL_MS);
    const pin = P.pinch / 100, pinch = pin > 0 ? clamp(t / pin) : 1, runFrom = pin * 0.78, runTo = Math.max(runFrom + 0.02, P.bendEnd / 100), cs = P.carryStart / 100;
    const run = clamp((t - runFrom) / (runTo - runFrom)), carry = clamp((t - cs) / Math.max(0.02, 1 - cs));
    const share = pin > 0 ? 0.2 : 0, g = share * pinch * pinch * (3 - 2 * pinch) + (1 - share) * PEEL_EASE[P.ease](run);   // slow under the fingers, then one smooth pull
    const fly = carry ** P.carryAccel, p = P0 + (P1 - P0) * g, R = radiusAt(p), Z = 150 * kk * fly;                        // Z: how far the whole sheet is off the wall
    const flat = cut(wide, p - 0.5, true);
    front.style.clipPath = poly(flat.length ? flat : [[0, 0], [0, 0], [0, 0]]); frontw.style.visibility = flat.length ? "" : "hidden";
    // where the paper has turned right over (half a turn) every band would be the same flat back: the bands stop there
    const span = p - P0, aFlat = P.back > 0 ? (Math.PI / 2) * R * (1 + 100 / P.back) : Infinity, aB = Math.min(span, aFlat), whole = aB > span - 0.01;
    const da = aB / PEEL_STRIPS; let spHi = p;
    parts.forEach(({ f, b, sheen, lit }, i) => {
      if (da < 0.05) { f.style.display = b.style.display = "none"; return; }
      const a0 = i * da, a1 = a0 + da, th0 = turnAt(a0, R), th1 = turnAt(a1, R), th = turnAt(a0 + da / 2, R), k = Math.cos(th);   // k: this band's width seen from above (negative: turned over)
      const spLo = spHi - k * da, sLo = p - a1, c = spLo - k * sLo, e = (k - 1) * (-ht * dy) + c;
      const m = `${1 + (k - 1) * dx * dx},${(k - 1) * dx * dy},${(k - 1) * dx * dy},${1 + (k - 1) * dy * dy}`;
      const lo = sLo - (i === PEEL_STRIPS - 1 && whole ? 9999 : 0.6), hi = p - a0 + 0.6, over = k < 0, mine = cut(cut(wide, lo, true), hi, false);
      const top = over ? b : f, off = over ? f : b;
      off.style.display = "none"; top.style.display = mine.length ? "" : "none";   // a band past the corner has nothing in it
      if (mine.length) {
        top.style.clipPath = poly(mine); top.style.transform = `matrix(${m},${e * dx},${e * dy})`;
        if (over) dim(top, 0.62 + 0.36 * clamp((th - Math.PI / 2) / 0.75));
        else {                                                             // shade and sheen run on from band to band (no steps)
          const [d0, w0] = shadeOf(th0), [d1, w1] = shadeOf(th1), s0 = sLo.toFixed(1), s1 = (p - a0).toFixed(1);
          sheen.style.background = `linear-gradient(${turn}deg,rgba(255,255,255,${(glossOf(th1) + w1).toFixed(3)}) ${s0}px,rgba(255,255,255,${(glossOf(th0) + w0).toFixed(3)}) ${s1}px),linear-gradient(${turn}deg,rgba(8,10,16,${d1.toFixed(3)}) ${s0}px,rgba(8,10,16,${d0.toFixed(3)}) ${s1}px)`;
          lit.style.backgroundColor = `rgba(8,10,16,${shadeOf(th)[0].toFixed(3)})`;
        }
      }
      spHi = spLo;
    });
    const flatAt = whole || da < 0.05 ? [] : cut(wide, p - aB + 0.6, false);
    flatBk.style.display = flatAt.length ? "" : "none";
    if (flatAt.length) {                                                   // a band with k = -1, as wide as all that is left: its place follows from the last band's edge
      const e = 2 * ht * dy + spHi + p - aB;
      flatBk.style.clipPath = poly(flatAt); flatBk.style.transform = `matrix(${1 - 2 * dx * dx},${-2 * dx * dy},${-2 * dx * dy},${1 - 2 * dy * dy},${e * dx},${e * dy})`;
      dim(flatBk, 0.62 + 0.36 * clamp(Math.PI / 2 / 0.75));
    }
    // the lifted part's shadow: its outline as the light throws it on the wall, further off the higher the paper is
    ink.clearRect(0, 0, shs.width, shs.height);
    if (p > 2 && P.shadow > 0) {
      const n = 30, up = [], down = [], step = p / n; let sp = p, zz = 0;
      const chord = (c) => { if (c <= 0.01) return [[0, ht], [0, ht]]; const q = cut(sheet, c, true).filter((pt) => Math.abs(sOf(pt) - c) < 0.01); return q.length >= 2 ? [q[0], q[q.length - 1]].sort((a, b2) => (a[0] * -dy + a[1] * dx) - (b2[0] * -dy + b2[1] * dx)) : null; };
      for (let j = 0; j <= n; j += 1) {
        const a = j * step, c = p - a, ch = chord(Math.min(c, sMax - 0.02));
        if (ch) { const mv = sp - c, hgt = zz + Z, ox = mv * dx + hgt * dist * sdir[0] + SM, oy = mv * dy + hgt * dist * sdir[1] + SM; up.push([ch[0][0] + ox, ch[0][1] + oy]); down.push([ch[1][0] + ox, ch[1][1] + oy]); }
        if (j < n) { const th = turnAt(a + step / 2, R); sp -= Math.cos(th) * step; zz += Math.sin(th) * step; }
      }
      if (up.length > 1) {
        ink.save(); ink.shadowColor = `rgba(0,0,0,${(P.shadow / 100).toFixed(2)})`; ink.shadowBlur = P.shadowBlur; ink.shadowOffsetX = 6000; ink.beginPath();
        [...up, ...down.reverse()].forEach(([x, y], i) => (i ? ink.lineTo(x - 6000, y) : ink.moveTo(x - 6000, y)));
        ink.closePath(); ink.fill(); ink.restore();
      }
    }
    const lift = clamp((p - P0) / ((P1 - P0) * 0.2));
    pic.style.setProperty("--pl-x", `${(Z * dist * sdir[0]).toFixed(1)}px`); pic.style.setProperty("--pl-y", `${(22 * kk + 10 * kk * lift + Z * dist * sdir[1]).toFixed(1)}px`);
    pic.style.setProperty("--pl-b", `${(26 * kk + 12 * kk * lift + Z * 0.22).toFixed(1)}px`);
    if (fly) {
      peel.style.transform = `translate(${(fly * far * Math.cos(ca)).toFixed(1)}px,${(-fly * far * Math.sin(ca)).toFixed(1)}px) rotate(${(fly * P.rotation).toFixed(2)}deg) scale(${(1 + (P.liftScale / 100 - 1) * fly).toFixed(4)})`;
      peel.style.opacity = String(1 - clamp((t - 0.9) / 0.1));
    }
    if (t < 1) { requestAnimationFrame(frame); return; }
    pic.classList.remove("peeling"); shs.remove(); strips.remove();
    for (const x of [front, frontw, peel]) x.removeAttribute("style");
    pic.style.clipPath = ""; for (const v of ["--pl-x", "--pl-y", "--pl-b"]) pic.style.removeProperty(v);
  };
  frame();
}
// The thread has gathered at Dana's end: from there HeatCare's light flies in one arc to the corner of her phone.
function flyOrb() {
  const orb = $("pair-orb"), k = document.querySelector(".pair-knot.k2").getBoundingClientRect(), p = $("dana-phone").getBoundingClientRect();
  // it ends where it will wait all through setup, outside her phone's corner (the phone has its own size by then)
  const end = setupCorner() || { x: p.right + 14, y: p.top - 16 };
  const x0 = k.left + k.width / 2, y0 = k.top + k.height / 2, x1 = end.x, y1 = end.y;
  const path = `path("M ${x0} ${y0} Q ${(x0 + x1) / 2} ${Math.min(y0, y1) - innerHeight * 0.09} ${x1} ${y1}")`;
  // the light itself stays at the end (the stage's own light takes its place there); its short tail fades
  const frames = (peak, stay) => [{ offsetDistance: "0%", opacity: 0, scale: 0.4 }, { offsetDistance: "0%", opacity: peak, scale: 1, offset: 0.1 },
    { offsetDistance: "100%", opacity: peak, scale: 1, offset: 0.86 }, { offsetDistance: "100%", opacity: stay ? peak : 0, scale: 1 }];
  const fly = (el, delay, peak, stay = false) => { el.style.offsetPath = path; return el.animate(frames(peak, stay), { duration: 1150, delay, easing: "cubic-bezier(.45,0,.25,1)", fill: "both" }); };
  fly(orb, 400, 1, true);
  for (let i = 1; i <= 4; i += 1) {                           // a short tail: fainter, smaller, a little later
    const g = orb.cloneNode(); g.removeAttribute("id"); g.style.width = g.style.height = `${44 - i * 7}px`; g.style.margin = `${-(44 - i * 7) / 2}px 0 0 ${-(44 - i * 7) / 2}px`;
    orb.after(g); fly(g, 400 + i * 38, 0.5 - i * 0.09).finished.then(() => g.remove(), () => g.remove());
  }
}
function startIntro() {
  intro = { beat: -1, timer: 0 };
  document.body.classList.add("intro");
  $("story").classList.add("cine");
  nextBeat();
}
function nextBeat() {
  if (!intro) return;
  clearTimeout(intro.timer);
  const beats = S.texts.story.beats;
  intro.beat = Math.min(intro.beat + 1, beats.length);
  book.intro(intro.beat);
  if (intro.beat < beats.length) {
    const b = beats[intro.beat];
    $("story-lines").replaceChildren(h("p", { class: "cap" }, h("span", { class: "capline" }, b.line), b.sub ? h("span", { class: "capsub" }, b.sub) : null));
    if (!HOLD) intro.timer = setTimeout(nextBeat, BEAT_MS + (b.sub ? 900 : 0));
  } else {
    $("story").classList.add("pitch");
    $("story-start").focus();
  }
}
function endIntro() {
  if (!intro) return;
  clearTimeout(intro.timer);
  intro = null;
  $("story").classList.remove("cine", "pitch");
  document.body.classList.remove("intro");
  book.intro(null);
  fit();
  showDayCard(D.day, "Three days earlier", 1300);           // from Thursday's flash-forward back to the start
}

// Dana's part of the setup comes first: only her phone is lit, the stage waits folded in the dark and the clock is
// put away. When her part is done (or skipped) the stage lights up and the rest of the story can start.
let danaFirst = false;
// Dana's phone is out when she has something to do or to see, and put away (a chip with one status line) when not:
// the stage then takes the whole width. A new alert, plan or status on her phone brings it out for a while; the chip
// opens or closes it by hand until the next event.
let dockBoot = false, dockRx = false, foldT = 0, foldDone = false, unfoldT = 0;
let danaRead = null, danaHand = null, danaKey = "", danaRun = null;   // danaRead: newest item she has seen (null: not looked yet)
function danaDock() {
  const feed = D.feeds.dana.filter((i) => ["alert", "push", "plan", "prep", "status"].includes(i.kind));
  const newest = feed.reduce((m, i) => Math.max(m, i.id), -1);
  if (D.run !== danaRun) { danaRun = D.run; danaRead = null; danaHand = null; }
  if (danaRead === null) danaRead = newest;                                // what is there when the page opens is not news
  const rxSide = rxOut();
  const act = rxSide ? D.focus.includes("pharmacy") || rxRosa : danaFirst || D.focus.includes("dana");
  const key = `${rxSide}|${act}|${newest}`;
  // (Dec 11) the days are about to pass on the stage: what the new day brought is still unread, and her phone stays shut
  const dayAhead = !rxSide && !!shown && S.forecast.findIndex((d) => d.day === D.day) > shown.idx;
  if (key !== danaKey) {
    const [wasRx, wasAct] = danaKey.split("|"); danaKey = key;
    // the tablet opens on the pharmacist's turn as before; Dana's phone closes when her turn is over, and never opens by itself
    if (rxSide ? act : (String(rxSide) !== wasRx || (!act && wasAct === "true"))) danaHand = null;
  }
  // News opens nothing by itself: a red badge says there is something to read. Her turn opens the phone.
  // (Dec 11) a beat no longer opens her phone by itself: her phone shakes, the light frames it, a tap opens it in place
  const out = danaFirst || refWait || (!dayAhead && (rxSide ? (danaHand ? danaHand === "out" : act) : danaHand === "out"));
  if (out && !rxSide) danaRead = Math.max(danaRead, newest);
  const unread = rxSide ? [] : feed.filter((i) => i.id > danaRead);
  danaNews = unread.some((i) => i.kind === "push" || i.kind === "plan" || i.kind === "prep");
  // Putting the phone away folds it up under its card first, and only then does the stage take its room; bringing it
  // out unfolds it from the card. No fold when the page opens, in setup, or with reduced motion.
  const fam = $("family"), col = $("col-dana"), wasDocked = fam.classList.contains("docked");
  const still = !dockBoot || calm() || danaFirst || document.body.classList.contains("lifting") || fam.hidden || rxSide !== dockRx;
  dockBoot = true; dockRx = rxSide;
  if (out || wasDocked || still || foldDone) {
    clearTimeout(foldT); foldT = 0; foldDone = false; col.classList.remove("folding");
    fam.classList.toggle("docked", !out);
    if (out && wasDocked && !still) { col.classList.add("unfold"); clearTimeout(unfoldT); unfoldT = setTimeout(() => col.classList.remove("unfold"), 460); }
  } else if (!foldT) {
    col.classList.remove("unfold"); col.classList.add("folding");
    foldT = setTimeout(() => { foldT = 0; foldDone = true; render(); }, 230);
  }
  $("dana-chip").setAttribute("aria-expanded", String(out));
  $("rx-chip").setAttribute("aria-expanded", String(out));
  $("dana-badge").textContent = unread.length ? String(unread.length) : "";
  $("dana-badge").hidden = !unread.length;
  const turn = !rxSide && !out && !dayAhead && (act || beatOn());       // her turn, or something she must see: the closed phone shakes too
  $("dana-chip").classList.toggle("news", unread.length > 0 || turn);
  const last = unread[unread.length - 1];
  $("dana-status").textContent = turn && !last ? S.texts.dana_turn || "Dana's turn" : last ? `${unread.length} new · ${last.title || (last.kind === "plan" ? "Today's plan" : last.text)}`
    : D.pending.optin === "rosa" ? "Waiting for Rosa's reply" : D.pending.optin === "elena" ? "Waiting for Elena's reply"
    : ["PRIMARY_ALERTED", "BACKUP_CALLING", "BACKUP_CHECKING", "NEEDS_PERSON"].includes(D.episodes.rosa.state) ? "Alert still open" : "Nothing new";
  $("dana-chip").setAttribute("aria-label", `Dana's phone${unread.length ? `: ${unread.length} new` : ""}. Open`);
  $("rx-status").textContent = D.focus.includes("pharmacy") || rxRosa ? "Can act now" : "Nothing to do now";
}
// -- Dana's moments (Dec 11): her phone comes forward over the dimmed stage and a panel says what HeatCare did, each
// step marked AI, Rule or Person. Testers did not see the product: the phone was small and the stage did nothing.
// In setup the same panel is taped on the painting beside her phone.
let panelKey = "", scrollT = 0, scrollT2 = 0;
function phoneScrollTo(sel) {
  const el = inPhone(sel);
  if (!el) return;
  let box = el.parentElement;
  while (box && !(box.scrollHeight > box.clientHeight + 2 && /(auto|scroll)/.test(getComputedStyle(box).overflowY))) box = box.parentElement;
  const win = $("dana-app").contentWindow;
  const bar = el.ownerDocument.querySelector(".app-top"), under = bar ? bar.getBoundingClientRect().bottom : 0;      // under her app's sticky top bar
  const top = el.getBoundingClientRect().top - Math.max(box ? box.getBoundingClientRect().top : 0, under) - 10;
  (box || win).scrollBy({ top, behavior: reduced() ? "auto" : "smooth" });
}
const setupMoment = () => { try { return $("dana-app").contentDocument.body.dataset.moment || ""; } catch { return ""; } };
function focusOf() {
  const P = S.texts.ai_panel;
  if (!P || view !== "family" || intro || !$("story").hidden) return null;
  if (!danaFirst && (animating || document.body.classList.contains("carding"))) return null;   // the stage has the passage of time
  if (danaFirst) {
    const m = setupMoment();
    return m && P.setup[m] && !document.body.classList.contains("lifting") ? { kind: "setup", m } : null;
  }
  const g = guideTo;
  if (!g || g[0] || !g[2] || !g[2].sel || $("family").classList.contains("docked") || rxOut() || portal) return null;
  if (g[2].sel === ".tcard.new") { const n = freshNews(); return n && P.news[n.kind] ? { kind: "news", n, g } : null; }
  if (g[2].sel === ".tcard.urgent" && beatOn()) return { kind: "beat", g };
  return null;
}
function setupFill(text) {
  const ph = S.photos, meds = D.setup.medicines;
  const kinds = meds.map((m) => (!m.standard_name ? "hid" : /brand/i.test(m.note || "") ? "brand" : /spell/i.test(m.note || "") ? "spell" : "read"));
  const ex = D.setup.explain;
  const v = { all: ph.length, mom: ph.filter((p) => p.mom).length, life: ph.filter((p) => !p.mom && !p.skip).length,
    other: ph.filter((p) => p.skip === "name").length, blur: ph.filter((p) => p.skip === "blur").length,
    named: kinds.filter((k) => k !== "hid").length, hid: kinds.filter((k) => k === "hid").length,
    a: ex ? ex.tier_a_count : 0, n: meds.length, brand: kinds.filter((k) => k === "brand").length, spell: kinds.filter((k) => k === "spell").length };
  return [text.replace(/\{(\w+)\}/g, (_m, k) => String(v[k] ?? "")), v];
}
// Setup (Dec 11): the painting is seen big for about 2 s, then sinks in place into the bottom-right corner, dimmed, and her
// phone comes forward as in her later moments. The painting keeps that corner until it is peeled off at the end of setup.
// (Dec 11, second pass) no "big, then small": from the two paintings, Dana's goes straight down into the corner at full
// brightness, and her phone and the card come only once it has landed.
const SP_SCALE = 0.28;
function spCorner() {
  const card = $("sp-card"), pic = $("setup-pic");
  card.classList.add("sp-measure");                       // its own place, without the opening's move or any scale
  const r = card.getBoundingClientRect();
  card.classList.remove("sp-measure"); void getComputedStyle(card).scale;
  if (!r.width) return;
  const m = Math.max(20, Math.round(window.innerWidth * 0.018)), ox = r.left + r.width / 2, oy = r.top;   // scaled from its top centre
  pic.style.setProperty("--spx", `${Math.round(window.innerWidth - m - ox - (r.width * SP_SCALE) / 2)}px`);
  pic.style.setProperty("--spy", `${Math.round(window.innerHeight - m - oy - r.height * SP_SCALE)}px`);
  pic.style.setProperty("--sps", String(SP_SCALE));
}
function setupSmall(f) {
  const B = document.body.classList;
  if (danaFirst && !B.contains("pairing") && !B.contains("pair-out") && !B.contains("sp-small")) { spCorner(); B.add("sp-small"); }
  else if (!danaFirst && !B.contains("lifting") && !$("setup-pic").classList.contains("peeling")) B.remove("sp-small");
  const settled = !B.contains("pairing") && (!B.contains("pair-out") || B.contains("landed"));
  return B.contains("sp-small") && settled && Boolean(f) && f.kind === "setup";
}
function drawFocus() {
  const f = focusOf(), ap = $("aipanel"), P = S.texts.ai_panel;
  const small = setupSmall(f);
  const story = Boolean(f) && (f.kind !== "setup" || small);
  if (document.body.classList.contains("dana-focus") !== story) {
    // (Dec 11) the phone grows from where it is: from the closed chip when it was just opened, never from elsewhere
    const opened = $("col-dana").classList.contains("unfold");
    const before = (opened ? $("dana-chip") : $("dana-side")).getBoundingClientRect();
    document.body.classList.toggle("dana-focus", story);
    part(fit);
    if (!danaFirst) flipPhone(before);
  }
  document.body.classList.toggle("setup-panel", Boolean(f) && f.kind === "setup");
  if (!f || (f.kind === "setup" && !small)) { ap.hidden = true; panelKey = ""; clearTimeout(scrollT2); return; }   // (the card comes after the painting has landed)
  let eb, title, steps, go = null, count = "";
  if (f.kind === "setup") {
    const c = P.setup[f.m], [t, v] = setupFill(c.title);
    eb = P.eyebrow_setup; title = f.m === "read" && !v.hid ? t.replace(/ It would not guess .*$/, "") : t;
    count = c.count ? setupFill(c.count)[0] : "";
    steps = c.steps.map(([k, a, b]) => [k, setupFill(a)[0], setupFill(b)[0], a])
      .filter(([, , , raw]) => !(/\{other\}/.test(raw) && !v.other) && !(/\{blur\}/.test(raw) && !v.blur) && !(/\{life\}/.test(raw) && !v.life)
        && !(f.m === "read" && ((/Brand/.test(raw) && !v.brand) || (/Misspelled/.test(raw) && !v.spell) || (/hidden/.test(raw) && !v.hid))));
  } else {
    eb = P.eyebrow.replace("{when}", `${D.day} ${D.time}`);
    if (f.kind === "news") {
      const c = P.news[f.n.kind];
      title = c.title; steps = c.steps;
      const nd = nextDue();
      go = nd && !sceneHold ? P.next.replace("{when}", `${nd.day} ${nd.time}`) : P.ok;
    } else { title = f.g[1]; steps = P.rules; go = P.go_on; }
  }
  const who = S.texts.portal && S.texts.portal.pharmacist ? S.texts.portal.pharmacist.name : "Her pharmacist";
  const key = JSON.stringify([eb, title, steps, go, count]);
  if (key !== panelKey) {
    panelKey = key;
    $("ap-eb").textContent = eb; $("ap-title").textContent = title;
    $("ap-count").textContent = count; $("ap-count").hidden = !count;
    $("ap-steps").replaceChildren(...steps.map(([k, a, b], i) => h("li", { class: `ap-s ${k}`, style: `--i:${i}` },
      h("span", { class: "ap-tag" }, P.tags[k]), h("span", { class: "ap-tx" }, h("b", {}, a.replace("{pharmacist}", who)), b ? h("small", {}, b) : null))));
    $("ap-go").hidden = !go; $("ap-keys").hidden = !go;
    $("ap-go-t").textContent = go || ""; $("ap-keys").textContent = P.keys;
    ap.classList.remove("in"); void ap.offsetWidth; ap.classList.add("in");
    // like a thumb on the phone: the new card is brought to the top, then (heat notes, the plan) down to her medicines
    if (f.kind === "news") {
      clearTimeout(scrollT); scrollT = setTimeout(() => phoneScrollTo(".tcard.new"), 380);
      if (f.n.kind === "prep") scrollT2 = setTimeout(() => phoneScrollTo(".tcard.new .rxnotes"), 2600);
    } else if (f.kind === "beat") { clearTimeout(scrollT); scrollT = setTimeout(() => phoneScrollTo(".tcard.urgent"), 380); }
  }
  ap.hidden = false;
  ap.dataset.kind = small ? "setup-focus" : f.kind;
  placePanel(ap.dataset.kind);
}
// where the panel goes: beside the phone (the story), or taped on the left of the painting (setup)
function placePanel(kind) {
  const ap = $("aipanel"), W = window.innerWidth, H = window.innerHeight;
  if (kind === "setup") {
    const card = $("sp-card"), r = card ? card.getBoundingClientRect() : null;
    if (!r || !r.width) return;
    const w = Math.max(300, Math.min(460, r.width * 0.44));
    Object.assign(ap.style, { left: `${Math.round(r.left + r.width * 0.035)}px`, top: `${Math.round(r.top + r.height * 0.06)}px`, width: `${Math.round(w)}px`, maxHeight: `${Math.round(r.height * 0.8)}px` });
    return;
  }
  // from the phone's place in focus (its box on the screen is still moving while it comes forward)
  const bs = getComputedStyle(document.body), fl = parseFloat(bs.getPropertyValue("--fl")) || 0, fw = parseFloat(bs.getPropertyValue("--fw")) || 0, ft = parseFloat(bs.getPropertyValue("--ft")) || 80;
  const left = Math.round(fl + fw + Math.max(36, W * 0.035)), w = Math.min(600, W - left - 40);
  ap.style.left = `${left}px`; ap.style.width = `${w}px`; ap.style.maxHeight = "";
  if (kind === "setup-focus") { ap.style.top = `${Math.round(ft + 28)}px`; return; }    // top right: the painting sits low in the corner
  const hgt = ap.offsetHeight, top = Math.round(Math.max(ft + 40, Math.min(ft + (H - ft - hgt) / 2, H - hgt - 24)));
  ap.style.top = `${top}px`;
}
// the phone comes forward: zoomed so its text is read from across a room, as tall as the window allows
function focusFit(phone, z) {
  const W = window.innerWidth, H = window.innerHeight, topY = document.querySelector("header.top").getBoundingClientRect().bottom;
  const zf = Math.min(1.5, Math.max(z, (W * 0.32) / PHONE_W));
  phone.style.height = "";
  const tall = phone.offsetHeight, chip = $("dana-chip").offsetHeight + 12;
  const cut = Math.min(tall, Math.floor((H - topY - 26 - chip) / zf));
  if (cut < tall) phone.style.height = `${cut}px`;
  phone.style.zoom = zf; danaZoom = zf;
  const pw = Math.round(PHONE_W * zf);
  const left = Math.max(24, Math.round(W * 0.43 - pw));
  const bs = document.body.style;
  bs.setProperty("--fl", `${left}px`); bs.setProperty("--ft", `${Math.round(topY + 12)}px`); bs.setProperty("--fw", `${pw}px`);
}
// the move between the two places is animated (FLIP): measured before, put in its new place, played from the old one
function flipPhone(a) {
  const side = $("dana-side");
  if (!side || calm() || !a || !a.width) return;
  requestAnimationFrame(() => {
    const b = side.getBoundingClientRect();
    if (!b.width) return;
    side.animate([{ transformOrigin: "0 0", transform: `translate(${a.left - b.left}px,${a.top - b.top}px) scale(${a.width / b.width})` }, { transformOrigin: "0 0", transform: "none" }],
      { duration: 520, easing: "cubic-bezier(.3,.9,.3,1)" });
  });
}
// the panel's button: says "Got it" for the viewer, then moves the story on when nothing else is waiting
function focusGo() {
  const g = guideTo && guideTo[2];
  if (!g || !g.done) return;
  g.done();
  if (guideTo && guideTo[0] === $("btn-next") && !$("btn-next").disabled) $("btn-next").click();
}
function render() {
  if (!S || !D) return;
  if (!beatBoot) { beatBoot = true; if (D.beat) beatAck.add(D.beat.key); }                  // what is there when the page opens is not news
  if (beatOn() && beatShown !== D.beat.key) { beatShown = D.beat.key; try { $("dana-app").contentWindow.scrollTo(0, 0); } catch { /* not loaded yet */ } }
  const storyShowing = !D.setup.permission && D.day === "Mon" && storySeenRun !== D.run;    // as drawStory decides
  // once her setup has started it holds until it is done: between two of its pages the focus can be empty for a moment,
  // and the phone must not shrink back and grow again at each page
  const wasFirst = danaFirst;
  danaFirst = !D.setup.done && !D.pending.optin && (D.focus.includes("dana") || danaFirst) && view === "family" && !storyShowing;
  document.body.classList.toggle("dana-first", danaFirst);
  if (wasFirst && !danaFirst && !storyShowing && !calm()) {       // her painting is peeled off the street: the light and its hints wait for it
    document.body.classList.add("lifting", "wallhold"); peelHold = true;
    if (D.pending.optin === "rosa") startHand();                                              // the light takes her setup to Rosa
    peelOff();
    setTimeout(() => document.body.classList.remove("wallhold"), PEEL_MS * 0.3);               // the wall stays until the corner is up
    setTimeout(() => { peelHold = false; render(); }, PEEL_MS * HAND.street);                  // the street starts to rise under the last of the sheet
    setTimeout(() => { document.body.classList.remove("lifting"); render(); }, PEEL_MS + 60);
  }
  if (hand && (danaFirst || D.pending.optin !== "rosa" || storyShowing)) endHand();          // a reset or an undo on the way
  if (view === "family") danaDock();
  document.body.dataset.level = D.forecast_today.heat_risk;
  const source = D.source;
  $("ai-badge").dataset.mode = source || "none";
  $("ai-badge").textContent = source === "live" ? "AI: live" : source === "sample" ? "AI: sample results" : "";   // a sample is never labeled live
  $("ai-badge").hidden = !source;                              // (Dec 11) no "AI: not used yet" tag before the first call
  const confirmed = D.episodes.rosa.state === "CONFIRMED" ? [...D.feeds.dana].reverse().find((i) => i.kind === "status" && i.ok) : null;
  // During Rosa's ending the line above the stage tells that scene; while her story is open, Walter's street waits
  // while Rosa's story is told, the lines about Walter's street wait
  const lines = rosaFirst() ? D.hints.filter((_t, i) => !["walter", "pharmacy"].includes(D.hint_who[i])) : D.hints;
  const more = lines.slice(1);
  const rxNow = rxRosa && Boolean(D.last_net);                        // the pharmacist has Rosa's name in front of them
  const beat = beatOn() ? D.beat : null;
  const auto = rosaAuto();
  $("hint").textContent = hand ? S.texts.handover : auto ? S.texts.rosa_auto[auto.auto] : refWait && D.referral ? D.referral.line : sceneHold ? (D.scene ? D.scene.text : D.outcome ? D.outcome.head : lines[0]) : beat && beat.line ? beat.line : rxNow ? S.texts.rx_rosa_hint : D.closing && !D.focus.length ? S.texts.closing.title : lines[0] || "";
  // Dana's own good news is repeated under the line only on Rosa's street, and not while it is the beat itself
  $("hint-more").textContent = hand || sceneHold || beat || auto ? "" : more.filter(Boolean).join(" ");
  $("dana-time").textContent = D.time.replace(/^0/, "");
  const people = D.focus.filter((f) => f !== "pharmacy");
  $("scene").classList.toggle("focusing", people.length > 0);
  for (const node of document.querySelectorAll(".hit")) node.classList.toggle("on", D.focus.includes(node.dataset.who));
  $("view-rx").classList.toggle("nudge", D.focus.includes("pharmacy") && view === "family");
  $("family").hidden = view !== "family";
  $("rx").hidden = view !== "rx";
  $("rx-close").hidden = view !== "rx";
  $("view-family").setAttribute("aria-pressed", String(view === "family"));
  $("view-rx").setAttribute("aria-pressed", String(view === "rx"));
  // Each part is drawn on its own: if one fails (a text this page expects and the server does not have), the
  // others are still drawn, so the screen never stops half-way between two moments of the story.
  part(drawStory);
  part(drawBar);
  if (view === "rx") { pharmacy.render($("rx"), D.roster); return; }
  part(drawLeft);
  part(drawPortal);                                          // the pharmacy's web page, over the dimmed stage, when it is open
  // which of Dana's phone and the tablet is out (fit measures it)
  part(fit);
  part(sky);
  part(endCheck);
  part(closingCheck);
  part(drawChoice);
  // a new day has come in: keep yesterday's sky on the page until sky() has dimmed it (no colour jump)
  if (book && shown && !animating && S.forecast.findIndex((d) => d.day === D.day) > shown.idx) book.holdLook(shown.level, false);
  if (book) part(() => book.update(D, { storyOpen: !$("story").hidden, hold: danaFirst || peelHold, stay: sceneHold || beatOn() || Boolean(lingering()) || Boolean(needsDana()), sceneWait: beatOn() || Boolean(lingering()) }));
  part(drawRelay);
  part(drawPops);
  part(drawElena);
  part(drawWalter);
  part(drawRosa);
  part(sizeDevice);                                          // after the devices are drawn: their height can change
  part(frameBook);
  guideTo = null;
  part(() => { guideTo = guideTarget(); });
  part(drawFocus);
}

// One part of the picture. A failure is kept for whoever looks (the console, and window.__stageErrors for checks),
// and a note asks for a restart: the usual cause is a server older than this page.
function part(draw) {
  try { draw(); } catch (err) {
    console.error("stage:", draw.name || "part", err);
    (window.__stageErrors ||= []).push(`${draw.name || "part"}: ${err.message}`);
    stale();
  }
}
function stale() {
  if ($("stale")) return;
  document.body.append(h("div", { class: "stale", id: "stale", role: "alert" },
    h("b", {}, "This page and the HeatCare server are different versions."),
    " Double-click Restart HeatCare, then reload this page (Cmd+Shift+R)."));
}

// ---- the ring: the one thing to tap now ------------------------------------------------------------------
// Chosen from who can act (the same state the hint line comes from); with nobody waiting, Next event.
let farSince = null;      // since when the person who can act has been on the other street
let guideTo = null, danaNews = false, guideBrought = null;
// The heat alert or plan that reached Dana at this very moment, and whether the viewer has said "Got it" to it
let newsAck = null;
const freshNews = () => { const n = [...D.feeds.dana].reverse().find((i) => i.kind === "push" || i.kind === "plan" || i.kind === "prep"); return n && n.at === D.now ? n : null; };
const newsKey = (n) => `${D.run}-${D.replay}-${n.id}`;
// Where the new card is on the screen: it lives inside Dana's phone (an iframe, scaled), so its box is mapped out here.
function newsCardRect(sel = ".tcard.new", least = 40) {
  const f = $("dana-app");
  if (!vis(f)) return null;
  try {
    const el = f.contentDocument.querySelector(sel);
    if (!el) return null;
    const fr = f.getBoundingClientRect(), k = fr.width / f.contentWindow.innerWidth, r = el.getBoundingClientRect();
    const top = Math.max(fr.top, fr.top + r.top * k), bottom = Math.min(fr.bottom, fr.top + r.bottom * k);
    if (bottom - top < least) return null;
    const left = fr.left + r.left * k, width = r.width * k;
    return { left, top, width, height: bottom - top, right: left + width };
  } catch { return null; }
}
const vis = (el) => Boolean(el) && el.offsetParent !== null && el.getBoundingClientRect().width > 0;
// an element inside Dana's phone (her app is a page of its own)
function inPhone(sel) {
  try { return $("dana-app").contentDocument.querySelector(sel); } catch { return null; }
}
// The card the guide frames on Dana's phone is scrolled into view when part of it is cut off (its top first, Dec 7)
function revealInPhone(sel) {
  const el = inPhone(sel);
  if (!el) return;
  let box = el.parentElement;
  while (box && !(box.scrollHeight > box.clientHeight + 2 && /(auto|scroll)/.test(getComputedStyle(box).overflowY))) box = box.parentElement;
  if (!box) return;
  const b = box.getBoundingClientRect(), r = el.getBoundingClientRect(), pad = 12;
  let dy = 0;
  if (r.bottom > b.bottom - pad) dy = r.bottom - b.bottom + pad;              // bring its end into view...
  if (r.top - dy < b.top + pad) dy = r.top - b.top - pad;                     // ...but never past its top
  if (Math.abs(dy) > 2) box.scrollBy({ top: dy, behavior: reduced() ? "auto" : "smooth" });
}
// The guide on the pharmacy's side: first the tablet's one door into the web page, then, inside the page, this
// street's person, then what the pharmacist does for them (the same words the tablet used to carry)
function rxGuide(who) {
  if (!rxCanAct(who)) return null;
  const name = who === "rosa" ? "Rosa" : "Walter";
  if (!portal) {
    const open = $("rx-open");
    if (!vis(open)) return null;
    const p = rxPeople().pins.find((x) => x.key === who);
    const rank = p ? PT().ranks[p.rank - 1] || "" : "";
    return [open, PT().tip_open.replace("{name}", name).replace("{rank}", rank).replace("  ", " ")];
  }
  if (portal.flash) return null;
  if (portal.sel === who && portal.mode !== "review") {
    const step = readStep(), rank = portalEl.querySelector(`tr[data-key="${who}"]`), why = portalEl.querySelector(".pdet .pwhy");
    const pin = rxPeople().pins.find((x) => x.key === who);
    if (step === 0 && pin) return vis(rank) ? [rank, PT().read_rank.replace("{name}", name).replace("{rank}", PT().ranks[pin.rank - 1] || ""), readOn(0)] : null;
    if (step === 1 && pin) return vis(why) ? [why, PT().read_why, readOn(1)] : null;
  }
  if (portal.sel !== who) {
    const row = portalEl.querySelector(`tr[data-key="${who}"]`);
    return vis(row) ? [row, PT().tip_row.replace("{name}", name)] : null;
  }
  const stepBox = portalEl.querySelector(".rxstep");
  if (vis(stepBox)) return [stepBox.closest(".pact") || stepBox, stepBox.classList.contains("police") ? "The pharmacist's choice: ask Mesa police, or try Walter again" : "The pharmacist arranges help for Walter, and logs it"];
  const log = portalEl.querySelector(".pact.logbox");
  if (vis(log)) return [log, `The pharmacist calls ${name}. Log what happened.`];
  return null;
}
function guideTarget() {
  const auto = rosaAuto();
  if (auto && !intro && !passing && !document.querySelector("dialog[open]")) {
    const key = `${D.run}-${D.replay}-${auto.id}`, bub = [...$("rosa").querySelectorAll(".bub.hc")].pop();
    return [bub && vis(bub) ? bub : $("rosa-pop"), S.texts.rosa_auto.tip, { ok: S.texts.beat_ok, done: () => { autoAck.add(key); render(); } }];
  }
  if (view !== "family" || danaFirst || intro || (sceneHold && !refWait) || passing || lingering() || !$("story").hidden || !D || document.querySelector("dialog[open]") || (D.closing && closingSeen !== D.closing.key)) return null;   // (the end card is about to open: no "Press Next event" just before it)
  // Dana has places to call, or the summary for Mesa police: the ring is on that card, on her phone
  // a simulated call to a number is ringing on Dana's phone: it ends by itself, and the ring frames the call
  if (newsCardRect(".callsheet.other")) return [null, S.texts.call_sheet.auto_tip, { rect: () => (vis($("dana-phone")) ? $("dana-phone").getBoundingClientRect() : null) }];
  const need = needsDana();
  if (need && !beatOn() && !rxTold() && (refWait || !sceneHold)) {
    if ($("family").classList.contains("docked") || rxOut()) return vis($("dana-chip")) ? [$("dana-chip"), "Dana has news: open her phone"] : vis($("btn-turn")) ? [$("btn-turn"), "Turn the stage to the other street"] : null;
    const card = need === "referral" ? D.referral : D.summary;
    const sel = need === "referral" ? ".tcard.refer" : ".tcard.summary";
    // Mom's AC: once Dana has called a place, the tip moves on to the button that says help is arranged
    const tip = need === "referral" && card.need_call && card.tip_after && inPhone(".tcard.refer .place.called") ? card.tip_after : card.tip;
    // (her tap is on her phone at once, and reaches this page a moment later: the tip does not stay on a button that is gone)
    const tapped = () => need === "referral" && inPhone(".tcard.refer.done");
    // the frame is the card; the tip is level with the thing to press now (the pharmacy, then the two places, then the
    // button), so it reads as "this one" and stays clear of the name tags on the street (Dec 8)
    const called = (need === "referral" && card.called) || {};
    const aimSel = need !== "referral" ? null : called.place || inPhone(".tcard.refer .place.called") ? ".tcard.refer .arranged"
      : card.pharmacy && !called.pharmacy ? ".tcard.refer .place.rx" : ".tcard.refer .places";
    return [null, tip, { sel, rect: () => (tapped() ? null : newsCardRect(sel) || (vis($("dana-phone")) ? $("dana-phone").getBoundingClientRect() : null)),
      aim: aimSel ? () => newsCardRect(aimSel, 12) : null }];
  }
  if (beatOn()) {
    // on Dana's phone, around the card that says it (the whole phone until her app has drawn it)
    if ($("family").classList.contains("docked") || rxOut()) return vis($("dana-chip")) ? [$("dana-chip"), "Dana has news: open her phone"] : vis($("btn-turn")) ? [$("btn-turn"), "Turn the stage to the other street"] : null;
    const key = D.beat.key;
    return [null, D.beat.tip, { sel: ".tcard.urgent", rect: () => newsCardRect(".tcard.urgent") || (vis($("dana-phone")) ? $("dana-phone").getBoundingClientRect() : null), ok: S.texts.beat_ok, done: () => { beatAck.add(key); danaHand = null; render(); } }];
  }
  if (vis($("choice"))) return [$("choice"), "Your choice"];
  if (rxReviewOpen()) {
    const R = S.texts.rx_review;
    if (!portal) return vis($("rx-open")) ? [$("rx-open"), R.tip_open] : vis($("rx-chip")) ? [$("rx-chip"), "The pharmacist's turn: open the tablet"] : null;
    if (portal.mode === "review" && !portal.flash) {
      const step = readStep(), notes = portalEl.querySelector(".pwhy.notes"), sug = portalEl.querySelector(".acts-sug"), ok = $("rx-approve");
      if (step === 0) return vis(notes) ? [notes, R.read_rank, readOn(0)] : null;
      if (step === 1) return vis(sug) ? [sug, R.read_actions, readOn(1)] : null;
      return vis(ok) ? [ok, R.tip_approve] : null;
    }
    return null;
  }
  // the pharmacy's page has the screen: the guide stays inside it, and says nothing while it closes (no early "Press
  // Next event" behind it after Approve, Dec 7); Dana's new card is pointed at once her phone is back
  if (portal) return portal.flash ? null : rxGuide(portal.street);
  if (rxReviewShown()) return null;
  if (rxRosa && D.last_net) { const g = rxGuide("rosa"); if (g) return g; }
  const side = book ? book.side : "rosa";
  const here = (w) => !book || ((w === "walter" || w === "pharmacy") ? side === "walter" : side === "rosa");
  const mine = D.focus.filter((w) => !(rosaFirst() && (w === "walter" || w === "pharmacy")));
  for (const w of ["rosa", "elena", "dana", "walter", "pharmacy"]) {
    if (!mine.includes(w)) continue;
    if (w === "dana") {
      // with no neighbor to ask (Elena declined), all Dana can do is call; the clock can also move on to the last net
      const alone = D.episodes.rosa.state === "PRIMARY_ALERTED" && !D.can.dana_ask && !D.dana_choice;
      if (!$("family").classList.contains("docked") && vis($("dana-phone"))) return [$("dana-phone"), alone ? "Dana's turn: she calls her mom. Or press Next event: nobody reaches her" : "Dana's turn, on her phone"];
      if (vis($("dana-chip"))) return [$("dana-chip"), "Dana's turn: open her phone"];
      continue;
    }
    if (!here(w)) {
      // the stage turns by itself after a moment; the button is pointed at only if it has not
      if (farSince === null) { farSince = performance.now(); setTimeout(render, 4200); }
      if (performance.now() - farSince > 4000 && vis($("btn-turn"))) return [$("btn-turn"), "Turn the stage to the other street"];
      return null;
    }
    farSince = null;
    if (w === "pharmacy") {
      const g = rxGuide("walter");
      if (g) return g;
      if (vis($("rx-chip"))) return [$("rx-chip"), "The pharmacist's turn: open the tablet"];
      continue;
    }
    const pop = $(w === "rosa" ? "rosa-pop" : `blk-${w}`);
    if (!vis(pop)) continue;
    const line = pop.querySelector(".landline.up"), bell = pop.querySelector(".landline.ring .ll-acts");
    const desk = pop.querySelector(".landline");
    if (vis(line) && line.classList.contains("offer")) return walterConnecting ? null : [line, S.texts.walter_911.tip, null, desk];
    if (vis(line)) return [line, "Press a lit key, or say “yes”", null, desk];
    if (vis(bell)) return [bell, D.pending.walter && D.pending.walter.call === "first" ? "Pick up, or let it ring (HeatCare calls again at 12:00)" : "Pick up, or let it ring (then his pharmacy steps in)", null, desk];
    const el = [".suggest .yes", ".answer .accept", ".pad", ".suggest"].map((q) => pop.querySelector(q)).find(vis);
    if (!vis(el)) continue;
    // the whole device stays lit (what it says is what the choice answers); the ring frames only the keys
    const lit = pop.querySelector(".devphone, .landline");
    const keys = el.classList.contains("pad") ? el.querySelectorAll("button:not(:disabled)").length : 0;
    const say = el.classList.contains("yes") ? (pop.querySelector(".suggest .stop") ? "Read the text, then tap YES or STOP" : "Read the text, then tap YES")
      : el.classList.contains("accept") ? "Answer the call, or don't pick up" : el.classList.contains("pad") ? `Elena's choice: ${keys > 2 ? "1, 2 or 3" : "1 or 2"}` : el.querySelector(".silent") ? "Rosa's choice: read the text, then reply, or don't answer" : "Read the text, then tap a reply";
    return [el.classList.contains("yes") ? el.closest(".suggest") || el : el.classList.contains("accept") ? el.closest(".answer") || el : el, say, null, lit];
  }
  if (!mine.length) {
    // What Dana has just received comes first: her phone opens, the ring stays on the new card (the phone is not
    // dimmed) until the viewer says "Got it"; only then does it move on to Next event.
    const news = freshNews();
    if (news && S.texts.news_tip && newsAck !== newsKey(news)) {      // (an older server has no such lines: then as before)
      if ($("family").classList.contains("docked")) { if (vis($("dana-chip"))) return [$("dana-chip"), "Dana has news: open her phone"]; }
      else if (!rxOut()) return [null, S.texts.news_tip[news.kind], { sel: ".tcard.new", rect: newsCardRect, ok: S.texts.news_tip.ok, done: () => { newsAck = newsKey(news); render(); } }];
    }
    if (!$("btn-next").disabled) return [$("btn-next"), "Press Next event"];
  }
  return null;
}
let guideJump = 0, ringingWas = false, nextSince = 0;
function guideFrame() {
  const ringing = Boolean(D && newsCardRect(".callsheet.other"));      // a simulated call began or ended on Dana's phone
  if (ringing !== ringingWas) { ringingWas = ringing; guideTo = guideTarget(); }
  // a block of the pharmacy page that the guide points at is brought into view once, when the window is too low to show it
  if (guideTo && guideTo[0] && portalEl && portalEl.contains(guideTo[0]) && guideBrought !== guideTo[0]) {
    guideBrought = guideTo[0];
    const box = guideTo[0].closest(".prev,.plist,.dscroll");
    if (box) {
      const a = guideTo[0].getBoundingClientRect(), b = box.getBoundingClientRect(), k = box.offsetHeight / (b.height || 1);   // the page may be drawn scaled
      if (a.bottom > b.bottom - 10) box.scrollTop += Math.min(a.bottom - b.bottom + 14, a.top - b.top - 10) * k;
      else if (a.top < b.top + 10) box.scrollTop -= (b.top + 10 - a.top) * k;
    }
  }
  $("dana-phone").classList.toggle("dark", Boolean(D && newsCardRect(".callsheet")));      // Dana's call screen is dark: so is her phone's frame
  const g = $("guide"), opt = guideTo ? guideTo[2] : null, was = g.hidden;
  const r = !guideTo ? null : opt && opt.rect ? opt.rect() : vis(guideTo[0]) ? guideTo[0].getBoundingClientRect() : null;
  const on = Boolean(r) && !hand && !$("presenter").matches(":popover-open") && !document.querySelector("dialog[open]");
  g.hidden = !on;
  // Next event is there, and waits its turn while the guide points at something else to read or press
  $("btn-next").classList.toggle("later", on && guideTo[0] !== $("btn-next"));
  if (on) {
    const say = guideTo[1], pad = 6, ring = $("guide-ring"), tip = $("guide-tip");
    if (was || tip.dataset.say !== say) guideJump = 3;       // new words appear in their own place: the tip does not fly there
    g.classList.toggle("jump", guideJump > 0);
    if (guideJump) guideJump--;
    Object.assign(ring.style, { left: `${r.left - pad}px`, top: `${r.top - pad}px`, width: `${r.width + 2 * pad}px`, height: `${r.height + 2 * pad}px` });
    // a device to read: the dimming leaves the whole device lit, and the ring (without dimming) frames the keys
    const litEl = guideTo[3] && vis(guideTo[3]) ? guideTo[3] : null, lit = $("guide-lit");
    lit.hidden = !litEl;
    if (litEl) {
      // the page dims around the device (a hard-edged hole) and around the person in the follow spot (a soft one):
      // the figure on the stage is cut out of the dimming, so the small spot on them reads bright without overexposure
      const b = litEl.getBoundingClientRect(), q = Math.min((parseFloat(getComputedStyle(litEl).borderTopLeftRadius) * (b.width / Math.max(1, litEl.offsetWidth))) || 16, b.width / 2, b.height / 2);
      const W = innerWidth, H = innerHeight, x0 = b.left, y0 = b.top, x1 = b.right, y1 = b.bottom;
      // the person's name card above the device is lit with it (whose phone this is, Dec 7)
      const pop = litEl.closest(".pop"), strip = pop ? pop.querySelector(".idstrip") : litEl.closest("#col-dana") ? $("dana-chip") : null;
      let card = "";
      if (strip && vis(strip)) {
        const c = strip.getBoundingClientRect(), k = Math.min(14, c.height / 2);
        if (c.bottom <= y0 + 1 || c.top >= y1 - 1 || c.right <= x0 + 1 || c.left >= x1 - 1)   // only when it lies outside the device
          card = ` M${c.left + k} ${c.top}H${c.right - k}A${k} ${k} 0 0 1 ${c.right} ${c.top + k}V${c.bottom - k}A${k} ${k} 0 0 1 ${c.right - k} ${c.bottom}H${c.left + k}A${k} ${k} 0 0 1 ${c.left} ${c.bottom - k}V${c.top + k}A${k} ${k} 0 0 1 ${c.left + k} ${c.top}Z`;
      }
      lit.style.clipPath = `path(evenodd, "M0 0H${W}V${H}H0Z M${x0 + q} ${y0}H${x1 - q}A${q} ${q} 0 0 1 ${x1} ${y0 + q}V${y1 - q}A${q} ${q} 0 0 1 ${x1 - q} ${y1}H${x0 + q}A${q} ${q} 0 0 1 ${x0} ${y1 - q}V${y0 + q}A${q} ${q} 0 0 1 ${x0 + q} ${y0}Z${card}")`;
      const fp = book && book.focusPoint ? book.focusPoint() : null;
      const hole = fp ? `radial-gradient(ellipse ${Math.round(fp.r * 0.95)}px ${Math.round(fp.r * 1.15)}px at ${Math.round(fp.x)}px ${Math.round(fp.y - fp.r * 0.15)}px, transparent 0, transparent 62%, #000 100%)` : "none";
      lit.style.maskImage = hole; lit.style.webkitMaskImage = hole;
    }
    ring.classList.toggle("nodim", Boolean(opt) || Boolean(litEl) || Boolean(portal));   // something to read: nothing around it is dimmed
    if (tip.dataset.say !== say) {
      tip.dataset.say = say;
      // a line to read comes with its own button; the ring moves on only when it is pressed
      const ok = opt && opt.ok ? h("button", { type: "button", onclick: () => { if (guideTo && guideTo[2]) guideTo[2].done(); $("btn-next").focus({ preventScroll: true }); } }, `${opt.ok} ›`) : null;
      tip.replaceChildren(say, ...(ok ? [ok] : []));
      if (opt && opt.sel) for (const ms of [60, 420, 1000]) setTimeout(() => { if (guideTo && guideTo[2] && guideTo[2].sel === opt.sel) revealInPhone(opt.sel); }, ms);
      if (ok) ok.focus({ preventScroll: true });           // the keyboard is on the one thing to press; after it, on Next event
    }
    const tw = tip.offsetWidth, th = tip.offsetHeight;
    // the tip goes on the side with room for it (the wider half first)
    const roomL = r.left - tw - 26 >= 8, roomR = r.right + 26 + tw <= innerWidth - 8;
    const left = roomL && (!roomR || r.left > innerWidth * 0.5);
    // Next event is the presenter's key, not a person's decision: after a moment it nudges (it grows a little, and
    // the tip leans toward it) until it is pressed; the people on the stage are never hurried like this
    const nextOn = guideTo[0] === $("btn-next");
    if (!nextOn) nextSince = 0; else if (!nextSince) nextSince = performance.now();
    const nudge = nextOn && performance.now() - nextSince > 2000;
    $("btn-next").classList.toggle("nudge", nudge);
    {                                                     // (Next event's tip is level with it again, Dec 7)
      // a tip beside its target must not lie over the left column's device (Dana's phone, the pharmacy's tablet), and the
      // tablet's own button keeps its tip inside the column, under the button, so the stage beside it stays clear
      const col = $("col-dana").getBoundingClientRect(), inCol = col.width > 0 && r.left >= col.left - 2 && r.right <= col.right + 2;
      const tx = left ? r.left - tw - 26 : r.right + 26;
      const overCol = col.width > 0 && !inCol && tx < col.right && tx + tw > col.left;
      const under = (overCol || (inCol && guideTo[0] && guideTo[0] === $("rx-open"))) && r.bottom + 16 + th <= innerHeight - 8;
      if (under) {
        const ux = inCol ? r.left + r.width / 2 - tw / 2 : r.right - tw;
        tip.className = `guide-tip d${inCol ? "" : " dr"}${opt && opt.ok ? " act" : ""}${nudge ? " nudge" : ""}`; tip.style.removeProperty("--ay");
        tip.style.left = `${Math.min(innerWidth - tw - 8, Math.max(8, ux))}px`;
        tip.style.top = `${r.bottom + 16}px`;
      } else {
        tip.className = `guide-tip ${left ? "l" : "r"}${opt && opt.ok ? " act" : ""}${nudge ? " nudge" : ""}`;
        tip.style.left = `${tx}px`;
        const aim = opt && opt.aim ? opt.aim() : null;      // a part of the framed card the tip points at, when it names one
        const cy = aim ? aim.top + aim.height / 2 : r.top + r.height / 2;
        let ty = Math.min(innerHeight - th - 8, Math.max(8, cy - th / 2));
        // beside a phone that has come down over the relay line, the tip stays above the line (it would hide the faces
        // on it); its arrow still points at the height of what is framed, as far as the tip reaches
        const relayTop = book && guideTo[0] && guideTo[0].closest && guideTo[0].closest(".pops") ? $("book").getBoundingClientRect().bottom : 0;
        if (relayTop && ty + th > relayTop - 8 && relayTop - th - 8 > 8) ty = relayTop - th - 8;
        tip.style.top = `${ty}px`;
        const ay = Math.min(th - 24, Math.max(10, cy - ty - 7));
        if (Math.abs(ay - (th / 2 - 7)) > 2) tip.style.setProperty("--ay", `${ay}px`); else tip.style.removeProperty("--ay");
      }
      // a tip never lies on the street switch (a mis-click would turn the stage): it moves up above it
      const tb = vis($("btn-turn")) ? $("btn-turn").getBoundingClientRect() : null, tl = parseFloat(tip.style.left), tt = parseFloat(tip.style.top);
      if (tb && tl < tb.right + 8 && tl + tw > tb.left - 8 && tt < tb.bottom + 8 && tt + th > tb.top - 8) tip.style.top = `${Math.max(8, tb.top - th - 12)}px`;
    }
  }
  // while a line waits for "Got it", the street switch rests (it cannot be pressed, and does not look pressable)
  document.body.classList.toggle("beatup", Boolean(on && guideTo && guideTo[2] && guideTo[2].ok));
  if (!on) { nextSince = 0; $("btn-next").classList.remove("nudge"); }
  placeHint(on && guideTo[0] === $("btn-next") ? $("guide-tip") : null);
  orbFrame(on ? r : null);
  requestAnimationFrame(guideFrame);
}
requestAnimationFrame(guideFrame);

// The caption in the clock bar. In the middle of the window when it fits there in two lines; otherwise it takes the
// room between the clock and Next event. The tip beside Next event ("Press Next event") is never over it: the room
// ends where the tip begins. If it is still too tall for the bar it is set smaller, and then loses its second line.
let hintKey = "";
function placeHint(tip) {
  const line = $("hint-line"), bar = $("bar");
  if (!line || document.body.classList.contains("dana-first")) { hintKey = ""; return; }
  const b = bar.getBoundingClientRect(), now = bar.querySelector(".now").getBoundingClientRect(), nx = $("btn-next").getBoundingClientRect();
  const t = tip ? tip.getBoundingClientRect() : null;
  const from = Math.round(now.right + 26), to = Math.round(Math.min(nx.left, t && t.width ? Math.min(t.left, parseFloat(tip.style.left) || t.left) : nx.left) - 22);
  const key = `${from}|${to}|${Math.round(b.width)}|${Math.round(b.height)}|${$("hint").textContent}|${$("hint-more").textContent}`;
  if (key === hintKey) return;
  hintKey = key;
  const mid = b.left + b.width / 2, half = Math.min(mid - from, to - mid), room = b.height - 10;
  const set = (l, w) => { line.style.setProperty("--cap-l", `${Math.round(l - b.left)}px`); line.style.setProperty("--cap-w", `${Math.round(w)}px`); };
  line.classList.remove("small", "tight");
  if (half > 150) { set(mid - half, 2 * half); if (line.offsetHeight <= room) return; }
  set(from, Math.max(120, to - from));
  if (line.offsetHeight <= room) return;
  line.classList.add("small");
  if (line.offsetHeight <= room) return;
  line.classList.add("tight");
}

// -- HeatCare, the light: the one guide on the stage ------------------------------------------------------------
// Everyone in the story is paper; HeatCare is the only light. A small teal orb stays with whoever has to decide now.
// People who are on the stage (Rosa, Elena, Walter) it waits beside, by the figure itself, and it walks with Elena;
// people who are not there have their device as their stand-in: Dana's phone, the pharmacist's tablet. It flies on
// only when the turn passes to someone else; while it waits it floats and breathes, slowly: it does not hurry anyone.
// What to press is shown by a teal frame of the same light, breathing with it. Neither can be pressed.
const orb = h("div", { class: "hc-orb", "aria-hidden": "true" }, h("i", { class: "hc-ripple" }));
const hcFrame = h("div", { class: "hc-frame", "aria-hidden": "true" });
document.body.append(hcFrame, orb);
const BREATH = 4800;                                    // one slow breath, the orb and the frame together (ms)
let orbEntered = null;          // the run in which the light has already come down onto the stage
let camWho = null;
let orbAt = null, orbFly = null, orbWho = null, orbHome = null, frameKey, frameAt = 0, orbPhase = 0, orbT = 0, lastHcb = "", readT = 0;
// orbHome: the person the light last settled by. It flies only when the person changes; when the same person (or the
// stage under them) moves, it glides along with them, so a click that keeps the same person never replays a flight.
// who has the turn, read from what the guide points at; Next event and the stage's turn button change nobody
function decider() {
  if (!guideTo) return null;
  const el = guideTo[0];
  if (!el) return "dana";                                // a card on Dana's phone
  if (el.closest("#rosa-pop")) return "rosa";
  if (el.closest("#blk-elena")) return "elena";
  if (el.closest("#blk-walter")) return "walter";
  if (el.closest("#rx-side, #portal")) return "pharmacy";
  if (el.closest("#dana-phone, #dana-chip") || el.id === "choice") return "dana";
  return null;
}
function edgeOf(el, k = 0.3) {
  if (!vis(el)) return null;
  const b = el.getBoundingClientRect();
  return { x: Math.min(innerWidth - 18, b.right + 4), y: b.top + b.height * k };
}
function placeOf(who) {
  if (who === "dana") return $("family").classList.contains("docked") || !vis($("dana-phone")) ? edgeOf($("dana-chip"), 0.4) : edgeOf($("dana-phone"));
  if (who === "pharmacy") {
    // a line to read on the page: the light rests at its left edge while it is read
    if (portal && guideTo && guideTo[2] && guideTo[2].read && vis(guideTo[0])) { const b = guideTo[0].getBoundingClientRect(); return { x: Math.max(18, b.left - 14), y: b.top + 14 }; }
    const win = portal ? portalEl.querySelector(".pwin") : null;       // the web page is open: the light waits at its corner, outside
    if (vis(win)) { const b = win.getBoundingClientRect(); return { x: Math.max(18, b.left + 6), y: Math.max(16, b.top - 22) }; }
    return edgeOf($("rx-tablet")) || edgeOf($("rx-chip"), 0.4);
  }
  const fp = book && book.figurePoint ? book.figurePoint(who) : null;
  return fp ? { x: fp.hx + fp.h * 0.62, y: fp.hy + fp.h * 0.42 } : null;      // by the shoulder, clear of the face
}
function avoid() {
  // what the flight must not cross: the heat card and a caption that is up
  const out = [];
  for (const el of [$("hud"), $("scenecard")]) {
    if (!el || !vis(el)) continue;
    const b = el.getBoundingClientRect();
    if (b.width && b.height && (el.id !== "scenecard" || el.classList.contains("on"))) out.push(b);
  }
  return out;
}
const inside = (p, b) => p.x > b.left - 10 && p.x < b.right + 10 && p.y > b.top - 10 && p.y < b.bottom + 10;
const qpt = (a, c, b, t) => ({ x: (1 - t) ** 2 * a.x + 2 * (1 - t) * t * c.x + t * t * b.x, y: (1 - t) ** 2 * a.y + 2 * (1 - t) * t * c.y + t * t * b.y });
function ripple() { const r = orb.firstChild; r.classList.remove("go"); void r.offsetWidth; r.classList.add("go"); }
function orbFrame(r) {
  const now = performance.now();
  // the first time HeatCare pins someone in a run, the light breathes quicker by the tablet, until the list is opened
  const quick = (Boolean(D) && portalRun !== D.run && rxOut() && !portal && orbWho === "pharmacy" && rxPeople().pins.length > 0) || orb.classList.contains("busy");
  orbPhase += ((now - (orbT || now)) * 2 * Math.PI) / (quick ? BREATH / 2 : BREATH); orbT = now;
  const breath = still() ? 0.5 : 0.5 - 0.5 * Math.cos(orbPhase);
  // on the three things that breathe only: a value set on the page's root made the whole page restyle every frame
  const hcb = breath.toFixed(3);
  if (hcb !== lastHcb) { lastHcb = hcb; for (const el of [orb, hcFrame, $("guide-tip")]) el.style.setProperty("--hcb", hcb); }
  const B = document.body.classList;
  // While Dana sets up, the light waits outside her phone's top-right corner: HeatCare is the one reading her photos.
  // While it reads the labels it breathes quicker and a little brighter.
  if (B.contains("dana-first") && !B.contains("intro") && !B.contains("pairing") && !B.contains("pair-out") && !hand) {
    frameKey = null; hcFrame.classList.remove("on"); orbFly = null; orb.classList.remove("flying");
    const p = setupCorner();
    orb.hidden = !p;
    if (!p) return;
    if (now - readT > 200) { readT = now; orb.classList.toggle("busy", !still() && Boolean(inPhone(".readgrid, .rollgrid.scan"))); }
    orbAt = orbAt && orbHome === "setup" ? { x: orbAt.x + (p.x - orbAt.x) * 0.12, y: orbAt.y + (p.y - orbAt.y) * 0.12 } : p;
    orbHome = orbWho = "setup";
    if (D) orbEntered = D.run;
    place(orbAt, breath);
    return;
  }
  orb.classList.remove("busy");
  if (hand) { handFrame(now, breath); return; }
  const hidden = document.body.classList.contains("intro") || document.body.classList.contains("dana-first") || !D || Boolean(document.querySelector("dialog[open]"));
  // the frame: on what to press; when that changes it folds away, then draws itself round the next thing
  // (not while a passage card has the stage: what it would frame is hidden behind it, an empty box)
  // (what is read step by step on the pharmacy's page is framed too: where to look, then "Got it", Dec 7)
  const key = hidden || !r || document.body.classList.contains("carding") ? null : guideTo[0] || guideTo[1];
  if (key !== frameKey) { frameKey = key; hcFrame.classList.remove("on"); frameAt = now + (still() ? 0 : 220); }
  if (key && now >= frameAt) {
    const pad = 6;
    Object.assign(hcFrame.style, { left: `${r.left - pad}px`, top: `${r.top - pad}px`, width: `${r.width + 2 * pad}px`, height: `${r.height + 2 * pad}px` });
    hcFrame.classList.add("on");
  }
  // the orb: with the person who decides; when nobody new does, it stays where it is (on this page)
  const who = hidden ? null : decider();
  if (who) orbWho = who;
  // the camera (book.js) goes close on the person on the stage who decides, and wide for everyone else, for any dialog
  // and for a passage card (time moving on has the whole street). Name signs stay standing in every shot.
  if (hidden || passing || document.body.classList.contains("carding") || portal) camWho = null; else if (who) camWho = who;
  if (book && book.setActor) { book.setActor(camWho); document.body.classList.toggle("cam-close", book.shot !== "wide"); }
  let to = hidden || !orbWho ? null : placeOf(orbWho);
  if (!hidden && !to && orbAt && !orbFly) to = { ...orbAt };            // the person's place is not known for a moment: stay
  if (!hidden && !to) { orbWho = book && book.side === "walter" ? "walter" : "rosa"; to = placeOf(orbWho); }
  // the first time in a run, the light waits until the stage has faded in and any day title has gone, then comes down
  if (to && !orbAt && orbEntered !== D.run && !still() &&
      (document.body.classList.contains("carding") || parseFloat(getComputedStyle($("scenewrap")).opacity) < 0.95)) { orb.hidden = true; return; }
  orb.hidden = !to;
  if (!to) { orbAt = null; orbFly = null; return; }
  if (!orbAt) {
    const top = $("book").getBoundingClientRect().top;
    if (orbEntered !== D.run && !still() && top > 0) {   // the first time in a run it comes down from behind the backdrop
      orbEntered = D.run; orbAt = { x: to.x + 60, y: top + 18 }; orbHome = null;
    } else { orbEntered = D.run; orbAt = { x: to.x, y: to.y }; orbHome = orbWho; place(orbAt, breath); ripple(); return; }
  }
  const far = Math.hypot(to.x - (orbFly ? orbFly.b.x : orbAt.x), to.y - (orbFly ? orbFly.b.y : orbAt.y));
  if (far > 40 && !still() && !orbFly && orbWho !== orbHome) {
    const a = { ...orbAt }, b = { x: to.x, y: to.y }, mid = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
    const d = Math.hypot(b.x - a.x, b.y - a.y), lift = Math.min(160, 40 + d * 0.25);
    const n = { x: (a.y - b.y) / (d || 1), y: (b.x - a.x) / (d || 1) };          // a normal to the straight line
    const tryC = (k) => ({ x: mid.x + n.x * lift * k, y: mid.y + n.y * lift * k });
    const blocks = avoid();
    const clear = (c) => [...Array(17)].map((_, i) => 0.1 + i * 0.05).every((t) => !blocks.some((bx) => inside(qpt(a, c, b, t), bx)));
    const cands = [tryC(n.y < 0 ? 1 : -1), tryC(n.y < 0 ? -1 : 1), tryC(2), tryC(-2), { x: b.x, y: a.y }, { x: a.x, y: b.y }, mid];   // arc upward first, then round a corner
    // to the other street, or down onto the stage the first time: over the top of the backdrop, then down to the person
    const street = (w) => (w === "rosa" || w === "elena" ? "rosa" : w === "walter" ? "walter" : null);
    const over = orbHome === null || (street(orbHome) && street(orbWho) && street(orbHome) !== street(orbWho));
    const top = $("book").getBoundingClientRect().top;
    orbFly = over ? { a, b, c: { x: (a.x + b.x) / 2, y: Math.max(8, top - 40) }, t0: now, dur: orbHome === null ? 1500 : 1900, last: 0 }
      : { a, b, c: cands.find(clear) || cands[0], t0: now, dur: Math.min(1400, 600 + d * 0.9), last: 0 };
    const log = (window.__orbLog ||= []);                 // for checks: each flight, who to, and what the guide pointed at
    log.push({ who: orbWho, dec: decider(), g: guideTo ? (guideTo[0] && (guideTo[0].id || guideTo[0].className)) || guideTo[1] : null, d: Math.round(d), clock: D && D.time });
    if (log.length > 60) log.shift();
  } else if (!orbFly) {                                   // waiting: it follows the person (Elena walking) and floats
    if (far > 40 && still() && orbWho !== orbHome) ripple();            // (reduced motion: it appears in its new place)
    const k = still() || far < 2 ? 1 : 0.2;                // the same person moved (or the stage did): glide, don't fly
    orbAt = { x: orbAt.x + (to.x - orbAt.x) * k, y: orbAt.y + (to.y - orbAt.y) * k }; place(orbAt, breath);
    orbHome = orbWho;
  }
  if (orbFly) {
    orbFly.b = { x: to.x, y: to.y };                      // the person or the phone can move a little while it flies
    const k = Math.min(1, (now - orbFly.t0) / orbFly.dur), e = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
    orbAt = qpt(orbFly.a, orbFly.c, orbFly.b, e); place(orbAt, 0);
    if (now - orbFly.last > 12) { orbFly.last = now; tail(orbAt); }
    orb.classList.add("flying");
    if (k >= 1) { orbFly = null; orbHome = orbWho; orb.classList.remove("flying"); ripple(); }
  }
}
// The handover's flight (see HAND): from her phone's corner over the sky to Rosa. Rosa's place is read again every
// frame, as the street rises and the camera goes in; the light holds just above her until her wall is down.
function handFrame(now, breath) {
  frameKey = null; hcFrame.classList.remove("on");
  const dt = now - hand.last; hand.last = now;
  const camOn = now - hand.t0 >= HAND.push;
  if (camOn && !hand.pushed) { hand.pushed = true; frameBook(); }
  if (book && book.setActor) { book.setActor(camOn ? "rosa" : null); B_camClose(); }
  // where Rosa is: read from the stage once it is up; until then about where she will stand. The aim glides to the
  // real place (it can move a little as the street rises and the camera goes in): the path never jumps
  const fp = placeOf("rosa"), bk = $("book").getBoundingClientRect();
  const real = fp && !peelHold && bk.width > 200 && fp.x > bk.left && fp.x < bk.right && fp.y > bk.top && fp.y < bk.bottom;
  const goal = real ? fp : { x: fp ? fp.x : innerWidth * 0.45, y: innerHeight * 0.42 };
  if (!hand.b) hand.b = { ...goal };
  const s = 1 - Math.exp(-Math.min(dt, 100) / 260);
  hand.b = { x: hand.b.x + (goal.x - hand.b.x) * s, y: hand.b.y + (goal.y - hand.b.y) * s };
  const b = hand.b;
  orb.hidden = false;
  if (hand.landed) {                                      // landed: it stays by her while her phone is about to open
    orbAt = { x: orbAt.x + (b.x - orbAt.x) * 0.2, y: orbAt.y + (b.y - orbAt.y) * 0.2 }; place(orbAt, breath);
    if (now - hand.landed >= HAND.open) endHand();
    return;
  }
  // The path, in two parts. 1: out to the right of the heat card at once (its corner is where her phone was), then
  // along the sky to a point above Rosa, arriving slowly as the camera starts to go in (HAND.push). It hovers there
  // until her front wall is half down. 2: it comes down beside her (HAND.drop), slowly at both ends.
  const el = now - hand.t0;
  const top = document.querySelector("header.top"), roof = top ? top.getBoundingClientRect().bottom + 26 : 40;
  const hb = vis($("hud")) ? $("hud").getBoundingClientRect() : null;
  const c1 = hb ? { x: hb.right + 40, y: Math.max(roof, hb.top + 10) } : { x: hand.a.x + 120, y: Math.max(roof, hand.a.y - 20) };
  const above = { x: Math.max(b.x, c1.x), y: c1.y };
  let p;
  const wallHalf = !book || book.wallFold < 0.5 || el > HAND.push + 5000;      // (a stage that never opens: it goes on)
  if (!hand.drop0 && el >= HAND.push && wallHalf) hand.drop0 = { t: now, from: { ...(orbAt || above) } };
  if (!hand.drop0) {
    const k = Math.min(1, el / HAND.push), e = 1 - (1 - k) ** 1.4, u = 1 - e;
    p = { x: u * u * u * hand.a.x + 3 * e * u * u * c1.x + 3 * e * e * u * above.x + e * e * e * above.x,
      y: u * u * u * hand.a.y + 3 * e * u * u * c1.y + 3 * e * e * u * above.y + e * e * e * above.y };
    if (k >= 1) { orbAt = { x: above.x, y: above.y }; place(orbAt, breath); orb.classList.remove("flying"); return; }   // it waits above her house, breathing
  } else {
    const k = Math.min(1, (now - hand.drop0.t) / HAND.drop), e = (1 - Math.cos(Math.PI * k)) / 2, u = 1 - e;
    const f = hand.drop0.from, c = { x: b.x, y: f.y };                          // it comes down onto her from above
    p = { x: u * u * f.x + 2 * u * e * c.x + e * e * b.x, y: u * u * f.y + 2 * u * e * c.y + e * e * b.y };
    if (k >= 1) { orbAt = p; place(orbAt, 0); hand.landed = now; orb.classList.remove("flying"); ripple(); return; }
  }
  if (hb && el > 500 && p.y < hb.bottom + 24 && p.x < hb.right + 24) p.x = hb.right + 24;     // never over the heat card
  orbAt = p; place(orbAt, 0);
  orb.classList.add("flying");
  if (now - (hand.tl || 0) > 12) { hand.tl = now; tail(orbAt); }
}
function B_camClose() { document.body.classList.toggle("cam-close", Boolean(book) && book.shot !== "wide"); }
// a slow float, up as it breathes in; translate, not transform, so the breathing scale stays on the orb
function place(p, breath) { orb.style.translate = `${p.x}px ${p.y - 5 * breath}px`; }
// the comet's tail: soft light laid along the last stretch of the path, widest and brightest at the head, thinning
// and fading behind it; no line, no hard edge. After the orb lands, what is left of the tail fades out.
const comet = h("canvas", { class: "hc-comet", "aria-hidden": "true" });
document.body.append(comet);
const trailPts = [];
let cometInk = false;           // something is drawn on the tail's canvas
function tail(p) { trailPts.push({ x: p.x, y: p.y, t: performance.now() }); }
const puff = (() => {                                             // one soft dot of light, drawn once and reused
  const c = document.createElement("canvas"); c.width = c.height = 64;
  const g = c.getContext("2d"), r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, "rgba(240,255,253,1)"); r.addColorStop(0.22, "rgba(190,238,234,.75)");
  r.addColorStop(0.5, "rgba(143,211,207,.28)"); r.addColorStop(1, "rgba(143,211,207,0)");
  g.fillStyle = r; g.fillRect(0, 0, 64, 64); return c;
})();
function drawComet() {
  const now = performance.now(), life = 420, LEN = 130;       // a point of the tail lasts 0.42 s; the tail is at most 130 px
  while (trailPts.length && now - trailPts[0].t > life) trailPts.shift();
  const dpr = devicePixelRatio || 1;
  if (comet.width !== innerWidth * dpr || comet.height !== innerHeight * dpr) { comet.width = innerWidth * dpr; comet.height = innerHeight * dpr; }
  const g = comet.getContext("2d");
  const pts = (orbFly || (hand && !hand.landed)) && orbAt ? [...trailPts, { x: orbAt.x, y: orbAt.y, t: now }] : trailPts;
  const draw = pts.length > 1 && !orb.hidden;
  if (!draw && !cometInk) { requestAnimationFrame(drawComet); return; }      // nothing there and nothing to draw: no work
  cometInk = draw;
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, innerWidth, innerHeight);
  if (draw) {
    g.globalCompositeOperation = "lighter";
    let s = 0;                                                    // distance behind the head
    for (let i = pts.length - 1; i > 0 && s < LEN; i--) {
      const p = pts[i], q = pts[i - 1], seg = Math.hypot(p.x - q.x, p.y - q.y);
      for (let d = 0; d < seg && s + d < LEN; d += 3) {
        const u = 1 - (s + d) / LEN, f = d / (seg || 1);
        const age = 1 - (now - (p.t + (q.t - p.t) * f)) / life;
        if (age <= 0) continue;
        const r = 4 + 13 * u;                                      // wide at the head, thin at the end
        g.globalAlpha = 0.34 * u ** 1.5 * Math.min(1, age * 1.6);
        g.drawImage(puff, p.x + (q.x - p.x) * f - r, p.y + (q.y - p.y) * f - r, 2 * r, 2 * r);
      }
      s += seg;
    }
    g.globalAlpha = 1; g.globalCompositeOperation = "source-over";
  }
  requestAnimationFrame(drawComet);
}
requestAnimationFrame(drawComet);

async function poll() {
  if (busy) return;
  try {
    const next = await call(`/api/demo/state?since=${D ? D.version : -1}`);
    if (next.changed === false || busy) return;
    D = next;
    render();
  } catch { /* the server is restarting; try again on the next tick */ }
}

async function start() {
  $("dana-app").src = `/app/?v=${Date.now()}`;      // always a fresh copy of Dana's app (a browser once kept an old one)
  [S, D] = await Promise.all([call("/api/scenario"), call("/api/demo/state")]);
  // A public link (one story per visitor): every opening starts at the curtain and the title card, whatever this
  // visitor had reached before (the person, Dec 8: the link resumed mid-story from its 2-hour cookie). The endings
  // found are kept. A shared, local demo is left as it is: the presenter's story survives a reload. "?resume" opts out.
  if (D.visitor && (D.setup.permission || D.day !== "Mon") && !new URLSearchParams(location.search).has("resume")) {
    try { D = await post("/api/demo/reset"); } catch { /* the story stays where it was */ }
  }
  if (VIDEO && (D.setup.permission || D.day !== "Mon")) { try { D = await post("/api/demo/reset"); } catch { /* the story stays where it was */ } }   // a line is played from its start
  if (S.texts.build !== BUILD) stale();             // the page and the server are released together (scenario/data.py STAGE_BUILD)
  $("scen-name").textContent = S.name;
  $("sim-note").title = S.texts.simulated_note;
  $("story-lines").replaceChildren(...S.texts.story.beats.map((b) => h("p", {}, b.line, b.sub ? h("span", { class: "sub" }, b.sub) : null)));
  const cut = S.texts.story.pitch.indexOf(". ") + 2;          // the second sentence is the promise: it stands out
  $("story-pitch").replaceChildren(S.texts.story.pitch.slice(0, cut), h("b", {}, S.texts.story.pitch.slice(cut)));
  $("story-start").textContent = S.texts.story.start;
  for (const id of ["choice-ask", "choice-busy", "choice-third"]) $(id).addEventListener("click", () => choose($(id).dataset.act));
  $("outcome-retry").textContent = S.texts.outcome.retry; $("outcome-go").textContent = S.texts.outcome.go;
  $("closing-title").textContent = S.texts.closing.title; $("closing-go").textContent = S.texts.closing.go;
  $("closing-restart").textContent = S.texts.closing.restart; $("closing-again").textContent = S.texts.closing.again;
  $("story-sub").textContent = S.texts.story.sub;
  $("story-skip").textContent = S.texts.story.quick;
  $("story").addEventListener("click", (e) => { if (intro && !e.target.closest("button") && intro.beat < S.texts.story.beats.length) nextBeat(); });
  $("opening").addEventListener("click", () => { if (pair && performance.now() - pair.at > CURTAIN_MS) endPair(); });   // seen: move on now
  $("story-note").textContent = S.texts.simulated_note;
  $("story-start").addEventListener("click", async () => { await bookReady; beginPair(); });
  $("story-skip").addEventListener("click", async () => {
    await bookReady;
    storySeenRun = D.run;
    // Dana's part only: Rosa and Elena reply YES themselves. "?nokey" in the address: Elena has no key to Rosa's home.
    await act("demo", "quick_setup", { replies: false, ...(new URLSearchParams(location.search).has("nokey") ? { key: false } : {}) });
    danaRun = D.run; danaRead = D.feeds.dana.reduce((m, i) => Math.max(m, i.id), -1);   // what Dana set up is not news
    render();
    openCurtain();                                             // straight onto the street
  });
  $("view-family").addEventListener("click", () => { view = "family"; render(); });
  // the presenter's controls are a popover (popovertarget): the browser opens and closes it, Esc and a click outside included
  for (const id of ["dana-chip", "rx-chip"]) $(id).addEventListener("click", () => { if (danaFirst) return; danaHand = $("family").classList.contains("docked") ? "out" : "in"; render(); });
  $("view-rx").addEventListener("click", () => { view = "rx"; render(); });
  $("rx-close").addEventListener("click", () => { view = "family"; render(); });
  document.addEventListener("keydown", (e) => {
    // in Dana's moments the panel's button moves on: right arrow or Space, as on a slide (not while typing)
    if ((e.key === "ArrowRight" || e.key === " ") && !$("aipanel").hidden && vis($("ap-go")) && !/INPUT|TEXTAREA|SELECT|BUTTON/.test((document.activeElement || {}).tagName || "")) { e.preventDefault(); $("ap-go").click(); }
  });
  $("ap-go").addEventListener("click", focusGo);
  if (VIDEO !== null) import("/stage/video.js").then((m) => m.startVideo({ line: VIDEO, guide: () => guideTo }));
  setInterval(() => { if (danaFirst && S && D) part(drawFocus); }, 300);   // the setup moments change inside her app
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && portal) { closePortal(); return; } if (e.key === "Escape" && view === "rx") { view = "family"; render(); } });
  $("btn-reset").addEventListener("click", async () => { if (!keepFound) { try { localStorage.removeItem(FOUND_KEY); } catch { /* private mode */ } } keepFound = false; storySeenRun = 0; danaRead = null; danaHand = null; danaKey = ""; view = "family"; pinned.clear(); dismissed.clear(); callAsk = false; refWait = false; linger = null; rxToldUntil = 0; rxWhat = null; await send("/api/demo/reset"); });
  for (const b of document.querySelectorAll("[data-min]")) b.addEventListener("click", () => clock({ minutes: Number(b.dataset.min) }));
  $("btn-day").addEventListener("click", () => clock({ next_day: true }));
  if (new URLSearchParams(location.search).has("debug")) document.body.classList.add("debug");
  $("btn-undo").addEventListener("click", () => send("/api/demo/undo", {}));
  // While a person in the story has the next move the button is greyed, and the clock waits for them: a first-time
  // visitor who presses it anyway is pointed back to the guide's line, and the story cannot be skipped by accident
  // (every "nobody answers" path has its own button). Shift+click still moves the clock, for whoever presents.
  $("btn-next").addEventListener("click", (e) => {
    if ($("btn-next").classList.contains("quiet") && !e.shiftKey) { waitBump(); return; }
    const d = nextDue(); if (d) clock({ to: `${d.day} ${d.time}` });
  });
  $("rosa-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const text = $("rosa-text").value.trim();
    if (!text) return;
    $("rosa-text").value = "";
    act("rosa", "reply", { text });
  });
  for (const hit of document.querySelectorAll(".hit[role=button]")) {
    const open = () => { if (hit.dataset.who === "pharmacy") { if (D.focus.includes("pharmacy")) { view = "rx"; render(); } } else toggle(hit.dataset.who); };
    hit.addEventListener("click", open);
    hit.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
  }
  for (const x of document.querySelectorAll("[data-close]")) x.addEventListener("click", () => toggle(x.dataset.close));
  for (const img of document.querySelectorAll("[class*=face-]")) {
    const who = [...img.classList].find((c) => c.startsWith("face-")).slice(5);
    if (img.tagName === "image") img.setAttribute("href", faceOf(who)); else img.src = faceOf(who);
  }
  // The title card does not wait for the paper theatre: it is built just after the first paint (Dec 10, load time).
  // "Start the story" and the quick setup wait for it, so the curtain never opens on an empty stage.
  render();
  const bookReady = (async () => {
    await new Promise((r) => requestAnimationFrame(() => setTimeout(r, 0)));   // let the title card paint first
    try {
      const { createBook } = await import("/stage/book.js");
      book = window.__book = createBook($("book"), {
        covered: stageCovered,
        onPick: (who) => { if (who === "pharmacy") { if (D.focus.includes("pharmacy")) { view = "rx"; render(); } } else toggle(who); },
        onTurned: (side) => {                                   // after a turn, show a device from that side if one is open
          turnLabel();
          const busy = Object.keys(DEVICES).filter(isOpen).some((w) => sideOf(w) === side && waiting(w));
          if (againTurn) { againTurn = false; showDayCard("Thursday 10:00", "The same morning, another path", 1700); }
          else if (bridgeTurn) { bridgeTurn = false; if (S.texts.bridge_clock) showDayCard(S.texts.bridge_clock.line, S.texts.bridge_clock.sub, 2200); }
          else if (busy) showDayCard("Meanwhile", side === "walter" ? "on Walter's street" : "on Rosa's street", 1500);
          if (device && sideOf(device) !== side) { const there = Object.keys(DEVICES).filter(isOpen).find((w) => sideOf(w) === side); if (there) device = there; }
          render();
        },
      });
      $("scenewrap").classList.add("gl");
      $("btn-turn").hidden = false;
      $("btn-turn").addEventListener("click", () => { book.turnTo(book.side === "rosa" ? "walter" : "rosa"); });
      turnLabel();
    } catch (err) {
      book = null;                                             // no WebGL here: say so instead of showing an old scene
      console.warn("Paper theatre unavailable:", err.message);
      $("scenewrap").classList.add("no3d");
      $("scenewrap").append(h("div", { class: "no3d-note", role: "status" },
        h("strong", {}, "This demo needs a browser that can show 3D."),
        h("span", {}, "Please open it in a current version of Chrome, Edge, Safari or Firefox, with hardware acceleration on.")));
    }
    render();
  })();
  window.addEventListener("resize", fit);
  new ResizeObserver(() => { placeBook(); frameBook(); tuckRelay(false); }).observe($("scenewrap"));   // the group's width glides when the phone opens
  document.fonts?.ready.then(fit);
  setInterval(poll, 1000);
  return bookReady;
}

start().then(() => { if ($("story").hidden) openCurtain(); }).catch((err) => { openCurtain(); document.body.append(h("p", { style: "padding:24px" }, `The stage could not start: ${err.message}`)); });

// Setup: the painting of Dana in Chicago sits beside her phone (it follows the phone's edge), and the painted phone
// lights up once at each tap on the real one
{
  const pic = $("setup-pic"), T = () => (S && S.texts && S.texts.setup_pic) || null;
  const hook = () => { try { $("dana-app").contentDocument.addEventListener("click", () => { if (!document.body.classList.contains("dana-first")) return; pic.classList.remove("tap"); void pic.offsetWidth; pic.classList.add("tap"); }, true); } catch (e) { /* not loaded yet */ } };
  $("dana-app").addEventListener("load", hook); hook();
  let said = false;
  const box = document.documentElement, card = $("sp-card"), tape = card.querySelector(".sp-tape");
  const px = (el, name, v) => el.style.setProperty(name, `${Math.round(v * 100) / 100}px`);
  // The two paintings of the opening: Rosa's box and thread in the middle of the window, and where Dana's painting
  // (the setup painting, drawn smaller) is held to be the right-hand one. Its top edge is what it turns and scales on.
  const placePair = () => {
    const vw = innerWidth, vh = innerHeight, vm = Math.min(vw, vh) / 100, gap = 9.5 * vm;
    const pw = Math.min(72 * vm, (vw - gap - 14 * vm) / 2), ph = pw * 896 / 1200, u = pw / 57;
    const left = (vw - 2 * pw - gap) / 2, top = (vh - ph) / 2 + vm;
    px(box, "--pb-l", left); px(box, "--pb-t", top); px(box, "--pb-w", 2 * pw + gap); px(box, "--pb-h", ph); px(box, "--pw", pw); px(box, "--u", u);
    const w0 = card.offsetWidth, h0 = card.offsetHeight, c = pic.getBoundingClientRect();
    if (!w0) return;
    const k = pw / w0;
    px(card, "--pp-x", left + pw + gap + pw / 2 - (c.left + c.width / 2)); px(card, "--pp-y", top + 1.2 * u - (c.top + (c.height - h0) / 2));
    card.style.setProperty("--pp-s", String(k)); px(card, "--ku", u / k);
    px(box, "--tp-w", tape.offsetWidth * k); px(box, "--tp-h", tape.offsetHeight * k);
    // the thread: from the lit phone in Dana's painting to the point beside Rosa (.pair-at), sagging a little between them
    const th = $("pair-thread"), bx = th.parentElement.getBoundingClientRect(), g = card.querySelector(".sp-glow").getBoundingClientRect(), r = $("pair-at").getBoundingClientRect();
    const ax = g.left + g.width / 2 - bx.left, ay = g.top + g.height / 2 - bx.top, rx = r.left - bx.left, ry = r.top - bx.top, span = ax - rx, sag = 0.11 * ph;
    const d = `M${ax.toFixed(1)} ${ay.toFixed(1)}C${(ax - 0.35 * span).toFixed(1)} ${(ay + sag).toFixed(1)} ${(rx + 0.35 * span).toFixed(1)} ${(ry + 1.1 * sag).toFixed(1)} ${rx.toFixed(1)} ${ry.toFixed(1)}`;
    if (th.dataset.d !== d && bx.width) {
      th.dataset.d = d; th.setAttribute("viewBox", `0 0 ${bx.width.toFixed(1)} ${bx.height.toFixed(1)}`); th.firstElementChild.setAttribute("d", d);
      px(box, "--ka-x", ax); px(box, "--ka-y", ay); px(box, "--kb-x", rx); px(box, "--kb-y", ry); px(box, "--tg-x", (ax + rx) / 2); px(box, "--tg-y", (ay + ry) / 2 + 0.79 * sag);
    }
  };
  let setupM = 0;
  const place = () => {
    const B = document.body.classList;
    if ((B.contains("dana-first") || B.contains("pairing")) && !B.contains("sp-small")) {      // (sunk into its corner: it stays there)
      const f = $("family").getBoundingClientRect(), c = $("dana-phone").getBoundingClientRect();
      pic.style.setProperty("--sp-l", `${Math.round(c.right + 44)}px`); pic.style.setProperty("--sp-t", `${Math.round(f.top)}px`);
      // her phone and the painting are one pair in the middle of the window: the same margin left of the phone and
      // right of the painting (the painting is 84% of its box's height, 1200:896, and never wider than its box)
      if (c.width && innerWidth > 1180) {
        const cardW = Math.min(0.84 * (innerHeight - f.top - 18) * 1200 / 896, innerWidth - 48 - c.width - 44 - 40);
        const m = Math.max(24, Math.round((innerWidth - c.width - 44 - cardW - 40) / 2));
        if (m !== setupM) { setupM = m; document.body.style.setProperty("--setup-m", `${m}px`); pic.style.setProperty("--sp-r", `${m}px`); }
      }
    }
    if (B.contains("pairing")) placePair();
    if (!said && T()) { said = true; $("sp-where").textContent = T().where; $("sp-line").textContent = T().line;
      const P = S.texts.pair; if (P) { $("pair-rosa").textContent = P.rosa; $("pair-dana").textContent = P.dana; $("pair-tag").textContent = P.apart; } }
    requestAnimationFrame(place);
  };
  requestAnimationFrame(place);
}

// ---------- below 1280 px the paper note (.narrow) covers the page: what is behind it cannot be clicked or reached by Tab ----------
{
  const mq = matchMedia("(max-width:1279.98px)"), note = document.getElementById("narrow");
  const sync = () => {
    for (const el of document.body.children) if (el !== note && el.tagName !== "SCRIPT") el.inert = mq.matches;
    const w = document.getElementById("narrow-w"); if (w) w.textContent = innerWidth.toLocaleString("en-US");
  };
  mq.addEventListener("change", sync); addEventListener("resize", sync); sync();
}
