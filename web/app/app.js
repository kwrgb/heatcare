// Dana's HeatCare app (PLAN-Interactive, slice C). A phone page on the shared demo session:
// it shows what /api/demo/state holds and sends what Dana does to /api/demo/act.
// No message is worded here: alerts, plans and status lines come from the API. Model output and
// everything else from the API is written with textContent (through h), never as HTML.
import { h } from "/panels.js";
import { face } from "/stage/people.js";

const $ = (id) => document.getElementById(id);
const TABS = ["today", "meds", "setup"];
const TIER = { A: ["a", "Needs extra care in heat"], B: ["", "Mentioned by CDC"], none: ["n", "Not listed"] };
const RANK = { A: 0, B: 1 };
const rank = (r) => (r.checked === false ? 3 : RANK[r.tier] ?? 2);
const cap = (name) => name.charAt(0).toUpperCase() + name.slice(1);

let S = null;                  // the fixed scenario: questions, texts
let D = null;                  // the demo session's state
let tab = "today";
let draft = {};                // names Dana is typing, by medicine index, until she confirms
let working = null;            // a short status while a request runs
let seen = 0;                  // the newest item of Dana's feed already shown on Today

async function call(path, options) {
  const r = await fetch(path, options);
  if (!r.ok) {
    let detail = `HTTP ${r.status}`;
    try { detail = (await r.json()).detail || detail; } catch { /* not JSON */ }
    throw new Error(detail);
  }
  return r.json();
}
const post = (path, body) => call(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

function toast(text) {
  $("toast").textContent = text;
  $("toast").classList.add("on");
  setTimeout(() => $("toast").classList.remove("on"), 2800);
}

// read-only (set by the stage while a card or a "Got it" line is up): taps do nothing, scrolling still works
document.addEventListener("click", (e) => { if (document.documentElement.classList.contains("ro")) { e.preventDefault(); e.stopPropagation(); } }, true);
async function act(action, payload = {}, status = null) {
  if (working) return;
  working = status || "…";
  render();
  try {
    take(await post("/api/demo/act", { actor: "dana", action, payload }));
  } catch (err) {
    toast(err.message);
  } finally {
    working = null;
    render();
  }
}

async function addPhotos(files) {
  if (!files.length || working) return;
  working = "Reading the labels…";
  render();
  const form = new FormData();
  for (const file of files) form.append("files", file, file.name);
  try {
    take(await call("/api/demo/photos", { method: "POST", body: form }));
  } catch (err) {
    toast(err.message);
  } finally {
    working = null;
    render();
  }
}

function take(state) {
  const restarted = D && state.run !== D.run;
  // the recommended setup (skipped on the stage) ends on Today, with one line saying what was chosen
  if (D && !restarted && !D.setup.done && state.setup.done && state.setup.quick) {
    tab = "today"; setTabs(); setTimeout(() => toast(S.texts.quick_setup_note), 300);
  }
  const replayed = D && !restarted && state.replay !== D.replay;      // "Try another path": Thursday 10:00 again
  D = state;
  if (replayed) { islandGone = new Set(); calling = null; called = false; seen = 0; cardSeen = ""; }
  if (restarted || replayed) { announced = new Set(); earlierOpen = new Set(); planWhy = false; prepTicked = false; }
  if (restarted) { proofFor = null; islandGone = new Set(); calling = null; called = false; cardSeen = ""; ticked = new Set(); draft = {}; seen = 0; aboutOk = false; editing = new Set(); whyOpen = new Set(); moreOpen = false; accOpen = false; pickFor = null; chosen = {}; rollOpen = false; rollScan = 0; readingUntil = 0; }
  const newest = D.feeds.dana.reduce((m, i) => Math.max(m, i.id), 0);
  const fresh = D.feeds.dana.some((i) => i.id > seen && (["alert", "push", "plan"].includes(i.kind) || (i.kind === "status" && i.ok)));   // good news opens Today too
  if (fresh && tab !== "today") {
    // A new alert or plan opens Today, as tapping a notification would; not while Dana is typing a name.
    const typing = document.activeElement && document.activeElement.tagName === "INPUT" && document.activeElement.type === "text";
    if (typing) $("today-dot").hidden = false;
    else { tab = "today"; setTabs(); window.scrollTo(0, 0); }
  }
  // a referral or the summary for Mesa police is news too: it opens Today, at the top
  const cardKey = (D.summary && D.summary.key) || (D.referral && D.referral.key) || "";
  if (cardKey && cardKey !== cardSeen) { cardSeen = cardKey; tab = "today"; setTabs(); window.scrollTo(0, 0); }
  if (tab === "today") { seen = newest; $("today-dot").hidden = true; }
}
let cardSeen = "";

function setTabs() {
  for (const t of TABS) {
    const on = t === tab;
    $(`t-${t}`).setAttribute("aria-selected", String(on));
    $(`t-${t}`).tabIndex = on ? 0 : -1;
    $(`p-${t}`).hidden = !on;
  }
}

function show(name) {
  tab = name;
  setTabs();
  if (D) take(D);
  render();
  window.scrollTo(0, 0);
}

// -- small pieces ---------------------------------------------------------------------------

const sim = (text = "simulated") => h("span", { class: "simtag" }, text);
const sourceChip = (source) => h("span", { class: `chip src-${source === "live" ? "live" : "sample"}` },
  source === "live" ? "AI: live" : "AI: sample results");                      // a sample is never labeled live
const safety = () => h("p", { class: "safety" }, S.texts.safety_sentence);     // fixed sentence, never generated
const cdc = (r) => h("a", { href: r.cdc_url, target: "_blank", rel: "noopener", title: r.tag ? `${r.id} + ${r.tag}` : r.id }, "Source: CDC");
const tierA = () => D.setup.names.filter((n) => D.setup.explain.results[n].checked !== false && D.setup.explain.results[n].tier === "A");
const button = (label, onclick, more = {}) => h("button", { class: "btn wide", type: "button", onclick, ...more }, label);
const busyLine = () => (working ? h("p", { class: "busy", role: "status" }, working) : null);

// -- Setup (§7.1) --------------------------------------------------------------------------------

// Small screen states of the setup steps (not part of the story: a reload starts them again)
let aboutOk = false;           // Dana has answered About Mom (her contact circle) and moved on to the medicines
let editing = new Set();       // medicine cards whose name Dana is editing
let whyOpen = new Set();       // heat-risk cards showing what CDC says
let moreOpen = false;          // the medicines not on the list, unfolded
let accOpen = false;           // the label-reading test sheet
let lastStep = null;           // the step last drawn: a new one starts at the top
let pickFor = null;            // the medicine card whose name Dana is choosing from the list
let chosen = {};               // About Mom: the answers Dana has tapped

function setupPanel() {
  const s = D.setup;
  // the people around Mom first (who is asked, who has a key), then her medicines, then what they mean in heat
  if (!s.permission) return permissionStep();
  if (!aboutOk && !s.answered) return aboutStep();
  if (!s.explain) return medicinesStep();
  if (!s.answered) return heatStep();
  return doneStep();
}

// Setup reads as three short steps with a bar on top. The first step says who it is for (Mom's card), what HeatCare
// does (three lines, each with a cut-paper icon) and asks for her permission on one large card.
const STEPS = ["Permission", "About Mom", "Medicines", "Heat risk"];
const stepBar = (n) => [
  h("div", { class: "steps", role: "img", "aria-label": `Step ${n} of ${STEPS.length}` }, STEPS.map((_, i) => h("i", { class: i < n ? "on" : "" }))),
  h("div", { class: "stepl" }, `Step ${n} of ${STEPS.length} · ${STEPS[n - 1]}`),
];
const svgNS = "http://www.w3.org/2000/svg";
function icon(kind) {                     // small cut-paper icons: a dark cut edge, two or three inks
  const svg = document.createElementNS(svgNS, "svg"); svg.setAttribute("viewBox", "0 0 26 26"); svg.setAttribute("width", "26"); svg.setAttribute("height", "26"); svg.setAttribute("aria-hidden", "true");
  const add = (tag, attrs) => { const e = document.createElementNS(svgNS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); svg.append(e); };
  if (kind === "sun") {
    for (let i = 0; i < 8; i++) { const a = (i * Math.PI) / 4; add("path", { d: `M${13 + Math.cos(a) * 8.5} ${13 + Math.sin(a) * 8.5} L${13 + Math.cos(a) * 12} ${13 + Math.sin(a) * 12}`, stroke: "#e0892c", "stroke-width": "2.6", "stroke-linecap": "round" }); }
    add("circle", { cx: 13, cy: 13, r: 6, fill: "#f2b93b", stroke: "#4a2c1c", "stroke-width": "1.3" });
  } else if (kind === "pill") {
    add("rect", { x: 7, y: 4, width: 12, height: 5, rx: 1.5, fill: "#f6efe2", stroke: "#4a2c1c", "stroke-width": "1.3" });
    add("rect", { x: 6, y: 8, width: 14, height: 15, rx: 3, fill: "#d9402c", stroke: "#4a2c1c", "stroke-width": "1.3" });
    add("rect", { x: 6, y: 12, width: 14, height: 6, fill: "#f6efe2", stroke: "#4a2c1c", "stroke-width": "1.1" });
  } else {
    add("path", { d: "M8 4 L11 4 L12.5 9 L10.5 10.5 Q12 14.5 15.5 15.5 L17 13.5 L22 15 L22 18 Q21 22 17 21.5 Q6 19 4.5 8 Q4.5 4.5 8 4 Z", fill: "#4f9a8c", stroke: "#4a2c1c", "stroke-width": "1.3", "stroke-linejoin": "round" });
  }
  return svg;
}
function permissionStep() {
  const mom = S.people.rosa;
  const box = h("input", { type: "checkbox", id: "perm", class: "perm-box" });
  const start = button("Start setup", () => act("permission"), { disabled: true });
  start.classList.add("go");
  const next = h("p", { class: "nexthint" }, "Tick the box above to start");
  const card = h("label", { class: "perm" }, box, h("span", { class: "tick", "aria-hidden": "true" }),
    h("span", {}, h("b", {}, "I have my parent's permission to set this up."), h("small", {}, "She is also asked herself, by text, before check-ins start.")));
  box.addEventListener("change", () => {
    start.disabled = !box.checked; card.classList.toggle("on", box.checked);
    next.textContent = box.checked ? "Next: about Mom and who is nearby" : "Tick the box above to start";
  });
  const feat = (kind, bg, title, sub) => h("div", { class: "feat" }, h("span", { class: "fic", style: `background:${bg}` }, icon(kind)), h("span", {}, h("b", {}, title), h("small", {}, sub)));
  return [
    ...stepBar(1),
    h("h3", { class: "big" }, "Set up heat check-ins for Mom"),
    h("div", { class: "mom" }, h("img", { src: face("rosa"), alt: "" }), h("span", {}, h("b", {}, `${mom.name}, ${mom.age}`), h("small", {}, `${mom.city}, Arizona · lives alone`))),
    h("div", { class: "feats" },
      feat("sun", "#fdf0d6", "Watches the forecast", `Knows which days are dangerous in ${mom.city}`),
      feat("pill", "#fbe3de", "Checks her medicines", "Some make heat more dangerous"),
      feat("phone", "#e1f0ec", "Checks in on hot days", "And makes sure someone knocks if she doesn't answer")),
    card,
    start,
    next,
  ];
}

function filePick(label, attrs, cls = "btn", before = null) {
  const input = h("input", { type: "file", accept: "image/png,image/jpeg", ...attrs });
  input.addEventListener("change", async () => { const files = [...input.files]; if (before) await before(); addPhotos(files); });
  return h("label", { class: cls }, label, input);
}

// The name as it is on her bottle, so Dana knows which one it is: "LASIX 20 MG" -> "Lasix 20 mg".
// A name HeatCare refused to read is shown as the name Dana chose.
function labelWords(text) {
  return text.replace(/…/g, " ").split(/\s+/).filter(Boolean).map((w) => (/^\d/.test(w) ? w.toLowerCase()
    : /^(mg|mcg|ml)$/i.test(w) ? w.toLowerCase() : w.length <= 2 ? w.toUpperCase() : w.charAt(0).toUpperCase() + w.slice(1).toLowerCase())).join(" ");
}
// The name as the family knows it: the label's own words (a brand stays a brand), but a misspelled label shows the
// corrected name, and "25mg" reads "25 mg"
const shown = (m) => {
  if (!m.standard_name) return `${cap(m.confirmed_name || "")} ${m.strength || ""}`.trim();
  const words = labelWords(m.label_text || m.standard_name).replace(/(\d)(mg|mcg|g)\b/gi, "$1 $2");
  return /spell/i.test(m.note || "") ? words.replace(/^\S+/, cap(m.standard_name)) : words;
};
const short = (m) => shown(m).split(" ")[0];
// A demo note is a sticky note on the screen, not part of the app: it says "Demo" and can be closed
const tipsClosed = new Set();
function demoTip(key, text) {
  if (tipsClosed.has(key)) return null;
  return h("aside", { class: "demotip", "aria-label": "Demo note" },
    h("b", {}, "Demo"), h("span", {}, text),
    h("button", { type: "button", "aria-label": "Close the demo note", onclick: () => { tipsClosed.add(key); render(); } }, "✕"));
}
const isDemo = (m) => /^bottle-\d\.png$/.test(m.file || "") || S.bottles.some((b) => b.file === m.file);
// a camera-roll photo is shown as its square crop everywhere (Dec 11: the wide crop left a bottle a few pixels tall)
const photo = (m, cls = "") => h("span", { class: `ph ${isDemo(m) ? "demo" : ""}${/^photos\//.test(m.file || "") ? " pic" : ""} ${cls}` }, h("img", { src: sqSrc(m), alt: "" }));
// The square crop of a photo (the camera roll's own thumbnail): a bottle reads as a bottle even when small (Dec 11)
const sqSrc = (m) => (/^photos\//.test(m.file || "") ? `/assets/${m.file.replace("photos/", "photos/thumbs/")}` : m.photo);
const sqPhoto = (m, cls = "") => h("span", { class: `sq ${cls}` }, h("img", { src: sqSrc(m), alt: "" }));
let proofFor = null;           // the medicine whose evidence card is open
// What the AI did with this label, in a few words (from its own note; anything else reads as "Read from label")
function how(m) {
  if (!m.standard_name) return ["hid", "Letters hidden"];
  const note = (m.note || "").toLowerCase();
  if (note.includes("brand")) return ["brand", "Brand → generic"];
  if (note.includes("spell")) return ["spell", "Spelling fixed · every letter visible"];
  return ["read", "Read from the label"];
}
function hiddenName(text) {          // "SER…LINE 50 MG" -> SER▇▇LINE: the hidden part drawn as blocks
  const name = (text || "").replace(/\s+\d.*$/, "");
  return h("div", { class: "hidname", "aria-label": `Label shows ${text}, with letters hidden` },
    name.split("…").flatMap((part, i) => (i ? [h("i"), h("i"), part] : [part])));
}

function medicinesStep() {
  const meds = D.setup.medicines;
  if (readingUntil > Date.now()) return readingStep();
  if (!meds.length) {
    return [
      ...stepBar(3),
      h("h3", { class: "big" }, "Add Mom's medicines"),
      h("p", { class: "lead" }, S.texts.picker.lead),
      h("p", { class: "hint norx" }, S.texts.no_rx),
      busyLine() || h("button", { class: "btn go wide", id: "roll-open", type: "button", onclick: openRoll }, S.texts.picker.open),
      rollSheet(),
      accuracyRow(), accuracySheet(),
    ];
  }
  const named = meds.filter((m) => m.standard_name).length;
  const names = () => meds.map((m, k) => (draft[k] ?? m.standard_name ?? "").trim());
  const confirm = button(`Confirm ${meds.length} medicine${meds.length === 1 ? "" : "s"}`,
    () => act("confirm_medicines", { names: names() }, "Matching to the CDC guidance…"), { disabled: names().some((n) => !n) });
  confirm.classList.add("go");
  const sample = meds.every(isDemo);              // the sample bottles: names follow the story (the page says so)
  const DEMO_NOTE = "In this demo the sample bottles follow Rosa's story. In the real app you can change a name or retake a photo.";
  const retake = (k) => (sample ? h("button", { class: "textlink small", type: "button", onclick: () => toast(DEMO_NOTE) }, "Retake photo")
    : filePick("Retake photo", {}, "textlink small", async () => { draft = {}; editing = new Set(); await act("remove_medicine", { index: k }); }));
  const nameInput = (k, m) => {                    // a button that opens the list; the name is chosen, never typed
    const v = draft[k] ?? m.standard_name ?? "";
    return h("button", { class: `pickbtn${v ? "" : " empty"}`, type: "button", onclick: () => { pickFor = k; render(); } },
      h("span", {}, v || "Choose the medicine"), h("em", { "aria-hidden": "true" }, "▾"));
  };
  const cards = meds.map((m, k) => [m, k]).sort((a, b) => Boolean(a[0].standard_name) - Boolean(b[0].standard_name))   // the refused ones first
    .map(([m, k]) => {
      const [kind, said] = how(m);
      if (!m.standard_name) {
        return h("div", { class: "rc hid" },
          photo(m),
          h("div", { class: "rd" }, "Label reads ", h("q", {}, m.label_text || "…")),
          hiddenName(m.label_text), h("span", { class: `how ${kind}` }, said),
          h("div", { class: "warn" }, S.texts.refused_note),
          h("div", { class: "nmf" }, "Which medicine is it?", nameInput(k, m)),
          h("div", { class: "acts" }, retake(k)));
      }
      const edit = editing.has(k);
      return h("div", { class: "rc" },
        photo(m),
        h("div", { class: "rd" }, "Label reads ", h("q", {}, m.label_text)),
        h("span", { class: `how ${kind}` }, said),
        h("div", { class: "res" }, (draft[k] ?? m.standard_name), m.strength ? h("small", {}, m.strength) : null),
        edit ? h("div", { class: "nmf" }, "Name (correct it if it is wrong)", nameInput(k, m)) : null,
        h("div", { class: "acts" },
          h("button", { class: "textlink small", type: "button", onclick: () => { if (sample) return toast(DEMO_NOTE); editing.has(k) ? editing.delete(k) : editing.add(k); render(); } }, edit ? "Done" : "Edit name"),
          retake(k)));
    });
  return [
    ...stepBar(3),
    h("h3", { class: "big" }, `HeatCare read ${meds.length} label${meds.length === 1 ? "" : "s"}`),
    h("div", { class: "row" }, sourceChip(D.setup.recognize_source),
      h("p", { class: "lead" }, h("b", {}, `${named} read`), named < meds.length ? [" · ", h("b", {}, `${meds.length - named} need${meds.length - named === 1 ? "s" : ""} you`)] : null)),
    h("p", { class: "hint" }, "Check each one. Nothing is used until you confirm."),
    sample ? demoTip("meds", "Sample bottles: the names follow Rosa's story. In the real app you can change a name or retake a photo.") : null,
    ...cards,

    working || meds.length >= 6 ? null : filePick("+ Add another photo", { multiple: true }, "textlink center"),
    accuracyRow(),
    busyLine() || confirm,
    safety(),
    accuracySheet(),
    pickSheet(meds, sample),
  ];
}

// Dana's photo picker (simulated camera roll): her own photos, Mom's six bottles and two bottles HeatCare will not
// add. HeatCare looks through them first (Mom's name on the label), picks Mom's six and says why it skipped the others.
// slowed down on Dec 11 so the viewer sees the AI look: 1.4 s and 2 s were over before anyone read the panel
const ROLL_SCAN_MS = 3000;
let rollOpen = false, rollScan = 0;      // rollScan: when the look-through ends (ms); 0 = done
function openRoll() {
  rollOpen = true;
  rollScan = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : Date.now() + ROLL_SCAN_MS;
  render();
  if (rollScan) setTimeout(() => { rollScan = 0; render(); }, ROLL_SCAN_MS + 50);
}
function rollSheet() {
  if (!rollOpen || D.setup.medicines.length) return null;
  const T = S.texts.picker, close = () => { rollOpen = false; rollScan = 0; render(); };
  const scanning = rollScan > Date.now();
  let n = 0;
  const tiles = S.photos.map((p) => {
    const k = p.mom ? ++n : 0, skip = !scanning && (p.skip || (!p.mom && "life"));
    return h("button", { type: "button", class: `rph${p.mom && !scanning ? " on" : ""}${skip ? " skip" : ""}`,
      "aria-pressed": String(Boolean(p.mom && !scanning)), "aria-disabled": String(!p.mom),
      onclick: () => { if (!p.mom && !scanning) toast(T.locked); } },
      h("img", { src: `/assets/${p.file.replace("photos/", "photos/thumbs/")}`, alt: "" }),
      p.mom && !scanning ? h("span", { class: "rchk", "aria-label": String(k) }, "✓") : null,
      skip ? h("span", { class: `rskip s-${skip}` }, skip === "life" ? T.not_label : T.skip[skip]) : null);
  });
  const add = h("button", { class: `btn go rolladd${scanning ? "" : " ready"}`, id: "roll-add", type: "button", disabled: scanning,
    onclick: () => { rollOpen = false; startReading(); act("demo_bottles", {}, "Reading the labels…"); } }, scanning ? T.add : `${T.add} (${n})`);
  return h("div", { class: "sheetwrap", onclick: (e) => { if (e.target === e.currentTarget) close(); } },
    h("div", { class: "sheet roll", role: "dialog", "aria-modal": "true", "aria-label": T.title },
      h("div", { class: "rollbar" },
        h("button", { class: "textlink", type: "button", onclick: close }, T.cancel),
        h("h3", {}, T.title), add),
      h("p", { class: `rollfound${scanning ? " scan" : ""}`, role: "status" }, scanning ? T.scanning : T.found.replace("{n}", n)),
      h("div", { class: `rollgrid${scanning ? " scan" : ""}` }, tiles)));
}

// After Add: HeatCare reads Mom's six labels at once, each photo swept by its light a moment after the last, a tick
// on each when it is read: about two seconds in all, so the reading is seen without anyone waiting long (Dec 7)
let readingUntil = 0;
const READ_ALL_MS = 3600;
function startReading() {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  readingUntil = Date.now() + (still ? 700 : READ_ALL_MS);
  setTimeout(render, (still ? 700 : READ_ALL_MS) + 40);
}
function readingStep() {
  const T = S.texts.picker, mom = S.photos.filter((p) => p.mom);
  return [
    ...stepBar(3),
    h("h3", { class: "big" }, T.reading.replace("{n}", mom.length)),
    h("p", { class: "lead" }, T.reading_lead),
    h("div", { class: "readgrid", role: "status", "aria-label": T.reading.replace("{n}", mom.length) }, mom.map((p, i) =>
      h("div", { class: "rdt", style: `--d:${(i * 0.42).toFixed(2)}s` },
        h("img", { src: `/assets/${p.file.replace("photos/", "photos/thumbs/")}`, alt: "" }),
        h("span", { class: `rdok${p.ask ? " ask" : ""}`, "aria-hidden": "true" }, p.ask ? "?" : "✓")))),
  ];
}

// The list Dana picks a name from: alphabetical, searchable, nothing chosen in advance and nothing filtered by the
// letters that are visible on the label (HeatCare never completes a hidden name, not even as a suggestion).
function pickSheet(meds, sample = false) {
  if (pickFor == null || !meds[pickFor]) return null;
  const k = pickFor, close = () => { pickFor = null; render(); };
  // With the sample bottles, only the story's name can be picked (Dana's choice in the story); the rest is greyed
  const bottle = S.bottles.find((b) => b.file === meds[k].file) || {};
  const storyName = sample ? (bottle.picked_by_caregiver || bottle.expected_name) : null;
  const list = h("div", { class: "picklist", role: "listbox", "aria-label": "Medicine names" });
  const fill = (q) => list.replaceChildren(...S.med_names.filter((n) => n.includes(q.trim().toLowerCase())).map((n) => {
    const locked = storyName && n !== storyName;
    return h("button", { type: "button", role: "option", class: `pickopt${locked ? " locked" : ""}`, disabled: locked, "aria-disabled": String(Boolean(locked)),
      onclick: () => { draft[k] = n; editing.delete(k); close(); } }, locked ? h("span", { class: "lock", "aria-hidden": "true" }, "🔒 ") : null, n);
  }));
  const search = h("input", { type: "search", class: "picksearch", placeholder: "Search", autocomplete: "off", autocapitalize: "none", spellcheck: "false", "aria-label": "Search medicine names" });
  search.addEventListener("input", () => fill(search.value));
  fill("");
  if (storyName) requestAnimationFrame(() => {
    const on = [...list.children].find((b) => b.textContent === storyName);
    if (on) { on.scrollIntoView({ block: "center" }); on.classList.add("pulse"); }
  });
  return h("div", { class: "sheetwrap", onclick: (e) => { if (e.target === e.currentTarget) close(); } },
    h("div", { class: "sheet", role: "dialog", "aria-modal": "true", "aria-label": "Choose the medicine" },
      h("div", { class: "grab", "aria-hidden": "true" }),
      h("h3", {}, "Which medicine is it?"),
      h("p", { class: "hint" }, "Pick the name from her prescription. Not listed? Retake the photo."),
      storyName ? demoTip("pick", `Dana picks ${storyName}, as in the story. HeatCare itself never suggests a name.`) : null,
      search, list,
      h("button", { class: "btn dark wide", type: "button", onclick: close }, "Cancel")));
}

// The label-reading test: the numbers come from the committed evaluation file, through the API
function accuracyRow() {
  if (!S.accuracy) return null;
  return h("button", { class: "accrow", type: "button", onclick: () => { accOpen = true; render(); } },
    h("span", { class: "dot", "aria-hidden": "true" }, "%"), h("span", {}, "How accurate is the label reading?"), h("em", {}, "See the test ›"));
}
function accuracySheet() {
  const a = S.accuracy;
  if (!a || !accOpen) return null;
  const pct = (n, d) => `${Math.round((100 * n) / d)}%`;
  // shown as a percentage (the count beside it): whole when it is exact, else one decimal, and never rounded up to 100
  const share = (n, d) => (!d ? "–" : n === d ? "100%" : `${Math.min(99.9, Math.round((1000 * n) / d) / 10).toFixed(1)}%`);
  const num = (n) => n.toLocaleString("en-US");
  const missed = ["brand", "misspelled"].every((k) => a.by_category[k] && a.by_category[k].baseline === 0);
  const close = () => { accOpen = false; render(); };
  return h("div", { class: "sheetwrap", onclick: (e) => { if (e.target === e.currentTarget) close(); } },
    h("div", { class: "sheet", role: "dialog", "aria-modal": "true", "aria-label": "How accurate is the label reading?" },
      h("div", { class: "grab", "aria-hidden": "true" }),
      h("h3", {}, "How accurate is the label reading?"),
      h("p", { class: "hint" }, `We tested HeatCare on ${num(a.total)} made-up bottle labels: printed names, brand names, misspellings, and labels with part of the name hidden or blurred.`),
      h("div", { class: "stat" }, h("b", {}, share(a.named, a.readable)), h("span", {}, "Readable labels named correctly"), h("small", {}, `${num(a.named)} of ${num(a.readable)} · printed names, brand names, misspellings`)),
      h("div", { class: "stat" }, h("b", {}, share(a.refused, a.unreadable)), h("span", {}, "Hidden or blurred names left for you to choose"), h("small", {}, `${num(a.refused)} of ${num(a.unreadable)} · names it completed by guessing: ${a.completed}`)),
      h("div", { class: "accbars" }, h("div", { class: "t" }, "Against a plain dictionary lookup"),
        h("div", { class: "accbar" }, "HeatCare AI", h("div", {}, h("i", { style: `width:${pct(a.named, a.readable)};background:#2f8a5b` })), share(a.named, a.readable)),
        h("div", { class: "accbar" }, "Dictionary", h("div", {}, h("i", { style: `width:${pct(a.baseline_named, a.readable)};background:#c9c2b5` })), share(a.baseline_named, a.readable)),
        missed ? h("p", { class: "hint" }, "The lookup missed every brand name and every misspelling.") : null),
      h("p", { class: "meta" }, `${num(a.total)} synthetic test labels`),
      h("button", { class: "btn dark wide", type: "button", onclick: close }, "Back to the medicines")));
}

// Step 3: what the CDC guidance says about her medicines, said the way a family reads it (§9.3, §10.2)
function heatStep(inTab = false) {
  const out = D.setup.explain, res = out.results;
  const meds = D.setup.medicines.map((m) => ({ m, name: m.confirmed_name, r: res[m.confirmed_name] }));
  const tier = (x) => (x.r.checked === false ? "x" : x.r.tier === "A" ? "A" : x.r.tier === "B" ? "B" : "none");
  const A = meds.filter((x) => tier(x) === "A"), B = meds.filter((x) => tier(x) === "B"), rest = meds.filter((x) => tier(x) === "none" || tier(x) === "x");
  const diu = A.filter((x) => x.r.id === "CDC-DIU"), combo = A.filter((x) => x.r.tag === "CDC-COMBO");
  const orderedA = [...diu, ...combo, ...A.filter((x) => !diu.includes(x) && !combo.includes(x))];
  const cdcUrl = (meds.find((x) => x.r.cdc_url) || {}).r?.cdc_url;
  const link = (text) => (cdcUrl ? h("a", { href: cdcUrl, target: "_blank", rel: "noopener" }, text) : text);
  const plain = (x) => (S.med_plain[x.r.id] || {});
  const toggle = (key) => { whyOpen.has(key) ? whyOpen.delete(key) : whyOpen.add(key); render(); };
  const badge = { A: "!", B: "~" };
  const tile = (x) => { const t = tier(x), ph = photo(x.m); if (badge[t]) ph.append(h("b", { "aria-hidden": "true" }, badge[t])); return h("div", { class: `tile t${t}` }, ph, h("span", {}, short(x.m))); };
  const card = (x) => {
    const p = plain(x), open = whyOpen.has(x.name);
    return h("div", { class: "hc" },
      photo(x.m),
      h("div", { class: "nm" }, shown(x.m), h("small", {}, [p.plain || x.r.class, x.name !== shown(x.m).split(" ")[0].toLowerCase() ? x.name : null].filter(Boolean).join(" · "),
        x.m.chosen_by_caregiver ? h("span", { class: "picked" }, " · name picked by you: the label was hidden") : null)),
      p.watch ? h("div", { class: "watch" }, h("b", {}, "On hot days, watch her for: "), p.watch.join(" · ")) : null,
      h("button", { class: "textlink small why", type: "button", "aria-expanded": String(open), onclick: () => toggle(x.name) }, open ? "What CDC says ▴" : "What CDC says ›"),
      open ? h("div", { class: "whyx" }, x.r.x, h("small", {}, link("CDC · Heat and Medications – Guidance for Clinicians ↗"), ` · entry ${x.r.id.replace("CDC-", "")}`)) : null);
  };
  const band = () => {
    if (!diu.length || !combo.length) return null;
    const open = whyOpen.has("combo"), c = combo[0];
    return h("div", { class: "band" },
      h("button", { type: "button", "aria-expanded": String(open), onclick: () => toggle("combo") },
        h("span", { "aria-hidden": "true" }, "⚠"), ` ${short(diu[0].m)} + ${short(c.m)} together: higher risk in heat`, h("em", {}, open ? "▴" : "›")),
      open ? h("div", { class: "whyx" }, c.r.combo_note, h("small", {}, link("CDC ↗"), " · entry COMBO · found by HeatCare's combination rule")) : null);
  };
  const cards = [];
  orderedA.forEach((x, i) => { cards.push(card(x)); if (diu.includes(x) && orderedA[i + 1] && combo.includes(orderedA[i + 1])) cards.push(band()); });
  const nA = A.length, n = meds.length;
  return [
    ...(inTab ? [] : stepBar(4)),
    h("h3", { class: "big" }, nA ? [h("em", {}, String(nA)), ` of Mom's ${n} medicines need extra care in heat`] : "None of Mom's medicines are in the heat guidance HeatCare uses"),
    h("p", { class: "lead" }, "Checked against ", link("CDC guidance ↗"), " and for risky combinations."),
    h("div", { class: "tiles" }, [...A, ...B, ...rest].map(tile)),
    A.length ? h("div", { class: "gh" }, h("span", { class: "ic a", "aria-hidden": "true" }, "!"), `Extra care in heat · ${A.length}`) : null,
    ...cards,
    B.length ? h("div", { class: "gh" }, h("span", { class: "ic b", "aria-hidden": "true" }, "~"), `Some risk in heat · ${B.length}`) : null,
    ...B.map(card),
    rest.length ? h("button", { class: "more", type: "button", "aria-expanded": String(moreOpen), onclick: () => { moreOpen = !moreOpen; render(); } },
      rest.map((x) => h("img", { src: x.m.photo, alt: "" })), h("span", {}, `${rest.length} more ${rest.length === 1 ? "is" : "are"} not on our list`), h("em", {}, moreOpen ? "▴" : "›")) : null,
    moreOpen ? h("div", { class: "morex" }, rest.map((x) => h("div", { class: "mx" }, h("b", {}, shown(x.m)), h("span", {}, x.r.x)))) : null,
    h("div", { class: "next" }, h("b", {}, "What happens next. "), "When the forecast reaches Level 3, HeatCare uses this list to write Mom's plan for the day and checks in with her."),
    inTab ? null : h("p", { class: "hint" }, "Rosa gets a text that says who will see her status. Check-ins start only after she replies YES."),
    inTab ? safety() : h("div", { class: "dock" }, safety(), busyLine() || sendOptIn()),
  ];
}
function sendOptIn() {
  const b = button("Send the opt-in texts", () => act("finish_setup"));
  b.classList.add("go", "wide");
  return b;
}

// Step 2: who Mom is and who is around her (the four questions, the neighbor and her key), each with what it changes.
// Nothing is sent yet: the opt-in texts go out at the end of setup, after the medicines (§7.1)
function aboutStep() {
  const s = D.setup;
  const all = s.answered || S.situation_questions.every((q) => chosen[q.key]);
  const next = button("Next: her medicines", () => { aboutOk = true; render(); window.scrollTo(0, 0); }, { disabled: !all });
  next.classList.add("go", "wide");
  // Each question shows every choice; in the demo only the story's answer can be chosen (the page says so)
  const ask = (q) => {
    const picked = s.answered || chosen[q.key];
    return h("div", { class: "qc" }, h("div", { class: "qq" }, q.question),
      h("div", { class: "opts" }, (q.options || [q.answer]).map((o) => {
        const story = o === q.answer, on = story && picked;
        return h("button", { type: "button", class: `opt${on ? " on" : ""}${story ? " story" : " locked"}`, disabled: !story || s.answered,
          "aria-pressed": String(Boolean(on)), title: story ? null : "This demo follows Rosa's story",
          onclick: () => {
            chosen[q.key] = true; render();
            // the one question that is a real choice sits below the fold: it comes into view once the others are answered
            const key = document.querySelector(".qc.key");
            if (key && S.situation_questions.every((x) => chosen[x.key])) key.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
          } }, story ? null : h("span", { class: "lock", "aria-hidden": "true" }, "🔒"), o);
      })),
      picked && S.situation_effect[q.key] ? h("small", {}, S.situation_effect[q.key]) : null);
  };
  return [
    ...stepBar(2),
    h("h3", { class: "big" }, "About Mom"),
    demoTip("about", "Answers follow Rosa's story. In the real app you can choose any."),
    h("div", { class: "group qa" }, S.situation_questions.map(ask)),
    // the neighbor first (who she is, and that the demo has picked her), then the question about her key
    h("div", { class: "group qa nb" },
      h("div", { class: "qrow" }, h("span", {}, "Neighbor, relative or friend"), h("b", {}, "Elena, next door")),
      s.contact_declined ? null : demoTip("neighbor", S.texts.key && S.texts.key.demo_note),
      keyAsk()),
    h("div", { class: "group" },
      h("div", { class: "qrow" }, h("span", {}, "Shared with"), h("b", {}, S.pharmacy))),
    // the button stays in reach at the bottom of the screen
    h("div", { class: "dock" }, next,
      all ? null : h("p", { class: "nexthint" }, `Answer all ${S.situation_questions.length} questions to continue`)),
  ];
}
// Setup is sent: the opt-in replies, then the heat-readiness card. Works with or without prescriptions.
function doneStep() {
  const s = D.setup;
  const waiting = D.pending.optin === "rosa" ? "Waiting for Rosa to reply YES to her text."
    : D.pending.optin === "elena" ? "Rosa replied YES. Waiting for Elena to reply." : null;
  const done = D.feeds.dana.find((i) => i.kind === "note" && i.day === "Mon");
  return [
    h("h3", { class: "big" }, s.done ? "Setup is finished" : "Texts sent"),
    waiting ? h("div", { class: "line", role: "status" }, waiting) : null,
    s.done ? readiness() : null,
    s.done && done ? h("div", { class: "line ok" }, done.text) : null,
    s.done ? button("Go to Today", () => show("today")) : null,
  ];
}
// Does the neighbor have a key? A real choice (default Yes): it changes what Elena can report from the door.
// Once Elena has said no, there is no neighbor to ask and the question is gone.
function keyAsk() {
  const k = S.texts.key, s = D.setup;
  if (!k || s.contact_declined) return null;
  return h("div", { class: "qc key" }, h("div", { class: "qq" }, k.question),
    h("div", { class: "opts" }, k.options.map((o, i) => {
      const value = i === 0, on = s.has_key === value;
      return h("button", { type: "button", class: `opt${on ? " on" : ""}`, disabled: s.answered || Boolean(working), "aria-pressed": String(on),
        onclick: () => { if (!on) act("set_key", { value }); } }, o);
    })),
    h("small", {}, k.help));
}
function readiness() {
  const first = S.forecast.find((d) => d.heat_risk >= 3);
  const res = D.setup.explain.results;
  const watch = D.setup.medicines.filter((m) => res[m.confirmed_name] && res[m.confirmed_name].checked !== false && res[m.confirmed_name].tier === "A").map(short);
  const row = (k, v) => h("div", { class: "rrow" }, h("span", {}, k), h("b", {}, v));
  return h("div", { class: "ready" },
    h("div", { class: "rt" }, "Heat-readiness card"),
    first ? row("First dangerous day", `${first.day} · Level ${first.heat_risk} · ${first.high_f}°F`) : null,
    row("Medicines to watch", watch.length ? watch.join(", ") : "None in the guidance"),
    row("Check-ins", "Rosa, by text · you confirm"),
    row("If no one reaches her", D.setup.contact_opted_in ? `Elena, next door${D.setup.has_key ? " · has a key" : ""}` : "No local contact"),
    row("Shared with", S.pharmacy),
    h("p", { class: "anyrx" }, S.texts.any_rx),
    h("small", {}, "forecast simulated"));
}

// -- Medicines ---------------------------------------------------------------------------------------

function medsPanel() {
  if (!D.setup.explain) {
    return [h("div", { class: "empty" }, h("h3", {}, "Mom's medicines"), h("p", {}, "The medicines you confirm in Setup appear here."),
      h("button", { class: "btn", type: "button", onclick: () => show("setup") }, "Go to Setup"))];
  }
  return heatStep(true);                               // the same page as setup's heat-risk step, without the step bar
}

// -- Today (§7.2, §7.3) ---------------------------------------------------------------------------------

// -- Today (§7.2, §7.3): the day's heat, what comes next, and her feed, in the same paper style as Setup ----------

const nTierA = () => (D.setup.explain ? D.setup.explain.tier_a_count : 0);   // the program's count
function hero() {
  const d = D.forecast_today, n = nTierA();
  return h("div", { class: `tday l${d.heat_risk}` },
    h("div", { class: "tday-top" }, h("span", {}, `Mesa, AZ · ${d.day}`), h("span", { class: "lv" }, `Level ${d.heat_risk} · ${d.label}`)),   // number and word
    h("div", { class: "tday-temp" }, `${d.high_f}°`),
    h("div", { class: "tday-sub" }, "Mom lives alone", n ? ` · ${n} of her medicines ${n === 1 ? "needs" : "need"} extra care` : "", " · ", sim("forecast simulated")),
    h("div", { class: "week", "aria-label": "This week's HeatRisk levels" }, S.forecast.map((f) =>
      h("span", { class: `wd l${f.heat_risk}${f.day === d.day ? " now" : ""}${S.forecast.indexOf(f) > S.forecast.findIndex((x) => x.day === S.last_day) ? " after" : ""}` }, h("i", { "aria-hidden": "true" }), h("b", {}, f.day.slice(0, 2)), h("small", {}, String(f.heat_risk))))));
}
// A medicine as Dana knows it: her bottle's photo and the name on its label
const medOf = (name) => D.setup.medicines.find((m) => m.confirmed_name === name);
function medChip(name) {
  const m = medOf(name);
  return h("button", { type: "button", class: "medchip", onclick: () => { proofFor = name; render(); } }, m ? sqPhoto(m) : null, h("b", {}, m ? short(m) : cap(name)));
}
// A medicine as a card (Dec 11): her bottle's photo on top, its name, what kind of medicine it is, and the note.
// A tap opens how HeatCare knows it (the evidence card).
function medCard(name, note) {
  const m = medOf(name), r = D.setup.explain ? D.setup.explain.results[name] : null, pl = (r && S.med_plain[r.id]) || {};
  return h("button", { type: "button", class: "mcard", onclick: () => { proofFor = name; render(); } },
    m ? h("span", { class: "mc-pic" }, sqPhoto(m), h("span", { class: "zoom", "aria-hidden": "true" }, "⤢")) : null,
    h("span", { class: "mc-b" }, h("b", {}, m ? short(m) : cap(name)), pl.plain ? h("span", { class: "cl" }, cap(pl.plain)) : null,
      note ? h("span", { class: "mc-t" }, note) : null));
}
function medRail(names, noteOf) {
  const rail = h("div", { class: "mrail" }, names.map((n) => medCard(n, noteOf(n))));
  const go = (k) => rail.scrollBy({ left: k * rail.clientWidth * 0.7, behavior: "smooth" });
  return h("div", { class: "mrailw" }, rail,
    names.length > 1 ? h("div", { class: "mnav" },
      h("button", { type: "button", class: "mprev", "aria-label": "Previous medicine", onclick: () => go(-1) }, "‹"),
      h("button", { type: "button", class: "mnext", "aria-label": "Next medicine", onclick: () => go(1) }, "›")) : null);
}
// How HeatCare knows it: the photo Dana added, what the label says, what the AI read, and what CDC says (Dec 11)
function proofSheet() {
  if (!proofFor) return null;
  const name = proofFor, m = medOf(name), r = D.setup.explain ? D.setup.explain.results[name] : null, pl = (r && S.med_plain[r.id]) || {};
  const close = () => { proofFor = null; render(); };
  const [kind, said] = m ? how(m) : ["", ""];
  const tier = r ? TIER[r.checked === false ? "none" : r.tier] || TIER.none : null;
  return h("div", { class: "sheetwrap", onclick: (e) => { if (e.target === e.currentTarget) close(); } },
    h("div", { class: "sheet proof", role: "dialog", "aria-modal": "true", "aria-label": S.texts.proof.title },
      h("div", { class: "grab", "aria-hidden": "true" }),
      h("h3", {}, S.texts.proof.title),
      m ? h("div", { class: "pf-pic" }, h("img", { src: m.photo, alt: "" })) : null,
      m ? h("div", { class: "pf-row" }, h("small", {}, S.texts.proof.label), h("q", {}, m.label_text || "…")) : null,
      m ? h("div", { class: "pf-row" }, h("small", {}, S.texts.proof.read), h("b", {}, m.standard_name ? shown(m) : cap(name)),
        h("span", { class: `how ${kind}` }, m.standard_name ? said : S.texts.proof.chose)) : null,
      pl.plain ? h("div", { class: "pf-row" }, h("small", {}, S.texts.proof.kind), h("b", {}, cap(pl.plain)),
        tier ? h("span", { class: `chip ${tier[0]}` }, tier[1]) : null) : null,
      pl.watch ? h("div", { class: "pf-row" }, h("small", {}, S.texts.proof.watch), h("span", {}, pl.watch.join(" · "))) : null,
      r && r.cdc_url ? h("div", { class: "pf-row" }, cdc(r)) : null,
      h("button", { class: "btn dark wide", type: "button", onclick: close }, S.texts.proof.back)));
}
let announced = new Set();       // heat alerts and plans whose arrival has been shown
let ticked = new Set();          // the plan's actions Dana has ticked (her own checklist; nothing is sent)
let planWhy = false;             // the plan's "Why": the medicines one by one, with what CDC says
function planCard(item, cls = "") {
  const p = D.plan, res = D.setup.explain.results;
  const names = tierA();
  return h("div", { class: `tcard plan${D.plan_expired ? " expired" : ""}${cls}` },
    h("div", { class: "tt" }, `Today's plan · ${item.day} ${item.time}`, sourceChip(p.source),
      D.plan_expired ? h("span", { class: "chip n" }, S.texts.plan_expired) : null, newTag(cls)),
    h("strong", { class: "tlead" }, p.push_text),
    h("div", { class: "checks" }, planActions().map(([a, i]) => {
      const on = ticked.has(i);
      return h("button", { type: "button", class: `check${on ? " on" : ""}`, "aria-pressed": String(on), onclick: () => { on ? ticked.delete(i) : ticked.add(i); render(); } },
        h("span", { class: "box", "aria-hidden": "true" }), h("span", {}, a));
    })),
    // what the plan was written from: the medicines as chips; each one's reason is behind "Why"
    names.length ? h("div", { class: "fromrow" }, h("div", { class: "lbl" }, S.texts.plan_from), ...names.map(medChip),
      h("button", { class: "textlink small more", type: "button", "aria-expanded": String(planWhy), onclick: () => { planWhy = !planWhy; render(); } }, planWhy ? "Why ▴" : "Why ›")) : null,
    approved() ? rxNotes(approved().names) : null,
    planWhy || !names.length ? h("div", { class: "basis" }, S.texts.plan_basis) : null,
    ...(planWhy ? names : []).map((n) => {
      const m = medOf(n), r = res[n], key = `plan:${n}`, open = whyOpen.has(key), pl = S.med_plain[r.id] || {};
      return h("div", { class: "pwhy" }, m ? photo(m) : null,
        h("div", {}, h("b", {}, m ? shown(m) : cap(n)), h("small", {}, pl.plain || r.class || ""),
          pl.watch ? h("div", { class: "pwatch" }, "Watch her for: ", pl.watch.join(" · ")) : null,
          h("button", { class: "textlink small", type: "button", "aria-expanded": String(open), onclick: () => { open ? whyOpen.delete(key) : whyOpen.add(key); render(); } }, open ? "What CDC says ▴" : "What CDC says ›"),
          open ? h("div", { class: "whyx" }, r.x, h("small", {}, h("a", { href: r.cdc_url, target: "_blank", rel: "noopener" }, "CDC · Heat and Medications – Guidance for Clinicians ↗"))) : null));
    }));
}
// Before the heat (Dec 7): HeatCare's notes for her medicines, approved by her pharmacist. On the day itself the plan
// keeps only what is left to do (the AC was checked before, and the notes replace the line about asking a doctor);
// the plan's own words are not changed, only which of them are shown.
const approved = () => (D.rx_review && D.rx_review.state === "approved" ? D.rx_review : null);
function planActions() {
  const all = D.plan.actions.map((a, i) => [a, i]);
  if (!approved()) return all;
  const left = all.filter(([a]) => !/\bAC\b|doctor/i.test(a));
  return left.length ? left : all;
}
function rxNotes(names) {
  const R = S.texts.rx_review, rv = D.rx_review;
  return h("div", { class: "rxnotes" },
    h("div", { class: "rxn-h" }, h("b", {}, R.notes_title), h("span", { class: "revd" }, R.reviewed)),
    medRail(names, (n) => R.notes[n]),
    h("p", { class: "rxn-all" }, R.always),
    rv && rv.approved ? h("small", { class: "rxn-by" }, R.reviewed_by.replace("{name}", S.texts.portal.pharmacist.name).replace("{day}", rv.day).replace("{time}", rv.approved)) : null);
}
let prepTicked = false;
function prepCard(item, cls = "") {
  const R = S.texts.rx_review;
  return h("div", { class: `tcard plan prep${cls}` },
    h("div", { class: "tt" }, `${R.dana_title} · ${item.day} ${item.time}`, newTag(cls)),
    h("strong", { class: "tlead" }, R.dana_lead),
    h("div", { class: "checks" }, h("button", { type: "button", class: `check${prepTicked ? " on" : ""}`, "aria-pressed": String(prepTicked), onclick: () => { prepTicked = !prepTicked; render(); } },
      h("span", { class: "box", "aria-hidden": "true" }), h("span", {}, R.dana_task))),
    rxNotes(item.names || []));
}
// What happened after an alert, in order: HeatCare's status lines up to the next alert (the engine's words)
function afterAlert(item) {
  const feed = D.feeds.dana, i = feed.indexOf(item), out = [];
  for (const x of feed.slice(i + 1)) { if (x.kind === "alert") break; if (x.kind === "status") out.push(x); }
  return out;
}
const lastAlert = () => [...D.feeds.dana].reverse().find((i) => i.kind === "alert" && !i.superseded);
// Mom confirmed she is OK herself, with no alert before it: today's good news gets its own card (the server's line)
const selfOk = () => (!lastAlert() && D.episodes.rosa.state === "CONFIRMED" ? [...D.feeds.dana].reverse().find((i) => i.kind === "status" && i.ok && i.day === D.day) : null) || null;
function okCard(item) {
  return h("div", { class: "tcard urgent closed safe" },
    h("div", { class: "tt" }, `Mom is OK · ${item.day} ${item.time}`, sim("simulated push"), h("span", { class: "chip ok" }, "✓ Confirmed")),
    h("strong", { class: "tlead" }, item.text.replace(/^✓\s*/, "")));
}
const safeNow = (item) => item.closed && afterAlert(item).some((x) => x.ok);
// A call to a number is simulated: it rings for about three seconds and ends by itself, then the story goes on
// (End call still ends it early). Nothing is ever dialed.
const hangUp = (c) => { if (calling !== c) return; calling = null; if (c.after) c.after(); else render(); };
function dial(c) { calling = c; render(); setTimeout(() => hangUp(c), 3200); }
let calling = null, called = false;      // a simulated call: to Mom, or to a number on a card (nothing is ever dialed)
function alertCard(item) {
  const open = !item.closed && !item.superseded, ok = safeNow(item), steps = afterAlert(item);
  const led = Boolean(D.summary) || Boolean(D.referral && !D.referral.done);      // the card above carries what to do now
  const asked = steps.find((x) => /Elena/.test(x.text));
  const okLine = ok ? [...steps].reverse().find((x) => x.ok) : null;
  // What to do next, said on the card. When the neighbor could not settle it, it is always there (with the 911 line).
  const state = D.episodes.rosa.state, cs = S.texts.call_sheet;
  const last = state === "NEEDS_PERSON" && !D.can.dana_ask && D.episodes.rosa.reason !== "backup_says_help";   // that alert already says what to do
  const lastLine = D.episodes.rosa.reason === "door_no_answer" && cs.after_last_door ? cs.after_last_door : cs.after_last;   // the door alert carries the 911 sentence itself
  const noNeighbor = !D.setup.contact_opted_in && S.texts.ask_none;                  // Elena said no at setup: the button says why it is off
  const reachedSelf = ok && /^✓?\s*You reached/.test(([...steps].reverse().find((x) => x.ok) || {}).text || "");   // Dana's own word, not a sighting
  const nextStep = last ? lastLine : !called ? null : D.can.dana_ask ? cs.after : state.startsWith("BACKUP") ? cs.after_wait
    : noNeighbor && state === "PRIMARY_ALERTED" && cs.after_alone ? cs.after_alone : null;
  const lastWord = [...steps].reverse().find((x) => /Elena/.test(x.text));          // the engine's own line about Elena
  return h("div", { class: `tcard urgent${open ? "" : " closed"}${ok ? " safe" : ""}`, role: open ? "alert" : null },
    h("div", { class: "tt" }, `${ok ? (reachedSelf ? "You reached Mom" : "Mom is OK") : "Urgent"} · ${item.day} ${item.time}`, sim("simulated push"),
      open ? null : h("span", { class: `chip ${ok ? "ok" : "n"}` }, ok ? "✓ Confirmed" : item.closed ? "Closed" : "Updated")),
    // once Mom is confirmed, the card leads with that; the alert it answers becomes the first line of the timeline
    h("strong", { class: "tlead" }, ok ? okLine.text.replace(/^✓\s*/, "") : item.text),
    // §13: buttons of equal weight, each at least 44 px tall. No "Call Mom" here: Dana calls her mom with her own
    // phone, and "I reached her" is how she says so (the demo decision of Dec 7).
    open && !led ? h("div", { class: "ubtns" },
      h("div", { class: "ubtn" },
        h("button", { class: "btn go", type: "button", disabled: !D.can.dana_ask || Boolean(working), onclick: () => act("ask") }, S.texts.ask_button),
        !D.can.dana_ask && asked ? h("small", { class: "why" }, last && lastWord ? lastWord.text : S.texts.ask_reason.replace("{time}", asked.time))
          : !D.can.dana_ask && noNeighbor ? h("small", { class: "why" }, noNeighbor) : null),
      h("button", { class: "btn go", type: "button", disabled: !D.can.dana_reached || Boolean(working), onclick: () => act("reached") }, S.texts.alert_buttons.reached)) : null,
    open && nextStep && !led ? h("p", { class: `callnext${last ? " last" : ""}` }, nextStep) : null,
    steps.length ? h("ol", { class: "tl", "aria-label": "What happened" }, (ok ? [{ time: item.time, text: item.text }, ...steps.filter((x) => x !== okLine)] : steps).map((x) =>
      h("li", { class: x.ok ? "ok" : "" }, h("span", { class: "ic", "aria-hidden": "true" }, x.ok ? "✓" : "•"), h("time", {}, x.time), h("span", {}, x.ok ? x.text.replace(/^✓\s*/, "") : x.text)))) : null);
}
// Who is being called, as a contact picture: 211, the City of Mesa, Mesa police, the pharmacy (a mark, not a letter:
// "2" or "C" read as nothing, Dec 7). Drawn here, white on the service's own colour; no teal (that is HeatCare's).
const CALL_ICONS = {
  "211": ["#2f6db5", '<text x="24" y="30.5" text-anchor="middle" font-family="-apple-system,system-ui,Helvetica,Arial,sans-serif" font-weight="800" font-size="17" fill="#fff">211</text>'],
  city: ["#56677a", '<path fill="#fff" d="M24 8 40 16H8z"/><rect fill="#fff" x="9" y="17" width="30" height="3"/><g fill="#fff"><rect x="12" y="21.5" width="3.4" height="12"/><rect x="18.8" y="21.5" width="3.4" height="12"/><rect x="25.6" y="21.5" width="3.4" height="12"/><rect x="32.4" y="21.5" width="3.4" height="12"/></g><rect fill="#fff" x="8" y="35" width="32" height="4"/>'],
  police: ["#1f3a5f", '<path fill="#fff" d="M24 7 37 12v11c0 8-6 14-13 17-7-3-13-9-13-17V12z"/><path fill="#1f3a5f" d="m24 15 2.4 5 5.4.6-4 3.7 1.1 5.3L24 27l-4.9 2.6 1.1-5.3-4-3.7 5.4-.6z"/>'],
  rx: ["#2e7d4f", '<path fill="#fff" d="M20 10h8v10h10v8H28v10h-8V28H10v-8h10z"/>'],
};
function callIcon(icon, name) {
  const k = CALL_ICONS[icon];
  if (!k) return h("div", { class: "cs-av", "aria-hidden": "true" }, (name || "?").charAt(0));
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">${k[1]}</svg>`;
  return h("div", { class: "cs-av ic", "aria-hidden": "true", style: `background:${k[0]}` }, h("img", { src: `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`, alt: "" }));
}
// A simulated call: a call sheet she ends herself. To Mom, the person trying the demo decides how it goes (she picks
// up: "I reached her"; no answer: logged once). To a number on a card (Mesa police, the city, 211), it only rings.
function callSheet() {
  if (!calling) return null;
  const cs = S.texts.call_sheet;
  if (calling.who !== "mom") {
    const c = calling, end = () => hangUp(c);
    return h("div", { class: "callsheet other", role: "dialog", "aria-modal": "true", "aria-label": calling.title },
      callIcon(calling.icon, calling.name),
      h("div", { class: "cs-name" }, calling.name), h("div", { class: "cs-state" }, calling.title),
      h("div", { class: "cs-auto" }, cs.auto),
      h("button", { class: "cs-end", type: "button", "aria-label": cs.end, onclick: end }, cs.end));
  }
  const noAnswer = () => { calling = null; called = true; if (D.can.dana_reached) act("call_mom", { answer: false }); else render(); };
  return h("div", { class: "callsheet", role: "dialog", "aria-modal": "true", "aria-label": cs.title },
    h("div", { class: "cs-av", "aria-hidden": "true" }, "R"),
    h("div", { class: "cs-name" }, "Mom"), h("div", { class: "cs-state" }, cs.title, " ", sim()),
    // nobody is really called: the person trying the demo decides how the call goes
    h("div", { class: "cs-decide" }, h("small", {}, sim("demo"), " ", cs.decide),
      h("div", { class: "cs-opts" },
        D.can.dana_reached ? h("button", { type: "button", class: "cs-yes", onclick: () => { calling = null; called = true; act("reached"); } }, cs.picks_up) : null,
        h("button", { type: "button", class: "cs-no", onclick: noAnswer }, cs.no_answer))),
    h("button", { class: "cs-end", type: "button", "aria-label": cs.end, onclick: noAnswer }, cs.end));
}
// Places to call when Mom's AC is out or her pharmacist says she needs follow-up. Each number opens a simulated
// call. The item closes when Dana says help is arranged (the words are the server's).
// The place Dana calls is the help she chooses (a 211 ride, or the City of Mesa's AC loaner), so "I've arranged
// help" waits for one call, and says which (Dec 7). After "needs follow-up" she calls the pharmacy first and
// reads what the pharmacist told her; then the places open (Dec 8).
let refStep = "";                       // the card and the calls made from it, as last drawn
function referralCard() {
  const r = D.referral;
  if (!r) return null;
  const called = r.called || {}, rx = r.pharmacy;
  // (a simulated call ends by itself; the server keeps which number she called)
  const ring = (name, title, icon, what) => () => dial({ who: "other", name, title, icon, after: () => act("ring", { what }) });
  const open = !rx || Boolean(called.pharmacy);          // after "needs follow-up" the places wait for the pharmacy call
  // a call changes the card (the pharmacist's words, the button that wakes up): bring the whole card under the top bar
  const step = `${r.key}:${called.pharmacy ? 1 : 0}${called.place ? 1 : 0}`;
  // and the thing to press next is always in view: on a short screen nobody should have to find out that the page
  // scrolls before they can go on (the pharmacy's number, then the two places, then "I've arranged help")
  if (step !== refStep) {
    const first = !refStep.startsWith(`${r.key}:`) || step.endsWith(":00");
    refStep = step;
    const press = r.done ? null : !open ? ".place.rx" : r.need_call && !called.place ? ".places" : ".arranged";
    requestAnimationFrame(() => {
      const card = document.querySelector(".tcard.refer"), top = document.querySelector(".app-top"), tabs = document.querySelector(".app-tabs");
      if (!card || !top) return;
      const ctl = press ? card.querySelector(press) : null;
      const low = (tabs ? tabs.getBoundingClientRect().top : window.innerHeight) - 10;
      let dy = first ? 0 : card.getBoundingClientRect().top - top.getBoundingClientRect().bottom - 8;
      if (ctl && ctl.getBoundingClientRect().bottom - dy > low) dy = ctl.getBoundingClientRect().bottom - low;
      if (dy) window.scrollBy({ top: dy, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    });
  }
  const wait = r.need_call && !called.place;
  return h("div", { class: `tcard refer${r.done ? " done" : ""}` },
    h("div", { class: "tt" }, "HeatCare", sim("simulated push")),
    h("strong", { class: "tlead" }, r.title),
    h("div", { class: "tbody" }, r.lead),
    !rx ? null : rx.done ? h("div", { class: "tline ok" }, rx.done)
      : h("button", { type: "button", class: "place rx", disabled: Boolean(r.done) || Boolean(working), onclick: ring(rx.name, rx.calling, "rx", "pharmacy") }, h("span", { class: "pic", "aria-hidden": "true" }, "✆"), h("span", {}, `Call ${rx.name}`)),
    rx && rx.heard ? h("div", { class: "tbody heard" }, h("b", {}, rx.heard.who), " ", rx.heard.text) : null,
    r.lead2 ? h("div", { class: `tbody${open ? "" : " off"}` }, r.lead2) : null,
    h("div", { class: "places" }, r.places.map((p) => {
      const on = called.place === p.key;                 // one place, once: the other steps back
      return h("button", { type: "button", class: `place${on ? " called" : ""}`, disabled: Boolean(r.done) || !open || Boolean(called.place) || Boolean(working), onclick: ring(p.name, p.calling, p.icon, p.key) },
        h("span", { class: "pic", "aria-hidden": "true" }, on ? "✓" : "✆"), h("span", {}, p.label));
    })),
    r.done ? h("div", { class: "tline ok" }, r.done)
      : h("button", { class: "btn go wide arranged", type: "button", disabled: Boolean(working) || wait, onclick: async () => { try { await post("/api/demo/clock", { minutes: 5 }); } catch { /* the clock stays */ } act("arranged", called.place ? { what: called.place } : {}); } }, r.button));   // the calls took her a few minutes
}
// The last rung: nobody has reached Mom. The local police number (found from her address) and what to say.
// Calling is Dana's choice, and the call is simulated; HeatCare itself calls no one.
function summaryCard() {
  const m = D.summary;
  if (!m) return null;
  // she reads the summary and decides: a few minutes pass before she calls (the clock moves, so the times differ)
  const call = () => dial({ who: "other", name: m.police, title: m.calling, icon: "police", after: async () => { try { await post("/api/demo/clock", { minutes: 5 }); } catch { /* the clock stays */ } act("call_police"); } });
  return h("div", { class: `tcard urgent summary${m.done ? " called" : ""}`, role: m.done ? null : "alert" },
    h("div", { class: "tt" }, "HeatCare", sim("simulated push")),
    h("strong", { class: "tlead" }, m.title),
    h("div", { class: "tbody" }, m.lead),
    h("div", { class: "pnum" }, h("b", {}, m.phone), h("small", {}, m.phone_note)),
    h("div", { class: "say" }, h("div", { class: "lbl" }, m.say_title), h("ol", {}, m.say.map((line) => h("li", {}, line)))),
    m.done ? h("div", { class: "tline" }, m.done) : null,
    m.done ? h("p", { class: "callnext" }, m.done_next) : null,
    h("div", { class: "ubtns" },
      m.done ? null : h("button", { class: "btn go police", type: "button", disabled: Boolean(working), onclick: call }, m.call),
      h("button", { class: "btn go", type: "button", disabled: !D.can.dana_reached || Boolean(working), onclick: () => act("reached") }, m.reached)));
}
// Dynamic Island: urgent news (until opened) and the moment Mom is confirmed safe; everything else uses the badge only
let islandGone = new Set();
// the island and the call sheet live outside the tab panels; made here if an older page has no place for them
function slot(id, cls) {
  let el = $(id);
  if (!el) { el = h("div", { id, class: cls }); document.body.append(el); }
  return el;
}
function island() {
  const el = slot("island", "island");
  const a = D.setup.done ? lastAlert() : null;
  let it = null;
  const news = a && !a.closed && D.episodes.rosa.state === "NEEDS_PERSON" ? afterAlert(a).filter((x) => /Elena/.test(x.text)).pop() : null;   // the neighbor could not settle it: that is the news now
  if (a && !a.closed) it = { key: `a${a.id}${news ? `n${news.id}` : ""}`, cls: "urgent", text: news ? news.text : a.text, open: true };
  else if (a && safeNow(a)) { const s = afterAlert(a).filter((x) => x.ok).pop(); it = { key: `s${s.id}`, cls: "ok", text: s.text }; }
  else if (D.setup.done && selfOk()) it = { key: `s${selfOk().id}`, cls: "ok", text: selfOk().text };
  if (it && it.open && (D.summary || (D.referral && !D.referral.done))) it = null;      // a card on Today leads now: the island's older line steps aside
  if (!it || islandGone.has(it.key)) { el.hidden = true; el.replaceChildren(); el.dataset.key = ""; return; }
  const go = () => { islandGone.add(it.key); el.hidden = true; if (tab !== "today") show("today"); window.scrollTo({ top: 0, behavior: "smooth" }); };
  if (el.dataset.key !== it.key) {
    el.dataset.key = it.key;
    el.replaceChildren(h("span", { class: "isl-dot", "aria-hidden": "true" }), h("span", { class: "isl-text" }, it.text),
      ...(it.open ? [h("button", { type: "button", class: "isl-go", onclick: go }, "Open")] : []));
    if (!it.open) setTimeout(() => { islandGone.add(it.key); el.hidden = true; }, 6000);
  }
  el.className = `island ${it.cls}`;
  el.hidden = false;
}
const newTag = (cls) => (cls.includes(" new") ? h("span", { class: "newtag" }, "New") : null);
// An older heat alert or plan: one line, opened on a tap (the page stays short, and nothing is said twice)
let earlierOpen = new Set();
function earlierRow(item) {
  const open = earlierOpen.has(item.id);
  const row = h("button", { type: "button", class: "tcard earlier", "aria-expanded": String(open), onclick: () => { open ? earlierOpen.delete(item.id) : earlierOpen.add(item.id); render(); } },
    h("small", {}, "Earlier"), h("b", {}, `${item.day} ${item.time} · ${item.kind === "prep" ? item.text : item.title || "Today's plan"}`), h("i", { "aria-hidden": "true" }, open ? "▴" : "›"));
  return open ? [row, feedItem(item)] : [row];
}
function feedItem(item, cls = "") {
  if (item.kind === "alert") return alertCard(item);
  if (item.kind === "plan") return D.plan ? planCard(item, cls) : null;
  if (item.kind === "prep") return prepCard(item, cls);
  if (item.kind === "push") {
    // the last sentence is the one about her medicines: it stands out (the words are the server's, split, not changed)
    const cut = item.text.lastIndexOf(". ", item.text.length - 3);
    const body = cut > 0 ? [item.text.slice(0, cut + 2), h("b", { class: "keyline" }, item.text.slice(cut + 2))] : [item.text];
    return h("div", { class: `tcard push${cls}` },
      h("div", { class: "tt" }, `HeatCare · ${item.day} ${item.time}`, sim("simulated push"), newTag(cls)),
      h("strong", { class: "tlead" }, item.title), h("div", { class: "tbody" }, ...body),
      (item.names || []).length ? h("div", { class: "medchips" }, item.names.map(medChip)) : null);
  }
  return h("div", { class: `tline${item.ok ? " ok" : ""}` }, item.kind === "note" ? `${item.day} ${item.time} · ${item.text}` : item.text);
}
function comingUp() {
  const due = (D.dana_next || []).slice(0, 3);
  if (!due.length) return null;
  return h("div", { class: "tcard soon" }, h("div", { class: "tt" }, "Coming up · HeatCare does this for you"),
    due.map((d) => h("div", { class: "srow" }, h("b", {}, `${d.day} ${d.time}`), h("span", {}, d.label))));
}
function todayPanel() {
  if (!D.setup.done) {
    return [hero(), h("div", { class: "empty" }, h("p", {}, "Heat alerts and check-ins start when setup is finished."),
      h("button", { class: "btn go", type: "button", onclick: () => show("setup") }, D.setup.permission ? "Continue setup" : "Start setup"))];
  }
  const items = [...D.feeds.dana].filter((i) => !(i.kind === "note" && i.day === "Mon")).reverse();     // newest first
  // The latest alert stays on top with its own timeline (open, or confirmed safe); its status lines live inside it
  const top = lastAlert(), lead = top && (!top.closed || safeNow(top)) ? [top] : [];
  const inside = new Set(lead.flatMap(afterAlert));
  const urgent = lead;
  const isNews = (i) => i.kind === "push" || i.kind === "prep" || (i.kind === "plan" && D.plan);
  const news = items.filter(isNews), current = news[0], older = news.slice(1);
  const fresh = Boolean(current) && current.at === D.now;                 // it arrived just now
  const arrive = fresh && !announced.has(current.id);                     // animate its arrival once
  if (arrive) { announced.add(current.id); window.scrollTo(0, 0); }
  $("p-today").classList.toggle("arriving", arrive);
  const card = current ? feedItem(current, fresh ? ` new${arrive ? " arrive" : ""}` : "") : null;
  const good = selfOk();
  const rest = items.filter((i) => !urgent.includes(i) && !inside.has(i) && !isNews(i) && i !== good);
  // the newest alert or plan sits right under the weather; only an open urgent alert (and what happens next) goes first
  const first = !urgent.length;
  return [proofSheet(), hero(), summaryCard(), referralCard(), ...urgent.map((i) => feedItem(i)), good ? okCard(good) : null, first ? card : null, comingUp(), first ? null : card,
    rest.length || current ? null : h("p", { class: "hint" }, "No dangerous heat in the forecast today. HeatCare is watching."),
    ...rest.map((i) => feedItem(i)), ...older.flatMap(earlierRow), safety()];
}

// -- drawing ----------------------------------------------------------------------------------------------

function render() {
  if (!D || !S) return;
  $("demo-time").textContent = `${D.day} ${D.time}`;
  document.body.classList.toggle("onboarding", !D.setup.done);          // no tab bar until setup is done: one thing at a time
  const source = D.source || (D.provider === "sample" ? "sample" : null);
  $("ai-badge").hidden = !source;
  if (source) {
    $("ai-badge").className = `chip src-${source === "live" ? "live" : "sample"}`;
    $("ai-badge").textContent = source === "live" ? "AI: live" : "AI: sample results";
  }
  const panel = $(`p-${tab}`);
  const typing = document.activeElement && panel.contains(document.activeElement) && document.activeElement.tagName === "INPUT"
    && document.activeElement.type === "text";
  if (typing && !working) return;                 // do not redraw under the keyboard; the next change will
  const step = tab !== "setup" ? tab : !D.setup.permission ? 1 : !aboutOk && !D.setup.answered ? 2 : !D.setup.explain ? (D.setup.medicines.length ? 3.5 : 3) : !D.setup.answered ? 4 : 5;
  if (step !== lastStep) { lastStep = step; window.scrollTo(0, 0); }
  // which setup moment is on screen: the stage's panel beside the phone says what HeatCare does in it (Dec 11)
  document.body.dataset.moment = D.setup.done || tab !== "setup" ? "" : step === 1 ? "permission" : step === 2 ? "about"
    : step === 3 ? (readingUntil > Date.now() ? "reading" : rollOpen ? (rollScan > Date.now() ? "roll-scan" : "roll") : "meds")
    : step === 3.5 ? "read" : step >= 4 ? "heat" : "";
  const parts = tab === "today" ? todayPanel() : tab === "meds" ? medsPanel() : setupPanel();
  panel.replaceChildren(...parts.flat().filter((p) => p != null && p !== false));
  island();
  slot("callsheet", "").replaceChildren(...[callSheet()].filter(Boolean));
  cueDraw();
}

// -- the scroll thumb -------------------------------------------------------------------------------------
// With a mouse the page gets a thin phone-style thumb, and a soft fade where more is below, instead of the wide bar of
// the operating system. The thumb stays in view while the page is longer than the screen, and it can be dragged.
let cueDraw = () => {};
function scrollCue() {
  if (!matchMedia("(hover: hover) and (pointer: fine)").matches) return;      // a real phone keeps its own
  document.documentElement.classList.add("cue");
  const thumb = h("i"), bar = h("div", { class: "scue", "aria-hidden": "true", hidden: "" }, thumb), fade = h("div", { class: "sfade", "aria-hidden": "true" });
  document.body.append(fade, bar);
  let head = 0, run = 0, over = 0;
  cueDraw = () => {
    const root = document.scrollingElement, tabs = document.querySelector(".app-tabs");
    const dock = [...document.querySelectorAll(".dock")].find((d) => d.getClientRects().length);
    const low = Math.min(window.innerHeight, tabs.getClientRects().length ? tabs.getBoundingClientRect().top : dock ? dock.getBoundingClientRect().top + 12 : window.innerHeight);
    head = document.querySelector(".app-top").getBoundingClientRect().bottom + 4;
    over = root.scrollHeight - window.innerHeight;
    bar.hidden = over < 4;
    fade.classList.toggle("on", over >= 4 && !dock && window.scrollY < over - 4);
    fade.style.bottom = `${window.innerHeight - low}px`;
    if (bar.hidden) return;
    const track = low - 4 - head, tall = Math.max(32, Math.round(track * window.innerHeight / root.scrollHeight));
    run = track - tall;
    thumb.style.height = `${tall}px`;
    thumb.style.translate = `0 ${Math.round(head + run * Math.min(1, window.scrollY / over))}px`;
  };
  let from = null;
  thumb.addEventListener("pointerdown", (e) => { from = { y: e.clientY, at: window.scrollY }; thumb.setPointerCapture(e.pointerId); thumb.classList.add("drag"); e.preventDefault(); });
  thumb.addEventListener("pointermove", (e) => { if (from && run > 0) window.scrollTo({ top: from.at + (e.clientY - from.y) * over / run, behavior: "instant" }); });
  for (const end of ["pointerup", "pointercancel"]) thumb.addEventListener(end, () => { from = null; thumb.classList.remove("drag"); });
  window.addEventListener("scroll", cueDraw, { passive: true });
  window.addEventListener("resize", cueDraw);
  new ResizeObserver(cueDraw).observe($("main"));
  cueDraw();
}

async function poll() {
  try {
    const next = await call(`/api/demo/state?since=${D ? D.version : -1}`);
    if (next.changed === false) return;
    take(next);
    render();
  } catch { /* the server is restarting; try again on the next tick */ }
}

async function start() {
  [S, D] = await Promise.all([call("/api/scenario"), call("/api/demo/state")]);
  take(D);
  for (const t of TABS) $(`t-${t}`).addEventListener("click", () => show(t));
  document.querySelector(".app-tabs").addEventListener("keydown", (e) => {
    const move = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!move) return;
    const next = TABS[(TABS.indexOf(tab) + move + TABS.length) % TABS.length];
    show(next);
    $(`t-${next}`).focus();
  });
  show(D.setup.done ? "today" : "setup");
  scrollCue();
  setInterval(poll, 1000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) poll(); });
}

const BUILD = "app 2026-12-06i";   // shown with a start error, so an old copy held by the browser is easy to spot
start().catch((err) => {
  const where = (err.stack || "").split("\n").find((l) => l.includes(".js")) || "";
  document.body.append(h("p", { style: "padding:24px" }, `HeatCare could not start: ${err.message} · ${BUILD} · ${where.trim()}`));
});
