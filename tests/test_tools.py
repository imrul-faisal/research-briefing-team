import pytest

from src import tools


class Ctx:
    def __init__(self):
        self.state = {}
        self.agent_name = "searcher_1"

        class A:
            escalate = False
        self.actions = A()


ATOM_XML = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
<id>http://arxiv.org/abs/1</id><title> A  Title </title><published>2024-01-01T00:00:00Z</published>
<summary>Abstract</summary><author><name>A. Author</name></author></entry></feed>"""


@pytest.mark.parametrize("bad", ["", "  ", "ab", "x" * 201, None, 5])
def test_validate_query_rejects(bad):
    with pytest.raises(ValueError):
        tools.validate_query(bad)


def test_validate_query_cleans():
    assert tools.validate_query("  multi   agent ") == "multi agent"


def test_search_invalid_input_returns_error_without_network(monkeypatch):
    monkeypatch.setattr(tools, "fetch_arxiv", lambda *a, **k: pytest.fail("network called"))
    assert "error" in tools.search_arxiv("", Ctx())


def test_search_success_parses(monkeypatch):
    monkeypatch.setattr(tools, "fetch_arxiv", lambda q: ATOM_XML)
    r = tools.search_arxiv("agents", Ctx())
    assert r["results"][0]["title"] == "A Title" and r["results"][0]["year"] == "2024"


def test_search_network_failure_is_returned_not_raised(monkeypatch):
    def boom(q):
        raise OSError("down")
    monkeypatch.setattr(tools, "fetch_arxiv", boom)
    assert "error" in tools.search_arxiv("agents", Ctx())


def test_search_call_limit_enforced(monkeypatch):
    monkeypatch.setattr(tools, "fetch_arxiv", lambda q: ATOM_XML)
    c = Ctx()
    for _ in range(tools.MAX_SEARCHES):
        assert "results" in tools.search_arxiv("agents", c)
    assert "limit" in tools.search_arxiv("agents", c)["error"]


def test_fetch_retries_with_backoff_then_raises(monkeypatch):
    calls, sleeps = [], []

    def fail(*a, **k):
        calls.append(1)
        raise OSError("x")
    monkeypatch.setattr(tools, "MIN_GAP_S", 0)
    monkeypatch.setattr(tools.urllib.request, "urlopen", fail)
    with pytest.raises(OSError):
        tools.fetch_arxiv("agents", sleep=sleeps.append)
    assert len(calls) == tools.RETRIES and sleeps == [1, 2]


def test_exit_loop_escalates_only_when_check_passes():
    c = Ctx()
    c.state = {"draft": "Paper 2401.00001 shows x.", "retrieved:searcher_1": ["http://arxiv.org/abs/2401.00001v2"]}
    assert tools.exit_loop(c)["status"] == "approved" and c.actions.escalate


def test_exit_loop_refused_for_ungrounded_or_long_draft():
    c = Ctx()
    c.state = {"draft": "cites 2401.99999", "retrieved:searcher_1": ["2401.00001"]}
    r = tools.exit_loop(c)
    assert r["status"] == "refused" and not c.actions.escalate
    c.state = {"draft": "word " * 401 + "2401.00001", "retrieved:searcher_1": ["2401.00001"]}
    assert "words" in tools.check_draft(c)["problems"][0]


def test_check_briefing_without_findings_fails():
    assert not tools.check_briefing("text", [])["ok"]


def test_search_records_ids_returned_by_tool(monkeypatch):
    monkeypatch.setattr(tools, "fetch_arxiv", lambda q: ATOM_XML)
    c = Ctx()
    tools.search_arxiv("agents", c)
    tools.search_arxiv("agents again", c)
    assert c.state["retrieved:searcher_1"] == ["http://arxiv.org/abs/1"] * 2


def test_invented_id_in_findings_does_not_ground_draft():
    c = Ctx()
    c.state = {"draft": "cites 2401.77777", "findings_1": "invented 2401.77777",
               "retrieved:searcher_1": ["http://arxiv.org/abs/2401.00001v1"]}
    r = tools.exit_loop(c)
    assert r["status"] == "refused" and "2401.77777" in r["problems"][0]
    c.state["draft"] = "cites 2401.00001"
    assert tools.exit_loop(c)["status"] == "approved"


def test_zero_citation_draft_fails():
    assert "cites no arXiv ids" in " ".join(tools.check_briefing("no citations", ["2401.00001"])["problems"])
