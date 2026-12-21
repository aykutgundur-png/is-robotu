"""LinkedIn hiring gönderileri: bilerek uygulanmadı (giriş gerektirir)."""
from .base import SourceBlocked


def fetch(query: str, location: str, limit: int) -> list[dict]:
    raise SourceBlocked("linkedin_posts", "uygulanmadı: giriş gerektirir")
