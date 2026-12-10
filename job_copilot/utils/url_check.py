import re


def _norm(u: str) -> str:
    return u.rstrip("/.,;)").lower()


def check_urls(brief_text: str, fetched, seen):
    """Brief ke har URL ko code se classify karta hai (model ki baat par bharosa nahi)."""
    fetched_n = {_norm(u) for u in fetched}
    seen_n = {_norm(u) for u in seen}
    rows = []
    for u in sorted(set(re.findall(r"https?://[^\s)\]>]+", brief_text))):
        n = _norm(u)
        if n in fetched_n:
            rows.append(("FETCHED", u))
        elif n in seen_n:
            rows.append(("ONLY IN SEARCH RESULTS", u))
        else:
            rows.append(("NOT SEEN BY ANY TOOL", u))
    return rows