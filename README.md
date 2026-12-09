# Research Briefing Team (Google ADK)

A multi-agent system that turns a research topic into a short, source-grounded Markdown briefing using real arXiv searches.

## Run

```bash
/opt/homebrew/bin/python3.13 -m venv .venv      # any Python 3.10-3.13
.venv/bin/pip install -r requirements.txt
cp .env.example .env                            # then put your own key in .env
.venv/bin/python research_team.py "multi-agent LLM orchestration"          # asks you to approve the plan
.venv/bin/python research_team.py "multi-agent LLM orchestration" --auto   # no human step
```

The briefing is printed and saved to `output/`. A sample run is in [output/](output/).

**Model backend.** The default is Gemini (`gemini-3.5-flash-lite` through Google's OpenAI-compatible endpoint). The project was developed on a machine that cannot reach the university network, so Lehmus AI (Gemma 4 31B) could not be used for the submitted run. Setting `BACKEND=lehmus` and `LEHMUS_API_KEY` switches to Lehmus, but that path has **not been tested**. `truststore` is used so HTTPS works behind TLS-inspecting proxies.

## Architecture

```
user topic
   |
 Planner  --plan-->  [human approves / gives feedback, loop]
   |
 ParallelAgent: Searcher 1 | Searcher 2 | Searcher 3   (arXiv tool)
   |  findings_1..3
 Writer --draft-->
   |
 LoopAgent (max 2): Reviewer (exit_loop tool when OK) -> Reviser
   |
 final briefing
```

Patterns (ADK native): `SequentialAgent` (pipeline), `ParallelAgent` (fan-out/aggregation), `LoopAgent` (generator-critic / iterative refinement). State flows between agents through `output_key` and `{key}` placeholders in instructions.

## Agents

| Agent | Role / objective | Input | Output (state key) | Tools | Stops when |
|---|---|---|---|---|---|
| planner | Split topic into 3 sub-questions | topic (+ human feedback) | `plan` | none | one plan produced; human approves |
| searcher_1..3 | Find papers for one sub-question | `plan` | `findings_i` | `search_arxiv` (max 3 calls each, enforced in code) | findings written or call limit hit |
| writer | Draft briefing from findings only | `plan`, `findings_*` | `draft` | none | one draft produced |
| reviewer | Check citations are grounded, coverage, length | `draft`, `findings_*` | `review` | `exit_loop` | approves (exit_loop) or loop hits 2 iterations |
| reviser | Fix the draft per review | `review`, `draft` | `draft` | none | one revision per iteration |

Limitations: search covers arXiv abstracts only (not full text); the Writer is told to cite only retrieved papers and the Reviewer checks this, but an LLM check is not a guarantee.

## Tools

- `search_arxiv(query)`: calls the public arXiv API; validates the query (3-200 chars), limits calls per agent, returns structured results, and returns an `error` dict instead of raising on network failure.
- `exit_loop()`: ends the review loop.

## Safety

No credentials in code (`.env` is git-ignored). Tool call counts and loop iterations are capped in code, not only in prompts. The only external call is the read-only arXiv API.

## Known issues

Output quality depends on the model; the reviewer may approve a draft above the 400-word target, and some arXiv results are only loosely relevant.
