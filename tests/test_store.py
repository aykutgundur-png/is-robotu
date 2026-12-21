from datetime import datetime, timedelta, timezone

import pytest

from robot.store import Store

NOW = datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc)


def make_job(url="https://tr.linkedin.com/jobs/view/1?trk=x", created=None, **kw):
    job = {
        "title": "Yazılım Mühendisi",
        "company": "Şirket A.Ş.",
        "location": "İstanbul",
        "description": "Çalışkan, özgür düşünen",
        "url": url,
        "source": "linkedin",
        "score": 55.0,
    }
    if created is not None:
        job["created_at"] = created.isoformat()
    job.update(kw)
    return job


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "alt" / "robot.db")


def test_add_and_duplicate(store):
    assert store.add(make_job()) is True
    assert store.add(make_job()) is False
    assert len(store.list("bekliyor")) == 1


def test_url_normalization_dedupes(store):
    store.add(make_job("https://WWW.Linkedin.com/jobs/view/1/?a=1#frag"))
    assert store.seen("https://www.linkedin.com/jobs/view/1") is True
    assert store.add(make_job("https://www.linkedin.com/jobs/view/1?b=2")) is False
    assert store.seen("https://www.linkedin.com/jobs/view/2") is False


def test_job_schema_and_get(store):
    store.add(make_job())
    job = store.list("bekliyor")[0]
    assert job["status"] == "bekliyor"
    assert job["applied_at"] is None
    assert job["title"] == "Yazılım Mühendisi"
    assert isinstance(job["id"], int)
    assert store.get(job["id"]) == job
    assert store.get(9999) is None


def test_seen_in_any_status(store):
    store.add(make_job(created=NOW - timedelta(hours=100)))
    store.expire(NOW)
    assert store.list("bekliyor") == []
    assert store.seen("https://tr.linkedin.com/jobs/view/1") is True
    assert store.add(make_job()) is False


def test_expire_boundary(store):
    store.add(make_job("https://x.com/a", created=NOW - timedelta(hours=72)))
    store.add(make_job("https://x.com/b", created=NOW - timedelta(hours=71)))
    assert store.expire(NOW) == 1
    assert [j["url"] for j in store.list("basvurulmadi")] == ["https://x.com/a"]
    assert [j["url"] for j in store.list("bekliyor")] == ["https://x.com/b"]


def test_mark_applied(store):
    store.add(make_job())
    jid = store.list("bekliyor")[0]["id"]
    assert store.mark_applied(jid) is True
    assert store.list("bekliyor") == []
    applied = store.list("basvuruldu")[0]
    assert applied["applied_at"] is not None
    assert store.mark_applied(jid) is False
    assert store.mark_applied(9999) is False


def test_mark_applied_not_from_expired(store):
    store.add(make_job(created=NOW - timedelta(hours=80)))
    store.expire(NOW)
    jid = store.list("basvurulmadi")[0]["id"]
    assert store.mark_applied(jid) is False


def test_list_newest_first(store):
    store.add(make_job("https://x.com/old", created=NOW - timedelta(hours=5)))
    store.add(make_job("https://x.com/new", created=NOW - timedelta(hours=1)))
    assert [j["url"] for j in store.list("bekliyor")] == ["https://x.com/new", "https://x.com/old"]


def test_indeed_distinct_jk_both_added(store):
    assert store.add(make_job("https://tr.indeed.com/viewjob?jk=abc")) is True
    assert store.add(make_job("https://tr.indeed.com/viewjob?jk=def")) is True


def test_indeed_same_jk_with_tracking_is_duplicate(store):
    store.add(make_job("https://tr.indeed.com/viewjob?jk=abc"))
    assert store.add(make_job("https://tr.indeed.com/viewjob?from=serp&jk=abc#x")) is False
    assert store.seen("https://tr.indeed.com/viewjob?jk=abc&from=serp") is True


def test_mark_declined(store):
    store.add(make_job())
    jid = store.list("bekliyor")[0]["id"]
    assert store.mark_declined(jid) is True
    assert store.list("bekliyor") == []
    declined = store.list("basvurmayacagim")[0]
    assert declined["applied_at"] is not None
    assert store.mark_declined(jid) is False
    assert store.mark_applied(jid) is False
    assert store.mark_declined(9999) is False


def test_declined_not_expired(store):
    store.add(make_job(created=NOW - timedelta(hours=80)))
    jid = store.list("bekliyor")[0]["id"]
    store.mark_declined(jid)
    assert store.expire(NOW) == 0
    assert store.list("basvurulmadi") == []
