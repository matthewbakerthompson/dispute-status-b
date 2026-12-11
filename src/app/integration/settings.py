"""Integration settings, read once from config/integration.yaml."""

from functools import cache
from pathlib import Path

import yaml

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "integration.yaml"


@cache
def load() -> dict:
    with CONFIG_PATH.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def interface_id() -> str:
    return load()["interface_id"]
