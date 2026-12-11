"""Settings read from config/integration.yaml."""

from functools import cache
from pathlib import Path

import yaml

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "integration.yaml"


@cache
def load() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))


def interface_id() -> str:
    return load()["interface_id"]
