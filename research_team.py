"""Research briefing team (Google ADK).

Planner -> [human approves plan] -> 3 parallel Searchers (arXiv tool) -> Writer -> Reviewer/Reviser loop.
Usage: python research_team.py "your topic" [--auto]
"""
import argparse
import asyncio
import os
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import truststore

truststore.inject_into_ssl()  # use the OS trust store (needed behind TLS-inspecting proxies)

from dotenv import load_dotenv
from google.adk.agents import LlmAgent, LoopAgent, ParallelAgent, SequentialAgent
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import ToolContext
from google.genai import types

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")
OUT = HERE / "output"
MAX_SEARCHES = 3  # per searcher, enforced in code
ATOM = "{http://www.w3.org/2005/Atom}"


def make_model():
    if os.environ.get("BACKEND") == "lehmus":
        return LiteLlm(model="openai/jwwqblcgkizlhxjjbkcp", api_base="https://api.lehmus-ai.oulu.fi/v1",
                       api_key=os.environ["LEHMUS_API_KEY"], num_retries=10, timeout=90)
    return LiteLlm(model="openai/" + os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
                   api_base="https://generativelanguage.googleapis.com/v1beta/openai/",
                   api_key=os.environ["GEMINI_API_KEY"], num_retries=10, timeout=90)


def search_arxiv(query: str, tool_context: ToolContext) -> dict:
    """Search arXiv for papers. Returns up to 4 results with title, authors, year, id, summary.

    Args:
        query: Short keyword query, e.g. "multi-agent LLM orchestration".
    """
    query = (query or "").strip()
    if not 3 <= len(query) <= 200:
        return {"error": "query must be 3-200 characters"}
    n = tool_context.state.get("searches:" + tool_context.agent_name, 0)
    if n >= MAX_SEARCHES:
        return {"error": f"Search limit ({MAX_SEARCHES}) reached. Write your findings now."}
    tool_context.state["searches:" + tool_context.agent_name] = n + 1
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(
        {"search_query": "all:" + query, "max_results": 4, "sortBy": "relevance"})
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            root = ET.fromstring(r.read())
    except Exception as e:  # network errors are returned to the agent, not raised
        return {"error": f"arXiv request failed: {e}"}
    papers = []
    for e in root.findall(ATOM + "entry"):
        g = lambda t: " ".join((e.findtext(ATOM + t) or "").split())
        papers.append({
            "title": g("title"),
            "authors": ", ".join(a.findtext(ATOM + "name") for a in e.findall(ATOM + "author"))[:120],
            "year": g("published")[:4],
            "id": g("id"),
            "summary": g("summary")[:600],
        })
    return {"results": papers}


def exit_loop(tool_context: ToolContext) -> dict:
    """Call when the draft is accurate, grounded in the sources and well-formed."""
    tool_context.actions.escalate = True
    return {"status": "approved"}


def build_agents():
    m = make_model()
    planner = LlmAgent(
        name="planner", model=m, output_key="plan",
        instruction=(
            "You are a research planner. Split the user's topic into exactly 3 distinct, searchable "
            "sub-questions. Output ONLY a numbered list '1. ...', '2. ...', '3. ...'. If the user gives "
            "feedback on a previous plan, revise the plan accordingly."))

    def searcher(i):
        return LlmAgent(
            name=f"searcher_{i}", model=m, output_key=f"findings_{i}", tools=[search_arxiv],
            instruction=(
                f"Research plan:\n{{plan}}\n\nYou handle sub-question {i} only. Use search_arxiv (1-3 calls, "
                "short keyword queries) to find relevant papers. Then output 3-5 bullet findings, each with "
                "paper title, year, arXiv id and one sentence of what it shows. Only report what the tool "
                "returned; never invent papers. If the tool fails, say so."))

    searchers = ParallelAgent(name="searchers", sub_agents=[searcher(1), searcher(2), searcher(3)])
    writer = LlmAgent(
        name="writer", model=m, output_key="draft",
        instruction=(
            "Write a concise research briefing (max 400 words) in Markdown on the user's topic, with a "
            "short intro, one section per sub-question and a 'References' list (title, year, arXiv id).\n"
            "Plan:\n{plan}\n\nFindings:\n{findings_1?}\n\n{findings_2?}\n\n{findings_3?}\n"
            "Use only the findings above; do not add papers not listed."))
    reviewer = LlmAgent(
        name="reviewer", model=m, output_key="review", tools=[exit_loop],
        instruction=(
            "Review the draft against the findings. Check: (1) every cited paper appears in the findings, "
            "(2) each sub-question is covered, (3) under 400 words. If all hold, call exit_loop and "
            "reply 'APPROVED'. Otherwise list the specific problems, briefly.\n"
            "Findings:\n{findings_1?}\n{findings_2?}\n{findings_3?}\n\nDraft:\n{draft}"))
    reviser = LlmAgent(
        name="reviser", model=m, output_key="draft",
        instruction=(
            "Review feedback:\n{review}\n\nCurrent draft:\n{draft}\n\nIf the feedback is 'APPROVED', output "
            "the draft unchanged. Otherwise output the full corrected draft only, fixing every issue."))
    loop = LoopAgent(name="review_loop", sub_agents=[reviewer, reviser], max_iterations=2)
    pipeline = SequentialAgent(name="pipeline", sub_agents=[searchers, writer, loop])
    return planner, pipeline


async def run(runner, sid, text, tag):
    msg = types.Content(role="user", parts=[types.Part(text=text)])
    async for ev in runner.run_async(user_id="u", session_id=sid, new_message=msg):
        if ev.content and ev.content.parts:
            for p in ev.content.parts:
                if p.function_call:
                    print(f"  [{ev.author}] tool call: {p.function_call.name}({dict(p.function_call.args or {})})")
        if ev.is_final_response():
            print(f"  [{ev.author}] done")


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("topic")
    ap.add_argument("--auto", action="store_true", help="skip the human plan approval")
    a = ap.parse_args()
    planner, pipeline = build_agents()
    svc = InMemorySessionService()
    s = await svc.create_session(app_name="research", user_id="u")
    plan_runner = Runner(agent=planner, app_name="research", session_service=svc)
    pipe_runner = Runner(agent=pipeline, app_name="research", session_service=svc)

    msg = a.topic
    while True:
        print("Planning...")
        await run(plan_runner, s.id, msg, "plan")
        plan = (await svc.get_session(app_name="research", user_id="u", session_id=s.id)).state["plan"]
        print("\nProposed plan:\n" + plan + "\n")
        if a.auto or not sys.stdin.isatty():
            break
        fb = input("Press Enter to approve, or type feedback to revise the plan: ").strip()
        if not fb:
            break
        msg = f"Topic: {a.topic}\nPrevious plan:\n{plan}\nFeedback: {fb}"

    print("Researching, writing and reviewing...")
    await run(pipe_runner, s.id, a.topic, "pipeline")
    st = (await svc.get_session(app_name="research", user_id="u", session_id=s.id)).state
    OUT.mkdir(exist_ok=True)
    slug = re.sub(r"\W+", "_", a.topic.lower())[:40]
    path = OUT / f"{slug}.md"
    path.write_text(st.get("draft", "(no draft produced)"))
    print(f"\nBriefing saved to {path}\n\n{st.get('draft', '')}")


if __name__ == "__main__":
    asyncio.run(main())
