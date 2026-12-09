"""Configuration: load and validate environment variables."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


class ConfigError(Exception):
    """Raised when required configuration is missing or invalid."""


@dataclass(frozen=True)
class Config:
    backend: str
    api_key: str = ""
    base_url: str = ""
    model_id: str = ""

    def __repr__(self):  # never expose the key in logs
        return f"Config(backend={self.backend!r}, base_url={self.base_url!r}, model_id={self.model_id!r})"


def load_config(env=None) -> Config:
    """Read configuration from the environment (and .env). BACKEND=lehmus|gemini (default gemini)."""
    if env is None:
        load_dotenv(ROOT / ".env")
        env = os.environ
    backend = env.get("BACKEND", "gemini").strip().lower()
    if backend == "lehmus":
        prefix, base, model = "LEHMUS", "https://api.lehmus-ai.oulu.fi/v1", "jwwqblcgkizlhxjjbkcp"
    elif backend == "gemini":
        prefix, base, model = "GEMINI", "https://generativelanguage.googleapis.com/v1beta/openai/", "gemini-3.5-flash-lite"
    else:
        raise ConfigError(f"BACKEND must be 'lehmus' or 'gemini', got {backend!r}")
    key = env.get(f"{prefix}_API_KEY", "").strip()
    if not key:
        raise ConfigError(f"{prefix}_API_KEY is not set. Copy .env.example to .env and fill it in.")
    return Config(
        backend=backend,
        api_key=key,
        base_url=env.get(f"{prefix}_BASE_URL", "").strip() or base,
        model_id=env.get(f"{prefix}_MODEL_ID", "").strip() or model,
    )
