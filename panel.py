"""Yerel web paneli: 4 sekmede ilanlar, başvuru işaretleme, ilana özel CV PDF."""
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, Response, abort, jsonify, render_template, request

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from robot.cvpdf import render_pdf, tailor  # noqa: E402
from robot.store import Store  # noqa: E402

SOURCES = {
    "linkedin": "LinkedIn",
    "kariyernet": "Kariyer.net",
    "indeed": "Indeed",
    "linkedin_posts": "LinkedIn Gönderi",
}
TURKISH = str.maketrans("ğüşıöçĞÜŞİÖÇ", "gusiocGUSIOC")
PREVIEW_CHARS = 400
LOCAL_ORIGIN = re.compile(r"^http://(localhost|127\.0\.0\.1)(:\d+)?$")


def safe_filename(company: str, title: str) -> str:
    def clean(text: str) -> str:
        return re.sub(r"[^A-Za-z0-9-]", "_", (text or "").translate(TURKISH))
    return f"CV_{clean(company)}_{clean(title)}.pdf"


def _parse(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _format_date(value) -> str:
    if not value:
        return ""
    return _parse(value).astimezone().strftime("%d.%m.%Y %H:%M")


def _read_json(path: Path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def create_app(db_path=None, cv_path=None, config_path=None) -> Flask:
    db_path = Path(db_path or ROOT / "data" / "jobs.db")
    cv_path = Path(cv_path or ROOT / "cv.json")
    config_path = Path(config_path or ROOT / "config.json")
    app = Flask(__name__, template_folder=str(ROOT / "templates"),
                static_folder=str(ROOT / "static"))

    def hours_to_expire() -> int:
        config = _read_json(config_path) or {}
        try:
            return int(config.get("hours_to_expire", 72))
        except (TypeError, ValueError):
            return 72

    def decorate(job: dict, hours: int) -> dict:
        description = job.get("description") or ""
        deadline = _parse(job["created_at"]) + timedelta(hours=hours)
        url = job.get("url") or ""
        job.update(
            link=url if url.lower().startswith(("http://", "https://")) else "#",
            source_label=SOURCES.get(job.get("source"), job.get("source") or "Diğer"),
            score_pct=round(job.get("score") or 0),
            preview=description[:PREVIEW_CHARS],
            truncated=len(description) > PREVIEW_CHARS,
            deadline=deadline.isoformat(),
            applied_label=_format_date(job.get("applied_at")),
            created_label=_format_date(job.get("created_at")),
        )
        return job

    @app.get("/")
    def index():
        hours = hours_to_expire()
        store = Store(db_path)
        store.expire(datetime.now(timezone.utc), hours)
        lists = {status: [decorate(j, hours) for j in store.list(status)]
                 for status in ("bekliyor", "basvuruldu", "basvurmayacagim",
                                "basvurulmadi")}
        # Bekleyen ve kacirilan ilanlar uyum puanina gore (yuksekten dusuge);
        # esit puanda store.list'in en-yeni-once sirasi korunur (stable sort).
        for status in ("bekliyor", "basvurulmadi"):
            lists[status].sort(key=lambda j: j.get("score") or 0, reverse=True)
        # Vazgecilenler: en son karar verilen ustte.
        lists["basvurmayacagim"].sort(key=lambda j: j.get("applied_at") or "",
                                      reverse=True)
        return render_template("index.html", pending=lists["bekliyor"],
                               applied=lists["basvuruldu"],
                               declined=lists["basvurmayacagim"],
                               missed=lists["basvurulmadi"], hours=hours)

    def decide(job_id: int, action: str):
        origin = request.headers.get("Origin")
        if origin is not None and not LOCAL_ORIGIN.match(origin):
            return jsonify(ok=False), 403
        if request.headers.get("X-Requested-With") != "IsRobotu":
            return jsonify(ok=False), 403
        store = Store(db_path)
        if store.get(job_id) is None:
            return jsonify(ok=False), 404
        if not getattr(store, action)(job_id):
            return jsonify(ok=False), 409
        return jsonify(ok=True)

    @app.post("/api/apply/<int:job_id>")
    def apply(job_id: int):
        return decide(job_id, "mark_applied")

    @app.post("/api/decline/<int:job_id>")
    def decline(job_id: int):
        return decide(job_id, "mark_declined")

    @app.get("/cv/<int:job_id>.pdf")
    def cv_pdf(job_id: int):
        job = Store(db_path).get(job_id)
        if job is None:
            abort(404)
        cv = _read_json(cv_path)
        if cv is None:
            return Response("cv.json bulunamadı. cv.ornek.json dosyasını cv.json "
                            "olarak kopyalayıp düzenleyin.", status=500,
                            mimetype="text/plain")
        pdf = render_pdf(tailor(cv, job))
        name = safe_filename(job.get("company"), job.get("title"))
        return Response(pdf, mimetype="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=8770)
