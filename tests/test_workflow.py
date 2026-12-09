import asyncio

import pytest
from google.adk.agents import LoopAgent, ParallelAgent, SequentialAgent

import main
from src import agents, workflow


@pytest.mark.parametrize("bad", ["", "   ", "abc", None, "x" * 301])
def test_malformed_topic_rejected(bad):
    with pytest.raises(workflow.InputError):
        workflow.validate_topic(bad)


def test_cli_rejects_empty_topic_and_missing_key(monkeypatch, capsys):
    assert main.main([""]) == 2
    monkeypatch.setattr(main, "load_config", lambda: (_ for _ in ()).throw(main.ConfigError("no key")))
    assert main.main(["a valid topic"]) == 2
    assert "no key" in capsys.readouterr().err


def test_structure_has_three_agents_and_bounded_loop():
    planner, pipeline = agents.build_agents(model="mock/none")
    assert isinstance(pipeline, SequentialAgent)
    par, writer, loop = pipeline.sub_agents
    assert isinstance(par, ParallelAgent) and len(par.sub_agents) == agents.N_SEARCHERS
    assert isinstance(loop, LoopAgent) and loop.max_iterations == agents.MAX_REVIEW_ITERATIONS
    names = {planner.name, writer.name, *[a.name for a in loop.sub_agents]}
    assert names == {"planner", "writer", "reviewer", "reviser"}


class FakeFlow:
    """Replaces the LLM-driven parts so the workflow logic can be tested offline."""

    def __init__(self, monkeypatch, state, plan_calls=None):
        self.state, self.runs = state, []
        monkeypatch.setattr(workflow, "build_agents", lambda m: (object(), object()))
        monkeypatch.setattr(workflow, "Runner", lambda **k: k["agent"])

        async def fake_run(runner, sid, text, trace):
            self.runs.append(text)
            if self.fail:
                raise RuntimeError("agent failed")

        async def fake_state(svc, sid):
            return self.state
        self.fail = False
        monkeypatch.setattr(workflow, "_run", fake_run)
        monkeypatch.setattr(workflow, "_state", fake_state)


GOOD = {"plan": "1. a\n2. b\n3. c", "findings_1": "f1", "review": "APPROVED", "draft": "# Briefing"}


def test_outputs_created(monkeypatch, tmp_path):
    FakeFlow(monkeypatch, dict(GOOD))
    out = asyncio.run(workflow.run_workflow("a research topic", None, tmp_path, auto=True))
    assert (out / "briefing.md").read_text() == "# Briefing"
    assert (out / "plan.md").exists() and (out / "findings_1.md").exists()
    assert "finished" in (out / "trace.jsonl").read_text()


def test_missing_draft_fails_clearly(monkeypatch, tmp_path):
    FakeFlow(monkeypatch, {"plan": "p"})
    with pytest.raises(RuntimeError, match="No briefing"):
        asyncio.run(workflow.run_workflow("a research topic", None, tmp_path, auto=True))


def test_missing_plan_fails_clearly(monkeypatch, tmp_path):
    FakeFlow(monkeypatch, {})
    with pytest.raises(RuntimeError, match="no plan"):
        asyncio.run(workflow.run_workflow("a research topic", None, tmp_path, auto=True))


def test_agent_failure_propagates(monkeypatch, tmp_path):
    f = FakeFlow(monkeypatch, dict(GOOD))
    f.fail = True
    with pytest.raises(RuntimeError, match="agent failed"):
        asyncio.run(workflow.run_workflow("a research topic", None, tmp_path, auto=True))


def test_plan_revision_is_bounded(monkeypatch, tmp_path):
    f = FakeFlow(monkeypatch, dict(GOOD))
    asyncio.run(workflow.run_workflow("a research topic", None, tmp_path, ask=lambda p: "change it",
                                      interactive=True))
    assert len(f.runs) == workflow.MAX_PLAN_REVISIONS + 1 + 1  # planner runs + one pipeline run


def test_human_approval_skips_revision(monkeypatch, tmp_path):
    f = FakeFlow(monkeypatch, dict(GOOD))
    asyncio.run(workflow.run_workflow("a research topic", None, tmp_path, ask=lambda p: "", interactive=True))
    assert len(f.runs) == 2  # one planner run + one pipeline run
