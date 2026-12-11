from fastapi import APIRouter

from options_platform.api.routes.accounts import router as accounts_router
from options_platform.api.routes.ai import router as ai_router
from options_platform.api.routes.chains import router as chains_router
from options_platform.api.routes.health import router as health_router
from options_platform.api.routes.pricing import router as pricing_router
from options_platform.api.routes.strategies import router as strategies_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(chains_router)
api_router.include_router(pricing_router)
api_router.include_router(strategies_router)

api_router.include_router(accounts_router)
api_router.include_router(ai_router)
