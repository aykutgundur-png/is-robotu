from pathlib import Path

import pytest

from robot.sources import run_sources
from robot.sources.base import SourceBlocked, check_blocked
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
