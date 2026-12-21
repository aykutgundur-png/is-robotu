"""Ilan - CV eslestirici: Turkce uyumlu normalizasyon ve 0-100 skor."""
import re

STOPWORDS = {
    "ve", "ile", "bir", "bu", "da", "de", "için", "icin", "veya", "ya", "ama",
    "gibi", "olan", "en", "çok", "daha", "mi", "mı", "mu", "mü",
    "the", "and", "for", "with", "you", "our", "are", "of", "to", "in", "an",
}

TITLE_WEIGHT = 2
DESC_WEIGHT = 1
MAX_TERMS_FOR_SCORE = 8  # uzun beceri listeleri skoru ezmesin: payda en fazla 8 terim
SUFFIX_MIN_LEN = 5  # bu uzunluktan uzun terimlerde ek almis kelimeler de eslesir


def normalize(text: str) -> str:
    """Turkce kurallarla kucuk harfe cevir, noktalamayi bosluga cevir."""
    text = (text or "").replace("İ", "i").replace("I", "ı").lower()
    text = re.sub(r"[\W_]+", " ", text)
    return " ".join(text.split())


def tokenize(text: str) -> set[str]:
    return {t for t in normalize(text).split() if len(t) >= 2 and t not in STOPWORDS}


def _contains(norm_text: str, term: str) -> bool:
    if not term:
        return False
    haystack = f" {norm_text}"
    if f" {term} " in f"{haystack} ":
        return True
    # ek almis hal: "yazılım" -> "yazılımcı"
    return len(term) >= SUFFIX_MIN_LEN and f" {term}" in haystack


def score(job: dict, cv: dict, keywords: list[str]) -> float:
    terms = []
    for raw in list(cv.get("skills", [])) + list(keywords or []):
        term = normalize(raw)
        if term and term not in terms:
            terms.append(term)
    if not terms:
        return 0.0
    title = normalize(job.get("title", ""))
    desc = normalize(job.get("description", ""))
    total = 0
    for term in terms:
        if _contains(title, term):
            total += TITLE_WEIGHT
        elif _contains(desc, term):
            total += DESC_WEIGHT
    return round(min(100.0, max(0.0, total / (TITLE_WEIGHT * min(len(terms), MAX_TERMS_FOR_SCORE)) * 100)), 1)
