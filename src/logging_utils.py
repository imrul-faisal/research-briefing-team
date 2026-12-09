"""Logging and run-artifact helpers. Never log credentials."""
import json
import logging
import re
from pathlib import Path


def setup_logging(log_dir: Path) -> logging.Logger:
    log_dir.mkdir(parents=True, exist_ok=True)
    log = logging.getLogger("research_team")
    log.setLevel(logging.INFO)
    log.handlers.clear()
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    for h in (logging.FileHandler(log_dir / "run.log", mode="w"), logging.StreamHandler()):
        h.setFormatter(fmt)
        log.addHandler(h)
    return log


def slugify(text: str) -> str:
    return re.sub(r"\W+", "_", text.lower()).strip("_")[:40] or "topic"


class Trace:
    """Append-only JSONL record of handoffs, tool calls and tool results."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        path.write_text("")

    def add(self, **rec):
        with self.path.open("a") as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
