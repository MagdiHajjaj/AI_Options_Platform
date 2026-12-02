from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from options_platform.api.router import api_router
from options_platform.core.config import Settings
from options_platform.providers.alpaca import AlpacaOptionsProvider


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title=settings.app_name, version="0.1.0", debug=settings.debug)
    app.state.settings = settings
    app.state.alpaca_provider = (
        AlpacaOptionsProvider(
            settings.alpaca_api_key.get_secret_value(),
            settings.alpaca_secret_key.get_secret_value(),
        )
        if settings.alpaca_api_key and settings.alpaca_secret_key
        else None
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Authorization"],
    )
    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
