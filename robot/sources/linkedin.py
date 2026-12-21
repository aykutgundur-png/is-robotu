"""LinkedIn guest jobs API kaynağı."""
import re
import time
from typing import Callable
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from .base import SourceBlocked, check_blocked, http_get

SEARCH = ("https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
          "?keywords={q}&location={loc}&start={start}&f_TPR=r86400&sortBy=DD")
DETAIL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{id}"


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def parse_search(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    jobs = []
    for card in soup.select("div.base-card"):
        m = re.search(r"jobPosting:(\d+)", card.get("data-entity-urn", ""))
        title = _text(card.select_one("h3.base-search-card__title"))
        if not m or not title:
            continue
        jobs.append({
            "title": title,
            "company": _text(card.select_one("h4.base-search-card__subtitle")),
            "location": _text(card.select_one("span.job-search-card__location")),
            "description": "",
            "url": f"https://www.linkedin.com/jobs/view/{m.group(1)}/",
            "source": "linkedin",
        })
    return jobs


def parse_detail(html: str) -> str:
    node = BeautifulSoup(html, "html.parser").select_one("div.show-more-less-html__markup")
    return node.get_text("\n", strip=True) if node else ""


MAX_PAGES = 10


def fetch(query: str, location: str, limit: int,
          seen: Callable[[str], bool] | None = None) -> list[dict]:
    jobs: list[dict] = []
    urls: set[str] = set()
    start = 0
    pages = 0
    while len(jobs) < limit and pages < MAX_PAGES:
        try:
            status, html = http_get(SEARCH.format(q=quote_plus(query), loc=quote_plus(location), start=start))
            check_blocked(status, html, "linkedin")
        except Exception as e:
            if not jobs:
                raise
            reason = e.reason if isinstance(e, SourceBlocked) else f"hata ({type(e).__name__}: {e})"
            raise SourceBlocked("linkedin", reason, partial=jobs[:limit])
        page = parse_search(html)
        if not page:
            break
        pages += 1
        for job in page:
            if job["url"] in urls or (seen is not None and seen(job["url"])):
                continue
            urls.add(job["url"])
            jobs.append(job)
        start += 10
        time.sleep(1.5)
    jobs = jobs[:limit]
    for job in jobs:
        job_id = job["url"].rstrip("/").rsplit("/", 1)[-1]
        try:
            status, html = http_get(DETAIL.format(id=job_id))
            check_blocked(status, html, "linkedin")
            job["description"] = parse_detail(html)
        except SourceBlocked as e:
            raise SourceBlocked("linkedin", e.reason, partial=jobs)
        except Exception:
            job["description"] = ""
        time.sleep(1.5)
    return jobs
