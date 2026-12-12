# Agent documentation table

The course slide (`AI Engineering - Agents.pptx`, this folder) uses the template's columns. This file uses the columns required by the project specification. Guardrails marked *code* are enforced in code; *prompt* only in the agent instruction.

| Agent | Role | Main objective | Input | Output | Tools | State/context | Communicates with | Stop or handoff condition |
|---|---|---|---|---|---|---|---|---|
| planner | Research planner | Split the topic into 3 distinct, searchable sub-questions | User topic; optional human feedback | Numbered plan (format: prompt only) | none | writes `plan` | Human (approval), then searchers via state | One plan; human approves or 3 revisions used |
| searcher_1, _2, _3 (parallel) | Literature retriever | Find arXiv papers for sub-question 1/2/3 and summarise them | `plan` | 3-5 findings with title, year, id | `search_arxiv` | reads `plan`; writes `findings_i`; per-agent search counter | Writer via state | Findings written, or 3 searches used (code) |
| writer | Briefing author | Write a <=400-word Markdown briefing with references from the findings only | `plan`, `findings_1..3` | Draft briefing | none | reads `plan`, `findings_*`; writes `draft` | Reviewer via state | One draft produced |
| reviewer | Critic | Check word count, citation grounding, coverage | `draft`, `findings_*` | `APPROVED` or problem list | `check_draft`, `exit_loop` | reads `draft`, `findings_*`; writes `review` | Reviser via state; ends loop with `exit_loop` | `exit_loop` approved (only if `check_draft` passes: code) or loop cap of 2 iterations (code) |
| reviser | Editor | Correct the draft according to the review | `review`, `draft` | Corrected draft (no new sources: prompt only) | none | reads `review`, `draft`; overwrites `draft` | Reviewer (next iteration) | One revision per iteration |
