"""Agent definitions and orchestration (Google ADK)."""
from google.adk.agents import LlmAgent, LoopAgent, ParallelAgent, SequentialAgent
from google.adk.models.lite_llm import LiteLlm

from .config import Config
from .tools import check_draft, exit_loop, search_arxiv

MAX_REVIEW_ITERATIONS = 2
N_SEARCHERS = 3


def make_model(cfg: Config):
    return LiteLlm(model="openai/" + cfg.model_id, api_base=cfg.base_url, api_key=cfg.api_key,
                   num_retries=10, timeout=90)


def build_agents(model):
    planner = LlmAgent(
        name="planner", model=model, output_key="plan",
        instruction=(
            "You are a research planner. Split the user's topic into exactly 3 distinct, searchable "
            "sub-questions. Output ONLY a numbered list '1. ...', '2. ...', '3. ...'. If the user gives "
            "feedback on a previous plan, revise the plan accordingly."))

    def searcher(i):
        return LlmAgent(
            name=f"searcher_{i}", model=model, output_key=f"findings_{i}", tools=[search_arxiv],
            instruction=(
                f"Research plan:\n{{plan}}\n\nYou handle sub-question {i} only. Use search_arxiv (1-3 calls, "
                "short keyword queries) to find relevant papers. Then output 3-5 bullet findings, each with "
                "paper title, year, arXiv id and one sentence of what it shows. Only report what the tool "
                "returned; never invent papers. If the tool fails, say so."))

    searchers = ParallelAgent(name="searchers", sub_agents=[searcher(i) for i in range(1, N_SEARCHERS + 1)])
    writer = LlmAgent(
        name="writer", model=model, output_key="draft",
        instruction=(
            "Write a concise research briefing (max 400 words) in Markdown on the user's topic, with a "
            "short intro, one section per sub-question and a 'References' list (title, year, arXiv id).\n"
            "Plan:\n{plan}\n\nFindings:\n{findings_1?}\n\n{findings_2?}\n\n{findings_3?}\n"
            "Use only the findings above; do not add papers not listed."))
    reviewer = LlmAgent(
        name="reviewer", model=model, output_key="review", tools=[check_draft, exit_loop],
        instruction=(
            "You review the draft. First call check_draft (it counts words and verifies that every cited "
            "arXiv id was really retrieved). Also check that each sub-question is covered. If check_draft "
            "reports ok and coverage is fine, call exit_loop and reply 'APPROVED'. Otherwise reply with a "
            "short list of the specific problems to fix (include the problems check_draft reported).\n"
            "Findings:\n{findings_1?}\n{findings_2?}\n{findings_3?}\n\nDraft:\n{draft}"))
    reviser = LlmAgent(
        name="reviser", model=model, output_key="draft",
        instruction=(
            "Review feedback:\n{review}\n\nCurrent draft:\n{draft}\n\nIf the feedback is 'APPROVED', output "
            "the draft unchanged. Otherwise output the full corrected draft only, fixing every issue."))
    loop = LoopAgent(name="review_loop", sub_agents=[reviewer, reviser], max_iterations=MAX_REVIEW_ITERATIONS)
    pipeline = SequentialAgent(name="pipeline", sub_agents=[searchers, writer, loop])
    return planner, pipeline
