"""kariyer.net kaynağı (en iyi çaba; engel olursa SourceBlocked)."""
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup

from .base import check_blocked, http_get


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def parse_search(html: str) -> list[dict]:
    jobs, seen = [], set()
    for a in BeautifulSoup(html, "html.parser").select('a[href*="/is-ilani/"]'):
        url = urljoin("https://www.kariyer.net", a["href"]).split("?")[0]
        title = _text(a.select_one('[data-test="ad-card-title"]')) or _text(a)
        if title and url not in seen:
            seen.add(url)
            jobs.append({"title": title,
                         "company": _text(a.select_one('[data-test="subtitle"]')),
                         "location": _text(a.select_one('[data-test="location"]')),
                         "description": "", "url": url, "source": "kariyernet"})
    return jobs


def fetch(query: str, location: str, limit: int, seen=None) -> list[dict]:
    status, html = http_get(f"https://www.kariyer.net/is-ilanlari?kw={quote_plus(query)}")
    check_blocked(status, html, "kariyernet")
    return parse_search(html)[:limit]
