// HeatCare demo — the scenario engine in the browser (PLAN-M3 A4 to A7, B1).
// The browser holds no wording of its own for messages: every text, call script and
// status line comes from the API (escalation/templates.py). Model output is always
// written with textContent, never as HTML.
import { h, clear, dana, rosa, elena, walter, pharmacy } from "./panels.js";

const $ = (id) => document.getElementById(id);
const DAY = "2026-07-09T";
let S = null;            // the scenario, from GET /api/scenario
let st = null;           // the state of this run
let run = 0;
const branch = { rosa: "2", dana: "ask", walter: "none" };

const api = {
  async get(path) {
    const r = await fetch(path);
    if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
    return r.json();
  },
  async post(path, body) {
    const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
    return r.json();
  },
};

function fresh() {
  run += 1;
  return { i: 0, eps: structuredClone(S.episodes), seq: 0, meds: null, names: [], explain: null, plan: null,
           busy: false, playing: false, view: "family", alert: null };
}

// -- stage -------------------------------------------------------------------------

function setClock(day, time) {
  const f = S.forecast.find((d) => d.day === day);
  st.day = f; st.time = time;
  $("clock").textContent = `${day} ${time}`;
  $("dana-time").textContent = $("rosa-time").textContent = time.replace(/^0/, "");
  document.body.dataset.l = f.heat_risk;
  $("level").dataset.l = f.heat_risk;
  $("level").textContent = `Level ${f.heat_risk} · ${f.label}`;        // never color alone
  for (const d of $("week").children) d.setAttribute("aria-current", String(d.dataset.day === day));
}

function drawWeek() {
  clear($("week"));
  for (const d of S.forecast) {
    $("week").append(h("div", { class: "day", "data-day": d.day, title: `${d.day}: Level ${d.heat_risk} · ${d.label}, ${d.high_f}°F` },
      h("i", { style: `--t:${Math.round((d.high_f - 98) * 1.3)};--c:var(--l${d.heat_risk})` }),
      h("b", {}, `${d.day} ${d.high_f}°`),
      h("span", { class: "lvl" }, `Level ${d.heat_risk}`), h("span", { class: "lvl" }, d.label)));   // number and word, never color alone
  }
}

function setBadge(source) {
  if (!source) return;
  st.source = source;
  $("ai-badge").dataset.mode = source === "live" ? "live" : "sample";
  $("ai-badge").textContent = source === "live" ? "AI: live" : "AI: sample results";   // a sample is never labeled live
}

function setStep(n) {
  const s = S.steps[n - 1];
  $("step-no").textContent = `Step ${n} of ${S.steps.length}`;
  $("step-title").textContent = s.title;
  $("step-what").textContent = s.what;
  clear($("progress"));
  S.steps.forEach((x) => $("progress").append(h("i", { class: x.n < n ? "done" : x.n === n ? "now" : "" })));
  setClock(s.day, s.time);
}

function toast(text) {
  $("toast").textContent = text;
  $("toast").classList.add("on");
  setTimeout(() => $("toast").classList.remove("on"), 2600);
}

function show(view) {
  st.view = view;
  $("family").hidden = view !== "family";
  $("weekwrap").hidden = view !== "family";
  $("rx").hidden = view !== "rx";
  $("view-family").setAttribute("aria-pressed", String(view === "family"));
  $("view-rx").setAttribute("aria-pressed", String(view === "rx"));
  fitPhones();
}

// Phones keep an iPhone's proportions: each is laid out at 411 x 870 and scaled as a whole.
// Side by side, the scale comes from the height left above the control bar; stacked, from the column's width.
const PHONE_W = 411;
function fitPhones() {
  const family = $("family");
  if (family.hidden) return;
  const wide = window.innerWidth > 1180;
  const phones = [$("dana-phone"), $("rosa-phone")];
  for (const p of phones) p.style.zoom = 1;
  let z = 1;
  if (wide) {
    const top = phones[0].getBoundingClientRect().top + window.scrollY;
    const room = window.innerHeight - $("bar").getBoundingClientRect().height - top - 14;
    z = room / phones[0].getBoundingClientRect().height;
    family.style.setProperty("--pw", `${Math.round(PHONE_W * Math.min(1.2, Math.max(0.55, z)))}px`);
  } else {
    family.style.removeProperty("--pw");
    z = Math.min(1, phones[0].parentElement.getBoundingClientRect().width / PHONE_W);
  }
  z = Math.min(1.2, Math.max(0.55, z));
  for (const p of phones) p.style.zoom = z;
}

function focusPanel(id) {
  const node = $(id);
  if (!node || window.innerWidth > 1180) return;
  node.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}

// -- engine calls -----------------------------------------------------------------------

async function send(who, name, time, payload = {}) {
  st.seq += 1;
  const out = await api.post("/api/escalation/step", {
    episode: st.eps[who],
    event: { id: `run${run}-${st.seq}`, name, time: `${DAY}${time}:00`, payload },
  });
  st.eps[who] = out.episode;
  return out.actions;
}
const textOf = (actions, name) => (actions.find((a) => a.name === name) || {}).text || null;

async function showPharmacy() {
  pharmacy.render($("rx"), await api.post("/api/pharmacy/roster", { rosa: st.eps.rosa, walter: st.eps.walter }));
  show("rx");
}

// -- the 13 steps -------------------------------------------------------------------------

const steps = [
  async function permission() {
    dana.permission($("dana"));
    focusPanel("col-dana");
  },

  async function recognize() {
    dana.reading($("dana"), S.bottles);
    const form = new FormData();
    for (const b of S.bottles) {
      const blob = await (await fetch(`assets/${b.file}`)).blob();        // the real image goes to the API
      form.append("files", blob, b.file);
    }
    const r = await fetch("/api/recognize", { method: "POST", body: form });
    if (!r.ok) throw new Error(`/api/recognize: HTTP ${r.status}`);
    const out = await r.json();
    st.meds = out.results;
    setBadge(out.source);
    dana.readings($("dana"), S, S.bottles, out);
  },

  async function explain() {
    // Dana confirms every name. Where HeatCare refused to name a bottle, she chooses it by hand.
    st.names = st.meds.map((m, k) => m.standard_name || S.bottles[k].picked_by_caregiver || S.bottles[k].expected_name);
    const out = await api.post("/api/explain", { medicines: st.names });
    st.explain = out;
    setBadge(out.source);
    dana.medicines($("dana"), S, st, out);
  },

  async function setupDone() {
    dana.questions($("dana"), S);
    rosa.stamp($("rosa"), "Mon 9:02 AM");
    rosa.incoming($("rosa"), S.texts.elder_opt_in);
    rosa.reply($("rosa"), "YES");
    elena.optIn($("elena"), S.texts.local_opt_in);
  },

  async function level2() {
    elena.standby($("elena"));
    dana.home($("dana"), S, st);
    dana.push($("dana"), st, S.texts.level2_alert, "Heat alert");
    ping("dana-phone");
  },

  async function plan() {
    const medicines = st.names.map((name) => ({ name, id: st.explain.results[name].id }));
    const out = await api.post("/api/plan", {
      forecast: S.forecast.map(({ day, heat_risk, high_f }) => ({ day, heat_risk, high_f })),
      today: "Thu", medicines,
      situation: S.situation,
      person: { called: S.people.rosa.called, city: S.people.rosa.city, pronoun: S.people.rosa.pronoun },
    });
    st.plan = out;
    setBadge(out.source);
    dana.home($("dana"), S, st);
    dana.plan($("dana"), S, st, out);
    ping("dana-phone");
  },

  async function checkin() {
    const a = await send("rosa", "checkin_due", "10:00");
    rosa.stamp($("rosa"), "Thu 10:00 AM");
    rosa.incoming($("rosa"), textOf(a, "send_checkin"));
    ping("rosa-phone");
    dana.line($("dana"), "10:00 · Check-in text sent to Mom.");
    const w = await send("walter", "checkin_due", "10:00");
    walter.ringing($("walter"), "10:00", textOf(w, "send_checkin"));
    if (branch.walter === "1") {
      await send("walter", "elder_reply", "10:01", { reply: "1" });
      walter.pressed($("walter"), "10:01");
    } else {
      walter.noAnswer($("walter"), "10:00", false);
    }
    focusPanel("col-rosa");
  },

  async function rosaReplies() {
    if (branch.rosa === "none") {
      rosa.note($("rosa"), "No reply");
      dana.line($("dana"), "10:07 · No reply from Mom yet. HeatCare will call her at 12:00.");
      return;
    }
    const reply = branch.rosa === "unclear" ? "hot here" : branch.rosa;
    const a = await send("rosa", "elder_reply", "10:07", { reply });
    rosa.reply($("rosa"), reply);
    const auto = textOf(a, "auto_reply_211") || textOf(a, "auto_reply_911");
    if (auto) rosa.incoming($("rosa"), auto);
    if (st.eps.rosa.state === "CONFIRMED") {
      dana.line($("dana"), textOf(a, "tell_primary") || "✓ Mom replied 1.", true);
    } else {
      st.alert = dana.alert($("dana"), S, "10:07", textOf(a, "urgent_alert_primary"), onAlertButton);
      ping("dana-phone");
    }
    focusPanel("col-dana");
  },

  async function danaActs() {
    if (st.eps.rosa.state !== "PRIMARY_ALERTED") {
      dana.line($("dana"), st.eps.rosa.state === "CONFIRMED" ? "10:09 · Nothing to do: Mom confirmed for herself." : "10:09 · Waiting.");
      return;
    }
    if (branch.dana === "reached") {
      await send("rosa", "primary_tap_reached", "10:09");
      dana.closeAlert(st.alert, "reached", "✓ You reached Mom at 10:09. Confirmed by family.");
      return;
    }
    const a = await send("rosa", "primary_tap_ask", "10:09");
    dana.closeAlert(st.alert, "ask", "Calling Elena…");
    elena.call($("elena"), "10:09", textOf(a, "call_local_contact_ask"), [["1", "I can go now"], ["2", "I can't"]]);
    focusPanel("col-mid");
    await pause(1400);
    const b = await send("rosa", "local_key", "10:09", { key: "1" });
    elena.press($("elena"), "1", textOf(b, "play_thankyou"));
    dana.status(st.alert, textOf(b, "tell_primary_agreed"));
    st.callback = textOf(b, "schedule_callback");
  },

  async function callback() {
    if (st.eps.rosa.state !== "BACKUP_CHECKING") {
      dana.line($("dana"), "10:29 · No callback is due.");
      return;
    }
    elena.call($("elena"), "10:29", st.callback, [["1", "Saw her, she's OK"], ["2", "She needs help"], ["3", "No one answered"]]);
    focusPanel("col-mid");
    await pause(1400);
    const a = await send("rosa", "callback_key", "10:29", { key: "1" });
    elena.press($("elena"), "1", "Thank you. We've let Dana know.");
    dana.status(st.alert, textOf(a, "tell_primary_saw_ok"), true);
    ping("dana-phone");
  },

  async function noon() {
    if (st.eps.walter.state === "AWAITING_ELDER") {
      const a = await send("walter", "retry_due", "12:00");
      walter.ringing($("walter"), "12:00", textOf(a, "call_elder"));
      await pause(900);
      await send("walter", "elder_call_unanswered", "12:01");
      walter.noAnswer($("walter"), "12:00", true);
    }
    if (st.eps.rosa.state === "AWAITING_ELDER") {             // the "no reply" branch
      const a = await send("rosa", "retry_due", "12:00");
      rosa.note($("rosa"), "Missed call from HeatCare · 12:00");
      st.alert = dana.alert($("dana"), S, "12:00", textOf(a, "urgent_alert_primary"), onAlertButton);
      ping("dana-phone");
    }
    focusPanel("col-mid");
  },

  async function pharmacyView() {
    await showPharmacy();
  },

  async function expiry() {
    show("family");
    for (const who of ["rosa", "walter"]) {
      st.seq += 1;
      const out = await api.post("/api/escalation/step", { episode: st.eps[who],
        event: { id: `run${run}-${st.seq}`, name: "heatrisk_below_3", time: "2026-07-12T06:00:00", payload: {} } });
      st.eps[who] = out.episode;
    }
    dana.home($("dana"), S, st);
    dana.plan($("dana"), S, st, st.plan, S.texts.plan_expired);
    dana.line($("dana"), "Sun 06:00 · HeatRisk is back to Level 2. Check-ins have stopped.");
    if (st.eps.walter.state === "EXPIRED") walter.expired($("walter"));
    focusPanel("col-dana");
  },
];

function onAlertButton(which) {
  if (which === "call") { toast("Calling Mom… (simulated)"); return; }
  if (st.busy || st.i !== 8) return;
  branch.dana = which;
  $("br-dana").value = which;
  next();
}

const pause = (ms) => new Promise((r) => setTimeout(r, matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : ms));
function ping(id) { $(id).classList.remove("ping"); void $(id).offsetWidth; $(id).classList.add("ping"); }

// -- controls ---------------------------------------------------------------------------------

async function next() {
  if (st.busy || st.i >= steps.length) return false;
  st.busy = true;
  $("btn-next").disabled = true;
  try {
    if (st.view === "rx" && st.i !== 11) show("family");
    setStep(st.i + 1);
    await steps[st.i]();
    st.i += 1;
  } catch (err) {
    toast(`Something went wrong: ${err.message}`);
    st.playing = false;
  } finally {
    st.busy = false;
    $("btn-next").disabled = st.i >= steps.length;
    $("btn-next").textContent = st.i >= steps.length ? "Done" : "Next";
  }
  return true;
}

async function playAll() {
  if (st.playing) { st.playing = false; $("btn-play").textContent = "Play all"; return; }
  st.playing = true;
  $("btn-play").textContent = "Pause";
  const mine = run;
  while (st.playing && mine === run && st.i < steps.length) {
    await next();
    await pause(2600);
  }
  if (mine === run) { st.playing = false; $("btn-play").textContent = "Play all"; }
}

function reset() {
  st = fresh();
  for (const id of ["dana", "rosa", "rx"]) clear($(id));
  elena.idle($("elena"));
  walter.idle($("walter"));
  dana.welcome($("dana"));
  show("family");
  setClock("Mon", "09:00");
  $("step-no").textContent = "Ready";
  $("step-title").textContent = "Press Next to start";
  $("step-what").textContent = S.texts.intro;
  clear($("progress"));
  S.steps.forEach(() => $("progress").append(h("i")));
  $("btn-next").disabled = false;
  $("btn-next").textContent = "Next";
  $("btn-play").textContent = "Play all";
  setBadge(st.source || S.startSource);
}

async function start() {
  S = await api.get("/api/scenario");
  const health = await api.get("/api/health");
  S.startSource = health.provider === "sample" ? "sample" : "live";
  $("ai-badge").title = health.provider === "sample" ? "Handwritten sample results. No model is called."
    : `Provider: ${health.provider} · ${health.model_id}`;
  $("scen-name").textContent = S.name;
  $("sim-note").title = S.texts.simulated_note;
  drawWeek();
  st = { source: S.startSource };
  reset();

  window.addEventListener("resize", fitPhones);
  document.fonts?.ready.then(fitPhones);
  $("btn-next").addEventListener("click", next);
  $("btn-play").addEventListener("click", playAll);
  $("btn-reset").addEventListener("click", reset);
  $("btn-branches").addEventListener("click", () => {
    $("br-rosa").value = branch.rosa; $("br-dana").value = branch.dana; $("br-walter").value = branch.walter;
    $("branches").showModal();
  });
  $("branches").addEventListener("close", () => {
    if ($("branches").returnValue !== "apply") return;
    branch.rosa = $("br-rosa").value; branch.dana = $("br-dana").value; branch.walter = $("br-walter").value;
    reset();
  });
  $("view-family").addEventListener("click", () => show("family"));
  $("view-rx").addEventListener("click", () => showPharmacy().catch((e) => toast(e.message)));
  document.addEventListener("keydown", (e) => {
    if (e.target.closest("dialog, select, input") || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.key === "ArrowRight" || e.key === "n") next();
  });
}

start().catch((err) => { document.body.append(h("p", { style: "padding:24px" }, `The demo could not start: ${err.message}`)); });
