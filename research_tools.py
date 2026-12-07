import httpx
from bs4 import BeautifulSoup
from ddgs import DDGS
from langchain_core.tools import tool

MAX_PAGE_CHARS = 3000   # ek page se itna hi text agent ko denge
SEARCH_LIMIT = 3        # ek run mein max web_search calls
FETCH_LIMIT = 2         # ek run mein max successful fetch_page calls

# Run ka hisaab code rakhta hai, model nahi. Isse baad mein verify kar sakte hain.
_state = {"searches": 0, "fetched": [], "seen": set()}


def reset_state():
    _state["searches"] = 0
    _state["fetched"].clear()
    _state["seen"].clear()


def fetched_urls():
    return list(_state["fetched"])


def seen_urls():
    return set(_state["seen"])


@tool
def web_search(query: str, max_results: int = 5) -> str:
    """Search the web (DuckDuckGo) and return titles, URLs and short snippets.
    Use this to find recent information about a company, its products,
    culture, funding or news. Returns up to max_results results."""
    if _state["searches"] >= SEARCH_LIMIT:
        return (f"Search limit reached ({SEARCH_LIMIT}). "
                "Do not search again. Write the brief with what you already have.")
    _state["searches"] += 1
    try:
        results = DDGS().text(query, max_results=max_results)
    except Exception as e:
        return f"Search failed: {e}. Try a different query."

    if not results:
        return "No results found. Try a different query."

    lines = []
    for r in results:
        if r.get("href"):
            _state["seen"].add(r["href"])
        lines.append(f"- {r.get('title')}\n  URL: {r.get('href')}\n  {r.get('body')}")
    return "\n".join(lines)


def clean_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return "\n".join(lines)


@tool
def fetch_page(url: str) -> str:
    """Download a web page and return its readable text (truncated).
    Use this AFTER web_search, to read a promising result in more detail."""
    if not url.startswith(("http://", "https://")):
        return "Invalid URL: must start with http:// or https://"
    if len(_state["fetched"]) >= FETCH_LIMIT:
        return (f"Fetch limit reached ({FETCH_LIMIT} pages). "
                "Do not fetch again. Write the brief with what you already have.")
    try:
        resp = httpx.get(
            url,
            timeout=15,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (JobCopilot learning project)"},
        )
        resp.raise_for_status()
    except Exception as e:
        return f"Could not fetch {url}: {e}"

    _state["fetched"].append(url)
    text = clean_html(resp.text)
    if len(text) > MAX_PAGE_CHARS:
        text = text[:MAX_PAGE_CHARS] + "\n...[truncated]"
    return text