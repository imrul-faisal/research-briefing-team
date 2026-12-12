"""Run the system on several topics with --auto behaviour and record simple metrics.

Usage: python evaluation/evaluate.py   (uses the real LLM and arXiv; about 5 runs)
Writes evaluation/results.csv, evaluation/results.md and per-topic artifacts in evaluation/runs/.
"""
import asyncio
import csv
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import truststore

truststore.inject_into_ssl()

from src.agents import make_model
from src.config import load_config
from src.logging_utils import setup_logging, slugify
from src.tools import ARXIV_ID, MAX_WORDS
from src.workflow import run_workflow

TOPICS = [
    "retrieval augmented generation evaluation",
    "LLM agent memory mechanisms",
    "prompt injection attacks on LLM agents",
    "multi-agent debate for reasoning",
    "small language models on edge devices",
]
RUNS = ROOT / "evaluation" / "runs"


def metrics(out: Path, seconds: float) -> dict:
    trace = [json.loads(line) for line in (out / "trace.jsonl").read_text().splitlines()]
    draft = (out / "briefing.md").read_text()
    retrieved = {i for r in trace if r["type"] == "retrieved_ids" for v in r.values() if isinstance(v, list)
                 for x in v for i in ARXIV_ID.findall(x)}
    cited = set(ARXIV_ID.findall(draft))
    calls = [r for r in trace if r["type"] == "tool_call"]
    headings = [h for h in re.findall(r"^#+\s*(.+)$", draft, re.M)
                if not re.match(r"(intro|reference|summary|conclusion)", h.strip(" *").lower())]
    final = next(r for r in trace if r["type"] == "final_check")
    return {
        "completed": True,
        "seconds": round(seconds),
        "searches": sum(c["tool"] == "search_arxiv" for c in calls),
        "review_rounds": sum(c["tool"] == "check_draft" for c in calls),
        "words": len(draft.split()),
        "within_limit": len(draft.split()) <= MAX_WORDS,
        "cited_ids": len(cited),
        "grounded_ids": len(cited & retrieved),
        "final_check_ok": final["ok"],
        "topic_sections": len(headings),
    }


def main():
    cfg = load_config()
    setup_logging(RUNS)
    rows = []
    for topic in TOPICS:
        t0 = time.time()
        row = {"topic": topic}
        try:
            out = asyncio.run(run_workflow(topic, make_model(cfg), RUNS, auto=True))
            row.update(metrics(out, time.time() - t0))
        except Exception as e:
            row.update({"completed": False, "error": type(e).__name__ + ": " + str(e)[:100]})
        print(row)
        rows.append(row)
    keys = ["topic", "completed", "seconds", "searches", "review_rounds", "words", "within_limit", "cited_ids",
            "grounded_ids", "final_check_ok", "topic_sections", "error"]
    with open(ROOT / "evaluation" / "results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, keys, restval="")
        w.writeheader()
        w.writerows(rows)
    lines = ["| " + " | ".join(keys[:-1]) + " |", "|" + "---|" * (len(keys) - 1)]
    lines += ["| " + " | ".join(str(r.get(k, "")) for k in keys[:-1]) + " |" for r in rows]
    (ROOT / "evaluation" / "results.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
