"""CLI entry point: python main.py "topic" [--auto]"""
import argparse
import asyncio
import sys

import truststore

truststore.inject_into_ssl()  # use the OS trust store (needed behind TLS-inspecting proxies)

from src.agents import make_model
from src.config import ROOT, ConfigError, load_config
from src.logging_utils import setup_logging
from src.workflow import InputError, run_workflow, validate_topic


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Research briefing team (Google ADK)")
    ap.add_argument("topic", help="research topic, 5-300 characters")
    ap.add_argument("--auto", action="store_true", help="skip the human plan approval")
    a = ap.parse_args(argv)
    try:
        topic = validate_topic(a.topic)
        cfg = load_config()
    except (InputError, ConfigError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    log = setup_logging(ROOT / "logs")
    log.info("Backend=%s model=%s", cfg.backend, cfg.model_id)
    try:
        out = asyncio.run(run_workflow(topic, make_model(cfg), ROOT / "output", auto=a.auto))
    except Exception as e:
        log.error("Run failed: %s: %s", type(e).__name__, e)
        return 1
    print(f"\n{(out / 'briefing.md').read_text()}\n\nArtifacts: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
