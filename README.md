# Research Briefing Team (Google ADK)

## Overview
A multi-agent system that turns a research topic into a short, source-grounded Markdown briefing. **Intended user:** a student or researcher who needs a quick, cited orientation in a topic. **Problem:** a single LLM prompt tends to invent references; here papers are retrieved from arXiv by tool calls, and a reviewer with a deterministic checker verifies length and that every cited arXiv id was actually retrieved.

- Framework: Google ADK `google-adk==2.14.1` (agents: `LlmAgent`, `SequentialAgent`, `ParallelAgent`, `LoopAgent`), LLM access through `litellm`.
- Python: tested with 3.13 only (ADK does not work with 3.14 here). Other versions were not tested.
- All code in this repository was newly written for this project; nothing is reused from earlier assignments.

## Architecture and orchestration pattern

```
topic -> Planner --plan--> [human approves / gives feedback (max 3 revisions)]
      -> ParallelAgent: Searcher 1 | Searcher 2 | Searcher 3   (search_arxiv)
      -> Writer --draft--> LoopAgent (max 2 iterations): Reviewer (check_draft, exit_loop) -> Reviser
      -> briefing.md
```

The human step is a plain CLI gate in `src/workflow.py` (not an ADK feature): the Planner agent runs, the user sees the plan and presses Enter or types feedback, which is sent back to the Planner; after approval the rest runs as one ADK pipeline over the same session state. `--auto` skips the gate and every other step stays agent-driven.

Combined native ADK patterns: **sequential workflow** (plan, research, write, review), **parallel fan-out/aggregation** (three independent sub-questions), **generator-critic / iterative refinement loop** (writer, reviewer, reviser), plus an optional **human-in-the-loop** approval of the plan. Parallel search lowers latency and gives each searcher one focused task; the dependent stages must be sequential; a separate critic catches errors the writer makes in its own output; all loops are bounded.

## Agents
Full table with all required columns: [documentation/agent_table.md](documentation/agent_table.md) (the filled course slide is in `documentation/`).

| Agent | Role | Reads (state) | Writes (state) | Tools | Stops / hands off when |
|---|---|---|---|---|---|
| planner | Splits topic into 3 sub-questions | user topic/feedback | `plan` | none | plan produced; human approves or 3 revisions used |
| searcher_1..3 | Find arXiv papers for sub-question *i* | `plan` | `findings_i` | `search_arxiv` | findings written or 3 searches used |
| writer | Drafts briefing (<=400 words) only from findings | `plan`, `findings_*` | `draft` | none | one draft |
| reviewer | Verifies the draft | `draft`, `findings_*` | `review` | `check_draft`, `exit_loop` | approves via `exit_loop` or loop cap (2) |
| reviser | Fixes draft per review | `review`, `draft` | `draft` | none | one revision per iteration |

## Tools (`src/tools.py`)
- `search_arxiv(query)`: public arXiv API. Validates the query (3-200 chars), max 3 calls per agent (enforced in code), 30 s timeout, 3 attempts with exponential backoff, a 3 s minimum gap between arXiv requests (shared lock, because the searchers run in parallel), a descriptive `User-Agent`, returns `{"results": [...]}` or `{"error": ...}` instead of raising.
- `check_draft()`: deterministic check of the current draft: word count <= 400, at least one arXiv id cited, and every cited id was returned by `search_arxiv` (ids are stored in state by the tool itself, not taken from the searchers' written text).
- `exit_loop()`: ends the review loop; **refuses** unless `check_draft` passes (enforced in code, not only in the prompt).

## State and message flow
Agents communicate only through ADK session state (`output_key` -> `{key}` placeholders in the next agent's instruction). `output/<topic>/` keeps every intermediate result (`plan.md`, `findings_i.md`, `review.md`, `briefing.md`) plus `trace.jsonl` (request, human feedback, each agent finishing, every tool call and result, final check) and `logs/run.log`.

## Stopping conditions
Plan revisions <= 3; searches <= 3 per searcher; review loop <= 2 iterations; timeout 900 s for the research pipeline (searchers, writer, review loop; the planner is bounded by the per-call timeout and revision cap, the human prompt is not timed); LLM calls have a 90 s timeout and `num_retries=10`. If the loop ends with an unresolved problem, a warning is logged and the `final_check` is recorded in the trace.

## Install and configure
```bash
python3.13 -m venv .venv                        # tested with Python 3.13
.venv/bin/pip install -r requirements.txt
cp .env.example .env                            # then fill in your own key (never commit .env)
```
Environment variables (see `.env.example`): `BACKEND` (`gemini` default, or `lehmus`), `GEMINI_API_KEY` / `GEMINI_MODEL_ID`, `LEHMUS_API_KEY` / `LEHMUS_BASE_URL` / `LEHMUS_MODEL_ID`. Missing configuration gives a clear error and exit code 2.

**Model backend.** The default is Gemini (`gemini-3.5-flash-lite`) through its OpenAI-compatible endpoint; the course instructor confirmed that using another API instead of Lehmus AI is acceptable. Lehmus AI is reachable only from the university network or VPN, which the development machine (employer-managed, mandatory Zscaler) could not use, so all submitted runs, tests and evaluation used Gemini. An optional Lehmus configuration (`BACKEND=lehmus`, model id `jwwqblcgkizlhxjjbkcp`, Gemma 4 31B; verify the id on the course page) exists but has **not been validated**; if Lehmus only serves `/v1/responses` it may need adjustment.

## Run
```bash
.venv/bin/python main.py "Evaluating LLM agent frameworks"          # interactive: approve or revise the plan
.venv/bin/python main.py "LLM agents tool use reliability" --auto   # no human step
```
Output: briefing printed and saved in `output/<topic>/briefing.md` (git-ignored; committed copies are in `examples/`). Empty or malformed topics (not 5-300 characters) are rejected with exit code 2; a failed run exits with code 1 and logs the error.

## Tests
```bash
.venv/bin/python -m pytest -q
```
36 tests, no network or LLM calls (mocked): tool input validation, tool errors, retry/backoff, call limit, `exit_loop` refusal, missing env vars, empty/malformed input, state and output-file creation, plan-revision cap, agent failure propagation, agent structure and loop cap.

## Observations from actual runs ([examples/](examples/))
The two example runs were recorded before the checker was changed to use tool-returned ids (see Evaluation for runs with the final code). Two complete runs with `gemini-3.5-flash-lite`; both exited with code 0.
- `run_auto`: the first draft had 531 words; the reviewer's `check_draft` call reported "531 words, limit is 400", the reviser shortened it to 311, the second check passed and `exit_loop` approved.
- `run_interactive`: the human gave feedback ("focus on benchmarks and evaluation"), the planner revised the plan, then the human approved; the final briefing had 369 words and passed the final check.
- Each searcher made 1-3 real arXiv calls (see `trace.jsonl`).

## Evaluation ([evaluation/](evaluation/))
`python evaluation/evaluate.py` runs 5 topics with the real LLM and arXiv (about 6 minutes) and writes `results.csv`/`results.md`, plus each run's artifacts in `evaluation/runs/`. Result with the final code (Gemini, one run per topic):

| topic | completed | seconds | searches | review_rounds | words | within_limit | cited_ids | grounded_ids | final_check_ok | topic_sections |
|---|---|---|---|---|---|---|---|---|---|---|
| retrieval augmented generation evaluation | True | 89 | 5 | 1 | 365 | True | 2 | 2 | True | 3 |
| LLM agent memory mechanisms | True | 55 | 6 | 2 | 382 | True | 8 | 8 | True | 3 |
| prompt injection attacks on LLM agents | True | 58 | 4 | 2 | 377 | True | 6 | 6 | True | 3 |
| multi-agent debate for reasoning | True | 61 | 7 | 2 | 347 | True | 7 | 7 | True | 3 |
| small language models on edge devices | True | 66 | 8 | 2 | 287 | True | 4 | 4 | True | 3 |

In 4 of 5 runs the first draft failed `check_draft` (583, 559, 419 and 406 words, all over the 400 limit; no ungrounded ids), and the review loop fixed all of them, so the "all within 400 words" result below is largely produced by the checker, not by the writer. All 5 runs completed, stayed within the caps, kept to <=400 words and had every cited id returned by the tool (grounding 27/27 cited ids). `topic_sections` counts non-intro/reference headings as a rough proxy for covering the 3 sub-questions; it does not measure quality. The sample is small (5 topics, one run each), there is no human relevance rating and no single-agent baseline. The first topic cited only 2 papers, so the briefing is thin there.

## Known limitations
- The checker verifies word count and arXiv ids only; it does not verify that author names or claims in the text match the papers, and the coverage/relevance review is LLM-based and can be wrong. Search relevance depends on arXiv keyword search; some results are only loosely relevant.
- Only abstracts are used. Output quality depends on the model. The evaluation covers 5 topics, one run each, with no human relevance rating and no single-agent baseline.
- Lehmus backend not validated (see above). Parallel/Loop/Sequential agents emit ADK deprecation warnings in 2.14.1 but work.

## Security note
No credentials in code, logs, examples or Git history (`.env` is git-ignored; `.env.example` has empty values; `Config.__repr__` hides the key; logs record tool calls but no headers or environment values). The only external call besides the LLM is the read-only arXiv API; arXiv text is untrusted, but no tool can write or execute anything beyond the briefing file. Only public abstracts and the topic are sent to the LLM provider.
