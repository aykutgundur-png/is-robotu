"""kariyer.net kaynağı (en iyi çaba; engel olursa SourceBlocked)."""
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup

from .base import check_blocked, http_get


def parse_search(html: str) -> list[dict]:
    jobs, seen = [], set()
    for a in BeautifulSoup(html, "html.parser").select('a[href*="/is-ilani/"]'):
        url = urljoin("https://www.kariyer.net", a["href"]).split("?")[0]
        title = " ".join(a.get_text(" ", strip=True).split())
        if title and url not in seen:
            seen.add(url)
            jobs.append({"title": title, "company": "", "location": "", "description": "",
                         "url": url, "source": "kariyernet"})
    return jobs


def fetch(query: str, location: str, limit: int, seen=None) -> list[dict]:
    status, html = http_get(f"https://www.kariyer.net/is-ilanlari?kw={quote_plus(query)}")
    check_blocked(status, html, "kariyernet")
    return parse_search(html)[:limit]
