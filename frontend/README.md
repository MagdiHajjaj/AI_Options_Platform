# Frontend

Reserved for the future options dashboard, strategy builder, and scenario charts.
No frontend framework or dependencies are installed yet.

The backend exposes a versioned API at `/api/v1` and OpenAPI at `/openapi.json`.
When the frontend is added, generate its API types from OpenAPI and configure its
development origin in `backend/.env` using `OPTIONS_CORS_ORIGINS`.

Keep financial calculations in the backend so the dashboard and future AI tools
use the same deterministic engine. Never expose provider credentials in client code.
