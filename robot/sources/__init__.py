"""Kaynakları çalıştırır; bir kaynağın hatası diğerlerini durdurmaz."""
import inspect

from . import indeed, kariyernet, linkedin, linkedin_posts
from .base import SourceBlocked

FETCHERS = {
    "linkedin": linkedin.fetch,
    "kariyernet": kariyernet.fetch,
    "indeed": indeed.fetch,
    "linkedin_posts": linkedin_posts.fetch,
}


def _accepts_seen(fn) -> bool:
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False
    return "seen" in params or any(p.kind is p.VAR_KEYWORD for p in params.values())


def run_sources(config: dict, fetchers: dict | None = None, seen=None) -> tuple[list[dict], list[str]]:
    fetchers = fetchers or FETCHERS
    sources = config.get("sources", {})
    jobs, errors, dedupe = [], [], set()
    for name, fn in fetchers.items():
        if not sources.get(name):
            continue
        if name == "linkedin_posts" and not config.get("linkedin_cookie"):
            continue
        for query in config.get("keywords", []):
            try:
                kwargs = {"seen": seen} if seen is not None and _accepts_seen(fn) else {}
                found = fn(query, config.get("location", ""), config.get("max_per_run", 25), **kwargs)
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
                if job["url"] not in dedupe:
                    dedupe.add(job["url"])
                    jobs.append(job)
            if blocked:
                break
    return jobs, errors
