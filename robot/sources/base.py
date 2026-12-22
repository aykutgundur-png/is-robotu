"""Ortak kaynak yardımcıları: SourceBlocked, http_get, check_blocked."""
import requests

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.5",
    "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
}

_BLOCK_MARKERS = ("px-captcha", "Just a moment", "cf-chl", "challenge-platform",
                  "Attention Required")


class SourceBlocked(Exception):
    def __init__(self, source: str, reason: str, partial: list[dict] | None = None):
        super().__init__(f"{source}: {reason}")
        self.source = source
        self.reason = reason
        self.partial = partial


class RateLimited(SourceBlocked):
    """Geçici istek sınırı (HTTP 429): sonraki sorgu yine denenebilir."""


def check_blocked(status: int, html: str, source: str) -> None:
    """Site bot korumasi/engel dondurduyse SourceBlocked firlatir."""
    if status == 429:
        raise RateLimited(source, "istek sınırı (HTTP 429)")
    if status == 403:
        raise SourceBlocked(source, f"erişim engellendi (HTTP {status})")
    if any(m in html for m in _BLOCK_MARKERS):
        raise SourceBlocked(source, "erişim engellendi (bot koruması)")
    if source == "linkedin" and 'http-equiv="refresh"' in html and "base-card" not in html:
        raise SourceBlocked(source, "erişim engellendi (doğrulama sayfası)")
    if status >= 400:
        raise SourceBlocked(source, f"HTTP {status} hatası")


def http_get(url: str, timeout: int = 20) -> tuple[int, str]:
    """Duz GET; (status, html) dondurur. Engel asma girisimi yoktur."""
    r = requests.get(url, headers=HEADERS, timeout=timeout)
    return r.status_code, r.text
