"""Workflow runner: plan -> human approval -> pipeline, with tracing and saved artifacts."""
import asyncio
import logging
import sys
from pathlib import Path

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from .agents import build_agents
from .logging_utils import Trace, slugify
from .tools import check_briefing, retrieved_sources

log = logging.getLogger("research_team")
APP, USER = "research", "u"
TIMEOUT_S = 900  # limit for the research pipeline (searchers, writer, review loop); the planner and human prompt are not covered
MAX_PLAN_REVISIONS = 3


class InputError(ValueError):
    pass


def validate_topic(topic) -> str:
    if not isinstance(topic, str) or not (t := " ".join(topic.split())):
        raise InputError("Topic must be a non-empty string.")
    if not 5 <= len(t) <= 300:
        raise InputError("Topic must be 5-300 characters.")
    return t


async def _run(runner, sid, text, trace):
    msg = types.Content(role="user", parts=[types.Part(text=text)])
    async for ev in runner.run_async(user_id=USER, session_id=sid, new_message=msg):
        for p in (ev.content.parts if ev.content and ev.content.parts else []):
            if p.function_call:
                args = dict(p.function_call.args or {})
                log.info("[%s] tool call %s %s", ev.author, p.function_call.name, args)
                trace.add(type="tool_call", agent=ev.author, tool=p.function_call.name, args=args)
            if p.function_response:
                r = str(p.function_response.response)
                trace.add(type="tool_result", agent=ev.author, tool=p.function_response.name, result=r[:1500])
        if ev.is_final_response():
            text_out = "".join(p.text or "" for p in (ev.content.parts if ev.content else []))
            log.info("[%s] finished", ev.author)
            trace.add(type="agent_done", agent=ev.author, output=text_out[:2000])


async def _state(svc, sid):
    return (await svc.get_session(app_name=APP, user_id=USER, session_id=sid)).state


async def run_workflow(topic, model, out_root: Path, auto=False, ask=input, interactive=None) -> Path:
    """Run the whole system. Returns the output directory. Raises on failure."""
    topic = validate_topic(topic)
    interactive = (sys.stdin.isatty() and not auto) if interactive is None else interactive
    out = out_root / slugify(topic)
    out.mkdir(parents=True, exist_ok=True)
    trace = Trace(out / "trace.jsonl")
    trace.add(type="request", topic=topic, human_in_loop=interactive)
    log.info("Request: %s", topic)

    planner, pipeline = build_agents(model)
    svc = InMemorySessionService()
    s = await svc.create_session(app_name=APP, user_id=USER)
    plan_runner = Runner(agent=planner, app_name=APP, session_service=svc)
    pipe_runner = Runner(agent=pipeline, app_name=APP, session_service=svc)

    msg = topic
    for attempt in range(MAX_PLAN_REVISIONS + 1):
        await _run(plan_runner, s.id, msg, trace)
        plan = (await _state(svc, s.id)).get("plan")
        if not plan:
            raise RuntimeError("Planner produced no plan.")
        print("\nProposed plan:\n" + plan + "\n")
        if not interactive:
            break
        if attempt == MAX_PLAN_REVISIONS:
            print("Revision limit reached; continuing with this plan.")
            break
        fb = ask("Press Enter to approve, or type feedback to revise the plan: ").strip()
        trace.add(type="human_feedback", feedback=fb or "approved")
        if not fb:
            break
        msg = f"Topic: {topic}\nPrevious plan:\n{plan}\nFeedback: {fb}"

    await asyncio.wait_for(_run(pipe_runner, s.id, topic, trace), timeout=TIMEOUT_S)
    st = await _state(svc, s.id)
    if not st.get("draft"):
        raise RuntimeError("No briefing was produced.")
    out_state = {k: v for k, v in st.items() if k.startswith("retrieved:")}
    trace.add(type="retrieved_ids", **{k.split(":")[1]: v for k, v in out_state.items()})
    for key in ("plan", "findings_1", "findings_2", "findings_3", "review"):
        if st.get(key):
            (out / f"{key}.md").write_text(str(st[key]))
    (out / "briefing.md").write_text(st["draft"])
    final = check_briefing(st["draft"], retrieved_sources(st))
    trace.add(type="final_check", **final)
    if not final["ok"]:
        log.warning("Final briefing still has problems after the review loop: %s", final["problems"])
    trace.add(type="finished", output="briefing.md")
    log.info("Finished. Briefing saved to %s", out.relative_to(out_root.parent) / "briefing.md")
    return out
