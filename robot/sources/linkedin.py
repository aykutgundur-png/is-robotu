"""LinkedIn guest jobs API kaynağı."""
import re
import time
from typing import Callable
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from .base import RateLimited, SourceBlocked, check_blocked, http_get

SEARCH = ("https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
          "?keywords={q}&location={loc}&start={start}&f_TPR={window}&sortBy={sort}")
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


# Her sorgu iki kez aranır: son 24 saatin en yenileri ve son 7 günün en alakalıları.
# Yalnızca "en yeni" sıralaması, yoğun günlerde uygun ilanları alt sayfalara gömüyor.
PASSES = (("r86400", "DD", 2), ("r604800", "R", 3))  # (zaman aralığı, sıralama, sayfa)
DELAY = 3
BACKOFF = (10, 30)  # 429 gelince beklenecek saniyeler; sonra vazgeçilir


def _get(url: str) -> str:
    for wait in (*BACKOFF, None):
        status, html = http_get(url)
        try:
            check_blocked(status, html, "linkedin")
            return html
        except RateLimited:
            if wait is None:
                raise
            time.sleep(wait)


def _job_id(job: dict) -> str:
    return job["url"].rstrip("/").rsplit("/", 1)[-1]


def fetch(query: str, location: str, limit: int,
          seen: Callable[[str], bool] | None = None,
          want: Callable[[dict], bool] | None = None) -> list[dict]:
    jobs: list[dict] = []
    urls: set[str] = set()
    problem: SourceBlocked | None = None
    for window, sort, pages in PASSES:
        for page_no in range(pages):
            if len(jobs) >= limit or problem:
                break
            try:
                page = parse_search(_get(SEARCH.format(
                    q=quote_plus(query), loc=quote_plus(location), start=page_no * 10,
                    window=window, sort=sort)))
            except SourceBlocked as e:
                problem = e
                break
            except Exception as e:
                if not jobs:
                    raise
                problem = SourceBlocked("linkedin", f"hata ({type(e).__name__}: {e})")
                break
            time.sleep(DELAY)
            if not page:
                break
            for job in page:
                if job["url"] in urls:
                    continue
                urls.add(job["url"])
                if (seen is None or not seen(job["url"])) and (want is None or want(job)):
                    jobs.append(job)
    jobs = jobs[:limit]
    if problem is None:
        for job in jobs:
            try:
                job["description"] = parse_detail(_get(DETAIL.format(id=_job_id(job))))
            except SourceBlocked as e:
                problem = e  # ilanlar açıklamasız da olsa kaybolmasın
                break
            except Exception:
                job["description"] = ""
            time.sleep(DELAY)
    if problem is not None:
        problem.partial = jobs or None
        raise problem
    return jobs
