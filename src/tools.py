"""Tools used by the agents."""
import logging
import re
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from google.adk.tools import ToolContext

log = logging.getLogger("research_team")

MAX_SEARCHES = 3  # per searcher agent, enforced in code
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV_URL = "https://export.arxiv.org/api/query?"
RETRIES = 3
MIN_GAP_S = 3.0  # arXiv asks for about one request per 3 seconds
_arxiv_lock = threading.Lock()
_last_call = [0.0]
MAX_WORDS = 400
ARXIV_ID = re.compile(r"\b(\d{4}\.\d{4,5})(?:v\d+)?\b")


def validate_query(query) -> str:
    """Return the cleaned query or raise ValueError."""
    if not isinstance(query, str):
        raise ValueError("query must be a string")
    q = " ".join(query.split())
    if not 3 <= len(q) <= 200:
        raise ValueError("query must be 3-200 characters")
    return q


def fetch_arxiv(query: str, max_results: int = 4, sleep=time.sleep) -> bytes:
    """GET the arXiv Atom feed with a timeout and limited retries with backoff."""
    url = ARXIV_URL + urllib.parse.urlencode(
        {"search_query": "all:" + query, "max_results": max_results, "sortBy": "relevance"})
    req = urllib.request.Request(url, headers={"User-Agent": "research-briefing-team/1.0 (course project)"})
    for attempt in range(RETRIES):
        try:
            with _arxiv_lock:  # the parallel searchers must not hit arXiv at the same moment
                wait = MIN_GAP_S - (time.monotonic() - _last_call[0])
                if wait > 0:
                    sleep(wait)
                _last_call[0] = time.monotonic()
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except Exception as e:
            if attempt == RETRIES - 1:
                raise
            log.warning("arXiv request failed (%s); retrying", type(e).__name__)
            sleep(2 ** attempt)


def parse_arxiv(xml_bytes: bytes) -> list:
    root = ET.fromstring(xml_bytes)
    papers = []
    for e in root.findall(ATOM + "entry"):
        def g(tag):
            return " ".join((e.findtext(ATOM + tag) or "").split())
        papers.append({
            "title": g("title"),
            "authors": ", ".join(a.findtext(ATOM + "name") or "" for a in e.findall(ATOM + "author"))[:120],
            "year": g("published")[:4],
            "id": g("id"),
            "summary": g("summary")[:600],
        })
    return papers


def search_arxiv(query: str, tool_context: ToolContext) -> dict:
    """Search arXiv for papers. Returns up to 4 results with title, authors, year, id, summary.

    Args:
        query: Short keyword query, e.g. "multi-agent LLM orchestration" (3-200 characters).
    """
    try:
        q = validate_query(query)
    except ValueError as e:
        return {"error": str(e)}
    key = "searches:" + tool_context.agent_name
    n = tool_context.state.get(key, 0)
    if n >= MAX_SEARCHES:
        return {"error": f"Search limit ({MAX_SEARCHES}) reached. Write your findings now."}
    tool_context.state[key] = n + 1
    try:
        papers = parse_arxiv(fetch_arxiv(q))
        key = "retrieved:" + tool_context.agent_name  # ids actually returned by the tool
        tool_context.state[key] = list(tool_context.state.get(key, [])) + [p["id"] for p in papers]
        return {"results": papers}
    except Exception as e:  # returned to the agent so the workflow does not crash
        return {"error": f"arXiv request failed: {type(e).__name__}"}


def check_briefing(draft: str, findings: list, max_words: int = MAX_WORDS) -> dict:
    """Deterministic checks: length and every cited arXiv id must appear in the retrieved findings."""
    words = len(draft.split())
    known = {i for f in findings for i in ARXIV_ID.findall(f or "")}
    ungrounded = sorted({i for i in ARXIV_ID.findall(draft)} - known)
    problems = []
    if words > max_words:
        problems.append(f"{words} words, limit is {max_words}")
    if ungrounded:
        problems.append("cited arXiv ids not in the findings: " + ", ".join(ungrounded))
    if not known:
        problems.append("no retrieved papers to ground the draft")
    if not ARXIV_ID.findall(draft):
        problems.append("draft cites no arXiv ids")
    return {"ok": not problems, "word_count": words, "problems": problems}


def retrieved_sources(state) -> list:
    """Ids returned by search_arxiv itself (not the searchers' own written findings)."""
    return [" ".join(state.get(f"retrieved:searcher_{i}", [])) for i in range(1, 4)]


def _check_state(tool_context) -> dict:
    s = tool_context.state
    return check_briefing(s.get("draft", ""), retrieved_sources(s))


def check_draft(tool_context: ToolContext) -> dict:
    """Check the current draft: word count and whether every cited arXiv id was actually retrieved."""
    return _check_state(tool_context)


def exit_loop(tool_context: ToolContext) -> dict:
    """Approve the draft and end the review loop. Refused unless check_draft passes."""
    res = _check_state(tool_context)
    if not res["ok"]:
        return {"status": "refused", "problems": res["problems"]}
    tool_context.actions.escalate = True
    return {"status": "approved"}
