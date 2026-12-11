"""
The interactive demo's shared session (PLAN-Interactive, slice B).

The session holds the clock and delivers what the engine decides; it must never
decide escalation itself or write a message of its own. These tests play the
default path and the branches through the HTTP API, on the sample provider.
"""

import re

import pytest

from escalation import templates
from scenario import data


@pytest.fixture
def client(make_client):
    return make_client()


def act(client, actor, action, expect=200, **payload):
    response = client.post("/api/demo/act", json={"actor": actor, "action": action, "payload": payload})
    assert response.status_code == expect, response.text
    return response.json()


def clock(client, expect=200, **body):
    response = client.post("/api/demo/clock", json=body)
    assert response.status_code == expect, response.text
    return response.json()


def texts(state, who, kind=None):
    return [i["text"] for i in state["feeds"][who] if kind is None or i["kind"] == kind]


@pytest.fixture
def at_alert(client, request):
    """Default setup, Thursday 10:07, Rosa has replied 2 and Dana is alerted. Elena has a key (the default) unless
    the test is marked no_key: without one, "no one answered the door" (key 3) is one of her answers."""
    act(client, "demo", "quick_setup", **({"key": False} if request.node.get_closest_marker("no_key") else {}))
    clock(client, to="Thu 10:07")
    return act(client, "rosa", "reply", text="2")


# -- setup (§7.1) ---------------------------------------------------------------------------------

def test_setup_step_by_step_reads_the_bottles_and_waits_for_both_opt_ins(client):
    act(client, "dana", "demo_bottles", expect=409)                      # permission comes first
    act(client, "dana", "permission")
    state = act(client, "dana", "demo_bottles")
    medicines = state["setup"]["medicines"]
    assert len(medicines) == 6 and state["setup"]["recognize_source"] == "sample"
    refused = [m for m in medicines if not m["standard_name"]]
    assert len(refused) == 1 and refused[0]["file"] == "photos/rosa-sertraline.jpg"     # the hidden name is never completed
    act(client, "dana", "finish_setup", expect=409)                       # nothing is used until Dana confirms
    act(client, "dana", "confirm_medicines", expect=400, names=["furosemide"])
    names = [m["standard_name"] or "sertraline" for m in medicines]
    state = act(client, "dana", "confirm_medicines", names=names)
    assert state["setup"]["explain"]["tier_a_count"] == 3
    assert [m["chosen_by_caregiver"] for m in state["setup"]["medicines"]] == [False] * 5 + [True]
    state = act(client, "dana", "finish_setup")
    assert state["pending"]["optin"] == "rosa" and not state["setup"]["done"]
    assert texts(state, "rosa") == [templates.render("elder_opt_in", data.initial_episode("rosa"))]
    assert texts(state, "elena") == []                                    # Elena is asked only after Rosa's YES
    state = act(client, "rosa", "reply", text="yes")
    assert state["setup"]["elder_opted_in"] and state["pending"]["optin"] == "elena"
    state = act(client, "elena", "reply", text="YES")
    assert state["setup"]["done"] and state["setup"]["contact_opted_in"] and "optin" not in state["pending"]


def test_no_check_in_goes_to_rosa_before_she_replies_yes(client):
    act(client, "dana", "permission")
    act(client, "dana", "demo_bottles")
    state = clock(client, to="Thu 10:00")
    assert state["episodes"]["rosa"]["state"] == "SCHEDULED"              # FR-S3
    assert state["episodes"]["walter"]["state"] == "AWAITING_ELDER"       # Walter enrolled at the counter
    assert texts(state, "dana") == []                                     # no alert, no plan without a setup


def test_a_contact_who_declines_is_never_asked(client):
    act(client, "dana", "permission")
    act(client, "dana", "demo_bottles")
    act(client, "dana", "confirm_medicines", names=["furosemide", "lisinopril", "quetiapine", "metformin", "atorvastatin", "sertraline"])
    act(client, "dana", "finish_setup")
    act(client, "rosa", "reply", text="YES")
    state = act(client, "elena", "reply", text="STOP")
    assert state["setup"]["done"] and not state["setup"]["contact_opted_in"]
    clock(client, to="Thu 10:07")
    state = act(client, "rosa", "reply", text="2")
    assert state["episodes"]["rosa"]["state"] == "PRIMARY_ALERTED" and state["can"]["dana_ask"] is False   # FR-S4
    act(client, "dana", "ask", expect=409)
    state = clock(client, minutes=31)                                     # row 14: nobody to call
    assert state["episodes"]["rosa"]["state"] == "NEEDS_PERSON" and texts(state, "elena", "call") == []


# -- the clock fires what is due (§7.2) ------------------------------------------------------------------

def test_the_clock_delivers_the_alert_the_plan_and_the_check_in_in_order(client):
    state = act(client, "demo", "quick_setup")
    assert [d["label"] for d in state["next_due"]][:4] == [data.DUE_LABELS["level2_alert"], data.DUE_LABELS["rx_review"], data.DUE_LABELS["plan"], data.DUE_LABELS["checkin"]]
    state = clock(client, to="Tue 06:00")
    push = state["feeds"]["dana"][-1]
    assert push["kind"] == "push" and push["text"] == data.LEVEL2_ALERT and len(push["names"]) == 3
    state = clock(client, to="Thu 10:00")
    kinds = [(i["day"], i["time"], i["kind"]) for i in state["feeds"]["dana"]]
    assert kinds[-3:] == [("Tue", "06:00", "push"), ("Thu", "06:00", "plan"), ("Thu", "10:00", "note")]
    assert len(state["plan"]["actions"]) == 3 and state["plan"]["source"] == "sample" and state["source"] == "sample"
    assert texts(state, "rosa")[-1] == templates.render("checkin", state["episodes"]["rosa"])
    assert state["pending"]["walter"]["call"] == "first" and state["forecast_today"]["heat_risk"] == 4


def test_the_pharmacist_approves_heatcares_heat_notes_before_dana_sees_them(client):
    act(client, "demo", "quick_setup")
    state = clock(client, to="Tue 09:00")
    review = state["rx_review"]
    assert review["state"] == "open" and review["names"] == ["furosemide", "lisinopril", "quetiapine"]
    assert "pharmacy" in state["focus"] and not any(i["kind"] == "prep" for i in state["feeds"]["dana"])
    state = act(client, "pharmacist", "approve_notes")
    assert state["rx_review"]["state"] == "approved" and state["rx_review"]["approved"] == "09:00"
    prep = state["feeds"]["dana"][-1]
    assert prep["kind"] == "prep" and prep["names"] == review["names"] and "pharmacy" not in state["focus"]
    act(client, "pharmacist", "approve_notes", expect=409)
    for note in data.RX_REVIEW["notes"].values():      # no dosing advice, nothing about stopping a medicine
        assert not re.search(r"\b(stop|skip|dose|double|mg)\b", note, re.I)
    state = clock(client, to="Thu 06:00")
    assert state["plan"]["actions"][0] == "Call Mom this morning and ask how she is feeling."


def test_the_clock_only_moves_forward(client):
    clock(client, to="Tue 06:00")
    clock(client, to="Mon 09:00", expect=409)
    clock(client, to="noon", expect=400)
    clock(client, expect=400)


def test_state_reports_no_change_when_the_version_is_current(client):
    state = client.get("/api/demo/state").json()
    assert client.get(f"/api/demo/state?since={state['version']}").json() == {"version": state["version"], "changed": False}
    newer = act(client, "dana", "permission")
    assert newer["version"] > state["version"]
    assert client.get(f"/api/demo/state?since={state['version']}").json()["setup"]["permission"] is True
    fresh = client.post("/api/demo/reset").json()
    assert fresh["version"] > newer["version"] and fresh["setup"]["permission"] is False and fresh["time"] == "09:00"


# -- the default path (§11.1 steps 7 to 13, revision 0.8.2) ----------------------------------------------

def test_default_path_ends_with_rosa_confirmed_by_elena_and_walter_by_the_pharmacist(client, at_alert):
    assert texts(at_alert, "rosa")[-1] == templates.render("auto_reply_2", at_alert["episodes"]["rosa"])
    alert = at_alert["feeds"]["dana"][-1]
    assert alert["kind"] == "alert" and alert["text"] == data.ALERT_HEADLINES["ac"] and at_alert["can"]["dana_ask"]
    clock(client, minutes=2)
    state = act(client, "dana", "ask")
    assert state["pending"]["elena"]["call"] == "request" and not state["can"]["dana_ask"]
    assert "Dana asked us to call you about Rosa" in texts(state, "elena", "call")[-1]
    state = act(client, "elena", "key", key="1")
    assert "We'll call her back at 10:29." in texts(state, "dana", "status")[-1]
    state = clock(client, minutes=20)
    assert state["time"] == "10:29" and state["pending"]["elena"]["call"] == "callback"
    state = act(client, "elena", "key", key="1")
    rosa = state["episodes"]["rosa"]
    assert rosa["state"] == "CONFIRMED" and rosa["closed_by"] == "local_contact"
    assert texts(state, "dana", "status")[-1] == "✓ Elena saw Mom at 10:29. She's OK."
    assert texts(state, "elena", "line")[-1] == "Thank you. We've let Dana know."
    assert all(i["closed"] for i in state["feeds"]["dana"] if i["kind"] == "alert")
    state = clock(client, to="Thu 12:30")
    assert state["episodes"]["walter"]["state"] == "NEEDS_PERSON"
    roster = state["roster"]
    assert (roster["confirmed"], roster["no_response"], roster["needs_help"]) == (35, 4, 1)
    assert state["can"]["pharmacist_log"] == ["walter"]
    state = act(client, "pharmacist", "log", person="walter", outcome="ok", initials="mp")
    roster = state["roster"]
    assert (roster["confirmed"], roster["no_response"], roster["needs_help"]) == (36, 3, 1)       # PRD 0.8.2
    assert roster["confirmed_by"] == {"self": 26, "family": 7, "local_contact": 2, "pharmacist": 1}
    walter = next(r for r in roster["rows"] if r["name"] == "Walter Brandt")
    assert walter["confirmed_by"] == "pharmacist" and "12:30 pharmacist logged: Reached — OK" in walter["timeline"]
    assert state["feeds"]["pharmacy"][-1]["initials"] == "MP"
    state = clock(client, to="Sun 06:00")                               # Thursday is the last day: the clock stops at its end
    assert (state["day"], state["time"]) == ("Thu", "23:59") and state["next_due"] == []


def test_nothing_sent_to_elena_names_a_medicine_or_a_health_detail(client, at_alert):
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    clock(client, minutes=20)
    state = act(client, "elena", "key", key="2")
    heard = " ".join(texts(state, "elena")).lower()
    for word in state["episodes"]["rosa"]["medicines_on_file"] + ["fluid", "diuretic", "medicine"]:
        assert word not in heard


# -- branches: every one ends in the engine's documented state ----------------------------------------------

@pytest.mark.parametrize("reply, state_after, reason", [
    ("1", "CONFIRMED", ""), ("3", "PRIMARY_ALERTED", "help"), ("hot here", "PRIMARY_ALERTED", "unclear")])
def test_rosas_reply_branches(client, reply, state_after, reason):
    act(client, "demo", "quick_setup")
    clock(client, to="Thu 10:07")
    state = act(client, "rosa", "reply", text=reply)
    rosa = state["episodes"]["rosa"]
    assert rosa["state"] == state_after and rosa["reason"] == reason
    if reply == "1":
        assert texts(state, "dana", "status")[-1] == data.CONFIRMED_SELF.format(time="10:07")
    if reply == "3":
        assert "911" in texts(state, "rosa", "in")[-1]
    if reply == "hot here":
        assert texts(state, "dana", "alert")[-1].endswith('"hot here"')


def test_no_reply_from_rosa_leads_to_a_call_and_an_alert_at_noon(client):
    act(client, "demo", "quick_setup")
    state = clock(client, to="Thu 12:00")
    assert state["episodes"]["rosa"]["state"] == "PRIMARY_ALERTED" and state["episodes"]["rosa"]["reason"] == "no_reply"
    assert state["feeds"]["rosa"][-1]["kind"] == "call" and texts(state, "dana", "alert")[-1] == data.ALERT_HEADLINES["no_reply"]


def test_dana_reached_her_closes_the_alert(client, at_alert):
    state = act(client, "dana", "reached")
    assert state["episodes"]["rosa"]["closed_by"] == "family"
    assert texts(state, "dana", "status")[-1] == data.DANA_NOTES["reached"].format(time="10:07")
    assert not any(d["label"] == data.DUE_LABELS["primary_timeout"] for d in state["next_due"])
    act(client, "dana", "reached", expect=409)


def test_thirty_minutes_without_an_action_calls_elena_automatically(client, at_alert):      # P2, row 13
    assert at_alert["next_due"][0]["label"] == data.DUE_LABELS["primary_timeout"] and at_alert["next_due"][0]["time"] == "10:37"
    state = clock(client, minutes=30)
    assert state["episodes"]["rosa"]["state"] == "BACKUP_CALLING" and state["pending"]["elena"]["call"] == "request"
    assert "Dana listed you as Rosa's nearby contact" in texts(state, "elena", "call")[-1]
    assert texts(state, "dana", "status")[-1] == "You haven't responded, so we called Elena."
    assert data.HINTS["elena_request_auto"] in state["hints"]                               # the stage says nobody asked


def test_elena_cannot_go(client, at_alert):                                                  # P2, row 16
    act(client, "dana", "ask")
    state = act(client, "elena", "key", key="2")
    assert state["episodes"]["rosa"]["state"] == "NEEDS_PERSON"
    assert texts(state, "dana", "status")[-1] == "Elena can't go right now."
    assert texts(state, "elena", "line")[-1] == "Thank you. We'll let Dana know."
    assert state["can"]["dana_reached"] and not state["can"]["dana_ask"]                     # a person has to close it


def test_elena_does_not_pick_up_twice(client, at_alert):                                     # P2, rows 17 and 18
    act(client, "dana", "ask")
    state = act(client, "elena", "no_pickup")
    assert state["episodes"]["rosa"]["state"] == "BACKUP_CALLING" and "elena" not in state["pending"]
    assert state["next_due"][0]["label"] == data.DUE_LABELS["request_retry"]
    state = clock(client, minutes=10)
    assert state["pending"]["elena"]["call"] == "request"
    assert "Dana asked us to call you about Rosa" in texts(state, "elena", "call")[-1]       # the same request again
    state = clock(client, minutes=3)                                                         # it rings out
    assert state["episodes"]["rosa"]["state"] == "NEEDS_PERSON"
    assert texts(state, "dana", "status")[-1] == "We couldn't reach Elena."


@pytest.mark.parametrize("key, reason, said, heard", [
    ("2", "backup_says_help", "Elena says Mom needs help.", "If this is an emergency, call 911 now. We're letting Dana know."),
    ("3", "door_no_answer", "No one answered the door.",
     "Thank you. We're letting Dana know now. If you're worried about her safety, call 911.")])
@pytest.mark.no_key
def test_elena_reports_a_problem_at_the_door(client, at_alert, key, reason, said, heard):   # P2, rows 20 and 21
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    clock(client, minutes=20)
    state = act(client, "elena", "key", key=key)
    rosa = state["episodes"]["rosa"]
    assert rosa["state"] == "NEEDS_PERSON" and rosa["reason"] == reason
    alerts = [i for i in state["feeds"]["dana"] if i["kind"] == "alert"]
    assert alerts[-1]["text"].startswith(said) and not alerts[-1]["closed"] and alerts[0]["superseded"]
    assert texts(state, "elena", "line")[-1] == heard                                        # §8.5, word for word
    assert state["roster"]["needs_help"] == 2                                                # the row is pinned


def test_elena_calls_911_herself_when_rosa_needs_help(client, at_alert):
    """A person's action on the stage: HeatCare sends nothing and never calls 911 (PRD §5.9); the story ends on it."""
    act(client, "elena", "call_911", expect=409)                                             # not at the door yet
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    clock(client, minutes=20)
    before = act(client, "elena", "key", key="2")
    assert before["last_net"]["why"] == "help" and before["scene"] is None
    state = act(client, "elena", "call_911")
    assert state["feeds"] == before["feeds"] and state["episodes"] == before["episodes"]    # nothing sent, nothing closed
    assert state["last_net"] is None and state["scene"]["kind"] == "911" and state["scene"]["text"] == data.SCENE_911
    assert state["outcome"]["path"] == "help911" and state["outcome"]["head"] == "Elena called 911 at 10:27."
    assert state["outcome"]["ending"] == "rosa_911" and state["outcome"]["pictures"] == ["ending-911"]
    assert state["outcome"]["did"][-2:] == [data.ENDING["did"]["911"], data.ENDING["did"]["flag"]]
    assert state["outcome"]["flow"][-1] == {"who": "elena", "time": "10:27", "text": "Elena called 911", "last": True}
    assert "dana" not in state["focus"]
    act(client, "elena", "call_911", expect=409)                                             # once


@pytest.mark.no_key
def test_no_answer_at_the_door_keeps_the_line_about_elena_knocking(client, at_alert):
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    clock(client, minutes=20)
    state = act(client, "elena", "key", key="3")
    assert data.HINTS["dana_door"] in state["hints"]
    act(client, "elena", "call_911", expect=409)                                             # 911 is offered only when she saw Rosa needs help


def test_elena_misses_the_callback_twice(client, at_alert):                                  # P2, rows 21a and 22b
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    clock(client, minutes=20)
    state = act(client, "elena", "no_pickup")
    assert state["episodes"]["rosa"]["state"] == "BACKUP_CHECKING"
    state = clock(client, minutes=10)
    assert state["pending"]["elena"]["call"] == "callback"
    state = act(client, "elena", "no_pickup")
    assert state["episodes"]["rosa"]["state"] == "NEEDS_PERSON" and state["episodes"]["rosa"]["reason"] == "backup_no_report"


def test_rosa_can_still_confirm_for_herself_while_elena_is_on_the_way(client):              # row 23
    act(client, "demo", "quick_setup")
    clock(client, to="Thu 10:07")
    act(client, "rosa", "reply", text="hot here")
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    state = act(client, "rosa", "reply", text="1")
    assert state["episodes"]["rosa"]["closed_by"] == "self"
    assert texts(state, "elena", "in")[-1] == templates.render("local_closing", state["episodes"]["rosa"])
    state = clock(client, minutes=30)
    assert "elena" not in state["pending"]                                                   # no callback after the closing text


def test_a_later_1_does_not_close_a_reported_problem(client, at_alert):                      # row 23a
    state = act(client, "rosa", "reply", text="1")
    assert state["episodes"]["rosa"]["state"] == "PRIMARY_ALERTED"                           # her AC may still be broken
    assert texts(state, "dana", "status")[-1] == "Rosa now says she's OK"


@pytest.mark.parametrize("key", ["1", "yes"])
def test_walter_confirms_for_himself_on_the_first_call(client, key):
    clock(client, to="Thu 10:00")
    state = act(client, "walter", "key", key=key)
    walter = state["episodes"]["walter"]
    assert walter["state"] == "CONFIRMED" and walter["closed_by"] == "self" and "walter" not in state["pending"]
    state = clock(client, to="Thu 12:30")
    assert texts(state, "walter", "call") == [templates.render("voice_call", walter)]       # no second call
    assert (state["roster"]["confirmed"], state["roster"]["no_response"]) == (35, 4)         # Rosa never set up here


def test_a_second_call_says_when_the_first_was_missed(client, at_alert):
    """A call that comes again looked like the same call (user, Dec 8): the phone and the line above the stage now
    say it is the second one, when the first was missed, and how long ago."""
    state = act(client, "dana", "ask")
    assert "again" not in state["pending"]["elena"] and state["hints"][0] == data.HINTS["elena_request"]
    act(client, "elena", "no_pickup")
    state = clock(client, minutes=10)
    again = state["pending"]["elena"]["again"]
    assert again == {"time": "10:07", "gap": "10 minutes", "missed": "Missed call · HeatCare · 10:07", "line": "Second call · 10 minutes later"}
    assert state["hints"][0] == "Elena didn't pick up at 10:07. HeatCare calls her a second time, 10 minutes later."
    state = act(client, "elena", "key", key="1")                             # she answers this one and goes
    assert "elena" not in state["pending"]
    state = clock(client, to=f"Thu {state['next_due'][0]['time']}")
    ring = state["pending"]["elena"]
    assert ring["call"] == "callback" and "again" not in ring                # the call back is a first call of its kind


def test_the_call_back_that_comes_again_says_so_too(client, at_alert):
    act(client, "dana", "ask")
    state = act(client, "elena", "key", key="1")                             # she goes; HeatCare calls her back later
    state = clock(client, to=f"Thu {state['next_due'][0]['time']}")
    missed = state["time"]
    assert state["pending"]["elena"]["call"] == "callback" and "again" not in state["pending"]["elena"]
    state = act(client, "elena", "no_pickup")
    due = next(d for d in state["next_due"] if d["label"] == data.DUE_LABELS["callback"])
    state = clock(client, to=f"Thu {due['time']}")
    assert state["pending"]["elena"]["again"]["missed"] == f"Missed call · HeatCare · {missed}"
    assert state["hints"][0] == f"Elena didn't pick up the call back at {missed}. HeatCare calls her back a second time, 10 minutes later."


def test_walter_s_second_call_says_two_hours_later(client):
    act(client, "demo", "quick_setup")
    state = clock(client, to="Thu 10:00")
    assert "again" not in state["pending"]["walter"] and data.HINTS["walter"] in state["hints"]
    state = clock(client, to="Thu 12:00")
    again = state["pending"]["walter"]["again"]
    assert again["time"] == "10:00" and again["gap"] == "2 hours" and again["line"] == "Second call · 2 hours later"
    assert "Walter didn't pick up at 10:00. HeatCare calls his landline a second time, 2 hours later." in state["hints"]


def test_walter_answers_the_second_call(client):
    clock(client, to="Thu 12:00")
    state = act(client, "walter", "key", key="1")
    assert state["episodes"]["walter"]["state"] == "CONFIRMED"
    assert [i["state"] for i in state["feeds"]["walter"] if i["kind"] == "call"] == ["no answer", "pressed 1"]


def test_a_pharmacist_log_other_than_ok_leaves_the_check_in_open(client):                   # row 26
    clock(client, to="Thu 12:30")
    state = act(client, "pharmacist", "log", person="walter", outcome="no_reach", initials="MP")
    assert state["episodes"]["walter"]["state"] == "NEEDS_PERSON"
    walter = next(r for r in state["roster"]["rows"] if r["name"] == "Walter Brandt")
    assert walter["timeline"][-2] == "12:30 pharmacist logged: Couldn't reach"
    act(client, "pharmacist", "log", expect=400, person="gloria", outcome="ok")
    assert state["rx_step"]["kind"] == "police"                              # the tablet now holds the card for Mesa police
    act(client, "pharmacist", "log", expect=409, person="walter", outcome="ok")           # that step comes first
    act(client, "pharmacist", "retry", person="walter")                                   # "Try Walter again": the keys are back
    act(client, "pharmacist", "log", person="walter", outcome="ok")
    act(client, "pharmacist", "log", expect=409, person="walter", outcome="ok")


def test_a_pharmacist_entry_for_rosa_is_shown_to_dana(client, at_alert):                    # §7.5 item 31
    state = act(client, "pharmacist", "log", person="rosa", outcome="ok", initials="MP")
    assert state["episodes"]["rosa"]["closed_by"] == "pharmacist"
    assert texts(state, "dana", "status")[-1] == data.DANA_NOTES["pharmacy_entry"].format(time="10:07", outcome="Reached — OK")


def test_unknown_actions_and_calls_that_are_not_ringing_are_refused(client):
    act(client, "dana", "fly", expect=400)
    act(client, "nobody", "reply", expect=400)
    act(client, "elena", "key", expect=409, key="1")
    act(client, "walter", "no_answer", expect=409)
    act(client, "rosa", "reply", expect=400, text="  ")


def test_when_live_calls_fail_the_session_shows_sample_results_and_says_so(make_client):
    from tests.conftest import FakeProvider
    provider = FakeProvider(error=RuntimeError("down"))
    client = make_client(provider)
    state = act(client, "demo", "quick_setup")
    assert state["source"] == "sample" and state["setup"]["explain"]["source"] == "sample"
    state = clock(client, to="Thu 06:00")
    assert state["plan"]["source"] == "sample" and state["source"] == "sample"        # never labeled live
    assert provider.calls == 1 and provider.explain_calls and provider.plan_calls


def test_added_photos_are_read_and_can_be_shown_by_every_screen(client, png):
    act(client, "dana", "permission")
    response = client.post("/api/demo/photos", files=[("files", ("kitchen.png", png, "image/png"))])
    assert response.status_code == 200, response.text
    medicine = response.json()["setup"]["medicines"][0]
    assert medicine["file"] == "kitchen.png" and medicine["standard_name"] is None      # sample results cannot read it, and say so
    shown = client.get(medicine["photo"])
    assert shown.status_code == 200 and shown.content == png and shown.headers["content-type"] == "image/png"
    assert client.get("/api/demo/photo/7").status_code == 404
    assert client.post("/api/demo/photos", files=[("files", ("notes.txt", b"hello", "text/plain"))]).status_code == 415
    client.post("/api/demo/reset")
    assert client.get("/api/demo/photo/0").status_code == 404                            # gone with the session


def test_danas_app_page_is_served_and_holds_no_message_wording(client):
    page = client.get("/app/")
    assert page.status_code == 200 and "viewport-fit=cover" in page.text
    script = client.get("/app/app.js").text
    # The alert, plan, opt-in and check-in sentences live in the back end only.
    for sentence in (data.LEVEL2_ALERT, data.ALERT_HEADLINES["ac"], data.SAFETY_SENTENCE, data.REFUSED_NOTE,
                     "Reply YES to join", "Reply 1 if you're OK"):
        assert sentence not in script
    assert "innerHTML" not in script                                       # API and model text goes in as text
    texts_ = client.get("/api/scenario").json()["texts"]
    assert texts_["refused_note"] == data.REFUSED_NOTE and texts_["simulated_call"] and texts_["pharmacist_outcomes"]["ok"] == "Reached — OK"


def test_the_state_says_who_can_act_now(client):
    state = client.get("/api/demo/state").json()
    assert state["focus"] == ["dana"] and state["hints"] == [data.HINTS["setup"]]
    act(client, "dana", "permission")
    act(client, "dana", "demo_bottles")
    act(client, "dana", "confirm_medicines", names=["furosemide", "lisinopril", "quetiapine", "metformin", "atorvastatin", "sertraline"])
    assert act(client, "dana", "finish_setup")["focus"] == ["rosa"]
    assert act(client, "rosa", "reply", text="YES")["focus"] == ["elena"]
    state = act(client, "elena", "reply", text="YES")
    assert state["focus"] == [] and state["hints"] == [data.HINTS["setup_done"]]      # Monday, right after the setup
    state = clock(client, to="Thu 10:00")
    assert state["focus"] == ["rosa", "walter"]                 # Rosa's street first, then Walter's
    clock(client, minutes=7)
    assert act(client, "rosa", "reply", text="2")["focus"] == ["dana"]
    state = act(client, "dana", "ask")
    assert state["focus"] == ["elena"] and state["hints"] == [data.HINTS["elena_request"]]
    act(client, "elena", "key", key="1")
    assert clock(client, minutes=20)["hints"] == [data.HINTS["elena_callback"]]
    state = act(client, "elena", "key", key="1")
    assert state["focus"] == ["dana"] and state["hints"][0] == data.HINTS["referral_ac"]   # her AC is still out: places to call
    act(client, "dana", "arranged")
    assert clock(client, to="Thu 12:30")["focus"] == ["pharmacy"]
    act(client, "pharmacist", "log", person="walter", outcome="ok")
    assert clock(client, to="Sun 06:00")["hints"] == [data.HINTS["end"]]


def test_the_interactive_stage_is_served_and_holds_no_message_wording(client):
    page = client.get("/stage/")
    assert page.status_code == 200 and 'src="/app/"' in page.text            # Dana's phone on the stage is the real app page
    script = client.get("/stage/stage.js").text
    for sentence in (data.STORY["pitch"], data.STORY["beats"][1]["line"], data.COOLING_SCENE, data.HINTS["dana"],
                     "Reply 1 if you're OK", "calling for", "We'll call you back", data.SAFETY_SENTENCE):
        assert sentence not in script
    assert "innerHTML" not in script
    texts_ = client.get("/api/scenario").json()["texts"]
    assert texts_["story"]["pitch"] == data.STORY["pitch"] and texts_["cooling_scene"] == data.COOLING_SCENE
    assert 'href="/stage/"' in client.get("/").text                           # the guided page links to it


# -- nothing on screen is a fixed number; a day's check-in stays in its day (found by the team, Dec 3) --------

@pytest.mark.parametrize("name, count, tail", [
    ("metformin", 0, "Mom lives alone, so we're letting you know."),
    ("furosemide", 1, "1 of Mom's medicines needs extra care."),
])
def test_the_first_alert_states_the_count_the_program_computed(client, png, name, count, tail):
    act(client, "dana", "permission")
    client.post("/api/demo/photos", files=[("files", ("one.png", png, "image/png"))])
    state = act(client, "dana", "confirm_medicines", names=[name])
    assert state["setup"]["explain"]["tier_a_count"] == count
    act(client, "dana", "finish_setup")
    act(client, "rosa", "reply", text="YES")
    act(client, "elena", "reply", text="YES")
    push = clock(client, to="Tue 06:00")["feeds"]["dana"][-1]
    assert push["kind"] == "push" and push["text"].endswith(tail) and len(push["names"]) == count
    assert "3 of Mom" not in push["text"]


def test_the_scenario_alert_still_says_three(client):
    act(client, "demo", "quick_setup")
    assert clock(client, to="Tue 06:00")["feeds"]["dana"][-1]["text"] == data.LEVEL2_ALERT == data.level2_alert(3)


def test_an_unanswered_thursday_ends_with_thursday(client):
    act(client, "demo", "quick_setup")
    state = clock(client, to="Thu 12:00")
    assert state["can"]["dana_reached"] is True
    state = clock(client, to="Fri 06:00")
    assert state["episodes"]["rosa"]["state"] == "EXPIRED" and state["episodes"]["walter"]["state"] == "EXPIRED"   # row 28
    assert state["can"]["dana_reached"] is False and state["can"]["dana_ask"] is False
    assert all(i["closed"] for i in state["feeds"]["dana"] if i["kind"] == "alert")
    act(client, "dana", "reached", expect=409)
    before = len(state["episodes"]["rosa"]["timeline"])
    state = act(client, "rosa", "reply", text="2")                      # a text on Friday is not about Thursday's check-in
    assert len(state["episodes"]["rosa"]["timeline"]) == before and state["feeds"]["rosa"][-1]["text"] == "2"


def test_the_story_never_runs_past_thursday(client, at_alert):
    act(client, "dana", "reached")
    state = clock(client, to="Fri 06:00")
    assert (state["day"], state["time"]) == ("Thu", "23:59") and state["next_due"] == []
    assert state["episodes"]["rosa"]["state"] == "CONFIRMED" and state["episodes"]["rosa"]["closed_by"] == "family"


# -- Undo and the day's timeline (presenter's tools) ------------------------------------------------------------

def test_undo_puts_back_the_story_before_the_last_step(client, at_alert):
    before = client.get("/api/demo/state").json()
    after = act(client, "dana", "ask")                         # Dana asks Elena to knock
    assert after["episodes"] != before["episodes"] or after["pending"] != before["pending"]
    assert after["can_undo"]
    back = client.post("/api/demo/undo").json()
    assert back["episodes"] == before["episodes"]
    assert back["feeds"] == before["feeds"] and back["pending"] == before["pending"] and back["time"] == before["time"]
    assert back["version"] > after["version"]                  # every screen sees the change


def test_undo_takes_back_a_clock_move_with_everything_it_fired(client):
    act(client, "demo", "quick_setup")
    before = client.get("/api/demo/state").json()
    moved = clock(client, to="Thu 12:30")
    assert moved["feeds"]["rosa"] != before["feeds"]["rosa"]
    back = client.post("/api/demo/undo").json()
    assert (back["day"], back["time"]) == (before["day"], before["time"])
    assert back["feeds"] == before["feeds"] and back["episodes"] == before["episodes"] and back["today"] == before["today"]


def test_a_step_that_is_refused_leaves_nothing_to_undo(client):
    state = client.get("/api/demo/state").json()
    assert not state["can_undo"]
    act(client, "elena", "reply", expect=409, text="YES")      # Elena has no text to answer yet
    assert not client.get("/api/demo/state").json()["can_undo"]
    assert client.post("/api/demo/undo").status_code == 409


def test_reset_clears_the_undo_history(client):
    act(client, "demo", "quick_setup")
    assert client.get("/api/demo/state").json()["can_undo"]
    assert not client.post("/api/demo/reset").json()["can_undo"]


def test_the_days_timeline_shows_what_happened_and_what_is_still_due(client):
    act(client, "demo", "quick_setup")
    state = clock(client, to="Thu 10:01")
    today = state["today"]
    done = [e for e in today if e["done"]]
    due = [e for e in today if not e["done"]]
    assert ("06:00", True) in [(e["time"], e["done"]) for e in done] and ("10:00", True) in [(e["time"], e["done"]) for e in done]
    assert due and all(e["time"] > "10:01" for e in due)
    assert [e["time"] for e in done] == sorted(e["time"] for e in done)


def test_dana_can_take_a_photo_out_before_confirming(client):
    client.post("/api/demo/reset")
    client.post("/api/demo/act", json={"actor": "dana", "action": "permission", "payload": {}})
    st = client.post("/api/demo/act", json={"actor": "dana", "action": "demo_bottles", "payload": {}}).json()
    photos = [m["photo"] for m in st["setup"]["medicines"]]
    st = client.post("/api/demo/act", json={"actor": "dana", "action": "remove_medicine", "payload": {"index": 5}}).json()
    assert [m["photo"] for m in st["setup"]["medicines"]] == photos[:5]      # the others keep their photos
    assert client.post("/api/demo/act", json={"actor": "dana", "action": "remove_medicine", "payload": {"index": 9}}).status_code == 400
    names = [m["standard_name"] for m in st["setup"]["medicines"]]
    client.post("/api/demo/act", json={"actor": "dana", "action": "confirm_medicines", "payload": {"names": names}})
    assert client.post("/api/demo/act", json={"actor": "dana", "action": "remove_medicine", "payload": {"index": 0}}).status_code == 409


def test_scenario_serves_plain_words_and_the_real_accuracy_numbers(client):
    from scenario import data
    s = client.get("/api/scenario").json()
    from api.texts import library
    for entry_id in library():
        if entry_id != "CDC-COMBO":
            assert entry_id in s["med_plain"], entry_id
    acc = s["accuracy"]
    assert acc and acc["named"] <= acc["readable"] and acc["refused"] <= acc["unreadable"] and acc["completed"] >= 0
    assert set(s["situation_effect"]) == {q["key"] for q in data.SITUATION_QUESTIONS}


def test_danas_coming_up_is_about_mom_only(client):
    client.post("/api/demo/reset")
    client.post("/api/demo/act", json={"actor": "demo", "action": "quick_setup", "payload": {}})
    st = client.post("/api/demo/clock", json={"to": "Thu 10:00"}).json()
    assert st["dana_next"] and not any("Walter" in d["label"] for d in st["dana_next"])


def test_rosas_story_ends_with_the_neighbors_scene_and_a_bridge(client):
    client.post("/api/demo/reset")
    act = lambda a, b, p={}: client.post("/api/demo/act", json={"actor": a, "action": b, "payload": p}).json()
    act("demo", "quick_setup")
    client.post("/api/demo/clock", json={"to": "Thu 10:00"})
    act("rosa", "reply", {"text": "2"})
    act("dana", "ask")
    st = act("elena", "key", {"key": "1"})
    assert st["scene"] is None and "Elena is at Rosa's door" in st["hints"][0]
    client.post("/api/demo/clock", json={"to": "Thu 10:20"})
    st = act("elena", "key", {"key": "1"})
    assert st["scene"]["text"] == data.COOLING_SCENE and st["scene"]["bridge"] == data.BRIDGE
    assert st["hints"] == [data.HINTS["referral_ac"]]                    # first the AC: Dana gets places to call
    st = act("dana", "arranged")
    assert st["hints"] == [data.HINTS["bridge"]]


def test_the_stage_skip_leaves_the_opt_in_replies_to_rosa_and_elena(client):
    client.post("/api/demo/reset")
    st = client.post("/api/demo/act", json={"actor": "demo", "action": "quick_setup", "payload": {"replies": False}}).json()
    assert st["setup"]["quick"] and not st["setup"]["done"] and st["pending"]["optin"] == "rosa"
    client.post("/api/demo/act", json={"actor": "rosa", "action": "reply", "payload": {"text": "YES"}})
    st = client.post("/api/demo/act", json={"actor": "elena", "action": "reply", "payload": {"text": "YES"}}).json()
    assert st["setup"]["done"]


def _to_thursday(client):
    client.post("/api/demo/reset")
    act = lambda a, b, p={}: client.post("/api/demo/act", json={"actor": a, "action": b, "payload": p}).json()
    act("demo", "quick_setup")
    client.post("/api/demo/clock", json={"to": "Thu 10:00"})
    return act


def test_dana_can_be_in_a_meeting_and_heatcare_calls_the_neighbor_itself(client):
    act = _to_thursday(client)
    st = act("rosa", "reply", {"text": "2"})
    assert st["dana_choice"] == {"to": "Thu 10:30", "timeout": 30, "alone": False, "called": None}
    st = client.post("/api/demo/clock", json={"to": st["dana_choice"]["to"]}).json()
    assert st["dana_choice"] is None and "elena" in st["focus"]
    act("elena", "key", {"key": "1"})
    client.post("/api/demo/clock", json={"to": "Thu 10:50"})
    out = act("elena", "key", {"key": "1"})["outcome"]
    assert out["path"] == "auto" and out["minutes"] == 50 and "20 minutes" in out["other"]


def test_try_another_path_goes_back_to_thursdays_check_in(client):
    act = _to_thursday(client)
    act("rosa", "reply", {"text": "1"})
    st = act("demo", "replay")
    assert (st["day"], st["time"]) == ("Thu", "10:00") and st["episodes"]["rosa"]["state"] == "AWAITING_ELDER"
    assert st["setup"]["done"] and st["outcome"] is None and st["replay"] == 1
    act("rosa", "reply", {"text": "2"}); act("dana", "ask"); act("elena", "key", {"key": "1"})
    client.post("/api/demo/clock", json={"to": "Thu 10:20"})
    out = act("elena", "key", {"key": "1"})["outcome"]
    assert out["path"] == "asked" and out["minutes"] == 20 and "50 minutes" in out["other"]


def test_the_closing_card_has_a_line_for_each_street(client):
    act = _to_thursday(client)
    act("rosa", "reply", {"text": "1"})
    client.post("/api/demo/clock", json={"to": "Thu 12:02"})
    st = act("pharmacist", "log", {"person": "walter", "outcome": "ok", "initials": "MB"})
    assert st["closing"]["lines"] == [data.CLOSING["rosa"]["self"], data.CLOSING["walter"]["reached"]]
    assert st["closing"]["notes"] == [] and st["closing"]["slogan"] == data.SLOGAN


def test_rosa_can_stay_silent_and_the_second_contact_names_who_it_is_for(client):
    act = _to_thursday(client)
    st = client.get("/api/demo/state").json()
    assert st["rosa_silent"] == {"to": "Thu 12:00"}
    assert any(d["label"] == data.RETRY_FOR.format(names="Rosa and Walter") for d in st["next_due"])
    st = client.post("/api/demo/clock", json={"to": "Thu 12:00"}).json()
    assert st["rosa_silent"] is None and st["dana_choice"]["to"] == "Thu 12:30"
    act("dana", "ask"); act("elena", "key", {"key": "1"})
    client.post("/api/demo/clock", json={"to": "Thu 12:20"})
    out = act("elena", "key", {"key": "1"})["outcome"]
    assert out["how"].startswith(data.OUTCOME["silent_lead"])


def test_a_pharmacy_call_that_did_not_reach_walter_still_ends_the_story(client):
    act = _to_thursday(client)
    act("rosa", "reply", {"text": "1"})
    client.post("/api/demo/clock", json={"to": "Thu 12:02"})
    st = act("pharmacist", "log", {"person": "walter", "outcome": "no_reach", "initials": "MB"})
    assert st["episodes"]["walter"]["state"] == "NEEDS_PERSON" and st["closing"] is None      # his pharmacist still has a turn
    assert st["rx_step"]["kind"] == "police" and st["rx_step"]["say"][1] == "He hasn't answered three calls today."
    st = act("pharmacist", "police", {"person": "walter"})
    assert st["episodes"]["walter"]["state"] == "NEEDS_PERSON" and st["rx_step"] is None      # asked, and still open
    assert st["closing"]["lines"][1] == data.CLOSING["walter"]["police"] and st["closing"]["notes"] == [data.CLOSING["never_police_walter"]]
    walter = next(r for r in st["roster"]["rows"] if r["name"] == "Walter Brandt")
    assert walter["timeline"][-2] == "12:02 pharmacist called Mesa police and asked them to check on Walter"


def test_dana_hears_about_her_new_alert_in_the_line_above_the_stage(client):
    client.post("/api/demo/reset")
    client.post("/api/demo/act", json={"actor": "demo", "action": "quick_setup", "payload": {}})
    assert client.post("/api/demo/clock", json={"to": "Tue 06:00"}).json()["hints"] == [data.HINTS["dana_push"]]
    assert client.post("/api/demo/clock", json={"to": "Thu 06:00"}).json()["hints"] == [data.HINTS["dana_plan"]]


def _elena_cannot_go(client):
    act = _to_thursday(client)
    act("rosa", "reply", {"text": "2"}); act("dana", "ask")
    return act, act("elena", "key", {"key": "2"})


def test_when_the_neighbor_cannot_go_the_story_says_who_is_left(client):
    act, st = _elena_cannot_go(client)
    assert st["episodes"]["rosa"]["state"] == "NEEDS_PERSON"
    assert st["last_net"] == {"lead": "Elena can't go right now.", "why": "unavailable", "can_reach": True, "can_log": True}
    assert st["hints"][0] == data.HINTS["dana_last"] and st["outcome"] is None
    out = act("dana", "reached")["outcome"]
    assert out["path"] == "reached_last" and out["how"] == data.OUTCOME["reached_last"]["how"]


def test_the_pharmacy_is_the_last_net_for_rosa(client):
    act, _ = _elena_cannot_go(client)
    st = act("pharmacist", "log", {"person": "rosa", "outcome": "ok", "initials": "MB"})
    assert st["episodes"]["rosa"]["closed_by"] == "pharmacist" and st["outcome"]["path"] == "pharmacist_last"
    assert st["outcome"]["head"].startswith("Rosa's pharmacy reached her at")


def test_a_pharmacy_call_that_does_not_reach_rosa_is_told_as_it_is(client):
    act, _ = _elena_cannot_go(client)
    st = act("pharmacist", "log", {"person": "rosa", "outcome": "no_reach", "initials": "MB"})
    assert st["episodes"]["rosa"]["state"] == "NEEDS_PERSON" and st["last_net"] is None
    assert st["outcome"] is None and st["focus"][0] == "dana"                   # the last rung is Dana's: the summary
    summary = st["summary"]
    assert st["hints"][0] == data.HINTS["summary_no_reach"] == summary["line"] and summary["done"] is None
    assert summary["say"][0] == "I'd like to request a welfare check on my mother, Rosa Delgado. She's 78 and lives alone at 218 Saguaro Bloom Lane, Mesa."
    assert summary["say"][1] == "It's 116°F today. At 10:00 AM she texted that her AC isn't working, and no one has reached her since."
    assert summary["say"][2] == "Her pharmacy called at 10:00 AM and got no answer."       # Elena never went: no line about the door
    assert summary["say"][-1] == "Her neighbor Elena has a key. Elena's number is 480-555-0117."
    before = st
    st = act("dana", "call_police")
    assert st["feeds"] == before["feeds"] and st["episodes"] == before["episodes"]        # HeatCare sent nothing, closed nothing
    assert st["summary"]["done"] == "You called Mesa police at 10:00." and "dana" not in st["focus"]
    out = st["outcome"]
    assert out["path"] == "police" and out["how"] == data.OUTCOME["police"]["how"]["neighbor_no_reach"] and out["after"] == ""
    # the ending screen: found by police, then recovering in hospital (two pictures); the police row settles it
    assert out["ending"] == "rosa_police" and out["pictures"] == data.ENDING["pictures"]["rosa_police"] and len(out["captions"]) == 2
    assert out["rows"][-1]["who"] == "police" and out["rows"][-1]["main"] and out["did"][-1] == data.ENDING["did"]["police"]
    assert out["flow"][0]["text"] == "HeatCare texted Rosa" and out["flow"][-1]["last"] and out["without"] == data.ENDING["without"]
    assert st["scene"]["kind"] == "police" and st["scene"]["note"] == data.SUMMARY["scene_note"]
    assert client.post("/api/demo/act", json={"actor": "dana", "action": "call_police", "payload": {}}).status_code == 409   # once
    client.post("/api/demo/clock", json={"to": "Thu 12:02"})
    st = act("pharmacist", "log", {"person": "walter", "outcome": "ok", "initials": "MB"})
    assert st["closing"]["lines"][0] == data.CLOSING["rosa"]["police_replied"]
    assert st["closing"]["notes"] == [data.CLOSING["never_police"]]


def test_when_elena_says_rosa_needs_help_the_card_says_so(client):
    act = _to_thursday(client)
    act("rosa", "reply", {"text": "2"}); act("dana", "ask"); act("elena", "key", {"key": "1"})
    client.post("/api/demo/clock", json={"to": "Thu 10:20"})
    st = act("elena", "key", {"key": "2"})
    assert st["last_net"]["why"] == "help" and st["last_net"]["lead"].startswith("Elena says Mom needs help")
    assert st["hints"][0] == data.HINTS["dana_help"]
    assert act("dana", "reached")["outcome"]["path"] == "reached_help"


def test_next_event_can_skip_what_shows_nothing(client):
    act = _to_thursday(client)
    act("rosa", "reply", {"text": "2"})
    st = act("dana", "ask")
    quiet = [d for d in st["next_due"] if d.get("quiet")]
    assert quiet and all("already acted" in d["label"] for d in quiet)
    assert any(d.get("who") == "walter" for d in st["next_due"])


# -- the stage's beats and scenes (overnight audit, Dec 6) -------------------------------------------------------

def _elena_sees_her(client):
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    clock(client, minutes=20)
    return act(client, "elena", "key", key="1")


def test_dana_is_shown_the_good_news_before_every_safe_ending(client, at_alert):
    state = _elena_sees_her(client)
    beat = state["beat"]
    assert beat["ok"] and beat["kind"] == "ok_seen" and beat["tip"] == data.BEATS["ok_seen"]["tip"]
    assert state["feeds"]["dana"][-1]["id"] == beat["item"] and state["feeds"]["dana"][-1]["ok"]


@pytest.mark.parametrize("how, kind", [("self", "ok_self"), ("family", "ok_reached"), ("pharmacist", "ok_pharmacy")])
def test_the_good_news_beat_says_how_dana_came_to_know(client, how, kind):
    _to_thursday(client)
    if how == "self":
        state = act(client, "rosa", "reply", text="1")
    else:
        act(client, "rosa", "reply", text="2")
        state = act(client, "dana", "reached") if how == "family" else act(client, "pharmacist", "log", person="rosa", outcome="ok")
    assert state["beat"]["kind"] == kind and state["beat"]["ok"]
    assert state["outcome"]                                    # the ending follows the beat


@pytest.mark.no_key
@pytest.mark.parametrize("key, kind", [("2", "help"), ("3", "door")])
def test_dana_is_shown_the_new_alert_before_the_card_that_asks_who_is_left(client, at_alert, key, kind):
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    clock(client, minutes=20)
    state = act(client, "elena", "key", key=key)
    alert = [i for i in state["feeds"]["dana"] if i["kind"] == "alert"][-1]
    assert state["beat"] == {"key": state["beat"]["key"], "kind": kind, "ok": False, "item": alert["id"],
                             "line": data.BEATS[kind]["line"], "tip": data.BEATS[kind]["tip"]}
    assert state["last_net"]
    if key == "2":
        assert act(client, "elena", "call_911")["beat"] is None           # her own call: nothing new for Dana


def test_the_beat_when_elena_cannot_go_or_never_reports(client):
    assert _elena_cannot_go(client)[1]["beat"]["kind"] == "unavailable"
    act(client, "demo", "replay")
    act(client, "rosa", "reply", text="2")
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    clock(client, minutes=20)
    act(client, "elena", "no_pickup")
    clock(client, minutes=10)
    state = act(client, "elena", "no_pickup")
    assert state["episodes"]["rosa"]["reason"] == "backup_no_report" and state["beat"]["kind"] == "no_report"


def test_no_beat_while_nothing_new_has_reached_dana(client, at_alert):
    assert client.get("/api/demo/state").json()["beat"] is None           # the first alert is the choice card's own moment
    assert act(client, "dana", "ask")["beat"] is None


@pytest.mark.parametrize("reply, kind, text", [("2", "cool", data.COOLING_SCENE), ("3", "stay", data.STAY_SCENE),
                                               ("the fan is loud", "stay", data.STAY_SCENE)])
def test_the_neighbors_scene_fits_what_rosa_said(client, reply, kind, text):
    _to_thursday(client)
    act(client, "rosa", "reply", text=reply)
    scene = _elena_sees_her(client)["scene"]
    assert scene["kind"] == kind and scene["text"] == text       # nobody is taken in "until the AC is fixed" when it never broke


@pytest.mark.parametrize("key, hint, line", [("2", "pharmacy_ac", "reached_ac"), ("3", "pharmacy_help", "reached_help")])
def test_walters_own_answer_is_told_as_he_gave_it(client, key, hint, line):
    _to_thursday(client)
    act(client, "rosa", "reply", text="1")
    state = act(client, "walter", "key", key=key)
    if key == "3":                                             # he is offered 911 first (Dec 7); he hangs up here
        assert data.HINTS["walter_offer"] in state["hints"]
        state = act(client, "walter", "hang_up")
    assert data.HINTS[hint] in state["hints"]
    state = act(client, "pharmacist", "log", person="walter", outcome="ok")
    if key == "2":                                             # his AC is out and he has no family: his pharmacist arranges help
        assert state["closing"] is None and state["rx_step"]["kind"] == "arrange" and data.HINTS["rx_arrange"] in state["hints"]
        act(client, "pharmacist", "arrange", expect=400, person="walter", what="a taxi")
        state = act(client, "pharmacist", "arrange", person="walter", what="loaner")
        walter = next(r for r in state["roster"]["rows"] if r["name"] == "Walter Brandt")
        assert "10:00 pharmacist arranged help: Portable AC loaner (City of Mesa)" in walter["timeline"]
    told = data.CLOSING["walter"][line].replace("{help}", data.WALTER_HELP["loaner"])  # the help his pharmacist arranged is named
    assert state["rx_step"] is None and state["closing"]["lines"][1] == told


@pytest.mark.no_key
def test_an_ending_where_elena_went_never_asks_what_if_she_had_gone(client, at_alert):
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    clock(client, minutes=20)
    act(client, "elena", "key", key="3")
    state = act(client, "pharmacist", "log", person="rosa", outcome="no_reach")
    assert state["summary"]["say"][2] == "Her neighbor knocked at 10:27 AM and got no answer. Her pharmacy called at 10:27 AM and got no answer."
    assert "has a key" not in " ".join(state["summary"]["say"])            # she has none: nothing is said about a key
    state = act(client, "dana", "call_police")
    assert state["outcome"]["other"] == data.OUTCOME["other_key"]          # the other path is the key


# -- after the independent story review (Dec 6) --------------------------------------------------------------------

def _elena_declines(client):
    act(client, "dana", "permission")
    act(client, "dana", "demo_bottles")
    act(client, "dana", "confirm_medicines", names=["furosemide", "lisinopril", "quetiapine", "metformin", "atorvastatin", "sertraline"])
    act(client, "dana", "finish_setup")
    act(client, "rosa", "reply", text="YES")
    return act(client, "elena", "reply", text="STOP")


def test_a_neighbor_who_said_no_is_never_promised_to_dana(client):
    state = _elena_declines(client)
    assert state["hints"] == [data.HINTS["setup_done_alone"]]              # the stage says so at once
    clock(client, to="Thu 10:00")
    state = act(client, "rosa", "reply", text="2")
    said = [d["label"] for d in state["dana_next"]]
    assert data.DANA_DUE["primary_timeout"] not in said and data.DANA_DUE_ALONE["primary_timeout"] in said
    state = act(client, "pharmacist", "log", person="rosa", outcome="ok")
    assert state["outcome"]["path"] == "pharmacist_alone" and state["outcome"]["other"] == data.OUTCOME["pharmacist_alone"]["other"]


def test_reaching_mom_after_elena_said_she_needs_help_is_not_called_ok(client, at_alert):
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    clock(client, minutes=20)
    act(client, "elena", "key", key="2")
    state = act(client, "dana", "reached")
    assert state["beat"]["kind"] == "ok_reached_help"
    assert state["outcome"]["path"] == "reached_help" and state["outcome"]["bridge"] == data.BRIDGE_HELP
    assert "too" not in state["outcome"]["other"]


def test_a_missed_call_back_is_told_as_missed(client, at_alert):
    act(client, "dana", "ask")
    state = act(client, "elena", "key", key="1")
    assert state["hints"][0] == data.HINTS["elena_going_key"].format(time="10:27")
    clock(client, minutes=20)
    state = act(client, "elena", "no_pickup")
    assert state["hints"][0] == data.HINTS["elena_callback_retry"].format(time="10:37")


def test_the_last_card_says_where_the_line_is_only_when_a_person_called(client, at_alert):
    act(client, "pharmacist", "log", person="rosa", outcome="ok")
    assert client.get("/api/demo/state").json()["closing"] is None         # her AC is still out: Dana has places to call
    act(client, "dana", "arranged")
    clock(client, to="Thu 12:00")
    state = act(client, "pharmacist", "log", person="walter", outcome="ok")
    assert state["closing"]["notes"] == [] and state["closing"]["lines"][0] == data.CLOSING["rosa"]["pharmacist_ac"]
    assert state["closing"]["slogan"] == data.SLOGAN


def test_a_pharmacist_who_reached_rosa_is_said_to_have_reached_her(client, at_alert):
    act(client, "dana", "ask")
    act(client, "elena", "key", key="2")                                   # Elena can't go
    state = act(client, "pharmacist", "log", person="rosa", outcome="follow_up")
    assert state["outcome"] is None and state["summary"] is None            # not an ending yet: Dana has places to call
    referral = state["referral"]
    assert referral["kind"] == "follow_up" and state["focus"] == ["dana"] and state["hints"][0] == data.HINTS["referral_follow_up"]
    assert referral["lead"] == "Mesa Community Pharmacy reached her at 10:07. Call the pharmacy to hear what she needs."
    state = act(client, "dana", "arranged")                                 # (an older page: no call is named)
    assert state["episodes"]["rosa"]["state"] == "CONFIRMED" and state["referral"]["done"] == "✓ You arranged help for Mom at 10:07."
    assert state["beat"] is None and state["outcome"]["path"] == "follow_up"
    assert state["outcome"]["head"] == data.OUTCOME["follow_up"]["head"].format(time="10:07")
    assert state["outcome"]["ending"] == "rosa_pharmacist" and state["outcome"]["rows"][-1]["text"] == data.OUTCOME["recap"]["dana_arranged"]
    act(client, "dana", "arranged", expect=409)                             # once


@pytest.mark.parametrize("place, ending", [("ride", "rosa_cooling"), ("loaner", "rosa_loaner")])
def test_after_needs_follow_up_dana_calls_the_pharmacy_then_one_place(client, at_alert, place, ending):
    """The card with places has three steps (user, Dec 8): the pharmacy call says what her mom needs, then ONE place,
    then "I've arranged help". The place she called is the ending, as when the AC was the cause."""
    text = data.REFERRAL["follow_up"]
    act(client, "dana", "ask")
    act(client, "elena", "key", key="2")
    referral = act(client, "pharmacist", "log", person="rosa", outcome="follow_up")["referral"]
    assert referral["called"] == {"pharmacy": None, "place": None} and referral["need_call"] is True
    assert referral["tip"] == text["tip"] and referral["pharmacy"]["done"] is None and referral["pharmacy"]["heard"] is None
    act(client, "dana", "ring", expect=409, what=place)                     # the places wait for the pharmacy call
    act(client, "dana", "ring", expect=400, what="mom")
    referral = act(client, "dana", "ring", what="pharmacy")["referral"]
    assert referral["called"]["pharmacy"] == "10:07" and referral["pharmacy"]["done"] == text["called"].format(time="10:07")
    assert referral["pharmacy"]["heard"] == text["heard"] and referral["tip"] == data.REFERRAL["ac"]["tip"]
    act(client, "dana", "ring", expect=409, what="pharmacy")                # once
    state = act(client, "dana", "ring", what=place)
    assert state["referral"]["called"]["place"] == place and state["referral"]["tip"] == data.REFERRAL["tip_after"]
    assert state["outcome"] is None and state["focus"] == ["dana"]          # still hers: she says when help is arranged
    other = "loaner" if place == "ride" else "ride"
    act(client, "dana", "ring", expect=409, what=other)                     # one place only
    out = act(client, "dana", "arranged")["outcome"]
    assert out["path"] == "follow_up" and out["ending"] == ending and out["pictures"] == data.ENDING["pictures"][ending]
    assert data.WALTER_HELP[place] in out["how"] and data.ENDING["did"][place] in out["did"]
    assert out["rows"][-1]["text"] == data.OUTCOME["recap"]["dana_ac" + ("_loaner" if place == "loaner" else "")]
    assert [t["text"] for t in out["flow"][-2:]] == [data.ENDING["flow"]["dana_rx_call"], data.ENDING["flow"]["dana_" + place]]
    assert data.ENDING["flow"]["primary_tap_reached"] not in [t["text"] for t in out["flow"]]   # she called the pharmacy, not her mom
    state = act(client, "pharmacist", "log", person="walter", outcome="ok")
    assert state["closing"]["lines"][0] == data.CLOSING["rosa"]["follow_up_help"].replace("{help}", data.WALTER_HELP[place])


def test_undo_takes_back_one_call_on_the_card_with_places(client, at_alert):
    act(client, "dana", "ask")
    act(client, "elena", "key", key="2")
    act(client, "pharmacist", "log", person="rosa", outcome="follow_up")
    act(client, "dana", "ring", what="pharmacy")
    act(client, "dana", "ring", what="ride")
    state = client.post("/api/demo/undo").json()
    assert state["referral"]["called"] == {"pharmacy": "10:07", "place": None}
    assert act(client, "dana", "ring", what="loaner")["referral"]["called"]["place"] == "loaner"


def test_mom_s_ac_card_takes_one_place_and_keeps_it(client, at_alert):
    """Rosa's AC: no pharmacy call on this card; the first place Dana calls is her choice, and the other is closed."""
    referral = act(client, "pharmacist", "log", person="rosa", outcome="ok")["referral"]
    assert referral["kind"] == "ac" and referral["pharmacy"] is None and referral["tip"] == data.REFERRAL["ac"]["tip"]
    act(client, "dana", "ring", expect=409, what="pharmacy")
    assert act(client, "dana", "ring", what="loaner")["referral"]["tip"] == data.REFERRAL["tip_after"]
    act(client, "dana", "ring", expect=409, what="ride")
    out = act(client, "dana", "arranged", what="ride")["outcome"]           # the call she made is what counts
    assert out["ending"] == "rosa_loaner"


# -- the storyline of Dec 5: the key, Dana's own call, the two closing rungs, Walter's own Thursday -----------------

def test_the_key_is_dana_s_own_answer_and_changes_what_elena_can_report(client):
    act(client, "dana", "permission")
    act(client, "dana", "demo_bottles")
    act(client, "dana", "confirm_medicines", names=["furosemide", "lisinopril", "quetiapine", "metformin", "atorvastatin", "sertraline"])
    assert client.get("/api/demo/state").json()["setup"]["has_key"] is True          # the default is Yes
    act(client, "dana", "set_key", expect=400, value="yes")
    assert act(client, "dana", "set_key", value=False)["setup"]["has_key"] is False
    act(client, "dana", "set_key", value=True)
    act(client, "dana", "finish_setup")
    act(client, "dana", "set_key", expect=409, value=False)                           # the texts have gone out
    act(client, "rosa", "reply", text="YES")
    state = act(client, "elena", "reply", text="YES")
    assert texts(state, "dana", "note") == [data.DANA_NOTES["setup_done_key"]]
    clock(client, to="Thu 10:07")
    act(client, "rosa", "reply", text="2")
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    clock(client, minutes=20)
    act(client, "elena", "key", expect=409, key="3")                                  # with a key she goes in: 1 or 2
    assert act(client, "elena", "key", key="2")["episodes"]["rosa"]["reason"] == "backup_says_help"


def test_a_neighbor_who_declined_has_no_key_on_file(client):
    state = _elena_declines(client)
    assert state["setup"]["has_key"] is False and texts(state, "dana", "note") == [data.DANA_NOTES["setup_done_no_contact"]]


def test_dana_s_own_unanswered_call_is_logged_once_and_the_alert_stays_open(client, at_alert):
    state = act(client, "dana", "call_mom", answer=False)
    assert state["dana_choice"]["called"] == "10:07" and state["episodes"]["rosa"]["state"] == "PRIMARY_ALERTED"
    assert texts(state, "dana", "status") == [data.DANA_NOTES["called"].format(time="10:07")]
    assert state["dana_choice"]["to"] == "Thu 10:37"                                  # HeatCare's 30 minutes run on
    state = act(client, "dana", "call_mom", answer=False)
    assert len(texts(state, "dana", "status")) == 1                                   # said once
    state = act(client, "dana", "call_mom", answer=True)                              # she picks up: "I reached her"
    assert state["outcome"]["path"] == "reached" and state["referral"]["kind"] == "ac"
    act(client, "dana", "call_mom", expect=409, answer=True)


def test_with_no_neighbor_dana_still_has_a_choice_and_the_last_rung(client):
    _elena_declines(client)
    clock(client, to="Thu 10:00")
    state = act(client, "rosa", "reply", text="3")
    assert state["dana_choice"] == {"to": "Thu 10:30", "timeout": 30, "alone": True, "called": None}
    act(client, "dana", "call_mom", answer=False)
    state = clock(client, to="Thu 10:30")                                             # nobody acts
    assert state["dana_choice"] is None and state["last_net"]["can_reach"]
    clock(client, minutes=30)
    state = act(client, "pharmacist", "silent", person="rosa")                        # her pharmacy logs nothing
    assert state["last_net"] is None and state["summary"]["why"] == "none" and state["hints"][0] == data.HINTS["summary_none"]
    say = state["summary"]["say"]
    assert say[1] == "It's 116°F today. At 10:00 AM she texted that she needs help, and no one has reached her since."
    assert say[2] == data.SUMMARY["say"]["medicines"] and len(say) == 3                # no door, no pharmacy call, no key
    act(client, "pharmacist", "silent", expect=409, person="rosa")
    state = act(client, "dana", "call_police")
    assert state["outcome"]["how"] == data.OUTCOME["police"]["how"]["alone_none"]
    assert state["outcome"]["other"] == data.OUTCOME["police"]["other_alone"] and state["outcome"]["bridge"] == data.BRIDGE_OPEN


def test_a_silent_rosa_is_described_as_silent_to_the_police(client):
    _to_thursday(client)
    clock(client, to="Thu 12:00")
    act(client, "dana", "ask")
    act(client, "elena", "key", key="2")
    state = act(client, "pharmacist", "log", person="rosa", outcome="no_action")
    assert state["summary"]["why"] == "none"
    assert state["summary"]["say"][1] == "It's 116°F today. She hasn't answered a text or a call since 10 this morning."
    state = act(client, "dana", "reached")                                            # she gets through after all
    assert state["summary"] is None and state["outcome"]["path"] == "reached_last" and state["referral"] is None


def test_the_ac_is_followed_up_on_every_ending_where_rosa_is_ok(client, at_alert):
    state = _elena_sees_her(client)
    assert state["referral"]["kind"] == "ac" and state["referral"]["done"] is None and state["closing"] is None
    assert [p["label"] for p in state["referral"]["places"]] == [p["label"] for p in data.PLACES]
    out = state["outcome"]
    state = act(client, "dana", "arranged")
    assert state["outcome"]["key"] == out["key"]                                      # the same ending, with one more sentence
    assert state["outcome"]["how"] == out["how"] + " " + data.OUTCOME["ac_arranged"]
    assert state["episodes"]["rosa"]["closed_by"] == "local_contact" and state["beat"]["kind"] == "ok_seen"
    clock(client, to="Thu 12:00")
    state = act(client, "walter", "key", key="1")
    assert state["closing"]["lines"] == [data.CLOSING["rosa"]["seen_ac"], data.CLOSING["walter"]["self"]]


def test_no_referral_when_the_ac_was_not_the_cause_or_911_was_called(client):
    _to_thursday(client)
    act(client, "rosa", "reply", text="3")
    assert _elena_sees_her(client)["referral"] is None
    act(client, "demo", "replay")
    act(client, "rosa", "reply", text="2")
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    clock(client, minutes=20)
    act(client, "elena", "key", key="2")
    state = act(client, "elena", "call_911")
    assert state["referral"] is None and state["summary"] is None
    clock(client, to="Thu 12:00")
    state = act(client, "walter", "key", key="1")
    assert state["closing"]["lines"][0] == data.CLOSING["rosa"]["help911"] and state["closing"]["notes"] == [data.CLOSING["never_911"]]


def test_walter_s_thursday_starts_again_when_the_stage_goes_to_his_street(client):
    _to_thursday(client)
    act(client, "demo", "walter_street", expect=409)                                  # Rosa's story comes first
    clock(client, to="Thu 12:00")                                                     # she never answers
    act(client, "dana", "reached")
    state = clock(client, to="Thu 12:30")
    assert state["episodes"]["walter"]["state"] == "NEEDS_PERSON" and state["walter_run"] == 0
    state = act(client, "demo", "walter_street")
    assert (state["day"], state["time"]) == ("Thu", "10:00") and state["walter_run"] == 1
    assert state["episodes"]["walter"]["state"] == "AWAITING_ELDER" and state["pending"]["walter"]["call"] == "first"
    assert state["episodes"]["rosa"]["state"] == "CONFIRMED" and state["outcome"]["path"] == "reached"   # her story stays as it ended
    state = act(client, "walter", "no_answer")
    state = clock(client, to="Thu 12:00")                                             # his second call is due again
    assert state["pending"]["walter"]["call"] == "second"
    state = act(client, "walter", "key", key="3")
    assert state["episodes"]["walter"]["state"] == "NEEDS_PERSON"
    act(client, "pharmacist", "log", expect=409, person="walter", outcome="no_action")   # not offered: nobody would take over
    state = act(client, "pharmacist", "log", person="walter", outcome="follow_up")
    assert state["rx_step"]["kind"] == "arrange" and state["closing"] is None
    state = act(client, "pharmacist", "arrange", person="walter", what="ride")
    assert state["closing"]["lines"][1] == data.CLOSING["walter"]["follow_up"].replace("{help}", data.WALTER_HELP["ride"])
    end = state["walter_outcome"]                                                     # his own ending screen: the 211 ride picture
    assert end["end"] == "follow_up" and end["ending"] == "walter_cooling" and end["pictures"] == ["w03-walter-cooling-center"]
    assert end["rows"][-1]["main"] and data.WALTER_HELP["ride"] in end["rows"][-1]["text"] and end["flow"][-1]["last"]


def test_walter_s_street_alone_can_be_played_again_from_his_ending(client):
    """The last screen offers "Try another path for Walter": only his Thursday starts again, and the same ending
    reached a second time is a new ending screen (its key differs), so the stage shows it again."""
    _to_thursday(client)
    act(client, "rosa", "reply", text="1")
    act(client, "demo", "walter_street")
    state = act(client, "walter", "key", key="1")
    first, rosa_end = state["walter_outcome"], {k: v for k, v in state["outcome"].items() if k != "bridge"}
    same = lambda st: {k: v for k, v in st["outcome"].items() if k != "bridge"} == rosa_end
    assert first["end"] == "self" and state["closing"]
    state = act(client, "demo", "walter_street")                                      # Try another path for Walter
    assert (state["day"], state["time"]) == ("Thu", "10:00") and state["walter_run"] == 2
    assert state["walter_outcome"] is None and state["closing"] is None
    assert state["pending"]["walter"]["call"] == "first" and same(state)   # Rosa's ending stays
    state = act(client, "walter", "key", key="1")                                     # the same ending again
    again = state["walter_outcome"]
    assert again["end"] == "self" and again["key"] != first["key"] and state["closing"]
    state = act(client, "demo", "walter_street")                                      # and a different path this time
    act(client, "walter", "no_answer")
    clock(client, to="Thu 12:00")
    act(client, "walter", "no_answer")
    state = act(client, "pharmacist", "log", person="walter", outcome="no_reach")
    state = act(client, "pharmacist", "retry", person="walter") if state["rx_step"]["can_retry"] else state
    state = act(client, "pharmacist", "log", person="walter", outcome="no_reach") if state["rx_step"] is None else state
    state = act(client, "pharmacist", "police", person="walter")
    assert state["walter_outcome"]["end"] == "police" and same(state)
    texts_ = client.get("/api/scenario").json()["texts"]["closing"]
    assert texts_["again_walter"] == "Try another path for Walter" and texts_["again_rosa"] == "Try another path for Rosa"


def test_walter_can_be_tried_again_once_before_police_are_asked(client):
    _to_thursday(client)
    act(client, "rosa", "reply", text="1")
    act(client, "walter", "key", key="2")
    state = act(client, "pharmacist", "log", person="walter", outcome="no_reach")
    step = state["rx_step"]
    assert step["can_retry"] and step["say"][1] == "At 10:00 AM he told an automated call his AC isn't working, and he hasn't answered since."
    assert "Walter Brandt" in step["say"][0] and "95 Ocotillo Shade Court" in step["say"][0]
    state = act(client, "pharmacist", "retry", person="walter")
    assert state["rx_step"] is None and state["can"]["pharmacist_log"] == ["walter"]
    state = act(client, "pharmacist", "log", person="walter", outcome="no_reach")
    assert state["rx_step"]["kind"] == "police" and not state["rx_step"]["can_retry"]
    act(client, "pharmacist", "retry", expect=409, person="walter")
    state = act(client, "pharmacist", "police", person="walter")
    assert state["closing"]["lines"][1] == data.CLOSING["walter"]["police_ac"]


def test_the_scenario_carries_the_slogan_and_the_key_question(client):
    texts_ = client.get("/api/scenario").json()["texts"]
    assert texts_["slogan"] == "AI doesn't knock on the door. People do. HeatCare makes sure someone knows to knock."
    assert texts_["key"]["question"] == "Does Elena have a key to Mom's home?" and texts_["key"]["default"] is True
    assert texts_["pharmacist_outcomes_alone"] == ["ok", "follow_up", "no_reach"]
    assert "never dials" in texts_["simulated_note"]


def test_the_result_card_says_dana_called_first_when_she_did(client, at_alert):
    act(client, "dana", "call_mom", answer=False)
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    clock(client, minutes=20)
    state = act(client, "elena", "key", key="1")
    assert state["outcome"]["path"] == "asked"
    assert state["outcome"]["how"].startswith(data.OUTCOME["asked"]["how_called"]) and "at once" not in state["outcome"]["how"]


def test_every_ending_picture_has_a_file_name_and_the_ac_line_ends_at_a_cooling_center():
    """Ending pictures are named in one place; Rosa's AC line ends with a 211 ride (user, Dec 7)."""
    names = [f for files in data.ENDING["pictures"].values() for f in files]
    assert len(names) == len(set(names)) == 18       # w06-walter-911, e09-rosa-ac-loaner added Dec 7
    assert "211 ride to a cooling center" in data.OUTCOME["ac_arranged"] and data.PLACES[0]["key"] == "ride"
    assert all("stays open" not in line for line in [*data.CLOSING["rosa"].values(), *data.CLOSING["walter"].values()])
    assert data.ending_files().get("ending-911") == "ending-911.jpg"


def test_walter_help_offers_911_on_the_same_call_and_he_chooses():
    """Walter presses 3: HeatCare offers to put him through to 911 now; 9 connects (his choice), hanging up keeps the
    pharmacy path (user, Dec 7). Nothing is dialed, and the engine itself is unchanged."""
    s = data.ENDING
    assert "walter_911" in s["pictures"] and "911" in s["walter_title"]
    assert "never calls 911 on its own" in data.CLOSING["never_911_walter"]
    assert "(simulated)" in data.WALTER_911["connected"]


def test_walter_presses_9_after_saying_he_needs_help_and_reaches_911(client):
    _to_thursday(client)
    act(client, "rosa", "reply", text="1")
    state = act(client, "walter", "key", key="3")
    assert state["walter_offer"] is True and state["walter_911"] is None
    state = act(client, "walter", "connect_911")
    assert state["walter_offer"] is False and state["walter_911"]
    out = state["walter_outcome"]
    assert out["end"] == "911" and out["ending"] == "walter_911" and out["note"] == data.CLOSING["never_911_walter"]
    assert state["rx_step"] is None
    act(client, "walter", "connect_911", expect=409)


def test_walter_hangs_up_on_the_911_offer_and_his_pharmacy_path_goes_on(client):
    _to_thursday(client)
    act(client, "rosa", "reply", text="1")
    act(client, "walter", "key", key="3")
    state = act(client, "walter", "hang_up")
    assert state["walter_offer"] is False and state["walter_outcome"] is None
    state = act(client, "pharmacist", "log", person="walter", outcome="ok")
    assert state["closing"]["lines"][1] == data.CLOSING["walter"]["reached_help"]


def test_the_place_dana_calls_for_mom_s_ac_picks_the_ending(client, at_alert):
    """Rosa's AC: Dana's call to 211 ends at a cooling center; her call to the City of Mesa ends with an AC loaner
    (user, Dec 7). The card waits for a call before "I've arranged help"; the server takes a 211 ride if none is named."""
    state = act(client, "pharmacist", "log", person="rosa", outcome="ok")
    assert state["referral"]["need_call"] is True and state["referral"]["tip_after"] == data.REFERRAL["tip_after"]
    assert [p["icon"] for p in state["referral"]["places"]] == ["211", "city"]
    state = act(client, "dana", "arranged", what="loaner")
    out = state["outcome"]
    assert out["ending"] == "rosa_loaner" and out["pictures"] == ["e09-rosa-ac-loaner"]
    assert data.ENDING["did"]["loaner"] in out["did"] and data.OUTCOME["ac_arranged_loaner"] in out["how"]
    assert out["flow"][-1]["text"] == data.ENDING["flow"]["dana_loaner"]


def test_a_211_ride_is_the_cooling_center_ending(client, at_alert):
    act(client, "pharmacist", "log", person="rosa", outcome="ok")
    out = act(client, "dana", "arranged", what="ride")["outcome"]
    assert out["ending"] == "rosa_cooling" and data.ENDING["did"]["ride"] in out["did"]


@pytest.mark.no_key
def test_both_found_by_police_share_one_hospital_picture(client, at_alert):
    """Rosa and Walter both found by police in one play: Walter's ending shows them in one hospital room (b01)."""
    act(client, "dana", "ask")
    act(client, "elena", "key", key="1")
    clock(client, minutes=20)
    act(client, "elena", "key", key="3")
    act(client, "pharmacist", "log", person="rosa", outcome="no_reach")
    state = act(client, "dana", "call_police")
    assert state["outcome"]["pictures"] == ["e06a-rosa-police-found", "e06b-rosa-hospital"]
    clock(client, to="Thu 12:30")                                           # Walter answered neither call
    act(client, "pharmacist", "log", person="walter", outcome="no_reach")
    act(client, "pharmacist", "retry", person="walter")
    act(client, "pharmacist", "log", person="walter", outcome="no_reach")
    end = act(client, "pharmacist", "police", person="walter")["walter_outcome"]
    assert end["pictures"] == ["w05a-walter-police-found", "b01-both-hospital"]
    assert end["captions"] == [data.ENDING["captions"]["walter_police"][0], data.ENDING["captions"]["both_hospital"]]


def test_the_accuracy_card_shows_the_1000_label_run_once_there_is_one(tmp_path):
    """The large synthetic set comes first when a valid live run exists, even with a name completed (real numbers,
    Dec 7); a sample run never counts. Until then the 26-label run."""
    import json, shutil
    from scenario import data
    from pathlib import Path
    src = Path(data.__file__).resolve().parent.parent / "eval" / "results" / data.ACCURACY_FILE
    shutil.copy(src, tmp_path / data.ACCURACY_FILE)
    assert data.accuracy(tmp_path)["total"] == 26
    big = {"date": "2026-12-08", "model_id": "cloud-model-lite", "provider": "cloud", "valid": True, "gate_passed": False,
           "total_labels": 1000, "readable_labels": 700, "unreadable_labels": 300, "name_accuracy": 0.99,
           "abstention_rate": 0.99, "hidden_names_completed": 3, "baseline": {"name_accuracy": 0.4}, "by_category": {}}
    (tmp_path / "2026-12-08_sample_1000.json").write_text(json.dumps({**big, "provider": "sample"}))
    assert data.accuracy(tmp_path)["total"] == 26
    (tmp_path / "2026-12-08_cloud-api__cloud-model-lite_second-opinion_1000.json").write_text(json.dumps(big))
    acc = data.accuracy(tmp_path)
    assert acc["total"] == 1000 and acc["named"] == 693 and acc["completed"] == 3 and acc["baseline_named"] == 280
    # a larger set of the same day comes first (the user, Dec 8: 1,200 labels); a stopped run of it never does
    more = {**big, "total_labels": 1200, "readable_labels": 840, "unreadable_labels": 360}
    (tmp_path / "2026-12-08_cloud-api__cloud-model-lite_second-opinion_1200_invalid.json").write_text(json.dumps({**more, "valid": False}))
    assert data.accuracy(tmp_path)["total"] == 1000
    (tmp_path / "2026-12-08_cloud-api__cloud-model-lite_second-opinion_1200.json").write_text(json.dumps(more))
    assert data.accuracy(tmp_path)["total"] == 1200


def test_the_large_label_set_keeps_its_mix_at_any_size():
    import json, sys
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root / "eval"))
    import gen_labels_1000 as gen
    assert gen.counts_for(1000) == gen.COUNTS
    c = gen.counts_for(1200)
    assert sum(c.values()) == 1200 and c == {"clear": 336, "brand": 264, "misspelled": 240, "hidden": 240, "blurred": 120}
    expected = json.loads((root / "eval" / "expected_1200.json").read_text(encoding="utf-8"))
    assert len(expected) == 1200 and sum(e["readable"] for e in expected) == 840
    assert all(e["standard_name"] is None and e["hidden_name"] for e in expected if not e["readable"])


# -- one session per visitor (a public link: HEATCARE_SESSIONS=visitor) -----------------------------

def test_by_default_every_screen_shares_one_session(make_client):
    """A presenter's own computer: a phone and a laptop on the same server show the same story."""
    from fastapi.testclient import TestClient
    laptop = make_client()
    phone = TestClient(laptop.app)
    act(laptop, "demo", "quick_setup")
    assert phone.get("/api/demo/state").json()["setup"]["done"] is True
    assert "set-cookie" not in laptop.get("/api/demo/state").headers
    assert phone.get("/api/demo/state").json()["visitor"] is False      # a reload keeps the presenter's story


def test_on_a_public_link_each_visitor_has_their_own_story(make_client, monkeypatch):
    from fastapi.testclient import TestClient
    monkeypatch.setenv("HEATCARE_SESSIONS", "visitor")
    first = make_client()
    second = TestClient(first.app)
    act(first, "demo", "quick_setup")
    clock(first, to="Thu 10:07")
    theirs = second.get("/api/demo/state").json()
    assert theirs["setup"]["done"] is False and theirs["day"] == "Mon"
    mine = first.get("/api/demo/state").json()                 # the same visitor keeps their story
    assert mine["setup"]["done"] is True and mine["day"] == "Thu"
    assert mine["visitor"] is True                             # the stage resets it when the link is opened again
    second.post("/api/demo/reset")                             # one visitor's reset leaves the other's story alone
    assert first.get("/api/demo/state").json()["setup"]["done"] is True


def test_the_visitor_cookie_is_a_random_id_and_nothing_else(make_client, monkeypatch):
    monkeypatch.setenv("HEATCARE_SESSIONS", "visitor")
    client = make_client()
    cookie = client.get("/api/demo/state").headers["set-cookie"]
    assert re.match(r"heatcare_demo=[A-Za-z0-9_-]{16,64};", cookie) and "HttpOnly" in cookie and "SameSite=lax" in cookie
    client.cookies.set("heatcare_demo", "../../etc/passwd")    # an id that was not issued here is replaced, not used
    assert re.match(r"heatcare_demo=[A-Za-z0-9_-]{16,64};", client.get("/api/demo/state").headers["set-cookie"])


def test_old_visitor_sessions_are_dropped_first(make_client, monkeypatch):
    from api import demo_session
    monkeypatch.setenv("HEATCARE_SESSIONS", "visitor")
    monkeypatch.setattr(demo_session, "MAX_SESSIONS", 3)
    app = make_client().app
    kept = demo_session.get_session(app, "visitor-a")
    for name in ("visitor-b", "visitor-c"):
        demo_session.get_session(app, name)
    assert demo_session.get_session(app, "visitor-a") is kept  # used again: now the newest
    demo_session.get_session(app, "visitor-d")                 # the fourth pushes out the one unused longest (b)
    assert set(app.state.demo_sessions) == {"visitor-c", "visitor-a", "visitor-d"}
