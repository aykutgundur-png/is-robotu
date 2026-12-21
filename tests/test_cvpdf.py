import copy
import json
from pathlib import Path

from robot.cvpdf import render_pdf, tailor

ROOT = Path(__file__).resolve().parent.parent


def load_cv():
    return json.loads((ROOT / "cv.ornek.json").read_text(encoding="utf-8"))


JOB = {
    "title": "Docker Uzmanı",
    "description": "Docker ve PostgreSQL deneyimi aranıyor.",
}


def test_matched_skills_first_original_order_kept():
    t = tailor(load_cv(), JOB)
    assert t["skills"][:2] == ["PostgreSQL", "Docker"]
    assert t["skills"][2:] == ["Python", "Flask", "Django", "SQL", "REST API", "Git", "JavaScript"]


def test_bullets_reordered_by_job_tokens():
    t = tailor(load_cv(), {"title": "Docker", "description": "Docker dağıtım süreçleri"})
    assert t["experience"][0]["bullets"][0].startswith("Docker ile")
    assert [e["title"] for e in t["experience"]] == [e["title"] for e in load_cv()["experience"]]


def test_summary_prefixed_once_and_input_not_mutated():
    cv = load_cv()
    before = copy.deepcopy(cv)
    t = tailor(cv, JOB)
    assert cv == before
    assert t["summary"].startswith("Docker Uzmanı pozisyonu için: ")
    assert tailor(t, JOB)["summary"] == t["summary"]


def test_pdf_turkish_characters():
    cv = load_cv()
    cv["name"] = "ĞÜŞİÖÇ ğüşıöç"
    cv["summary"] = "ğüşıöçİĞÜŞÖÇ"
    data = render_pdf(tailor(cv, JOB))
    assert isinstance(data, bytes)
    assert data.startswith(b"%PDF")


def test_empty_summary_stays_empty_and_skips_section():
    cv = load_cv()
    cv["summary"] = ""
    t = tailor(cv, JOB)
    assert t["summary"] == ""
    assert render_pdf(t).startswith(b"%PDF")


def test_render_pdf_skips_empty_parts(monkeypatch):
    import robot.cvpdf as cp
    lines = []
    orig = cp.FPDF.multi_cell

    def spy(self, w, h=None, text="", *a, **k):
        lines.append(text)
        return orig(self, w, h, text, *a, **k)
    monkeypatch.setattr(cp.FPDF, "multi_cell", spy)
    cv = load_cv()
    cv["summary"] = ""
    cv["experience"] = [{"title": "Geliştirici", "company": "", "start": "", "end": "",
                         "bullets": []}]
    cv["education"] = [{"school": "Ege", "degree": "", "year": ""},
                       {"school": "", "degree": "", "year": "2020"}]
    render_pdf(tailor(cv, JOB))
    assert "Geliştirici" in lines and "Ege" in lines and "2020" in lines
    assert not any(l.endswith(" - ") or l.endswith(", ") or l.startswith(" - ") for l in lines)
    assert "ÖZET" not in lines


def test_render_pdf_includes_certifications_and_projects():
    base = {"name": "Ad Soyad", "skills": ["SQL"]}
    extra = dict(base, certifications=["ISTQB Certified Tester"], projects=["Online Sipariş Projesi"])
    assert len(render_pdf(extra)) > len(render_pdf(base))
