"""
api/settings.py — Environment settings.

Secrets come from environment variables (project rule 11). For local runs the
variables may be kept in a `.env` file at the project root, which is never
committed. This module reads that file without printing or logging any value.
"""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# The four variables that must be set before the watsonx provider is used (R2).
REQUIRED_FOR_WATSONX = (
    "WATSONX_API_KEY",
    "WATSONX_URL",
    "WATSONX_PROJECT_ID",
    "WATSONX_VISION_MODEL_ID",
)


def load_env_file(path: Path | None = None) -> list[str]:
    """
    Read KEY=VALUE lines from a .env file into os.environ.

    A variable that is already set in the environment is left alone.
    Returns the names (never the values) that were set from the file.
    Does nothing when HEATCARE_SKIP_DOTENV=1 (the test suite sets this, so a
    test can never make a live call by accident).
    """
    if os.environ.get("HEATCARE_SKIP_DOTENV") == "1":
        return []
    path = path or (ROOT / ".env")
    if not path.is_file():
        return []
    loaded = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value
            loaded.append(key)
    return loaded


def env(name: str) -> str:
    """Return a stripped environment value, or "" when it is not set."""
    return (os.environ.get(name) or "").strip()


def second_opinion_enabled() -> bool:
    """
    R4: the occlusion second opinion. On unless RECOGNIZE_SECOND_OPINION=0.

    The plan had it off by default. The Dec 1 evaluation showed that the model
    the team keeps completes a hidden name without it, so the safe setting is
    the default and turning it off has to be asked for.
    """
    return env("RECOGNIZE_SECOND_OPINION") != "0"
