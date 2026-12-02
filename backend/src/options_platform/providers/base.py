from typing import Protocol

from options_platform.schemas.chains import ChainSnapshot


class SymbolNotFoundError(Exception):
    pass


class ProviderUnavailableError(Exception):
    pass


class OptionsDataProvider(Protocol):
    def get_chain(self, symbol: str) -> ChainSnapshot:
        """Return a normalized snapshot or a typed provider error."""
        ...
