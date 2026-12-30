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
NVIDIA_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"


@dataclass(frozen=True)
class ModelSettings:
    """How to reach the model.

    Attributes:
        base_url: The address of the service.
        name: The model that answers.
        api_keys: The keys that take turns. Never shown when printed.
    """

    base_url: str
    name: str
    api_keys: tuple[str, ...] = field(repr=False)


def read_env_file(path: Path) -> dict[str, str]:
    """Read NAME=value lines, without comments and quotes."""
    if not path.exists():
        return {}
    lines = path.read_text().splitlines()
    pairs = [line.split("=", 1) for line in lines if "=" in line]
    return {
        name.strip(): value.strip().strip("\"'")
        for name, value in pairs
        if not name.lstrip().startswith("#")
    }


def read_keys(values: dict[str, str]) -> tuple[str, ...]:
    """Return the NVIDIA keys among the settings, and nothing else."""
    found = (values.get(name, "") for name in (KEY_NAME, SECOND_KEY_NAME))
    return tuple(key for key in found if key.startswith(KEY_PREFIX))


def has_model_key(path: Path = ENV_FILE) -> bool:
    """Tell whether live questions can reach the model."""
    return bool(read_keys(read_env_file(path) | dict(os.environ)))


def load_model_settings(path: Path = ENV_FILE) -> ModelSettings:
    """Read the keys and the model name. The environment wins over the file.

    Args:
        path: The local settings file. It may be missing.

    Raises:
        RuntimeError: There is no NVIDIA key.
    """
    values = read_env_file(path) | dict(os.environ)
    api_keys = read_keys(values)
    if not api_keys:
        raise RuntimeError(f"{KEY_NAME} is missing or is not an NVIDIA key")
    name = values.get(MODEL_CHOICE) or NVIDIA_MODEL
    return ModelSettings(NVIDIA_URL, name, api_keys)
