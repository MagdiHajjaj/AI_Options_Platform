from datetime import date
from importlib.resources import files

from pydantic import ValidationError

from options_platform.providers.base import ProviderUnavailableError, SymbolNotFoundError
from options_platform.schemas.chains import ChainSnapshot


class FixtureOptionsProvider:
    """Frozen synthetic data, never represented as current market quotes."""

    def get_chain(self, symbol: str, expiration: date | None = None) -> ChainSnapshot:
        if symbol != "DEMO":
            raise SymbolNotFoundError(symbol)
        try:
            payload = (
                files("options_platform.providers.data")
                .joinpath("demo.json")
                .read_text(encoding="utf-8")
            )
            return ChainSnapshot.model_validate_json(payload)
        except (OSError, ValidationError) as exc:
            raise ProviderUnavailableError("Sample data could not be loaded") from exc
