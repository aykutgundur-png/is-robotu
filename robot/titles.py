"""Başlık ve konum süzgeci: ilan ayrıntısı çekilmeden önce alakasızları eler."""
from .matcher import normalize

FILLER = {"ve", "veya", "and", "or", "of", "for", "the"}


def _tokens(text: str) -> list[str]:
    # "IT"/"Istanbul" gibi İngilizce yazımlar Türkçe küçültmede ı olur; i/ı farkını yok say
    return [t for t in normalize(text).replace("ı", "i").split() if t not in FILLER]


def _same(want: str, have: str) -> bool:
    # ek almış hal: "analist" ~ "analisti"; kısa terimler (sap, erp, uat) birebir eşleşmeli
    return want == have or (min(len(want), len(have)) >= 4
                            and (have.startswith(want) or want.startswith(have)))


def title_has(title: str, phrase: str) -> bool:
    """İfadenin bütün kelimeleri (sıradan bağımsız) başlıkta geçiyor mu?"""
    have, want = _tokens(title), _tokens(phrase)
    return bool(want) and all(any(_same(w, h) for h in have) for w in want)


def excluded(title: str, config: dict) -> bool:
    """Dışlanan kelime birebir geçmeli: "intern", "International" ilanını elememeli."""
    have = set(_tokens(title))
    return any(want and want <= have
               for want in (set(_tokens(p)) for p in config.get("exclude_titles") or []))


def on_target(job: dict, config: dict) -> bool:
    """Başlık aranan rollerden (keywords + title_terms) birine uyuyor mu?"""
    phrases = list(config.get("keywords") or []) + list(config.get("title_terms") or [])
    return any(title_has(job.get("title", ""), p) for p in phrases)


def wanted(job: dict, config: dict) -> bool:
    """İlan değerlendirmeye alınsın mı? title_terms boşsa yalnızca dışlamalar uygulanır."""
    if excluded(job.get("title", ""), config):
        return False
    place = " ".join(_tokens(job.get("location", "")))
    if not any(ok in place for ok in ("istanbul", "remote", "uzaktan")):
        if any(title_has(place, city) for city in config.get("exclude_locations") or []):
            return False
    return not config.get("title_terms") or on_target(job, config)
