from datetime import date, datetime, timedelta

from options_platform.providers.base import OptionsDataProvider
from options_platform.schemas.chains import OptionsChain


class ExpirationNotFoundError(Exception):
    pass


def get_options_chain(
    provider: OptionsDataProvider,
    symbol: str,
    *,
    expiration: date | None,
    now: datetime,
    stale_after_seconds: int,
) -> OptionsChain:
    if now.utcoffset() is None:
        raise ValueError("Evaluation time must be timezone-aware")
    if stale_after_seconds <= 0:
        raise ValueError("Staleness threshold must be positive")
    snapshot = provider.get_chain(symbol, expiration=expiration)
    if snapshot.retrieved_at is not None:
        now = max(now, snapshot.retrieved_at)
    expirations = sorted({quote.contract.expiration for quote in snapshot.quotes})
    if expiration is not None and expiration not in expirations:
        raise ExpirationNotFoundError(str(expiration))

    quotes = []
    for original in snapshot.quotes:
        if expiration is not None and original.contract.expiration != expiration:
            continue
        quote = original.model_copy(deep=True)
        age = now - quote.quoted_at if quote.quoted_at is not None else None
        quote.is_stale = age is None or age > timedelta(seconds=stale_after_seconds)
        flags = set(quote.quality_flags) - {"stale_quote", "future_timestamp"}
        if age is None:
            flags.add("missing_timestamp")
        elif quote.is_stale:
            flags.add("stale_quote")
        if age is not None and age < timedelta(0):
            flags.add("future_timestamp")
        for field in ("bid", "ask", "last", "volume", "open_interest"):
            if getattr(quote, field) is None:
                flags.add(f"missing_{field}")
        quote.quality_flags = sorted(flags)
        quotes.append(quote)

    quotes.sort(key=lambda q: (q.contract.expiration, q.contract.strike, q.contract.option_type))
    warnings = list(snapshot.warnings)
    if snapshot.is_sample:
        warnings.append("Synthetic sample data; not live market quotes.")
    if any(q.quality_flags for q in quotes):
        warnings.append("Some quotes have quality flags; inspect each quote before use.")
    return OptionsChain(
        symbol=snapshot.symbol,
        source=snapshot.source,
        is_sample=snapshot.is_sample,
        as_of=snapshot.as_of,
        quotes=quotes,
        evaluated_at=now,
        stale_after_seconds=stale_after_seconds,
        available_expirations=expirations,
        warnings=warnings,
        feed=snapshot.feed,
        retrieved_at=snapshot.retrieved_at,
        expiration_from=snapshot.expiration_from,
        expiration_to=snapshot.expiration_to,
    )
