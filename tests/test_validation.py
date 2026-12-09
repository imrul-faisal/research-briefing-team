import pytest

from src.config import ConfigError, load_config


def test_missing_key_gives_clear_error():
    with pytest.raises(ConfigError, match="GEMINI_API_KEY"):
        load_config({})


def test_missing_lehmus_key():
    with pytest.raises(ConfigError, match="LEHMUS_API_KEY"):
        load_config({"BACKEND": "lehmus"})


def test_bad_backend():
    with pytest.raises(ConfigError, match="BACKEND"):
        load_config({"BACKEND": "nope", "GEMINI_API_KEY": "k"})


def test_defaults_and_overrides():
    c = load_config({"GEMINI_API_KEY": "k"})
    assert c.backend == "gemini" and c.model_id
    c = load_config({"BACKEND": "lehmus", "LEHMUS_API_KEY": "k", "LEHMUS_MODEL_ID": "m"})
    assert c.model_id == "m" and "lehmus" in c.base_url


def test_key_not_in_repr():
    assert "secret123" not in repr(load_config({"GEMINI_API_KEY": "secret123"}))
