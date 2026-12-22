"""kariyer.net kaynağı (en iyi çaba; engel olursa SourceBlocked)."""
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup

from ..titles import _tokens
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


def in_city(job: dict, location: str) -> bool:
    """Site tüm Türkiye'yi döndürüyor; aranan şehir (ya da uzaktan) dışındakileri ele."""
    city = " ".join(_tokens(location.split(",")[0]))
    place = " ".join(_tokens(job.get("location", "")))
    return (not city or city == "türkiye" or not place or city in place
            or "uzaktan" in place or "il daha" in place)


def fetch(query: str, location: str, limit: int, seen=None, want=None) -> list[dict]:
    status, html = http_get(f"https://www.kariyer.net/is-ilanlari?kw={quote_plus(query)}")
    check_blocked(status, html, "kariyernet")
    jobs = [j for j in parse_search(html) if in_city(j, location)
            and (seen is None or not seen(j["url"])) and (want is None or want(j))]
    return jobs[:limit]
