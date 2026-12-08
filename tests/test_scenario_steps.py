"""
tests/test_scenario_steps.py — The scenario through the API (PLAN-M3 §3, PLAN-M4):
GET /api/scenario, POST /api/escalation/step, POST /api/pharmacy/roster, the 13
steps of the default path, the P1 branches and the counts-by-branch table (§11).
No test makes a live call.
"""

import pytest

from escalation import templates
from escalation.privacy import privacy_check
from scenario import data
from tests.test_plan import SCENARIO as PLAN_BODY

DAY = "2026-07-09T"
SIX = ["furosemide", "lisinopril", "quetiapine", "metformin", "atorvastatin", "sertraline"]


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def scenario(client):
    return client.get("/api/scenario").json()


def send(client, episode, name, at, payload=None, event_id=None):
    response = client.post("/api/escalation/step", json={"episode": episode, "event": {
        "id": event_id or f"{name}-{at}", "name": name, "time": DAY + at, "payload": payload or {}}})
    assert response.status_code == 200, response.text
    body = response.json()
    return body["episode"], body["actions"]


def names(actions):
    return [a["name"] for a in actions]


def text_of(actions, name):
    return next(a["text"] for a in actions if a["name"] == name)


def rosa_default(client, scenario, reply="2"):
    ep, _ = send(client, scenario["episodes"]["rosa"], "checkin_due", "10:00:00")
    ep, _ = send(client, ep, "elder_reply", "10:07:00", {"reply": reply})
    ep, _ = send(client, ep, "primary_tap_ask", "10:09:00")
    ep, _ = send(client, ep, "local_key", "10:09:30", {"key": "1"})
    ep, _ = send(client, ep, "callback_key", "10:29:00", {"key": "1"})
    return ep


def walter_default(client, scenario):
    ep, _ = send(client, scenario["episodes"]["walter"], "checkin_due", "10:00:00")
    ep, _ = send(client, ep, "retry_due", "12:00:00")
    ep, _ = send(client, ep, "elder_call_unanswered", "12:01:00")
    return ep


def roster(client, rosa, walter):
    response = client.post("/api/pharmacy/roster", json={"rosa": rosa, "walter": walter})
    assert response.status_code == 200, response.text
    return response.json()


# -- GET /api/scenario -----------------------------------------------------------------

def test_scenario_people_present(scenario):
    assert {"dana", "rosa", "elena", "walter"} <= set(scenario["people"])
    assert scenario["name"] == "Mesa · July heat wave"


def test_scenario_forecast_seven_days(scenario):
    assert [d["day"] for d in scenario["forecast"]] == ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    assert [d["heat_risk"] for d in scenario["forecast"]] == [1, 2, 2, 4, 2, 2, 1]
    assert [d["high_f"] for d in scenario["forecast"]] == [104, 108, 110, 116, 109, 107, 104]
    assert scenario["forecast"][3]["label"] == "Extreme"         # the number is always shown with the word


def test_scenario_medicines_six(scenario):
    assert [b["file"] for b in scenario["bottles"]] == [f"photos/rosa-{n}.jpg" for n in (
        "lasix", "lisinopril", "quetiapine", "metformin", "atorvastatin", "sertraline")]
    mom = [p["file"] for p in scenario["photos"] if p.get("mom")]
    assert mom == [b["file"] for b in scenario["bottles"]] and len(scenario["photos"]) == 12
    assert {p["skip"] for p in scenario["photos"] if p.get("skip")} == set(scenario["texts"]["picker"]["skip"])
    hidden = scenario["bottles"][5]
    assert hidden["expected_name"] is None and hidden["picked_by_caregiver"] == "sertraline"


def test_scenario_thirteen_steps(scenario):
    assert [s["n"] for s in scenario["steps"]] == list(range(1, 14))
    assert {s["n"]: s.get("ai") for s in scenario["steps"] if s.get("ai")} == \
        {2: "recognize", 3: "explain", 6: "plan"}


def test_scenario_texts_come_from_the_templates(scenario):
    rosa = scenario["episodes"]["rosa"]
    assert scenario["texts"]["elder_opt_in"] == templates.render("elder_opt_in", rosa)
    assert scenario["texts"]["ask_button"] == "Ask Elena to check on her"
    assert scenario["texts"]["safety_sentence"] == \
        "Don't stop or change any medicine without talking to her doctor or pharmacist."


def test_scenario_holds_no_generated_or_live_content(scenario, make_client):
    # The scenario endpoint makes no model call.
    from tests.conftest import FakeProvider
    provider = FakeProvider()
    make_client(provider).get("/api/scenario")
    assert provider.calls == 0 and provider.explain_calls == [] and provider.plan_calls == []


def test_scenario_bottle_images_are_served(client, scenario):
    for photo in scenario["photos"]:
        for path in (photo["file"], photo["file"].replace("photos/", "photos/thumbs/")):
            response = client.get(f"/assets/{path}")
            assert response.status_code == 200 and response.headers["content-type"] == "image/jpeg"


def test_level_2_alert_follows_the_threshold_rule(scenario):
    # §10.1: Level 2 alerts only with a tier A medicine, no working AC, or living alone.
    assert scenario["forecast"][1]["heat_risk"] == 2 and scenario["texts"]["level2_alert_applies"] is True


def test_level_2_alert_names_the_medicine_count_the_program_computes(client, scenario):
    # PRD §7.2 item 10: the first alert says how many medicines need extra care.
    # The sentence is fixed text, so its number must equal the tier A count for the scenario's medicines.
    names = [b["expected_name"] or b["picked_by_caregiver"] for b in scenario["bottles"]]
    out = client.post("/api/explain", json={"medicines": names}).json()
    assert out["tier_a_count"] == 3
    assert f"{out['tier_a_count']} of Mom's medicines need extra care" in scenario["texts"]["level2_alert"]
    assert "Level 2 today" in scenario["texts"]["level2_alert"]


def test_scenario_carries_the_fixed_texts_the_page_shows(scenario):
    # The page holds no sentence of its own for these: intro, plan basis, the global honesty note.
    for key in ("intro", "plan_basis", "simulated_note"):
        assert isinstance(scenario["texts"][key], str) and scenario["texts"][key].strip()
    assert "simulated" in scenario["texts"]["simulated_note"].lower()
    for medicine in data.initial_episode("rosa")["medicines_on_file"]:
        assert medicine not in scenario["texts"]["intro"].lower()


# -- §8.5 wording (the Dec 2 pronoun fix) -------------------------------------------------

def test_templates_use_the_right_pronoun_forms(scenario):
    rosa = scenario["episodes"]["rosa"]
    assert templates.render("elder_opt_in", rosa).endswith(
        "we may tell Elena and ask her to knock. Reply YES to join.")
    assert templates.render("local_callback", rosa) == (
        "This is HeatCare, calling back about Rosa. Press 1 if you saw her and she's OK. "
        "Press 2 if she needs help. Press 3 if no one answered the door.")
    assert templates.render("caregiver_agreed", rosa, time="10:29") == \
        "Elena is going over. We'll call her back at 10:29."
    assert templates.render("caregiver_saw_ok", rosa, time="10:29") == "✓ Elena saw Mom at 10:29. She's OK."
    assert templates.render("caregiver_needs_help", rosa) == \
        "Elena says Mom needs help. Call her now. If it's an emergency, call 911."


def test_templates_pronoun_forms_for_a_man_and_an_unknown_contact():
    names = {"elder": "Walter", "primary": "Sam", "contact": "Alex", "pronoun": "he", "possessive": "his"}
    episode = {"names": names}
    assert templates.render("caregiver_ask_button", episode) == "Ask Alex to check on him"
    assert templates.render("caregiver_agreed", episode, time="10:29") == \
        "Alex is going over. We'll call them back at 10:29."
    assert "saw him and he's OK" in templates.render("local_callback", episode)


# -- POST /api/escalation/step ---------------------------------------------------------------

def test_step_route_duplicate_event(client, scenario):
    ep, first = send(client, scenario["episodes"]["rosa"], "checkin_due", "10:00:00", event_id="same")
    again, second = send(client, ep, "checkin_due", "10:00:00", event_id="same")
    assert names(first) == ["send_checkin"] and second == [] and again["state"] == ep["state"]


@pytest.mark.parametrize("change", [
    {"state": "SOMETHING_ELSE"}, {"names": None}, {"timeline": "drop"},
])
def test_step_route_bad_episode(client, scenario, change):
    episode = {**scenario["episodes"]["rosa"], **change}
    if change.get("timeline") == "drop":
        del episode["timeline"]
    response = client.post("/api/escalation/step", json={"episode": episode, "event": {
        "id": "e", "name": "checkin_due", "time": DAY + "10:00:00"}})
    assert response.status_code == 422


@pytest.mark.parametrize("event", [
    {"name": "checkin_due", "time": DAY + "10:00:00"},
    {"id": "", "name": "checkin_due", "time": DAY + "10:00:00"},
    {"id": "e", "name": "checkin_due", "time": "ten o'clock"},
    {"id": "e", "name": "checkin_due", "time": DAY + "10:00:00", "payload": "2"},
])
def test_step_route_bad_event(client, scenario, event):
    response = client.post("/api/escalation/step",
                           json={"episode": scenario["episodes"]["rosa"], "event": event})
    assert response.status_code == 422


def test_step_route_does_not_keep_state_between_calls(client, scenario):
    fresh = scenario["episodes"]["rosa"]
    send(client, fresh, "checkin_due", "10:00:00")
    ep, actions = send(client, fresh, "checkin_due", "10:00:00")      # the same fresh episode again
    assert ep["state"] == "AWAITING_ELDER" and names(actions) == ["send_checkin"]


def test_every_message_to_the_local_contact_passes_the_privacy_check(client, scenario):
    ep = scenario["episodes"]["rosa"]
    sent = []
    for name, at, payload in [("checkin_due", "10:00:00", {}), ("elder_reply", "10:07:00", {"reply": "2"}),
                              ("primary_tap_ask", "10:09:00", {}), ("local_key", "10:09:30", {"key": "1"}),
                              ("callback_key", "10:29:00", {"key": "1"})]:
        ep, actions = send(client, ep, name, at, payload)
        sent += [a["text"] for a in actions if a["recipient"] == "local_contact" and a["text"]]
    assert len(sent) >= 3
    for text in sent:
        assert privacy_check(text, "Rosa", "Elena", ep["medicines_on_file"])
        assert "furosemide" not in text.lower() and "pharmacy" not in text.lower()


# -- the 13 steps, default path (§11.1) ---------------------------------------------------------

def test_step02_recognize_five_named_one_refused(client, scenario):
    files = [("files", (b["file"], client.get(f"/assets/{b['file']}").content, "image/png"))
             for b in scenario["bottles"]]
    body = client.post("/api/recognize", files=files).json()
    got = [r["standard_name"] for r in body["results"]]
    assert got == ["furosemide", "lisinopril", "quetiapine", "metformin", "atorvastatin", None]
    assert body["results"][5]["unreadable"] is True                       # AC2: never completed


def test_step03_explain_six_medicines(client):
    body = client.post("/api/explain", json={"medicines": SIX}).json()
    assert body["tier_a_count"] == 3 and body["matched_count"] == 4
    assert body["results"]["lisinopril"]["tag"] == "CDC-COMBO"            # AC5
    assert all(r["cdc_url"] for r in body["results"].values() if r["id"] != "NONE")    # AC4


def test_step06_plan_level3(client):
    body = client.post("/api/plan", json=PLAN_BODY).json()
    assert len(body["actions"]) == 3 and body["tier_a_count"] == 3 and body["source"] == "sample"


def test_step07_checkin_rosa_and_first_call_to_walter(client, scenario):
    rosa, actions = send(client, scenario["episodes"]["rosa"], "checkin_due", "10:00:00")
    assert rosa["state"] == "AWAITING_ELDER"
    assert text_of(actions, "send_checkin").startswith("Hi Rosa, it's very hot today. Reply 1")
    walter, actions = send(client, scenario["episodes"]["walter"], "checkin_due", "10:00:00")
    assert walter["state"] == "AWAITING_ELDER"
    assert text_of(actions, "send_checkin").startswith("This is HeatCare, calling for Walter.")   # a call, not a text


def test_step08_rosa_reply_2(client, scenario):
    ep, _ = send(client, scenario["episodes"]["rosa"], "checkin_due", "10:00:00")
    ep, actions = send(client, ep, "elder_reply", "10:07:00", {"reply": "2"})
    assert (ep["state"], ep["reason"]) == ("PRIMARY_ALERTED", "ac")
    assert text_of(actions, "auto_reply_211").endswith("For a free ride to a cooling center, call 211.")
    assert text_of(actions, "urgent_alert_primary") == "Mom replied 2: her AC isn't working."


def test_step09_dana_asks_elena_and_elena_presses_1(client, scenario):
    ep, _ = send(client, scenario["episodes"]["rosa"], "checkin_due", "10:00:00")
    ep, _ = send(client, ep, "elder_reply", "10:07:00", {"reply": "2"})
    ep, actions = send(client, ep, "primary_tap_ask", "10:09:00")
    assert ep["state"] == "BACKUP_CALLING"
    assert text_of(actions, "call_local_contact_ask") == (
        "This is HeatCare, calling for Elena. Dana asked us to call you about Rosa. It's very hot in Mesa "
        "today and she says her air conditioning isn't working. Can you knock on her door in the next few "
        "minutes? Press 1 if you can go now. Press 2 if you can't.")
    ep, actions = send(client, ep, "local_key", "10:09:30", {"key": "1"})
    assert ep["state"] == "BACKUP_CHECKING"
    assert text_of(actions, "tell_primary_agreed") == "Elena is going over. We'll call her back at 10:29."   # AC11
    callback = next(a for a in actions if a["name"] == "schedule_callback")
    assert callback["schedule_in_minutes"] == 20


def test_step10_elena_callback_1(client, scenario):
    ep = scenario["episodes"]["rosa"]
    actions = []
    for name, at, payload in [("checkin_due", "10:00:00", {}), ("elder_reply", "10:07:00", {"reply": "2"}),
                              ("primary_tap_ask", "10:09:00", {}), ("local_key", "10:09:30", {"key": "1"}),
                              ("callback_key", "10:29:00", {"key": "1"})]:
        ep, actions = send(client, ep, name, at, payload)
    assert (ep["state"], ep["closed_by"]) == ("CONFIRMED", "local_contact")
    assert text_of(actions, "tell_primary_saw_ok") == "✓ Elena saw Mom at 10:29. She's OK."


def test_step11_walter_second_call_no_answer(client, scenario):
    ep, _ = send(client, scenario["episodes"]["walter"], "checkin_due", "10:00:00")
    ep, actions = send(client, ep, "retry_due", "12:00:00")
    assert ep["state"] == "AWAITING_ELDER" and names(actions) == ["call_elder"]        # row 8a
    ep, actions = send(client, ep, "elder_call_unanswered", "12:01:00")
    assert ep["state"] == "NEEDS_PERSON"                                              # row 10
    assert not any(a["recipient"] == "local_contact" for a in actions)                # AC13: nobody to call


def test_step12_pharmacy_counts_default(client, scenario):
    view = roster(client, rosa_default(client, scenario), walter_default(client, scenario))
    assert (view["enrolled"], view["confirmed"], view["no_response"], view["needs_help"]) == (40, 35, 4, 1)   # AC8
    assert view["confirmed_by"] == {"self": 26, "family": 7, "local_contact": 2}


def test_step12_timelines_match_the_spec(client, scenario):
    view = roster(client, rosa_default(client, scenario), walter_default(client, scenario))
    rows = {r["name"]: r["timeline"] for r in view["rows"]}
    assert rows["Rosa"] == ["10:00 text", "10:07 replied 2", "10:07 auto-reply 211", "10:07 family notified",
                            "10:09 local contact asked", "10:29 local contact saw her"]
    assert rows["Walter Brandt"] == ["10:00 call — no answer", "12:00 call — no answer",
                                 "no family or local contact on file"]
    assert rows["Gloria T."][-1] == "no family on file"


def test_step13_heatrisk_below_3_expires_walter(client, scenario):
    ep, actions = send(client, walter_default(client, scenario), "heatrisk_below_3", "06:00:00")
    assert ep["state"] == "EXPIRED" and "expire_episode" in names(actions)             # row 28
    done, actions = send(client, rosa_default(client, scenario), "heatrisk_below_3", "06:00:00")
    assert done["state"] == "CONFIRMED" and actions == []                               # a closed episode stays closed


# -- P1 branches (§11.2) ----------------------------------------------------------------------------

def test_branch_rosa_reply_1(client, scenario):
    ep, _ = send(client, scenario["episodes"]["rosa"], "checkin_due", "10:00:00")
    ep, actions = send(client, ep, "elder_reply", "10:07:00", {"reply": "1"})
    assert (ep["state"], ep["closed_by"]) == ("CONFIRMED", "self")
    assert not any(a["name"] == "urgent_alert_primary" for a in actions)


def test_branch_rosa_reply_3(client, scenario):
    ep, _ = send(client, scenario["episodes"]["rosa"], "checkin_due", "10:00:00")
    ep, actions = send(client, ep, "elder_reply", "10:07:00", {"reply": "3"})
    assert (ep["state"], ep["reason"]) == ("PRIMARY_ALERTED", "help")
    assert text_of(actions, "auto_reply_911") == "If this is an emergency, call 911 now. We're letting Dana know."
    assert text_of(actions, "urgent_alert_primary") == "Mom replied 3: she needs help."


def test_branch_rosa_reply_unclear_shows_the_exact_message(client, scenario):
    ep, _ = send(client, scenario["episodes"]["rosa"], "checkin_due", "10:00:00")
    ep, actions = send(client, ep, "elder_reply", "10:07:00", {"reply": "hot here"})
    assert (ep["state"], ep["reason"]) == ("PRIMARY_ALERTED", "unclear")               # AC6
    assert text_of(actions, "urgent_alert_primary").endswith('"hot here"')


def test_branch_rosa_no_reply(client, scenario):
    ep, _ = send(client, scenario["episodes"]["rosa"], "checkin_due", "10:00:00")
    ep, actions = send(client, ep, "retry_due", "12:00:00")
    assert (ep["state"], ep["reason"]) == ("PRIMARY_ALERTED", "no_reply")
    assert "call_elder" in names(actions)
    assert text_of(actions, "urgent_alert_primary") == "Mom hasn't answered today's check-in or our call."


def test_branch_dana_tap_reached(client, scenario):
    ep, _ = send(client, scenario["episodes"]["rosa"], "checkin_due", "10:00:00")
    ep, _ = send(client, ep, "elder_reply", "10:07:00", {"reply": "2"})
    ep, _ = send(client, ep, "primary_tap_reached", "10:09:00")
    assert (ep["state"], ep["closed_by"]) == ("CONFIRMED", "family")


def test_branch_walter_answers_1(client, scenario):
    ep, _ = send(client, scenario["episodes"]["walter"], "checkin_due", "10:00:00")
    ep, _ = send(client, ep, "elder_reply", "10:01:00", {"reply": "1"})
    assert (ep["state"], ep["closed_by"]) == ("CONFIRMED", "self")


# -- counts by branch (§11.4, AC16) ------------------------------------------------------------------

def _rosa(client, scenario, events):
    ep = scenario["episodes"]["rosa"]
    for name, at, payload in events:
        ep, _ = send(client, ep, name, at, payload)
    return ep


START = [("checkin_due", "10:00:00", {})]
ASK = [("primary_tap_ask", "10:09:00", {}), ("local_key", "10:09:30", {"key": "1"})]
BRANCHES = {
    "default": (START + [("elder_reply", "10:07:00", {"reply": "2"})] + ASK + [("callback_key", "10:29:00", {"key": "1"})],
                False, (35, 4, 1), (26, 7, 2)),
    "reply 3": (START + [("elder_reply", "10:07:00", {"reply": "3"})] + ASK + [("callback_key", "10:29:00", {"key": "1"})],
                False, (35, 4, 1), (26, 7, 2)),
    "unclear": (START + [("elder_reply", "10:07:00", {"reply": "what"})] + ASK + [("callback_key", "10:29:00", {"key": "1"})],
                False, (35, 4, 1), (26, 7, 2)),
    "I reached her": (START + [("elder_reply", "10:07:00", {"reply": "2"}), ("primary_tap_reached", "10:09:00", {})],
                      False, (35, 4, 1), (26, 8, 1)),
    "reply 1": (START + [("elder_reply", "10:07:00", {"reply": "1"})], False, (35, 4, 1), (27, 7, 1)),
    "no answer at the door": (START + [("elder_reply", "10:07:00", {"reply": "2"})] + ASK + [("callback_key", "10:29:00", {"key": "3"})],
                              False, (34, 4, 2), (26, 7, 1)),
    "Rosa needs help": (START + [("elder_reply", "10:07:00", {"reply": "2"})] + ASK + [("callback_key", "10:29:00", {"key": "2"})],
                        False, (34, 4, 2), (26, 7, 1)),
    "no reply, no action": (START + [("retry_due", "12:00:00", {})], False, (34, 5, 1), (26, 7, 1)),
    "Walter presses 1": (START + [("elder_reply", "10:07:00", {"reply": "2"})] + ASK + [("callback_key", "10:29:00", {"key": "1"})],
                         True, (36, 3, 1), (27, 7, 2)),
}


@pytest.mark.parametrize("branch", list(BRANCHES))
def test_counts_by_branch_match_the_table(client, scenario, branch):
    events, walter_answers, counts, by = BRANCHES[branch]
    rosa = _rosa(client, scenario, events)
    if walter_answers:
        walter, _ = send(client, scenario["episodes"]["walter"], "checkin_due", "10:00:00")
        walter, _ = send(client, walter, "elder_reply", "10:01:00", {"reply": "1"})
    else:
        walter = walter_default(client, scenario)
    view = roster(client, rosa, walter)
    assert (view["confirmed"], view["no_response"], view["needs_help"]) == counts
    assert (view["confirmed_by"]["self"], view["confirmed_by"]["family"], view["confirmed_by"]["local_contact"]) == by
    assert view["confirmed"] + view["no_response"] + view["needs_help"] == view["enrolled"] == 40


def test_pharmacy_view_shows_no_medicine_and_no_task(client, scenario):
    view = roster(client, rosa_default(client, scenario), walter_default(client, scenario))
    flat = str(view).lower()
    for word in ["furosemide", "lasix", "lisinopril", "quetiapine", "metformin", "atorvastatin", "sertraline",
                 "diuretic", "assigned", "task"]:
        if word in ("assigned", "task"):
            assert word not in flat.replace("no assigned tasks", "")
        else:
            assert word not in flat, word


def test_pharmacy_view_lists_exceptions_first(client, scenario):
    rows = roster(client, rosa_default(client, scenario), walter_default(client, scenario))["rows"]
    statuses = [r["status"] for r in rows]
    assert statuses == sorted(statuses, key=["needs_help", "no_response", "confirmed"].index)


def test_pharmacy_view_never_copies_an_unclear_reply(client, scenario):
    rosa = _rosa(client, scenario, START + [("elder_reply", "10:07:00", {"reply": "my water pills ran out"})])
    row = next(r for r in roster(client, rosa, walter_default(client, scenario))["rows"] if r["name"] == "Rosa")
    assert "10:07 unclear reply" in row["timeline"] and "water pills" not in str(row)


# -- acceptance checks across the path -----------------------------------------------------------------

def test_ac12_no_timeout_or_unanswered_call_ends_in_confirmed(client, scenario):
    for events in ([("retry_due", "12:00:00", {}), ("primary_timeout", "12:30:00", {}),
                    ("local_no_pickup", "12:31:00", {}), ("local_no_pickup", "12:41:00", {}),
                    ("day_ends", "20:00:00", {})],
                   [("elder_reply", "10:07:00", {"reply": "2"}), ("primary_timeout", "10:37:00", {}),
                    ("local_key", "10:38:00", {"key": "9"}), ("window_closes", "20:00:00", {})]):
        ep = _rosa(client, scenario, START + events)
        assert ep["state"] != "CONFIRMED"


def test_ac15_every_action_is_in_the_timeline_in_order(client, scenario):
    ep = scenario["episodes"]["rosa"]
    seen = []
    for name, at, payload in START + [("elder_reply", "10:07:00", {"reply": "2"})] + ASK:
        ep, actions = send(client, ep, name, at, payload)
        seen += names(actions)
    logged = [item["name"] for item in ep["timeline"] if item["type"] == "action"]
    assert logged == seen
    times = [item["time"] for item in ep["timeline"]]
    assert times == sorted(times)


def test_the_lines_beside_what_dana_receives_come_from_the_server(client):
    """The stage shows one line beside a new heat alert or plan, with a button; the browser writes none of it."""
    texts = client.get("/api/scenario").json()["texts"]
    assert texts["plan_from"] == "Written from her medicines"
    assert set(texts["news_tip"]) == {"push", "plan", "prep", "ok"}
    assert all(texts["news_tip"].values())
