"""
api/providers/ — one interface, two implementations: watsonx and sample (§9.5).
"""

import logging

from api.providers.cloud import CloudProvider
from api.providers.second import SecondProvider
from api.providers.protocol import ProviderError, ProviderProtocol
from api.providers.sample import SampleProvider
from api.providers.watsonx import WatsonxProvider
from api.settings import REQUIRED_FOR_WATSONX, env

__all__ = ["CloudProvider", "SecondProvider", "ProviderError", "ProviderProtocol", "SampleProvider",
           "WatsonxProvider", "get_provider"]

log = logging.getLogger("heatcare.providers")


# Providers for another vendor's API, chosen with HEATCARE_PROVIDER=<name>.
OTHER_PROVIDERS = {
    "cloud": (CloudProvider, "CLOUD_API_KEY"),
    "second": (SecondProvider, "SECOND_API_KEY"),
}


def get_provider() -> ProviderProtocol:
    """
    Choose the provider from the environment (R2).

    The watsonx provider is returned only when WATSONX_API_KEY, WATSONX_URL,
    WATSONX_PROJECT_ID and WATSONX_VISION_MODEL_ID are all set. Otherwise, or
    when HEATCARE_PROVIDER=sample, the sample provider is returned, so the app
    runs with no credentials.
    """
    choice = env("HEATCARE_PROVIDER").lower()
    if choice == "sample":
        return SampleProvider()
    if choice in OTHER_PROVIDERS:
        # Chosen by name only (Dec 2). Without its key the app runs on sample.
        provider_class, key_name = OTHER_PROVIDERS[choice]
        if not env(key_name):
            log.info("Using the sample provider; not set: %s", key_name)
            return SampleProvider()
        try:
            return provider_class.from_env()
        except Exception as exc:  # pragma: no cover - defensive
            log.warning("Using the sample provider; %s could not start: %s", choice, type(exc).__name__)
            return SampleProvider()
    missing = [name for name in REQUIRED_FOR_WATSONX if not env(name)]
    if missing:
        # Names only. A value is never logged.
        log.info("Using the sample provider; not set: %s", ", ".join(missing))
        return SampleProvider()
    try:
        return WatsonxProvider.from_env()
    except Exception as exc:  # pragma: no cover - defensive
        log.warning("Using the sample provider; watsonx could not start: %s", type(exc).__name__)
        return SampleProvider()
