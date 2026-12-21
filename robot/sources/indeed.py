"""Indeed TR kaynağı (en iyi çaba; engel olursa SourceBlocked)."""
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from .base import check_blocked, http_get


def parse_search(html: str) -> list[dict]:
    jobs, seen = [], set()
    for a in BeautifulSoup(html, "html.parser").select("a[data-jk]"):
        jk = a["data-jk"]
        title = " ".join(a.get_text(" ", strip=True).split())
        if title and jk not in seen:
            seen.add(jk)
            jobs.append({"title": title, "company": "", "location": "", "description": "",
                         "url": f"https://tr.indeed.com/viewjob?jk={jk}", "source": "indeed"})
    return jobs


def fetch(query: str, location: str, limit: int, seen=None) -> list[dict]:
    status, html = http_get(f"https://tr.indeed.com/jobs?q={quote_plus(query)}&l={quote_plus(location)}")
    check_blocked(status, html, "indeed")
    return parse_search(html)[:limit]
