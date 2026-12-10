"""Har subagent ko apna alag search/fetch budget dene ke liye tools ka factory.

research_tools.py ke tools mein ek hi global counter hai, to teen subagents
ek hi budget baant-te. Yahan har call par naye tools banate hain jinke counters
apne hain. Sirf 'kaun si URL dekhi/fetch hui' ka record shared rehta hai.
"""
import httpx
from ddgs import DDGS
from langchain_core.tools import tool

import job_copilot.tools.research as rt


def make_research_tools(max_searches: int = 2, max_fetches: int = 2):
    used = {"searches": 0, "fetches": 0}

    @tool
    def web_search(query: str, max_results: int = 5) -> str:
        """Search the web (DuckDuckGo) and return titles, URLs and short snippets.
        Returns up to max_results results."""
        if used["searches"] >= max_searches:
            return (f"Search limit reached ({max_searches}). "
                    "Do not search again. Answer with what you already have.")
        used["searches"] += 1
        try:
            results = DDGS().text(query, max_results=max_results)
        except Exception as e:
            return f"Search failed: {e}. Try a different query."
        if not results:
            return "No results found. Try a different query."
        lines = []
        for r in results:
            if r.get("href"):
                rt._state["seen"].add(r["href"])
            lines.append(f"- {r.get('title')}\n  URL: {r.get('href')}\n  {r.get('body')}")
        return "\n".join(lines)

    @tool
    def fetch_page(url: str) -> str:
        """Download a web page and return its readable text (truncated).
        Use this AFTER web_search, to read a promising result in more detail."""
        if not url.startswith(("http://", "https://")):
            return "Invalid URL: must start with http:// or https://"
        if used["fetches"] >= max_fetches:
            return (f"Fetch limit reached ({max_fetches} pages). "
                    "Do not fetch again. Answer with what you already have.")
        try:
            resp = httpx.get(
                url, timeout=15, follow_redirects=True,
                headers={"User-Agent": "Mozilla/5.0 (JobCopilot learning project)"},
            )
            resp.raise_for_status()
        except Exception as e:
            return f"Could not fetch {url}: {e}"
        used["fetches"] += 1
        rt._state["fetched"].append(url)
        text = rt.clean_html(resp.text)
        if len(text) > rt.MAX_PAGE_CHARS:
            text = text[:rt.MAX_PAGE_CHARS] + "\n...[truncated]"
        return text

    return web_search, fetch_page