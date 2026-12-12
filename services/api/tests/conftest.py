import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_project_dict() -> dict:
    return json.loads((FIXTURES / "project.json").read_text(encoding="utf-8"))
