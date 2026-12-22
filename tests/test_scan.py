from datetime import datetime, timedelta, timezone

from robot.scan import format_message, run_scan
from robot.sources.base import SourceBlocked
from robot.store import Store

NOW = datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc)

CV = {"skills": ["Python", "Flask", "SQL"]}


def make_config(**over):
    cfg = {
        "keywords": ["python"], "location": "İstanbul", "max_per_run": 25,
        "min_score": 20, "hours_to_expire": 72,
        "sources": {"linkedin": True, "kariyernet": True, "indeed": True,
                    "linkedin_posts": False},
        "linkedin_cookie": "", "telegram": {"token": "", "chat_id": ""},
        "panel_url": "http://localhost:8765",
    }
    cfg.update(over)
    return cfg


def job(n, desc="Python Flask SQL geliştirici", title="Python Developer"):
    return {"title": f"{title} {n}", "company": f"Firma{n}", "location": "İstanbul",
            "description": desc, "url": f"https://example.com/j/{n}",
            "source": "linkedin"}


def fetcher(jobs):
    return {"linkedin": lambda q, loc, n, seen=None: jobs}


def test_low_score_filtered(tmp_path):
    store = Store(tmp_path / "a.db")
    bad = job(1, desc="muhasebe satış pazarlama", title="Muhasebeci")
    s = run_scan(make_config(), CV, store, now=NOW, fetchers=fetcher([bad, job(2)]))
    assert s["new"] == 1
    assert len(store.list("bekliyor")) == 1


def test_seen_not_readded(tmp_path):
    store = Store(tmp_path / "a.db")
    run_scan(make_config(), CV, store, now=NOW, fetchers=fetcher([job(1)]))
    s = run_scan(make_config(), CV, store, now=NOW, fetchers=fetcher([job(1)]))
    assert s["new"] == 0
    assert len(store.list("bekliyor")) == 1


def test_cap_enforced_highest_scores(tmp_path):
    store = Store(tmp_path / "a.db")
    jobs = [job(1, desc="Python"), job(2, desc="Python Flask SQL"),
            job(3, desc="Python Flask")]
    s = run_scan(make_config(max_per_run=2, min_score=1), CV, store, now=NOW,
                 fetchers=fetcher(jobs))
    assert s["new"] == 2
    urls = {j["url"] for j in store.list("bekliyor")}
    assert urls == {"https://example.com/j/2", "https://example.com/j/3"}
    assert len(s["top"]) == 2
    assert s["top"][0]["score"] >= s["top"][1]["score"]


def test_blocked_source_error_reported(tmp_path):
    store = Store(tmp_path / "a.db")

    def blocked(q, loc, n):
        raise SourceBlocked("linkedin", "HTTP 403")
    s = run_scan(make_config(), CV, store, now=NOW, fetchers={"linkedin": blocked})
    assert s["new"] == 0
    assert any("linkedin" in e for e in s["errors"])


def test_expired_count_reported(tmp_path):
    store = Store(tmp_path / "a.db")
    old = (NOW - timedelta(hours=72)).isoformat()
    store.add({**job(9), "created_at": old, "score": 50})
    s = run_scan(make_config(), CV, store, now=NOW, fetchers=fetcher([]))
    assert s["expired"] == 1
    assert len(store.list("basvurulmadi")) == 1


def test_format_message():
    summary = {"new": 3, "expired": 2, "errors": ["indeed: HTTP 403"],
               "top": [{"title": "Dev", "company": "X", "source": "linkedin",
                        "score": 80.0}]}
    msg = format_message(summary, "http://localhost:8765")
    assert "Yeni ilan: 3" in msg and "taşınan: 2" in msg
    assert "• Dev – X (linkedin, %80)" in msg
    assert "⚠️ Sorunlar:" in msg and "indeed: HTTP 403" in msg
    assert "Panel: http://localhost:8765" in msg


def test_format_message_no_errors():
    msg = format_message({"new": 0, "expired": 0, "errors": [], "top": []}, "http://p")
    assert "Sorunlar" not in msg


def test_run_scan_passes_store_seen_to_fetchers(tmp_path):
    store = Store(tmp_path / "a.db")
    got = {}

    def f(q, loc, n, seen=None):
        got["seen"] = seen
        return []

    store.add(job(1))
    run_scan(make_config(), CV, store, now=NOW, fetchers={"linkedin": f})
    assert got["seen"](job(1)["url"]) and not got["seen"](job(2)["url"])


def test_run_scan_missing_config_keys_safe(tmp_path):
    store = Store(tmp_path / "a.db")
    s = run_scan({"sources": {"linkedin": True}}, CV, store, now=NOW,
                 fetchers=fetcher([job(1)]))
    assert s["new"] == 0 and s["errors"] == []


def test_sample_cv_note():
    from robot.scan import is_sample_cv
    base = {"new": 0, "expired": 0, "errors": [], "top": []}
    assert "örnek CV" in format_message({**base, "sample_cv": True}, "http://p")
    assert "örnek CV" not in format_message(base, "http://p")
    assert is_sample_cv({"name": "A"}, {"name": "A"})
    assert not is_sample_cv({"name": "B"}, {"name": "A"})
    assert not is_sample_cv({}, {"name": "A"})


def test_target_title_without_description_is_kept(tmp_path):
    store = Store(tmp_path / "a.db")
    cfg = make_config(title_terms=["process architect"])
    s = run_scan(cfg, CV, store, now=NOW, fetchers=fetcher([job(1, desc="", title="Process Architect")]))
    assert s["new"] == 1
