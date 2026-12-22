"""Tek tarama: süresi dolanları taşı, kaynakları tara, puanla, kaydet."""
from datetime import datetime, timezone

from .matcher import score as match_score
from .sources import run_sources
from .titles import on_target


def run_scan(config: dict, cv: dict, store, now: datetime | None = None,
             fetchers: dict | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    expired = store.expire(now, config.get("hours_to_expire", 72))
    jobs, errors = run_sources(config, fetchers, seen=store.seen)

    scored = []
    for j in jobs:
        if store.seen(j["url"]):
            continue
        s = match_score(j, cv, config.get("keywords", []))
        # Başlığı aranan role uyan ilan, açıklaması çekilemediği için düşük puan alsa da elenmez.
        if s >= config.get("min_score", 20) or (config.get("title_terms") and on_target(j, config)):
            scored.append((s, j))
    scored.sort(key=lambda p: p[0], reverse=True)

    added = []
    for s, j in scored[: config.get("max_per_run", 25)]:
        if store.add({**j, "score": s, "created_at": now.isoformat()}):
            added.append({"title": j.get("title", ""), "company": j.get("company", ""),
                          "source": j.get("source", ""), "score": s})
    return {"new": len(added), "expired": expired, "errors": errors, "top": added[:5]}


def is_sample_cv(cv: dict, sample: dict | None) -> bool:
    name = (cv or {}).get("name")
    return bool(sample) and bool(name) and name == sample.get("name")


def format_message(summary: dict, panel_url: str) -> str:
    lines = [
        "🤖 İş Robotu taraması tamamlandı",
        f"🆕 Yeni ilan: {summary['new']}",
        f"⌛ Başvurulmayanlara taşınan: {summary['expired']}",
    ]
    for t in summary.get("top", []):
        lines.append(f"• {t['title']} – {t['company']} ({t['source']}, %{t['score']:.0f})")
    if summary.get("errors"):
        lines.append("⚠️ Sorunlar:")
        lines.extend(summary["errors"])
    if summary.get("sample_cv"):
        lines.append("ℹ️ cv.json hâlâ örnek CV — lütfen kendi bilgilerinle doldur.")
    lines.append(f"🔗 Panel: {panel_url}")
    return "\n".join(lines)
