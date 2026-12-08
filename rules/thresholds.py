"""
rules/thresholds.py — Alert threshold logic (§10.1).

When to alert (a product decision, not a clinical standard):

  HeatRisk >= 3                                     → alert
  HeatRisk == 2 and (tier_a_present OR no_working_ac OR lives_alone) → alert
  HeatRisk == 2 and none of the above               → app_only
  HeatRisk <= 1                                      → none

Check-ins (§8) run on days at HeatRisk 3 or above.
"""


def alert_level(
    heatrisk: int,
    tier_a_present: bool = False,
    working_ac: bool = True,
    lives_alone: bool = False,
) -> str:
    """
    Return the alert level: "alert", "app_only", or "none".

    Parameters
    ----------
    heatrisk       : NWS HeatRisk level (0–4+)
    tier_a_present : True if any tier-A medicine is in the person's list
    working_ac     : True if the person has working air conditioning
    lives_alone    : True if the person lives alone
    """
    if heatrisk >= 3:
        return "alert"
    if heatrisk == 2:
        if tier_a_present or not working_ac or lives_alone:
            return "alert"
        return "app_only"
    return "none"


def checkin_required(heatrisk: int) -> bool:
    """Return True when an automated check-in should be sent (HeatRisk >= 3)."""
    return heatrisk >= 3
