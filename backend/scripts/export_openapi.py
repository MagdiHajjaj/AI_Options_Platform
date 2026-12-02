"""Export the API contract for documentation and frontend type generation."""

import json
from pathlib import Path

from options_platform.main import create_app

destination = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"
destination.write_text(json.dumps(create_app().openapi(), indent=2) + "\n", encoding="utf-8")
print(f"Exported {destination.name}")
