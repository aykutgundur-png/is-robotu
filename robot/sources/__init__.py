"""Kaynakları çalıştırır; bir kaynağın hatası diğerlerini durdurmaz."""
import inspect
import time

from ..titles import wanted
from . import indeed, kariyernet, linkedin, linkedin_posts
from .base import RateLimited, SourceBlocked

FETCHERS = {
    "linkedin": linkedin.fetch,
    "kariyernet": kariyernet.fetch,
    "indeed": indeed.fetch,
    "linkedin_posts": linkedin_posts.fetch,
}


RATE_LIMIT_PAUSE = 30
MAX_RATE_LIMITS = 3  # üst üste bu kadar sorgu sınıra takılırsa kaynak bırakılır


def _accepted(fn, options: dict) -> dict:
    """fn'in kabul ettiği isteğe bağlı parametreler."""
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return {}
    if any(p.kind is p.VAR_KEYWORD for p in params.values()):
        return options
    return {k: v for k, v in options.items() if k in params}


def run_sources(config: dict, fetchers: dict | None = None, seen=None) -> tuple[list[dict], list[str]]:
    fetchers = fetchers or FETCHERS
    sources = config.get("sources", {})
    jobs, errors, dedupe = [], [], set()

    def known(url: str) -> bool:
        return url in dedupe or (seen is not None and seen(url))

    def want(job: dict) -> bool:
        return wanted(job, config)

    for name, fn in fetchers.items():
        if not sources.get(name):
            continue
        if name == "linkedin_posts" and not config.get("linkedin_cookie"):
            continue
        options = _accepted(fn, {"seen": known, "want": want})
        limited, skipped = 0, []
        for query in config.get("keywords", []):
            stop = False
            try:
                found = fn(query, config.get("location", ""), config.get("max_per_run", 25), **options)
                limited = 0
            except RateLimited as e:
                found = e.partial or []
                skipped.append(query)
                limited = 0 if found else limited + 1  # kısmi sonuç geldiyse devam etmeye değer
                stop = limited >= MAX_RATE_LIMITS
                if not stop:
                    time.sleep(RATE_LIMIT_PAUSE)
            except SourceBlocked as e:
                found = e.partial or []
                errors.append(f"{name}: {e.reason}")
                stop = True
            except Exception as e:
                found = []
                errors.append(f"{name}: hata ({type(e).__name__}: {e})")
            for job in found:
                if job["url"] not in dedupe and want(job):
                    dedupe.add(job["url"])
                    jobs.append(job)
            if stop:
                break
        if skipped:
            errors.append(f"{name}: istek sınırı (HTTP 429), eksik taranan sorgular: {', '.join(skipped)}"
                          + (" – kaynak bu turda bırakıldı" if limited >= MAX_RATE_LIMITS else ""))
    return jobs, errors
