import os
from functools import lru_cache
from pathlib import Path

import yaml


@lru_cache
def load() -> dict:
    path = Path(os.environ.get("INTEGRATION_CONFIG", Path(__file__).parents[3] / "config" / "integration.yaml"))
    return yaml.safe_load(path.read_text())
