"""Kaynakları çalıştırır; bir kaynağın hatası diğerlerini durdurmaz."""
from . import indeed, kariyernet, linkedin, linkedin_posts
from .base import SourceBlocked

FETCHERS = {
    "linkedin": linkedin.fetch,
    "kariyernet": kariyernet.fetch,
    "indeed": indeed.fetch,
    "linkedin_posts": linkedin_posts.fetch,
}


def run_sources(config: dict, fetchers: dict | None = None) -> tuple[list[dict], list[str]]:
    fetchers = fetchers or FETCHERS
    sources = config.get("sources", {})
    jobs, errors, seen = [], [], set()
    for name, fn in fetchers.items():
        if not sources.get(name):
            continue
        if name == "linkedin_posts" and not config.get("linkedin_cookie"):
            continue
        for query in config["keywords"]:
            try:
                found = fn(query, config["location"], config["max_per_run"])
            except SourceBlocked as e:
                found = e.partial or []
                errors.append(f"{name}: {e.reason}")
                blocked = True
            except Exception as e:
                found = []
                errors.append(f"{name}: hata ({type(e).__name__}: {e})")
                blocked = False
            else:
                blocked = False
            for job in found:
                if job["url"] not in seen:
                    seen.add(job["url"])
                    jobs.append(job)
            if blocked:
                break
    return jobs, errors
