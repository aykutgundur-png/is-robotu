"""LinkedIn "hiring" gönderilerini İş Robotu ilanlarına dönüştürür ve depoya ekler.

Gönderiler Claude'un Chrome'da çalıştırdığı robot/sources/linkedin_posts.js betiğinden gelir:
her kayıt {name, profile, days, emails, text}.
"""
import hashlib
import re
from datetime import datetime

from .matcher import normalize, score
from .titles import excluded

MAX_DAYS = 7
SIMILARITY = 0.6
# Baslik secimi icin oncelik sirasi: once Turkce "ariyoruz" cumleleri, sonra Ingilizce, sonra rol adi.
TITLE_PRIORITY = (
    ("arıyoruz", "arayışımız", "arayışındayız", "alıyoruz", "arıyor"),
    ("hiring", "looking for"),
    ("analist", "analyst", "owner", "stajyer"),
)
HEADLINE_WORDS = {"recruitment", "recruiter", "hr", "human", "resources", "talent", "acquisition",
                  "insan", "kaynakları", "merhaba", "it", "tech"}


# İşveren gönderisi mi? Kalıplar _fold() uygulanmış metinde aranır (küçük harf, ı -> i).
SEEKING = re.compile(
    r"\bopen ?to ?work\b|\bopen to (?:new )?(?:job |career )?opportunit"
    r"|\b(?:looking for|seeking) (?:my next|a (?:new )?job|new (?:job |career )?opportunit)"
    r"|\bnew chapter in my career\b"
    r"|\bfirsat\w* (?:aramakta|ariyorum|aramaya|aci[kg])"
    r"|\biş (?:aramakta|ariyorum|arayişinda)"
    # birinci tekil şahıs: aday kendini tanıtıyor
    r"|\b(?:ilgilendigim|hedefledigim|mezun oldum|mezunuyum|görev aldim|özgecmişim)\b")
HIRING = re.compile(
    r"\bariyor|\barayiş|\baramakta|\baraniyor|\baranmakta|\baliyoruz\b|\bbaşvur|\bişe alim"
    r"|\biş ilan|\bpozisyon|\bkariyer firsat|\bhiring\b|\blooking for\b|\bapply\b|\bjoin (?:us|our)\b"
    r"|\bvacanc|\bopen (?:role|position)")

# Şirket sayfası gönderilerinde metnin başında kalan arayüz yazısı; yaş bilgisi de burada.
PAGE_HEADER = re.compile(r"^.{0,200}?Takip Et\s+(\d+)\s?(dakika|saat|gün|hafta|ay|yıl)\s+")
UNIT_DAYS = {"dakika": 0, "saat": 0, "gün": 1, "hafta": 7, "ay": 30, "yıl": 365}


def clean_post(post: dict) -> dict:
    """Metnin başındaki arayüz yazısını atar; yaş okunamamışsa oradan alır."""
    text = post.get("text") or ""
    m = PAGE_HEADER.match(text)
    if not m:
        return post
    days = post.get("days", -1)
    if days is None or days < 0:
        days = int(m[1]) * UNIT_DAYS[m[2]]
    return {**post, "text": text[m.end():], "days": days}


def _fold(text: str) -> str:
    # "HIRING"/"I" Türkçe küçültmede ı olur; i/ı farkını yok say
    return normalize(text).replace("ı", "i").replace("ğ", "g").replace("ç", "c")


def is_hiring(text: str) -> bool:
    """İşveren ilanı mı? İş arayanların ve ilan içermeyen gönderilerin hepsi elenir."""
    folded = _fold(text)
    return bool(HIRING.search(folded)) and not SEEKING.search(folded)


def _tokens(text: str) -> set[str]:
    return {t for t in normalize(text).split() if len(t) > 2}


def similar(a: str, b: str) -> bool:
    """Aynı ilanın farklı işe alımcılarca yeniden paylaşımı mı? (Jaccard benzerliği)"""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return False
    return len(ta & tb) / len(ta | tb) >= SIMILARITY


def _clean_title(sentence: str) -> str:
    s = sentence.split("|")[-1]                      # isealimcinin unvan kismini at
    s = re.sub(r"^[^\wÇĞİÖŞÜçğıöşü]+", "", s).strip(" -–!.")
    words = s.split()
    while len(words) > 3 and normalize(words[0]) in HEADLINE_WORDS:
        words.pop(0)
    s = " ".join(words)
    if len(s) > 90 and normalize(s).endswith(TITLE_PRIORITY[0]):
        s = "…" + s[-90:].split(" ", 1)[-1]          # "... yeni bir İş Analisti arıyoruz": rol sonda
    elif len(s) > 90:
        s = s[:90].rsplit(" ", 1)[0] + "…"
    return s


def _title(text: str, name: str) -> str:
    sentences = [x for x in re.split(r"(?<=[.!?])\s+|\s?[🚀📍🏢✅🔹📢•]\s?", text) if x.strip()]
    for words in TITLE_PRIORITY:
        for sentence in sentences:
            if any(w in normalize(sentence) for w in words):
                title = _clean_title(sentence)
                if title:
                    return title
    return f"LinkedIn gönderisi – {name}".strip(" –")


def post_to_job(post: dict) -> dict:
    text = (post.get("text") or "").strip()
    name = (post.get("name") or "").strip()
    profile = (post.get("profile") or "https://www.linkedin.com/feed/").split("?")[0]
    key = hashlib.sha1(normalize(text).encode("utf-8")).hexdigest()[:12]
    emails = [e for e in post.get("emails") or [] if e]
    description = text + (f"\n\nE-posta: {', '.join(emails)}" if emails else "")
    return {"title": _title(text, name), "company": name, "location": "",
            "description": description, "url": f"{profile}?postKey={key}",
            "source": "linkedin_posts"}


def import_posts(posts: list[dict], config: dict, cv: dict, store, now: datetime) -> dict:
    """Uygun gönderileri ekler. Dönüş: {new, skipped, top}."""
    known = [j for status in ("bekliyor", "basvuruldu", "basvurmayacagim", "basvurulmadi")
             for j in store.list(status)]
    old = [j for j in known if j["source"] == "linkedin_posts"]
    listings = [(normalize(j["title"]), normalize(j["company"])) for j in known
                if j["source"] != "linkedin_posts" and j["title"] and j["company"]]
    recent = [j["description"] for j in old]
    titles = {normalize(j["title"]) for j in old}
    keywords = config.get("keywords", [])
    min_score = config.get("min_score", 10)
    added, skipped = [], 0
    for post in map(clean_post, posts):
        days = post.get("days", -1)
        if days is not None and days > MAX_DAYS:
            skipped += 1
            continue
        if not is_hiring(post.get("text") or ""):
            skipped += 1
            continue
        job = post_to_job(post)
        title_key = normalize(job["title"])
        if excluded(job["title"], config):
            skipped += 1
            continue
        if (store.seen(job["url"]) or title_key in titles
                or any(similar(job["description"], t) for t in recent)):
            skipped += 1
            continue
        body = f" {normalize(job['description'])} "
        if any(f" {t} " in body and f" {c} " in body for t, c in listings):
            skipped += 1                             # aynı ilan iş ilanı olarak zaten panelde
            continue
        job["score"] = score(job, cv, keywords)
        if job["score"] < min_score:
            skipped += 1
            continue
        job["created_at"] = now.isoformat()
        if store.add(job):
            recent.append(job["description"])
            if not job["title"].startswith("LinkedIn gönderisi"):
                titles.add(title_key)
            added.append(job)
    added.sort(key=lambda j: j["score"], reverse=True)
    top = [{k: j[k] for k in ("title", "company", "source", "score")} for j in added[:5]]
    return {"new": len(added), "skipped": skipped, "top": top}


def format_posts_message(summary: dict, panel_url: str, errors: list[str] | None = None) -> str:
    lines = ["🔎 LinkedIn gönderi taraması tamamlandı", f"🆕 Yeni gönderi ilanı: {summary['new']}"]
    for j in summary.get("top", []):
        lines.append(f"• {j['title']} – {j['company']} (%{j['score']:g})")
    if errors:
        lines.append("⚠️ Sorunlar:")
        lines.extend(errors)
    lines.append(f"🔗 Panel: {panel_url}")
    return "\n".join(lines)
