import pytest
from fastapi.testclient import TestClient

from options_platform.core.config import Settings
from options_platform.main import create_app


@pytest.fixture
def client():
    settings = Settings(_env_file=None, environment="test", cors_origins=[])
    with TestClient(create_app(settings)) as test_client:
        yield test_client
