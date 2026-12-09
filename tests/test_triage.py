"""Tests for rules/triage.py (pharmacy list order) and eval/triage_backtest.py."""

from rules.triage import explain, rank, score
from eval import triage_backtest as tb


def row(**kw):
    base = {"reason": "no_reply", "state": "NEEDS_PERSON", "tier_a_count": 0,
            "has_primary": True, "has_local_contact": True, "heat_risk": 3, "flagged_at": 720}
    return {**base, **kw}


def test_points_add_up_and_explain():
    points, parts = score(row(reason="help", tier_a_count=3, has_primary=False, has_local_contact=False, heat_risk=4))
    assert points == 4 + 2 + 1 + 1                      # medicines are not points
    assert explain({"parts": parts}) == ("Asked for help +4 · No one else is handling it +2 · "
                                         "No family or neighbor on file +1 · Level 4 heat today +1")


def test_report_of_trouble_outranks_silence():
    assert score(row(reason="backup_says_help"))[0] > score(row(reason="ac"))[0] > score(row(reason="door_no_answer"))[0]
    assert score(row(reason="door_no_answer"))[0] == score(row(reason="no_reply"))[0]


def test_medicines_break_ties_but_never_jump_a_reported_problem():
    out = rank([row(id="silent_meds", tier_a_count=3, flagged_at=600), row(id="ac_none", reason="ac", flagged_at=700),
                row(id="silent_none", flagged_at=500)])
    assert [r["id"] for r in out] == ["ac_none", "silent_meds", "silent_none"]
    capped = rank([row(id="five", tier_a_count=5, flagged_at=700), row(id="two", tier_a_count=2, flagged_at=600)])
    assert [r["id"] for r in capped] == ["two", "five"]                     # counted up to 2, then who waited longer
    plain = rank([row(id="a", tier_a_count=2, flagged_at=700), row(id="b", flagged_at=600)], use_medicines=False)
    assert [r["id"] for r in plain] == ["b", "a"]


def test_ties_go_to_who_waited_longer():
    out = rank([row(id="late", flagged_at=800), row(id="early", flagged_at=700)])
    assert [r["id"] for r in out] == ["early", "late"] and [r["rank"] for r in out] == [1, 2]


def test_backtest_is_reproducible_and_beats_unsorted():
    a = tb.summarize([tb.one_day(d, 300, 3) for d in range(10)])
    b = tb.summarize([tb.one_day(d, 300, 3) for d in range(10)])
    assert a == b
    hc, alpha = a["orders"]["heatcare"]["first_10_calls"], a["orders"]["alphabetical"]["first_10_calls"]
    assert hc["calls_to_people_who_were_fine_share"] < alpha["calls_to_people_who_were_fine_share"]
    no_meds = a["orders"]["heatcare_no_meds"]["first_10_calls"]
    assert hc["at_risk_reached_share"] >= no_meds["at_risk_reached_share"] - 0.03   # the tie-break costs (almost) no at-risk reach


def test_her_own_words_are_not_erased_by_a_later_silence():
    p, parts = score(row(reason="door_no_answer", said="ac"))
    assert parts[0] == ("AC not working", 3)
    assert score(row(reason="backup_says_help", said="ac"))[1][0] == ("Neighbor says help is needed", 4)
