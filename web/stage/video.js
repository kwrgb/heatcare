// Recording mode (Dec 11). "/stage/?video" hides what a presenter needs and a film does not (the guide's tips and
// rings, the teal frames, the caption, Next event, the Presenter menu) and moves the story on by itself wherever there
// is nothing to decide: it holds each thing for as long as it takes to read, then goes on. "/stage/?video=<line>" also
// makes the decisions of one storyline (the same plans as the test walker), so a whole line plays from one address:
// open it, start the screen recording, press Space. Nothing here decides what happens in the story: it presses the
// same buttons a person would.
//
//   ?video            read-only steps move on by themselves; every decision waits for a click
//   ?video=D1         plays line D1 from the title card (see LINES below); Space or a click starts it
//   &pace=1.3         every hold 1.3 times as long (0.5 to 3)
//   &nokey            Elena has no key to Rosa's home (line C3 needs it)

const W1 = { walter_pick: [true], walter_key: ["1"] };
const WRX = { walter_pick: [false, false], rx: ["ok"] };
const GO = { elena_answer: [true, true], elena_key: ["1", "1"] };
export const LINES = {
  "S1": { setup: "full", stop_at: "Rosa has a check-in text" },
  "R1": { rosa: ["1"], ...W1 },
  "R3": { rosa: ["3"], choice: ["ask"], ...GO, ...W1 },
  "R5": { rosa: ["silent"], choice: ["ask"], ...GO, ...WRX },
  "D1": { rosa: ["2"], choice: ["ask"], ...GO, place: [true], ...W1 },
  "D2": { rosa: ["2"], choice: ["busy"], ...GO, ...WRX },
  "D3": { rosa: ["2"], choice: ["call", "call_no", "ask"], ...GO, ...W1 },
  "D4": { rosa: ["2"], choice: ["call", "call_yes"], ...W1 },
  "E1": { rosa: ["2"], choice: ["ask", "rx"], elena_answer: [true], elena_key: ["2"], rx: ["ok"], ...W1 },
  "E3": { rosa: ["2"], choice: ["ask"], elena_answer: [false, true, true], elena_key: ["1", "1"], ...W1 },
  "P1": { rosa: ["2"], choice: ["ask", "rx"], elena_answer: [false, false], rx: ["follow_up"], place: [true], ...W1 },
  "P2": { rosa: ["silent"], choice: ["ask", "rx"], elena_answer: [true], elena_key: ["2"], rx: ["no_reach"], summary: ["police"], ...W1 },
  "C2": { rosa: ["2"], choice: ["ask", "e911"], elena_answer: [true, true], elena_key: ["1", "2"], ...W1 },
  "C3": { rosa: ["2"], choice: ["ask", "rx"], elena_answer: [true, true], elena_key: ["1", "3"], rx: ["no_reach"], summary: ["police"], ...W1 },
  "W2": { rosa: ["1"], walter_pick: [true], walter_key: ["2"], rx: ["ok"], rx_arrange: ["loaner"] },
  "W3": { rosa: ["1"], walter_pick: [true], walter_key: ["3"], rx: ["follow_up"], rx_arrange: ["ride"] },
  "W5": { rosa: ["1"], walter_pick: [false, false], rx: ["no_reach"], rx_police: ["police"] },
  // the film's own lines: the whole setup, then Dana in a meeting, Elena goes, and Walter's pharmacy lends him an AC
  "V1": { setup: "full", rosa: ["2"], choice: ["busy"], ...GO, walter_pick: [false, false], rx: ["follow_up"], rx_arrange: ["loaner"] },
  "V2": { rosa: ["2"], choice: ["busy"], ...GO, walter_pick: [false, false], rx: ["follow_up"], rx_arrange: ["loaner"] },
};

export function startVideo({ line, guide }) {
  const $ = (id) => document.getElementById(id);
  const params = new URLSearchParams(location.search);
  const pace = Math.min(3, Math.max(0.5, Number(params.get("pace")) || 1));
  const src = line ? LINES[line] || LINES[line.split("-")[0]] : null;
  const plan = src ? Object.fromEntries(Object.entries(src).map(([k, v]) => [k, Array.isArray(v) ? [...v] : v])) : null;
  const auto = Boolean(plan);
  document.body.classList.toggle("video-auto", auto);
  const log = [];
  const say = (t) => { log.push(`${(performance.now() / 1000).toFixed(1)}s ${t}`); };
  const state = { line: line || "", auto, log, done: false, stuck: "", unknown: !plan && Boolean(line) };
  window.__video = state;
  if (state.unknown) console.warn(`video: no line called "${line}". Lines: ${Object.keys(LINES).join(", ")}`);

  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const vis = (el) => Boolean(el) && el.offsetParent !== null && el.getBoundingClientRect().width > 0;
  const q = (sel) => document.querySelector(sel);
  const app = () => { try { return $("dana-app").contentDocument; } catch { return null; } };
  const fq = (sel) => { const d = app(); return d ? d.querySelector(sel) : null; };
  const take = (key, dflt) => { const v = plan ? plan[key] : undefined; if (Array.isArray(v)) return v.length ? v.shift() : dflt; return v === undefined ? dflt : v; };
  const words = (t) => (t || "").trim().split(/\s+/).filter(Boolean).length;
  // long enough to read it once, aloud: about three words a second, never rushed and never left hanging
  const readMs = (text, least = 1800, most = 7000) => Math.round(Math.min(most, Math.max(least, 900 + words(text) * 330)) * pace);
  const textOf = (el) => (el ? (el.innerText || el.textContent || "") : "");

  // a press that can be seen: the thing dips, as under a finger, then the click
  async function press(el) {
    if (!el) return false;
    try { el.animate([{ scale: "1", filter: "brightness(1)" }, { scale: ".94", filter: "brightness(.86)" }, { scale: "1", filter: "brightness(1)" }], { duration: 340, easing: "ease-out" }); } catch { /* no Web Animations: just the click */ }
    await wait(190);
    el.click();
    return true;
  }
  const until = async (fn, ms = 25000) => { const t0 = performance.now(); while (performance.now() - t0 < ms) { const v = fn(); if (v) return v; await wait(200); } return null; };

  // Dana's setup on her phone, as the story has it; each step is held for as long as its panel takes to read
  async function setup() {
    const hold = async (least = 2200) => { await wait(600); await wait(readMs(textOf($("ap-title")), least, 6000)); };
    const go = (text) => { const d = app(); return d ? [...d.querySelectorAll("button.go")].find((b) => b.textContent.includes(text)) : null; };
    await until(() => fq("#perm")); await hold();
    await press(fq("#perm")); await wait(700 * pace);
    await press(await until(() => go("Start setup"))); await hold();
    for (const b of app().querySelectorAll(".opt.story")) { await press(b); await wait(500 * pace); }
    await wait(900 * pace);
    await press(await until(() => go("Next: her medicines"))); await hold();
    await press(await until(() => fq("#roll-open")));
    await until(() => fq("#roll-add.ready")); await hold(3200);
    await press(fq("#roll-add"));
    await until(() => [...app().querySelectorAll("h3.big")].find((n) => n.textContent.includes("HeatCare read")), 60000); await hold(3600);
    const pick = fq(".pickbtn.empty");
    if (pick) { await press(pick); await wait(1400 * pace); await press(await until(() => fq(".pickopt:not(.locked)"))); await wait(1200 * pace); }
    await press(await until(() => go("Confirm")));
    await until(() => go("Send the opt-in texts"), 60000); await hold(3600);
    await press(go("Send the opt-in texts"));
    await wait(1500);
  }

  // one decision or one step, from what the guide points at (the same reading as the test walker's)
  async function step(tip, g) {
    const el = g[0], opt = g[2] || null, lit = g[3] || null;
    const P = ":is(#rxt,#portal)";
    const has = (s) => tip.startsWith(s);
    const same = () => { const x = guide(); return Boolean(x) && x[1] === tip; };   // (the guide has not moved on meanwhile)
    const need = (key, what) => { const v = take(key); if (v === undefined) { if (auto) { state.stuck = `${what}: not in line ${line}`; say(`STUCK ${state.stuck}`); } return undefined; } return v; };
    if (opt && opt.ok && opt.done) {                                   // something to read, with "Got it"
      const read = el ? textOf(el) : opt.sel ? textOf(fq(opt.sel)) : "";
      await wait(readMs(read));
      const x = guide();
      if (x && x[1] === tip && x[2] && x[2].done) { x[2].done(); say(`read: ${tip}`); }
      return;
    }
    if (tip === "Press Next event") { await wait(1100 * pace); if (same()) { $("btn-next").click(); say("Next event"); } return; }
    if (has("Dana's turn: open") || has("Dana has news")) { await wait(1500 * pace); if (same()) { await press($("dana-chip")); say("opens Dana's phone"); } return; }
    if (has("Turn the stage")) { await wait(900 * pace); if (same()) { $("btn-turn").click(); say("turns the stage"); } return; }
    if (has("A simulated call")) { await wait(1200); return; }
    if (has("The pharmacist's turn: open the tablet") || (has("The pharmacist's turn") && el && el === $("rx-chip"))) { await wait(1500 * pace); if (same()) { await press($("rx-chip")); say("opens the tablet"); } return; }
    if (el && el === $("rx-open")) { await wait(readMs(textOf($("rxt")), 2200, 5000)); if (same()) { await press($("rx-open")); say("opens the pharmacy's page"); } return; }
    if (el && el.matches && el.matches("#portal tr[data-key]")) { await wait(2000 * pace); if (same()) { await press(el); say("opens the row"); } return; }
    if (!auto) return;                                                 // from here on: decisions, only with a line to play
    const seen = readMs(textOf(lit || el), 2200, 6000);
    if (tip === "Your choice") {
      const pick = need("choice", "Dana's choice card"); if (pick === undefined) return;
      await wait(readMs(textOf($("choice")), 2600, 6000)); await press(q(`#choice button[data-act='${pick}']`)); say(`choice ${pick}`); return;
    }
    if (tip.includes("YES")) { const pick = take("optin", "YES"); await wait(seen); await press(q(`.pop:not([hidden]) .suggest .${pick === "YES" ? "yes" : "stop"}`)); say(pick); return; }
    if (has("Answer the call")) {
      const pick = take("elena_answer", true);
      await wait((pick ? 2200 : 4200) * pace); await press(q(pick ? "#elena .accept" : "#elena .decline")); say(pick ? "Elena answers" : "Elena does not pick up"); return;
    }
    if (has("Elena's choice")) { const pick = need("elena_key", "Elena's keys"); if (pick === undefined) return; await wait(1600 * pace); await press(q(`#elena .pkey:nth-child(${pick})`)); say(`Elena presses ${pick}`); return; }
    if (has("Rosa's choice") || tip === "Read the text, then tap a reply") {
      const pick = need("rosa", "Rosa's reply"); if (pick === undefined) return;
      await wait(seen);
      if (pick === "silent") await press(q("#rosa-quick .silent"));
      else if (["1", "2", "3"].includes(pick)) await press(q(`#rosa-quick button:nth-child(${pick})`));
      else { $("rosa-text").value = pick; await wait(900); $("rosa-form").requestSubmit(); }
      say(`Rosa: ${pick}`); return;
    }
    if (has("Dana taps")) { await wait(1800 * pace); await press(fq(".tcard.refer .arranged")); say("Dana: help arranged"); return; }
    if (has("Dana calls the pharmacy")) { await wait(readMs(textOf(fq(".tcard.refer")), 2600, 6000)); await press(fq(".tcard.refer .place.rx")); say("Dana calls the pharmacy"); return; }
    if (has("Dana's choice: call 211")) { await wait(seen); await press(fq(".tcard.refer .place")); say("Dana taps 211"); return; }
    if (has("Dana arranges") || has("Dana calls her mom and arranges")) {
      await wait(readMs(textOf(fq(".tcard.refer")), 2600, 6000));
      if (take("place", false)) { await press(fq(".tcard.refer .place")); await wait(5200); }       // the simulated call ends by itself
      await press(await until(() => fq(".tcard.refer .arranged"), 8000)); say("Dana: help arranged"); return;
    }
    if (has("Dana's choice: call Mesa police")) {
      const pick = need("summary", "the summary card"); if (pick === undefined) return;
      await wait(readMs(textOf(fq(".tcard.summary")), 2600, 6000));
      if (pick === "police") { await press(fq(".tcard.summary .police")); await wait(5200); }
      else { const b = app().querySelectorAll(".tcard.summary .ubtns .btn"); await press(b[b.length - 1]); }
      say(`Dana: ${pick}`); return;
    }
    if (has("The pharmacist arranges help")) {
      const pick = take("rx_arrange", "ride");
      await wait(2200 * pace); await press(document.querySelectorAll(`${P} .rxstep .picks button`)[["ride", "loaner", "other"].indexOf(pick)]);
      await wait(1200 * pace); await press(q(`${P} .rxstep .go`)); say(`pharmacist arranged ${pick}`); return;
    }
    if (has("The pharmacist's choice")) { const pick = take("rx_police", "police"); await wait(2600 * pace); await press(document.querySelectorAll(`${P} .rxstep .acts2 button`)[pick === "police" ? 0 : 1]); say(`pharmacist: ${pick}`); return; }
    if (el && el === $("rx-approve")) { await wait(2000 * pace); await press($("rx-approve")); say("pharmacist approves the notes"); return; }
    if (has("The pharmacist calls")) {
      const pick = need("rx", "the pharmacist's log"); if (pick === undefined) return;
      await wait(2800 * pace);
      if (pick === "silent") await press(q(`${P} .logbox :is(button.silent,.silent-b)`));
      else await press(document.querySelectorAll(`${P} .logbox .acts button`)[["ok", "follow_up", "no_reach", "no_action"].indexOf(pick)]);
      say(`pharmacist logs ${pick}`); return;
    }
    if (has("Pick up")) { const pick = take("walter_pick", true); await wait((pick ? 2400 : 4200) * pace); await press(q(pick ? "#walter .pick" : "#walter .let")); say(pick ? "Walter picks up" : "Walter lets it ring"); return; }
    if (has("Rosa can call 211")) {
      await wait(seen);
      if (take("rosa_211", "close") === "call") { await press(q("#rosa .rcall")); await wait(5200); } else q("#rosa-pop .idstrip button").click();
      say("Rosa's 211 card"); return;
    }
    if (has("Walter's choice: press 9")) { const pick = take("walter_911", "9"); await wait(2600 * pace); await press(q(pick === "9" ? "#walter .ll-keys button.lit" : "#walter .let")); await wait(2600); say(`Walter: ${pick}`); return; }
    if (has("Press a lit key")) {
      const pick = take("walter_key", "1");
      await wait(3200 * pace);
      if (pick === "yes") await press(q("#walter .say")); else await press(document.querySelectorAll("#walter .ll-keys button.lit")[Number(pick) - 1]);
      say(`Walter presses ${pick}`); return;
    }
    if (has("Dana's turn")) {
      const pick = need("dana_phone", "Dana's phone"); if (pick === undefined) return;
      await wait(seen);
      const b = app().querySelectorAll(".ubtns .btn");
      if (pick === "ask") await press(b[0]); else if (pick === "reached") await press(b[1]); else if (pick === "next") $("btn-next").click();
      say(`Dana: ${pick}`); return;
    }
    state.stuck = `a step this mode does not know: ${tip}`; say(`STUCK ${state.stuck}`);
  }

  let started = !auto, running = false, last = "", since = 0, setupDone = false, panelKey = "";
  if (auto) {
    const begin = (e) => { if (started || (e.type === "keydown" && e.key !== " " && e.key !== "Enter")) return; if (e.type === "keydown") e.preventDefault(); started = true; };
    document.addEventListener("keydown", begin, true);
    document.addEventListener("pointerdown", (e) => { if (!started && !e.target.closest("button,a")) begin(e); }, true);
  }
  async function tick() {
    if (running || state.done || state.stuck) return;
    running = true;
    try {
      const now = performance.now();
      const cards = ["daycard", "scenecard"].some((id) => $(id).classList.contains("on"));
      const story = !$("story").hidden;
      const dlg = document.querySelector("dialog[open]");
      if (story) {
        since = 0; last = "";
        if (auto && started && $("story").classList.contains("pitch") && vis($("story-start"))) {
          const how = take("setup", "quick");
          await wait(400); await press($(how === "full" ? "story-start" : "story-skip")); say(`title card: ${how} setup`); await wait(2500);
        }
        return;
      }
      if (document.body.classList.contains("dana-first")) {
        if (auto && !setupDone) { setupDone = true; say("setup begins"); await setup(); say("setup done"); }
        return;
      }
      if (cards) { since = 0; last = ""; return; }
      if (dlg) {
        if (!auto) return;
        const key = `dlg:${dlg.id}:${textOf(dlg).length}`;
        if (key !== last) { last = key; since = now; return; }
        if (now - since < 7000 * pace) return;
        const final = dlg.id === "outcome" && $("outcome-go").dataset.final === "1";
        if (final || dlg.id === "slogan") { state.done = true; say("END (last screen)"); return; }
        if (dlg.id === "outcome") { const pick = take("outcome", "go"); await press($(pick === "go" ? "outcome-go" : "outcome-retry")); say(`ending card: ${pick}`); }
        else if (dlg.id === "closing") { await press($("closing-go")); say("closing: continue"); }
        last = ""; await wait(1600); return;
      }
      // Dana's moment: her phone is forward and the panel has a way on
      if (!$("aipanel").hidden && !$("ap-go").hidden && document.body.classList.contains("dana-focus")) {
        const key = `panel:${$("ap-title").textContent}:${$("ap-go-t").textContent}`;
        if (key !== panelKey) { panelKey = key; since = now; return; }
        const card = fq(".tcard.new") || fq(".tcard.urgent");
        if (now - since < readMs(`${$("ap-title").textContent} ${textOf(card)}`, 3200, 7500)) return;
        panelKey = ""; $("ap-go").click(); say(`Dana's moment over: ${$("ap-title").textContent}`); await wait(1500); return;
      }
      panelKey = "";
      const g = guide();
      if (!g || $("guide").hidden) { since = 0; last = ""; return; }
      const tip = g[1] || "";
      if (plan && plan.stop_at && `${tip} ${$("hint").textContent}`.includes(plan.stop_at)) { state.done = true; say("END (the line stops here)"); return; }
      if (tip !== last) { last = tip; since = now; return; }
      if (now - since < 700) return;                                    // it has settled
      await step(tip, g);
      last = ""; since = 0;
      await wait(1100);
    } catch (e) { state.stuck = String(e && e.message ? e.message : e); say(`STUCK ${state.stuck}`); }
    finally { running = false; }
  }
  // the yellow "DEMO" notes in Dana's app are for a visitor, not for the film
  const quiet = () => { const d = app(); if (d && d.head && !d.getElementById("video-quiet")) { const st = d.createElement("style"); st.id = "video-quiet"; st.textContent = ".demotip{display:none!important}"; d.head.append(st); } };
  setInterval(quiet, 500);
  setInterval(tick, 250);
  return state;
}
