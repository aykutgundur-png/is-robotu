from pathlib import Path

import pytest

from robot.sources import run_sources
from robot.sources.base import RateLimited, SourceBlocked, check_blocked
from robot.sources.linkedin import parse_detail, parse_search

FX = Path(__file__).parent / "fixtures"


def read(name):
    return (FX / name).read_text(encoding="utf-8")


def test_parse_search_fixture():
    jobs = parse_search(read("linkedin_search.html"))
    assert len(jobs) == 10
    for j in jobs:
        assert j["title"] and j["url"].startswith("https://www.linkedin.com/jobs/view/")
        assert j["source"] == "linkedin"


def test_parse_detail_fixture():
    assert parse_detail(read("linkedin_job.html")).strip()


def test_linkedin_challenge_blocked():
    with pytest.raises(SourceBlocked):
        check_blocked(200, read("linkedin_challenge.html"), "linkedin")


def test_search_fixture_not_blocked():
    check_blocked(200, read("linkedin_search.html"), "linkedin")


def test_kariyernet_and_indeed_blocked():
    with pytest.raises(SourceBlocked) as e:
        check_blocked(403, read("kariyernet_blocked.html"), "kariyernet")
    assert "403" in e.value.reason
    with pytest.raises(SourceBlocked):
        check_blocked(403, read("indeed_blocked.html"), "indeed")
    with pytest.raises(SourceBlocked):
        check_blocked(200, read("kariyernet_blocked.html"), "kariyernet")


def _job(url, source):
    return {"title": "t", "company": "c", "location": "", "description": "", "url": url, "source": source}


def test_run_sources_one_fails_others_continue():
    cfg = {"keywords": ["python"], "location": "İstanbul", "max_per_run": 25,
           "sources": {"linkedin": True, "kariyernet": True, "indeed": True, "linkedin_posts": False}}

    def ok(q, loc, limit):
        return [_job("https://a/1", "linkedin"), _job("https://a/1", "linkedin")]

    def blocked(q, loc, limit):
        raise SourceBlocked("indeed", "erişim engellendi (HTTP 403)")

    jobs, errors = run_sources(cfg, fetchers={"linkedin": ok, "indeed": blocked})
    assert [j["url"] for j in jobs] == ["https://a/1"]
    assert errors == ["indeed: erişim engellendi (HTTP 403)"]


def test_run_sources_generic_exception_and_posts_skipped():
    cfg = {"keywords": ["x"], "location": "", "max_per_run": 5, "linkedin_cookie": "",
           "sources": {"linkedin": True, "linkedin_posts": True}}

    def boom(q, loc, limit):
        raise TimeoutError("zaman aşımı")

    jobs, errors = run_sources(cfg, fetchers={"linkedin": boom, "linkedin_posts": boom})
    assert jobs == [] and len(errors) == 1 and errors[0].startswith("linkedin:")


def test_kariyernet_parse_search():
    from robot.sources.kariyernet import parse_search as kp
    html = ('<a href="/is-ilani/abc-123?x=1">  Python  Developer </a>'
            '<a href="/is-ilani/abc-123?y=2">Python Developer</a><a href="/hakkimizda">x</a>')
    jobs = kp(html)
    assert len(jobs) == 1
    assert jobs[0]["url"] == "https://www.kariyer.net/is-ilani/abc-123"
    assert jobs[0]["title"] == "Python Developer" and jobs[0]["source"] == "kariyernet"


def test_indeed_parse_search():
    from robot.sources.indeed import parse_search as ip
    jobs = ip('<a data-jk="k1"><h2 class="jobTitle">Yazılım Uzmanı</h2></a><a data-jk="k1">dup</a>')
    assert len(jobs) == 1
    assert jobs[0]["url"] == "https://tr.indeed.com/viewjob?jk=k1"
    assert jobs[0]["title"] == "Yazılım Uzmanı"


def _card(i):
    return (f'<li><div class="base-card" data-entity-urn="urn:li:jobPosting:{i}">'
            f'<h3 class="base-search-card__title">Job {i}</h3></div></li>')


def _patch_linkedin(monkeypatch, handler):
    from robot.sources import linkedin
    monkeypatch.setattr(linkedin, "http_get", handler)
    monkeypatch.setattr(linkedin.time, "sleep", lambda s: None)
    return linkedin


def test_linkedin_fetch_pagination_limit_and_detail_fallback(monkeypatch):
    def handler(url, timeout=20):
        if "seeMoreJobPostings" in url:
            start = int(url.split("start=", 1)[1].split("&")[0])
            return 200, "".join(_card(start + k) for k in range(1, 11))
        if url.endswith("/3"):
            raise TimeoutError("x")
        return 200, '<div class="show-more-less-html__markup">Açıklama</div>'

    li = _patch_linkedin(monkeypatch, handler)
    jobs = li.fetch("python", "İstanbul", 12)
    assert len(jobs) == 12
    assert jobs[0]["description"] == "Açıklama"
    assert jobs[2]["description"] == ""


def test_linkedin_fetch_detail_blocked_gives_partial(monkeypatch):
    def handler(url, timeout=20):
        if "seeMoreJobPostings" in url:
            return 200, "".join(_card(k) for k in range(1, 4))
        if url.endswith("/2"):
            return 429, ""
        return 200, '<div class="show-more-less-html__markup">D</div>'

    li = _patch_linkedin(monkeypatch, handler)
    with pytest.raises(SourceBlocked) as e:
        li.fetch("python", "x", 3)
    assert len(e.value.partial) == 3 and e.value.partial[0]["description"] == "D"


def test_linkedin_fetch_later_page_failure_gives_partial(monkeypatch):
    def handler(url, timeout=20):
        if "start=0" in url:
            return 200, "".join(_card(k) for k in range(1, 11))
        return 403, ""

    li = _patch_linkedin(monkeypatch, handler)
    with pytest.raises(SourceBlocked) as e:
        li.fetch("python", "x", 25)
    assert len(e.value.partial) == 10


def test_linkedin_fetch_first_page_failure_no_partial(monkeypatch):
    li = _patch_linkedin(monkeypatch, lambda url, timeout=20: (403, ""))
    with pytest.raises(SourceBlocked) as e:
        li.fetch("python", "x", 5)
    assert e.value.partial is None


def test_run_sources_keeps_partial_and_keyword_semantics():
    cfg = {"keywords": ["a", "b", "c"], "location": "", "max_per_run": 5,
           "sources": {"linkedin": True, "indeed": True}}
    calls = {"linkedin": [], "indeed": []}

    def li(q, loc, limit):
        calls["linkedin"].append(q)
        raise SourceBlocked("linkedin", "erişim engellendi (HTTP 429)", partial=[_job("https://p/1", "linkedin")])

    def ind(q, loc, limit):
        calls["indeed"].append(q)
        if q == "a":
            raise ValueError("bozuk")
        return [_job(f"https://i/{q}", "indeed")]

    jobs, errors = run_sources(cfg, fetchers={"linkedin": li, "indeed": ind})
    assert calls["linkedin"] == ["a"]
    assert calls["indeed"] == ["a", "b", "c"]
    assert sorted(j["url"] for j in jobs) == ["https://i/b", "https://i/c", "https://p/1"]
    assert len(errors) == 2 and errors[0].startswith("linkedin: erişim")


def test_linkedin_searches_newest_then_most_relevant(monkeypatch):
    urls = []

    def handler(url, timeout=20):
        urls.append(url)
        return 200, ""

    li = _patch_linkedin(monkeypatch, handler)
    li.fetch("python", "x", 5)
    assert "f_TPR=r86400" in urls[0] and "sortBy=DD" in urls[0]
    assert "f_TPR=r604800" in urls[1] and "sortBy=R" in urls[1]


def test_linkedin_fetch_skips_seen_before_detail_and_counts_unseen(monkeypatch):
    detail_ids = []

    def handler(url, timeout=20):
        if "seeMoreJobPostings" in url:
            start = int(url.split("start=", 1)[1].split("&")[0])
            return 200, "".join(_card(start + k) for k in range(1, 11))
        detail_ids.append(url.rsplit("/", 1)[-1])
        return 200, '<div class="show-more-less-html__markup">D</div>'

    li = _patch_linkedin(monkeypatch, handler)
    seen_ids = set(range(1, 16))
    jobs = li.fetch("python", "x", 3,
                    seen=lambda u: int(u.rstrip("/").rsplit("/", 1)[-1]) in seen_ids)
    assert [j["url"].rstrip("/").rsplit("/", 1)[-1] for j in jobs] == ["16", "17", "18"]
    assert detail_ids == ["16", "17", "18"]


def test_linkedin_fetch_page_budget(monkeypatch):
    pages = []

    def handler(url, timeout=20):
        if "seeMoreJobPostings" in url:
            start = int(url.split("start=", 1)[1].split("&")[0])
            pages.append(start)
            return 200, "".join(_card(start + k) for k in range(1, 11))
        return 200, ""

    li = _patch_linkedin(monkeypatch, handler)
    jobs = li.fetch("python", "x", 5, seen=lambda u: True)
    assert jobs == [] and pages == [0, 10, 0, 10, 20]


def test_run_sources_passes_seen_only_to_fetchers_accepting_it():
    cfg = {"keywords": ["a"], "location": "", "max_per_run": 5,
           "sources": {"linkedin": True, "indeed": True}}
    got = {}

    def li(q, loc, limit, seen=None):
        got["seen"] = seen
        return []

    def ind(q, loc, limit):
        return []

    marker = lambda u: u == "https://eski"  # noqa: E731
    run_sources(cfg, fetchers={"linkedin": li, "indeed": ind}, seen=marker)
    assert got["seen"]("https://eski") and not got["seen"]("https://yeni")


def test_kariyernet_parse_search_real_fixture():
    from robot.sources.kariyernet import parse_search as kp
    jobs = kp(read("kariyernet_search.html"))
    assert len(jobs) >= 10
    for j in jobs[:5]:
        assert "Tam zamanlı" not in j["title"] and " gün" not in j["title"]
    assert sum(bool(j["company"]) for j in jobs) >= len(jobs) * 0.8
    assert sum(bool(j["location"]) for j in jobs) >= len(jobs) * 0.8


def test_linkedin_retries_after_rate_limit(monkeypatch):
    calls = []

    def handler(url, timeout=20):
        calls.append(url)
        if len(calls) == 1:
            return 429, ""
        if "seeMoreJobPostings" in url:
            return 200, _card(1)
        return 200, '<div class="show-more-less-html__markup">D</div>'

    li = _patch_linkedin(monkeypatch, handler)
    jobs = li.fetch("python", "x", 5)
    assert [j["description"] for j in jobs] == ["D"] and calls[0] == calls[1]


def test_linkedin_unwanted_titles_cost_no_detail_request(monkeypatch):
    details = []

    def handler(url, timeout=20):
        if "seeMoreJobPostings" in url:
            return 200, _card(1) + _card(2)
        details.append(url)
        return 200, ""

    li = _patch_linkedin(monkeypatch, handler)
    jobs = li.fetch("python", "x", 5, want=lambda j: j["title"] == "Job 2")
    assert [j["title"] for j in jobs] == ["Job 2"] and len(details) == 1


def _limited_run(monkeypatch, fn):
    import robot.sources as src
    monkeypatch.setattr(src.time, "sleep", lambda s: None)
    cfg = {"keywords": ["a", "b", "c", "d", "e"], "location": "", "max_per_run": 5,
           "sources": {"linkedin": True}}
    return run_sources(cfg, fetchers={"linkedin": fn})


def test_rate_limit_on_one_query_does_not_stop_the_source(monkeypatch):
    def li(q, loc, limit):
        if q == "a":
            raise RateLimited("linkedin", "istek sınırı (HTTP 429)")
        return [_job(f"https://l/{q}", "linkedin")]

    jobs, errors = _limited_run(monkeypatch, li)
    assert len(jobs) == 4
    assert errors == ["linkedin: istek sınırı (HTTP 429), eksik taranan sorgular: a"]


def test_repeated_rate_limit_gives_up(monkeypatch):
    calls = []

    def li(q, loc, limit):
        calls.append(q)
        raise RateLimited("linkedin", "istek sınırı (HTTP 429)")

    jobs, errors = _limited_run(monkeypatch, li)
    assert calls == ["a", "b", "c"] and len(errors) == 1 and "bırakıldı" in errors[0]


def test_kariyernet_keeps_only_searched_city():
    from robot.sources.kariyernet import in_city
    for place, ok in (("İstanbul(Avr.)", True), ("Ankara, İstanbul(Asya)", True), ("", True),
                      ("Uzaktan", True), ("Denizli", False), ("Bursa", False)):
        assert in_city({"location": place}, "Istanbul, Türkiye") is ok, place
