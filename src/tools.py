"""Tools used by the agents."""
import logging
import re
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
    for attempt in range(RETRIES):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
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
        return {"results": parse_arxiv(fetch_arxiv(q))}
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
    return {"ok": not problems, "word_count": words, "problems": problems}


def _check_state(tool_context) -> dict:
    s = tool_context.state
    return check_briefing(s.get("draft", ""), [s.get(f"findings_{i}", "") for i in range(1, 4)])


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
