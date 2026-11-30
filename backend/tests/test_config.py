from fastapi.testclient import TestClient

from options_platform.core.config import Settings
from options_platform.main import create_app


def test_environment_overrides_dotenv(monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("OPTIONS_APP_NAME=From file\nOPTIONS_DEBUG=false\n", encoding="utf-8")
    monkeypatch.setenv("OPTIONS_APP_NAME", "From environment")
    settings = Settings(_env_file=env_file)
    assert settings.app_name == "From environment"
    assert settings.debug is False


def test_cors_only_allows_configured_frontend():
    settings = Settings(_env_file=None, cors_origins=["http://localhost:3000"])
    with TestClient(create_app(settings)) as client:
        allowed = client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
        denied = client.get("/api/v1/health", headers={"Origin": "https://untrusted.example"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in denied.headers
