# AI Options Platform

A new options analysis platform. The initial backend foundation includes a
FastAPI application, environment configuration, validated option/quote/pricing
schemas, a synthetic options chain endpoint, and tests. Financial calculations
and live data integration come next.

## Repository layout

```text
AI_Options_platform/
|-- backend/
|   |-- src/options_platform/
|   |   |-- api/routes/       # HTTP endpoints
|   |   |-- core/            # Configuration
|   |   |-- schemas/         # Contracts, quotes, pricing inputs/outputs
|   |   |-- providers/       # Provider interface and packaged sample data
|   |   |-- services/        # Chain filtering and quote quality checks
|   |   |-- domain/          # Future deterministic calculations
|   |   `-- main.py          # Application factory
|   |-- tests/
|   |-- .env.example
|   |-- pyproject.toml
|   `-- uv.lock
|-- frontend/               # Reserved for the dashboard
`-- docs/                   # Architecture and API conventions
```

## Backend setup (PowerShell)

Prerequisites: Python 3.12 or newer and uv. Run from the repository root:

```powershell
cd backend
uv sync --locked
Copy-Item .env.example .env
uv run uvicorn options_platform.main:app --reload --host 127.0.0.1 --port 8000
```

Copy the environment template only on first setup; preserve any existing `.env`.
`uv sync` creates an isolated `backend/.venv` and installs development tools.
The committed lockfile pins the resolved dependencies for repeatable installs.
If uv is missing, install it with `python -m pip install uv`.

- Health: http://127.0.0.1:8000/api/v1/health returns `{"status":"ok"}`.
- Interactive API documentation: http://127.0.0.1:8000/docs
- OpenAPI: http://127.0.0.1:8000/openapi.json

In a second terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

The health endpoint checks process liveness only. No database, API keys, or data
provider account is needed for this setup.

## Try the options chain

With the server running, open `/docs` and use **GET /api/v1/options/chains/{symbol}**
with symbol `DEMO`. It returns 12 synthetic calls and puts across three strikes
and two expirations. The quotes are a frozen sample, not current market data.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/options/chains/DEMO
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/options/chains/DEMO?expiration=2027-01-15'
```

The filtered response contains six quotes. Unknown symbols and unavailable
expirations return 404; invalid dates return 422. Missing bid/ask and other fields
remain null, with per-quote quality flags. See [the chain API guide](docs/options-chain-api.md)
for timestamp, staleness, and provider behavior.

## Configuration

Settings load from `backend/.env`; process environment variables take precedence.
See `backend/.env.example`. Debug defaults to false and cross-origin access defaults
to an empty allowlist. When a frontend exists, set its specific origin, for example:

```dotenv
OPTIONS_CORS_ORIGINS=["http://localhost:3000"]
```

Secrets, virtual environments, build output, and the private planning PDF are
ignored by Git. Never force-add the private PDF or environment secrets.

## Validation

Run from `backend/`:

```powershell
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

See [architecture and schema conventions](docs/architecture.md) for module
boundaries, units, and the scope of the foundation. No pricing endpoints,
frontend application, authentication, or live market data are implemented yet.
