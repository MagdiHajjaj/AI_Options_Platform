# AI Options Platform

A local options research MVP with a FastAPI backend and TypeScript dashboard.
Build and compare eleven strategies, explore payoff and pre-expiry scenarios, price
European/American options, calculate Greeks, and solve implied volatility.
Market data can use clearly labeled synthetic fixtures or Alpaca's indicative feed.

## Repository layout

```text
AI_Options_platform/
|-- backend/
|   |-- src/options_platform/
|   |   |-- api/routes/       # HTTP endpoints
|   |   |-- core/            # Configuration
|   |   |-- schemas/         # Contracts, quotes, pricing inputs/outputs
|   |   |-- providers/       # Provider interface and packaged sample data
|   |   |-- services/        # Chain, pricing, and strategy workflows
|   |   |-- domain/          # Pure pricing, Greeks, IV, and payoff calculations
|   |   `-- main.py          # Application factory
|   |-- tests/
|   |-- scripts/            # OpenAPI export and reference generation
|   |-- .env.example
|   |-- pyproject.toml
|   `-- uv.lock
|-- frontend/               # TypeScript dashboard, charts, browser tests
`-- docs/                   # Architecture and API conventions
```

## Backend setup (PowerShell)

Prerequisites: Python 3.12 or newer and uv. Run from the repository root:

```powershell
cd backend
uv sync --locked
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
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

## Dashboard setup

Use Node.js 22.12+ or a supported newer release. Leave the backend running and
open a second terminal at the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open **http://127.0.0.1:5173**. Keep both terminals running; stop with Ctrl+C.
If connection fails, start the backend and use Retry connection.

The dashboard includes eleven editable strategies, payoff/scenario charts,
an expiration-first What-if view with chart hover details, optional before-expiry
time/volatility inputs, up to four comparison snapshots, a pricing lab,
and a quote explorer. The default Long Call has unlimited profit potential,
$500 max loss, and a $105 break-even price before fees, using synthetic assumptions.

For Alpaca, save paper-account credentials in `backend/.env`, restart the backend,
and choose **Market data → Data source → Alpaca indicative → Load chain**.
See [Alpaca setup and limitations](docs/alpaca-setup.md). Quotes are indicative,
not live OPRA exchange quotes. Strategy presets stay synthetic.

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
to an empty allowlist. Vite proxies `/api` to the backend on port 8000, so no CORS
change is needed for local development. Quote staleness defaults to 900 seconds.

Secrets, virtual environments, build output, and the private planning PDF are
ignored by Git. Never force-add the private PDF or environment secrets.

## Validation

Run from `backend/`:

```powershell
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv build
```

From `frontend/`:

```powershell
npm run build
npm run format:check
npx playwright install chromium
npm run test:e2e
```

Tests own ports 8765 and 5174. See [frontend setup](frontend/README.md) for using
installed Chrome instead of downloading Chromium.

## Scope and review

Alpaca indicative data is connected through an optional read-only adapter with
bounded caching and rate controls. Full real-time OPRA, production-scale rate
limits, accounts, persistence, AI, paper trading, and deployment remain future
work. American prices/Greeks are approximate; probability is model-dependent,
not a forecast. Discrete cash dividends, early assignment paths, and exit costs
are not modeled.

- [Architecture](docs/architecture.md)
- [Pricing, Greeks, and IV](docs/pricing-api.md)
- [Strategy analysis](docs/strategy-api.md)
- [Weeks 1–2 review checklist](docs/weeks-1-2-review.md)

## Account creation, AI builder and Strategy DNA (new)

The app now includes local email/password registration, persistent SQLite research
history, and an optional OpenAI Responses API integration. The original Options
chain, Strategy workspace and Pricing lab remain available without an account.

### Run locally on macOS/Linux

Terminal 1 (from the project root):

```bash
cd backend
uv sync --locked
[ -f .env ] || cp .env.example .env
uv run uvicorn options_platform.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2 (from the project root):

```bash
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173 and click **Sign in** > **Create account**. Use
**AI builder** > **Try sample parameters** > **Build & compare strategies** to
try the deterministic comparison without API keys. The frozen DEMO starts with
$5,000 available, a $300 modeled loss limit and a moderate rise within 45 days.
For a broader comparison, set the horizon to 80 days and the loss limit to $600.
Switch between lower loss and higher scenario profit and rebuild to compare
the rankings of long calls, bull call spreads and bull put spreads.

The builder screens up to three expirations, then ranks eligible positions
using your confirmed priorities. Each comparison shows the family winners,
top six overall, scenario profit, modeled probability, score breakdown and
maximum whole units within both limits. See the [comparison methodology](docs/ai-integration.md#ranking-version-1)
for the scoring assumptions and model limitations.

For natural-language extraction and AI explanation, edit `backend/.env`:

```dotenv
OPENAI_API_KEY=your_openai_api_key
OPTIONS_OPENAI_MODEL=Your preferred model 
```

Create an API key at https://platform.openai.com/api-keys. API usage is billed
separately from ChatGPT subscriptions. Select a model available to your project
that supports Structured Outputs. Restart the backend after changing `.env`.
To research non-DEMO symbols, also configure the existing Alpaca credentials
as described in `docs/alpaca-setup.md`.

The database is created on first account use at `backend/data/options.sqlite3`
(or `OPTIONS_DATABASE_PATH` if set). Do not commit the database or `.env`.
See [AI integration guide](docs/ai-integration.md) for architecture, endpoints,
limits and test instructions.
