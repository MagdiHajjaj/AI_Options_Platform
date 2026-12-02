from datetime import date
from typing import Protocol

from options_platform.schemas.chains import ChainSnapshot


class SymbolNotFoundError(Exception):
    pass


class ProviderUnavailableError(Exception):
    public_message = "Options data is temporarily unavailable."


class ProviderAuthenticationError(ProviderUnavailableError):
    public_message = "Alpaca rejected the credentials. Check the paper-account key and secret."


class ProviderEntitlementError(ProviderUnavailableError):
    public_message = (
        "Alpaca denied access to the indicative feed or contract metadata. Check account access."
    )


class ProviderRateLimitError(ProviderUnavailableError):
    public_message = "Alpaca rate limit reached. Please wait and retry."


class ProviderCapacityError(ProviderUnavailableError):
    public_message = "The chain exceeded the request limit. Select a specific expiration and retry."


class OptionsDataProvider(Protocol):
    def get_expirations(self, symbol: str) -> list[date]:
        """Discover supported listed expirations before requesting quotes."""
        ...

    def get_chain(self, symbol: str, expiration: date | None = None) -> ChainSnapshot:
        """Return a normalized snapshot or a typed provider error."""
        ...
