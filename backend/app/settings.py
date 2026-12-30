"""Read the model settings from the environment or the local .env file.

The NVIDIA key is only ever paired with NVIDIA's address, so a key for one
service cannot be sent to another.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
PROJECT = Path(__file__).resolve().parents[2]
COMPANIES = PROJECT / "backend" / "companies"
DATA = PROJECT / "data"
RUNS = PROJECT / "runs"
KEY_NAME = "NVIDIA_API_KEY"
SECOND_KEY_NAME = "NVIDIA_API_KEY_2"
MODEL_CHOICE = "NVIDIA_MODEL"
KEY_PREFIX = "nvapi-"
NVIDIA_URL = "https://integrate.api.nvidia.com/v1"
NVIDIA_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"


@dataclass(frozen=True)
class ModelSettings:
    base_url: str
    name: str
    api_keys: tuple[str, ...] = field(repr=False)


def read_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    lines = path.read_text().splitlines()
    pairs = [line.split("=", 1) for line in lines if "=" in line]
    return {
        name.strip(): value.strip().strip("\"'")
        for name, value in pairs
        if not name.lstrip().startswith("#")
    }


def load_model_settings(path: Path = ENV_FILE) -> ModelSettings:
    values = read_env_file(path) | dict(os.environ)
    found = (values.get(name, "") for name in (KEY_NAME, SECOND_KEY_NAME))
    api_keys = tuple(key for key in found if key.startswith(KEY_PREFIX))
    if not api_keys:
        raise RuntimeError(f"{KEY_NAME} is missing or is not an NVIDIA key")
    name = values.get(MODEL_CHOICE) or NVIDIA_MODEL
    return ModelSettings(NVIDIA_URL, name, api_keys)
