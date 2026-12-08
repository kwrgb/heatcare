// HeatCare demo — the panels. Each function draws one thing from data it is given.
// Text from the API or a model is always set with textContent (through h), never as HTML.

export function h(tag, props = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === false || v == null) continue;
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid != null && kid !== false) node.append(kid);
  return node;
}
export const clear = (node) => node.replaceChildren();

const sim = (text = "simulated") => h("span", { class: "simtag" }, text);        // one quiet style for every honesty label
const sourceChip = (source) => h("span", { class: `chip src-${source === "live" ? "live" : "sample"}` },
  source === "live" ? "AI: live" : "AI: sample results");
const safety = (S) => h("p", { class: "safety" }, S.texts.safety_sentence);     // fixed sentence, never generated
const toBottom = (node) => { node.scrollTop = node.scrollHeight; };
const TIER = { A: ["a", "Needs extra care in heat"], B: ["", "Mentioned by CDC"], none: ["n", "Not listed"] };
const RANK = { A: 0, B: 1 };
const rank = (r) => (r.checked === false ? 3 : RANK[r.tier] ?? 2);
const cap = (name) => name.charAt(0).toUpperCase() + name.slice(1);
// The library ID stays out of sight (it is in the link's title); the reader sees the source.
const cdc = (r) => h("a", { href: r.cdc_url, target: "_blank", rel: "noopener", title: r.tag ? `${r.id} + ${r.tag}` : r.id }, "Source: CDC");
const tierA = (st) => st.names.filter((n) => st.explain.results[n].checked !== false && st.explain.results[n].tier === "A");

// -- Dana's caregiver app -----------------------------------------------------------------

function feed(screen) {
  let node = screen.querySelector(".feed");
  if (!node) { node = h("div", { class: "feed", style: "display:grid;gap:10px" }); screen.append(node); }
  return node;
}

export const dana = {
  welcome(screen) {
    clear(screen);
    screen.append(h("h3", {}, "HeatCare"), h("p", { class: "hint" }, "Heat check-ins for a parent who lives alone."));
  },

  permission(screen) {
    clear(screen);
    screen.append(
      h("h3", {}, "Set up heat check-ins for Mom"),
      h("p", { class: "hint" }, "HeatCare watches the forecast, looks at her medicines and checks in with her on dangerous days."),
      h("div", { class: "group" }, h("label", { class: "check" },
        h("input", { type: "checkbox", checked: true, disabled: true }), "I have my parent's permission to set this up.")),
      h("button", { class: "btn done", type: "button", disabled: true }, "Setup started"));
  },

  reading(screen, bottles) {
    clear(screen);
    screen.append(
      h("h3", {}, "Add Mom's medicines"),
      h("div", { class: "row" }, h("p", { class: "hint" }, "Six bottle photos"), sim("simulated photos")),
      h("div", { class: "thumbs" }, bottles.map((b) => h("img", { src: `assets/${b.file}`, alt: `Photo of ${b.file}` }))),
      h("p", { class: "hint", role: "status" }, "Reading the labels…"));
  },

  readings(screen, S, bottles, out) {
    clear(screen);
    const named = out.results.filter((r) => r.standard_name).length;
    screen.append(
      h("h3", {}, "Check each name"),
      h("div", { class: "row" }, sourceChip(out.source),
        h("p", { class: "hint" }, `${named} named · ${out.results.length - named} not read`)),
      // The refused bottle comes first: it is the one Dana has to act on.
      ...out.results.map((r, k) => [r, k]).sort((a, b) => Boolean(a[0].standard_name) - Boolean(b[0].standard_name))
        .map(([r, k]) => h("div", { class: `med enter${r.standard_name ? "" : " unread"}` },
        h("img", { src: `assets/${bottles[k].file}`, alt: "" }),
        h("div", {}, h("div", { class: "nm" }, r.standard_name || "Name not read"),
          h("div", { class: "rd" }, `Label reads: ${r.label_text || "…"}`)),
        h("span", { class: `chip ${r.standard_name ? "n" : ""}` }, r.standard_name ? "Read" : "You choose"),
        r.standard_name ? null : h("div", { class: "x" },
          "Part of the name is hidden. HeatCare does not guess a hidden name. Choose the medicine yourself."))),
      h("p", { class: "hint" }, "Nothing is used until you confirm it."),
      safety(S));
    screen.scrollTop = 0;
  },

  medicines(screen, S, st, out) {
    clear(screen);
    screen.append(
      h("h3", {}, "Mom's medicines"),
      h("div", { class: "row" }, sourceChip(out.source),
        h("p", { class: "hint" }, `${out.tier_a_count} need extra care in heat · ${out.matched_count - out.tier_a_count} more in the CDC guidance · ${st.names.length - out.matched_count} not listed`)),
      // Shown in order of care needed, so the medicine Dana chose by hand is not at the bottom.
      ...st.names.map((name, k) => [name, k]).sort((a, b) => rank(out.results[a[0]]) - rank(out.results[b[0]])).map(([name, k]) => {
        const r = out.results[name];
        const [cls, label] = r.checked === false ? ["n", "Not checked"] : TIER[r.tier] || TIER.none;
        const chosen = !st.meds[k].standard_name;
        return h("div", { class: "med enter" },
          h("img", { src: `assets/${S.bottles[k].file}`, alt: "" }),
          h("div", {}, h("div", { class: "nm" }, name),
            h("div", { class: "rd" }, chosen ? "Chosen by Dana: the label was partly hidden" : "Confirmed by Dana")),
          h("span", { class: `chip ${cls}` }, label),
          h("div", { class: `x${r.id !== "NONE" ? " q" : ""}` }, r.x),
          r.combo_note ? h("div", { class: "x" }, h("strong", {}, "With a diuretic: "), r.combo_note) : null,
          r.id !== "NONE" ? h("div", { class: "src" }, cdc(r)) : null);
      }),
      safety(S));
    screen.scrollTop = 0;
  },

  questions(screen, S) {
    clear(screen);
    screen.append(
      h("h3", {}, "About Mom"),
      h("div", { class: "group" }, S.situation_questions.map((q) =>
        h("div", { class: "qrow" }, h("span", {}, q.question), h("b", {}, q.answer)))),
      h("div", { class: "group" },
        h("div", { class: "qrow" }, h("span", {}, "Neighbor, relative or friend"), h("b", {}, "Elena, next door")),
        h("div", { class: "qrow" }, h("span", {}, "Shared with"), h("b", {}, S.pharmacy))),
      h("div", { class: "line ok" }, "Setup done. Rosa and Elena each replied YES to the opt-in text."));
    screen.scrollTop = 0;
  },

  home(screen, S, st) {
    let hero = screen.querySelector(".hero");
    if (!hero) {
      clear(screen);
      hero = h("div", { class: "hero" });
      screen.append(hero, feed(screen), safety(S));
    }
    const d = st.day;
    hero.dataset.l = d.heat_risk;
    const extra = st.explain ? `${st.explain.tier_a_count} of Mom's medicines need extra care` : "";
    hero.replaceChildren(
      h("div", { class: "hero-top" }, h("span", {}, `Mesa, AZ · ${d.day}`), h("span", { class: "lv" }, `Level ${d.heat_risk} · ${d.label}`)),
      h("div", { class: "hero-temp" }, `${d.high_f}°`),
      h("div", { class: "hero-sub" }, `Mom lives alone${extra ? ` · ${extra}` : ""} · forecast simulated`));
    screen.scrollTop = 0;
  },

  push(screen, st, text, title) {
    feed(screen).prepend(h("div", { class: "card push enter", "data-when": `${st.day.day} ${st.time}`, "data-title": title },
      h("div", { class: "t" }, `HeatCare · ${st.day.day} ${st.time}`, sim("simulated push")),
      h("strong", {}, title), h("div", {}, text),
      // Which medicines the count means: the names Dana confirmed, nothing generated.
      st.explain ? h("div", { class: "names" }, tierA(st).map((n) => h("span", { class: "chip a" }, cap(n)))) : null));
  },

  plan(screen, S, st, out, expired) {
    const old = screen.querySelector(".plan");
    if (old) old.remove();
    for (const p of screen.querySelectorAll(".card.push")) {          // an earlier alert shrinks to one line
      p.replaceWith(h("div", { class: "line" }, `${p.dataset.when} · ${p.dataset.title} sent`));
    }
    feed(screen).prepend(h("div", { class: `card plan enter${expired ? " expired" : ""}` },
      h("div", { class: "t" }, "Today's plan · Thu 06:00", sourceChip(out.source), expired ? h("span", { class: "chip n" }, expired) : null),
      h("strong", {}, out.push_text),
      h("ol", {}, out.actions.map((a) => h("li", {}, a))),
      h("div", { class: "basis" }, S.texts.plan_basis),
      // §7.2 item 11: which medicines need care and why, each with its source.
      h("div", { class: "t" }, "Why these medicines"),
      h("div", { class: "why" }, tierA(st).map((n) => h("div", {}, h("b", {}, cap(n)), " ", st.explain.results[n].x, " ", cdc(st.explain.results[n]))))));
    screen.scrollTop = 0;
  },

  line(screen, text, ok) {
    feed(screen).prepend(h("div", { class: `line enter${ok ? " ok" : ""}` }, text));
    screen.scrollTop = 0;
  },

  alert(screen, S, time, headline, onButton) {
    const button = (which, label) => h("button", { class: "btn", type: "button", "data-which": which,
      onclick: () => onButton(which) }, label);
    const card = h("div", { class: "card urgent enter", role: "alert" },
      h("div", { class: "t" }, `Urgent · Thu ${time}`, sim("simulated push")),
      h("strong", {}, headline || "Mom needs attention."),
      // §13: three buttons of equal weight, each at least 44 px tall.
      button("call", S.texts.alert_buttons.call), button("ask", S.texts.ask_button), button("reached", S.texts.alert_buttons.reached),
      h("div", { class: "statuses", style: "display:grid;gap:6px", "aria-live": "polite" }));
    feed(screen).prepend(card);
    screen.scrollTop = 0;
    return card;
  },

  closeAlert(card, which, text) {
    if (!card) return;
    for (const b of card.querySelectorAll("button")) {
      b.disabled = true;
      if (b.dataset.which === which) b.classList.add("done");
    }
    this.status(card, text, which === "reached");
  },

  status(card, text, done) {
    if (!card || !text) return;
    card.querySelector(".statuses").append(h("div", { class: `line enter${done ? " ok" : ""}` }, text));
    if (done) { card.classList.add("closed"); card.querySelector(".t").append(h("span", { class: "chip n" }, "Closed")); }
  },
};

// -- Rosa's text messages ---------------------------------------------------------------------

export const rosa = {
  stamp(thread, text) { thread.append(h("div", { class: "stamp" }, text)); toBottom(thread); },
  incoming(thread, text) { if (text) thread.append(h("div", { class: "bub enter" }, text)); toBottom(thread); },
  reply(thread, text) {
    thread.append(h("div", { class: "bub me enter" }, text), h("div", { class: "deliv" }, "Delivered"));
    toBottom(thread);
  },
  note(thread, text) { thread.append(h("div", { class: "stamp" }, text)); toBottom(thread); },
};

// -- Elena's phone ------------------------------------------------------------------------------

const head = (initial, name, sub, state) => h("div", { class: "call-h" },
  h("span", { class: "dot" }, initial), h("div", {}, name, h("small", {}, sub)), h("span", { class: "state" }, state));

export const elena = {
  idle(card) {
    card.className = "callcard";
    card.replaceChildren(head("E", "Elena's phone", "No app. Calls and texts only.", "idle"),
      h("p", { class: "idle" }, "Elena hears from HeatCare only if she agrees, and only when Rosa may need someone at the door."));
  },
  standby(card) {
    card.className = "callcard";
    card.replaceChildren(head("E", "Elena's phone", "Agreed on Monday to be Rosa's local contact", "opted in"),
      h("p", { class: "idle" }, "HeatCare calls Elena only when Rosa may need someone at the door."));
  },
  optIn(card, text) {
    card.replaceChildren(head("E", "Elena's phone", "Text from HeatCare · Mon 9:02 AM", "text"),
      h("div", { class: "sms enter" }, text), h("div", { class: "sms me enter" }, "YES"));
  },
  call(card, time, script, keys) {
    card.className = "callcard ring";
    card.replaceChildren(head("H", "HeatCare", `Automated call · Thu ${time}`, "ringing"),
      h("div", { class: "wave", "aria-hidden": "true" }, Array.from({ length: 14 }, () => h("i"))),
      h("p", { class: "caption enter" }, script),
      h("div", { class: "keys" }, keys.map(([k, label]) => h("div", { class: "key", "data-key": k }, k, h("small", {}, label)))));
  },
  press(card, key, after) {
    card.className = "callcard";
    card.querySelector(".state").textContent = `pressed ${key}`;
    const wave = card.querySelector(".wave");
    if (wave) wave.remove();
    const node = card.querySelector(`[data-key="${key}"]`);
    if (node) node.classList.add("pressed");
    if (after) card.append(h("p", { class: "caption them enter" }, after));
  },
};

// -- Walter's landline ----------------------------------------------------------------------------

export const walter = {
  idle(card) {
    card.className = "callcard land";
    card.replaceChildren(head("W", "Walter's landline", "Enrolled at the pharmacy counter", "idle"),
      h("p", { class: "idle" }, "Walter confirms for himself by answering a call and pressing 1."),
      h("div", { class: "log", style: "display:grid;gap:6px" }));
  },
  ringing(card, time, script) {
    card.className = "callcard land ring";
    card.querySelector(".state").textContent = "ringing";
    const idle = card.querySelector(".idle");
    if (idle) idle.remove();
    const old = card.querySelector(".caption");
    if (old) old.remove();
    card.querySelector(".log").before(h("div", { class: "wave", "aria-hidden": "true" }, Array.from({ length: 14 }, () => h("i"))),
      h("p", { class: "caption enter" }, script));
  },
  _end(card, state, pill, text) {
    card.className = "callcard land";
    card.querySelector(".state").textContent = state;
    const wave = card.querySelector(".wave");
    if (wave) wave.remove();
    card.querySelector(".log").append(h("div", { class: "row enter" }, h("span", { class: `pill ${pill}` }, text)));
  },
  noAnswer(card, time, second) {
    this._end(card, "no answer", "warn", `${time} · call, no answer`);
    if (second) card.querySelector(".log").append(h("div", { class: "row enter" },
      h("span", { class: "pill crit" }, "Needs a person · nobody on file to ask"),
      h("span", { class: "sub" }, "His pharmacy sees this.")));
  },
  pressed(card, time) { this._end(card, "pressed 1", "ok", `✓ ${time} · Walter pressed 1. He's OK.`); },
  expired(card) {
    card.querySelector(".state").textContent = "closed";
    card.querySelector(".log").append(h("div", { class: "row enter" },
      h("span", { class: "pill warn" }, "Sun 06:00 · episode closed as Unresolved, kept in history")));
  },
};

// -- pharmacy view ------------------------------------------------------------------------------------

const STATUS = { confirmed: "✓ Confirmed OK", no_response: "○ No response", needs_help: "! Needs help" };
const BY = { self: "self", family: "family", local_contact: "local contact", pharmacist: "pharmacist" };

export const pharmacy = {
  render(node, r) {
    const pct = (n) => `width:${(n / r.enrolled) * 100}%`;
    const row = (p) => h("div", { class: "rx-row" },
      h("strong", {}, p.name),
      h("span", {}, h("span", { class: `st ${p.status}` }, STATUS[p.status]),
        p.confirmed_by ? h("div", { class: "rx-note" }, `by ${BY[p.confirmed_by] || p.confirmed_by}`) : null),
      h("div", { class: "tl" }, p.timeline.join(" · ")));
    const open = r.rows.filter((p) => p.status !== "confirmed");
    const closed = r.rows.filter((p) => p.status === "confirmed");
    node.replaceChildren(
      h("div", { class: "win-bar" }, h("i"), h("i"), h("i"), h("span", { class: "url" }, "portal.heatcare.example / check-ins"),
        h("span", { class: "simtag" }, "simulated")),
      h("div", { class: "rx" },
        h("nav", {}, h("b", {}, r.pharmacy), h("span", { "aria-current": "page" }, "Heat check-ins"), h("span", {}, "History"), h("span", {}, "Enrollment")),
        h("div", { class: "rx-main" },
          h("div", {}, h("h2", {}, `Heat check-ins · ${r.as_of}`), h("p", { class: "rx-note" }, r.note)),
          h("div", { class: "kpis" },
            h("div", { class: "kpi" }, h("b", {}, r.enrolled), h("span", {}, "Enrolled")),
            h("div", { class: "kpi" }, h("b", {}, r.confirmed), h("span", {}, "✓ Confirmed")),
            h("div", { class: "kpi" }, h("b", {}, r.no_response), h("span", {}, "○ No response")),
            h("div", { class: "kpi" }, h("b", {}, r.needs_help), h("span", {}, "! Needs help"))),
          h("div", { class: "pbar", role: "img", "aria-label": `${r.confirmed} confirmed, ${r.no_response} no response, ${r.needs_help} needs help` },
            h("i", { class: "c", style: pct(r.confirmed) }), h("i", { class: "n", style: pct(r.no_response) }), h("i", { class: "h", style: pct(r.needs_help) })),
          h("p", {}, h("strong", {}, "Confirmed by: "),
            `self ${r.confirmed_by.self} · family ${r.confirmed_by.family} · local contact ${r.confirmed_by.local_contact}`),
          h("h3", { style: "font:600 15px/1.2 inherit" }, `Not confirmed (${open.length})`),
          open.map(row),
          h("h3", { style: "font:600 15px/1.2 inherit" }, `Confirmed (${r.confirmed})`),
          closed.map(row),
          h("p", { class: "rx-note" }, `${r.confirmed - closed.length} more confirmed people are not listed here.`))));
  },
};
