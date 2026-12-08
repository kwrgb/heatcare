"""
escalation/constants.py — Named constants and enumerations from §8.2.
"""

import datetime
from enum import Enum


# ---------------------------------------------------------------------------
# Timing constants
# ---------------------------------------------------------------------------

CHECKIN_TIME = datetime.time(10, 0)          # 10:00 local time
RETRY_TIME = datetime.time(12, 0)            # 12:00 local time
CALL_WINDOW_START = datetime.time(8, 0)      # 08:00
CALL_WINDOW_END = datetime.time(20, 0)       # 20:00

PRIMARY_TIMEOUT = datetime.timedelta(minutes=30)
BACKUP_RETRY = datetime.timedelta(minutes=10)
BACKUP_CALLBACK = datetime.timedelta(minutes=20)

# ---------------------------------------------------------------------------
# Daily contact caps
# ---------------------------------------------------------------------------

ELDER_DAILY_CONTACTS = 2    # scheduled contacts (10:00 and 12:00)
BACKUP_DAILY_CALLS = 4      # max automated calls to local contact per day

# ---------------------------------------------------------------------------
# States
# ---------------------------------------------------------------------------

class State(str, Enum):
    SCHEDULED = "SCHEDULED"
    AWAITING_ELDER = "AWAITING_ELDER"
    PRIMARY_ALERTED = "PRIMARY_ALERTED"
    BACKUP_CALLING = "BACKUP_CALLING"
    BACKUP_CHECKING = "BACKUP_CHECKING"
    NEEDS_PERSON = "NEEDS_PERSON"
    CONFIRMED = "CONFIRMED"
    EXPIRED = "EXPIRED"


# ---------------------------------------------------------------------------
# Reasons
# ---------------------------------------------------------------------------

class Reason(str, Enum):
    NONE = ""
    AC = "ac"
    HELP = "help"
    UNCLEAR = "unclear"
    NO_REPLY = "no_reply"
    BACKUP_SAYS_HELP = "backup_says_help"
    DOOR_NO_ANSWER = "door_no_answer"
    BACKUP_NO_REPORT = "backup_no_report"


# ---------------------------------------------------------------------------
# Open states (§8.3: "open state" means these five)
# ---------------------------------------------------------------------------

OPEN_STATES = frozenset({
    State.AWAITING_ELDER,
    State.PRIMARY_ALERTED,
    State.BACKUP_CALLING,
    State.BACKUP_CHECKING,
    State.NEEDS_PERSON,
})

# String values for dict-based episode compatibility
OPEN_STATE_VALUES = frozenset({s.value for s in OPEN_STATES})

# ---------------------------------------------------------------------------
# Sentinel used in state table rows that apply to any open state
# ---------------------------------------------------------------------------

OPEN = "OPEN"
