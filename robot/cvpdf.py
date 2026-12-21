"""Ilana ozel, ATS uyumlu (tek sutun, duz metin) CV PDF uretimi."""
import copy
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from robot.matcher import normalize, tokenize

FONT_REGULAR = Path("C:/Windows/Fonts/arial.ttf")
FONT_BOLD = Path("C:/Windows/Fonts/arialbd.ttf")


def tailor(cv: dict, job: dict) -> dict:
    """CV'nin ilana gore siralanmis kopyasini dondurur; icerik uydurmaz."""
    out = copy.deepcopy(cv)
    text = f"{job.get('title', '')} {job.get('description', '')}"
    norm = f" {normalize(text)} "
    job_tokens = tokenize(text)

    def skill_matched(skill: str) -> bool:
        s = normalize(skill)
        return bool(s) and f" {s} " in norm

    skills = out.get("skills", [])
    out["skills"] = [s for s in skills if skill_matched(s)] + [
        s for s in skills if not skill_matched(s)
    ]
    for exp in out.get("experience", []):
        exp["bullets"] = sorted(
            exp.get("bullets", []),
            key=lambda b: -len(tokenize(b) & job_tokens),
        )
    title = (job.get("title") or "").strip()
    summary = out.get("summary", "")
    if title and summary:
        prefix = f"{title} pozisyonu için: "
        if not summary.startswith(prefix):
            out["summary"] = prefix + summary
    return out


def render_pdf(tailored: dict) -> bytes:
    for font in (FONT_REGULAR, FONT_BOLD):
        if not font.exists():
            raise RuntimeError(f"PDF için gerekli yazı tipi bulunamadı: {font}")
    pdf = FPDF(format="A4")
    pdf.set_margins(18, 16, 18)
    pdf.set_auto_page_break(True, margin=16)
    pdf.add_font("Arial", "", str(FONT_REGULAR))
    pdf.add_font("Arial", "B", str(FONT_BOLD))
    pdf.add_page()

    def line(text, size=10, bold=False, h=5.5, gray=False):
        pdf.set_font("Arial", "B" if bold else "", size)
        pdf.set_text_color(60 if gray else 0)
        pdf.multi_cell(0, h, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def heading(text):
        pdf.ln(3)
        line(text, size=11, bold=True, h=6)

    line(tailored.get("name", ""), size=18, bold=True, h=9)
    if tailored.get("title"):
        line(tailored["title"], size=12, h=6)
    contact = " | ".join(
        tailored[k] for k in ("email", "phone", "location") if tailored.get(k)
    )
    if contact:
        line(contact, gray=True)

    if tailored.get("summary"):
        heading("ÖZET")
        line(tailored["summary"])
    if tailored.get("skills"):
        heading("YETKİNLİKLER")
        line(", ".join(tailored["skills"]))
    if tailored.get("experience"):
        heading("DENEYİM")
        for exp in tailored["experience"]:
            head = " - ".join(x for x in (exp.get("title"), exp.get("company")) if x)
            if head:
                line(head, bold=True)
            period = " - ".join(x for x in (exp.get("start"), exp.get("end")) if x)
            if period:
                line(period, gray=True)
            for b in exp.get("bullets", []):
                line(f"- {b}")
            pdf.ln(1.5)
    if tailored.get("education"):
        heading("EĞİTİM")
        for ed in tailored["education"]:
            text = ", ".join(x for x in (
                " - ".join(y for y in (ed.get("school"), ed.get("degree")) if y),
                ed.get("year")) if x)
            if text:
                line(text)
    if tailored.get("certifications"):
        heading("SERTİFİKALAR")
        for c in tailored["certifications"]:
            line(f"- {c}")
    if tailored.get("projects"):
        heading("PROJELER")
        line(", ".join(tailored["projects"]))
    if tailored.get("languages"):
        heading("DİLLER")
        line(", ".join(tailored["languages"]))
    return bytes(pdf.output())
