import json
from datetime import datetime, timedelta, timezone

import pytest

from panel import create_app, safe_filename
from robot.store import Store

CV = {
    "name": "Ayşe Çalışkan", "title": "Yazılım Geliştirici", "email": "a@example.com",
    "phone": "+90 500", "location": "İzmir", "summary": "Python geliştirici.",
    "skills": ["Python", "Flask"],
    "experience": [{"title": "Geliştirici", "company": "Örnek", "start": "2022",
                    "end": "Devam", "bullets": ["Flask servisleri yazdı."]}],
    "education": [{"school": "Ege Üniversitesi", "degree": "Bilgisayar Müh.", "year": "2020"}],
    "languages": ["Türkçe", "İngilizce"],
}


H = {"X-Requested-With": "IsRobotu"}


def iso(hours_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()


def job(url, hours_ago=1, **over):
    data = {"title": "Python Geliştirici", "company": "Şirket A.Ş.", "location": "İstanbul",
            "description": "Python ve Flask bilen geliştirici aranıyor.", "url": url,
            "source": "linkedin", "score": 55.0, "created_at": iso(hours_ago)}
    data.update(over)
    return data


@pytest.fixture
def env(tmp_path):
    db = tmp_path / "jobs.db"
    cv = tmp_path / "cv.json"
    cfg = tmp_path / "config.json"
    cv.write_text(json.dumps(CV, ensure_ascii=False), encoding="utf-8")
    cfg.write_text(json.dumps({"hours_to_expire": 72}), encoding="utf-8")
    app = create_app(db_path=db, cv_path=cv, config_path=cfg)
    app.config["TESTING"] = True
    return {"db": db, "cv": cv, "client": app.test_client()}


def add(env, data) -> int:
    store = Store(env["db"])
    store.add(data)
    return store.list(data.get("status", "bekliyor"))[0]["id"]


def test_index_shows_three_tabs(env):
    resp = env["client"].get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    for label in ("Başvuru Bekleyenler", "Başvurulanlar", "Başvurulmayanlar"):
        assert label in html


def test_apply_moves_job_to_applied(env):
    job_id = add(env, job("https://www.linkedin.com/jobs/view/1"))
    resp = env["client"].post(f"/api/apply/{job_id}", headers=H)
    assert resp.status_code == 200
    assert resp.get_json() == {"ok": True}
    store = Store(env["db"])
    assert store.list("bekliyor") == []
    applied = store.list("basvuruldu")
    assert [j["id"] for j in applied] == [job_id]
    html = env["client"].get("/").get_data(as_text=True)
    assert "Başvuruldu" in html

    again = env["client"].post(f"/api/apply/{job_id}", headers=H)
    assert again.status_code == 409
    assert again.get_json() == {"ok": False}


def test_apply_missing_job_404(env):
    resp = env["client"].post("/api/apply/999", headers=H)
    assert resp.status_code == 404
    assert resp.get_json() == {"ok": False}


def test_pdf_route_returns_pdf(env):
    job_id = add(env, job("https://www.linkedin.com/jobs/view/2"))
    resp = env["client"].get(f"/cv/{job_id}.pdf")
    assert resp.status_code == 200
    assert resp.mimetype == "application/pdf"
    assert resp.data.startswith(b"%PDF")
    disp = resp.headers["Content-Disposition"]
    assert "CV_Sirket_A_S__Python_Gelistirici.pdf" in disp


def test_pdf_missing_job_404(env):
    assert env["client"].get("/cv/999.pdf").status_code == 404


def test_pdf_without_cv_json_500(env):
    job_id = add(env, job("https://www.linkedin.com/jobs/view/3"))
    env["cv"].unlink()
    resp = env["client"].get(f"/cv/{job_id}.pdf")
    assert resp.status_code == 500
    assert "cv.json" in resp.get_data(as_text=True)


def test_old_job_expires_on_index(env):
    add(env, job("https://www.linkedin.com/jobs/view/4", hours_ago=73,
                 title="Eski İlan Başlığı"))
    html = env["client"].get("/").get_data(as_text=True)
    store = Store(env["db"])
    assert store.list("bekliyor") == []
    assert len(store.list("basvurulmadi")) == 1
    missed = html.split('id="tab-missed"', 1)[1]
    assert "Eski İlan Başlığı" in missed
    assert "Süresi doldu" in missed


def test_description_html_is_escaped(env):
    add(env, job("https://www.linkedin.com/jobs/view/5",
                 description='<script>alert("x")</script> iyi ilan'))
    html = env["client"].get("/").get_data(as_text=True)
    assert '<script>alert("x")</script>' not in html
    assert "&lt;script&gt;" in html


def test_safe_filename_transliterates_turkish():
    assert safe_filename("Çağrı Şirketi", "Yazılım Müh./İş") == \
        "CV_Cagri_Sirketi_Yazilim_Muh__Is.pdf"


def test_apply_requires_custom_header(env):
    job_id = add(env, job("https://www.linkedin.com/jobs/view/7"))
    assert env["client"].post(f"/api/apply/{job_id}").status_code == 403
    assert Store(env["db"]).list("basvuruldu") == []


def test_apply_rejects_foreign_origin(env):
    job_id = add(env, job("https://www.linkedin.com/jobs/view/8"))
    resp = env["client"].post(f"/api/apply/{job_id}",
                              headers={**H, "Origin": "http://evil.example"})
    assert resp.status_code == 403
    assert Store(env["db"]).list("basvuruldu") == []


@pytest.mark.parametrize("origin", ["http://127.0.0.1:8765", "http://localhost:8765",
                                    "http://localhost:5000"])
def test_apply_accepts_local_origin(env, origin):
    job_id = add(env, job("https://www.linkedin.com/jobs/view/9"))
    resp = env["client"].post(f"/api/apply/{job_id}", headers={**H, "Origin": origin})
    assert resp.status_code == 200


def test_bad_hours_to_expire_falls_back(env, tmp_path):
    cfg = tmp_path / "bad.json"
    cfg.write_text(json.dumps({"hours_to_expire": "abc"}), encoding="utf-8")
    app = create_app(db_path=env["db"], cv_path=env["cv"], config_path=cfg)
    assert app.test_client().get("/").status_code == 200


def test_pending_and_missed_sorted_by_score(env):
    add(env, job("https://x.com/low", title="Dusuk Puanli", score=12.0, hours_ago=1))
    add(env, job("https://x.com/high", title="Yuksek Puanli", score=80.0, hours_ago=5))
    add(env, job("https://x.com/mid", title="Orta Puanli", score=40.0, hours_ago=3))
    html = env["client"].get("/").get_data(as_text=True)
    assert html.index("Yuksek Puanli") < html.index("Orta Puanli") < html.index("Dusuk Puanli")


def test_index_shows_declined_tab(env):
    html = env["client"].get("/").get_data(as_text=True)
    assert "Başvurmadıklarım" in html
    assert "Başvurmayacağım" not in html  # bekleyen ilan yokken buton da yok
    add(env, job("https://www.linkedin.com/jobs/view/5"))
    assert "Başvurmayacağım" in env["client"].get("/").get_data(as_text=True)


def test_decline_moves_job_to_declined(env):
    job_id = add(env, job("https://www.linkedin.com/jobs/view/6"))
    resp = env["client"].post(f"/api/decline/{job_id}", headers=H)
    assert resp.status_code == 200
    assert resp.get_json() == {"ok": True}
    store = Store(env["db"])
    assert store.list("bekliyor") == []
    assert [j["id"] for j in store.list("basvurmayacagim")] == [job_id]
    html = env["client"].get("/").get_data(as_text=True)
    assert "Başvurulmayacak" in html

    again = env["client"].post(f"/api/decline/{job_id}", headers=H)
    assert again.status_code == 409


def test_decline_missing_job_404(env):
    assert env["client"].post("/api/decline/999", headers=H).status_code == 404


def test_decline_requires_header_and_local_origin(env):
    job_id = add(env, job("https://www.linkedin.com/jobs/view/7"))
    assert env["client"].post(f"/api/decline/{job_id}").status_code == 403
    resp = env["client"].post(f"/api/decline/{job_id}",
                              headers={**H, "Origin": "https://evil.example"})
    assert resp.status_code == 403
    assert Store(env["db"]).list("basvurmayacagim") == []
