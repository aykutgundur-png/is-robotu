"""SQLite ilan deposu ve 72 saatlik durum yönetimi."""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

COLUMNS = ("id", "title", "company", "location", "description", "url",
           "source", "score", "created_at", "status", "applied_at")


ID_PARAMS = {"jk", "currentJobId", "postKey"}


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    path = parts.path.rstrip("/")
    keep = sorted((k, v) for k, v in parse_qsl(parts.query) if k in ID_PARAMS)
    query = f"?{urlencode(keep)}" if keep else ""
    return f"{parts.scheme.lower()}://{parts.netloc.lower()}{path}{query}"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class Store:
    def __init__(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path))
        self._db.row_factory = sqlite3.Row
        self._db.execute(
            """CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url_key TEXT NOT NULL UNIQUE,
                title TEXT, company TEXT, location TEXT, description TEXT,
                url TEXT, source TEXT, score REAL,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'bekliyor',
                applied_at TEXT
            )""")
        self._db.commit()

    def seen(self, url: str) -> bool:
        row = self._db.execute("SELECT 1 FROM jobs WHERE url_key = ?",
                               (normalize_url(url),)).fetchone()
        return row is not None

    def add(self, job: dict) -> bool:
        created = job.get("created_at") or _now().isoformat()
        cur = self._db.execute(
            """INSERT OR IGNORE INTO jobs (url_key, title, company, location,
               description, url, source, score, created_at, status)
               VALUES (?,?,?,?,?,?,?,?,?,'bekliyor')""",
            (normalize_url(job["url"]), job.get("title", ""), job.get("company", ""),
             job.get("location", ""), job.get("description", ""), job["url"],
             job.get("source", ""), job.get("score", 0.0), created))
        self._db.commit()
        return cur.rowcount == 1

    def get(self, job_id: int):
        row = self._db.execute(f"SELECT {', '.join(COLUMNS)} FROM jobs WHERE id = ?",
                               (job_id,)).fetchone()
        return dict(row) if row else None

    def list(self, status: str) -> list:
        rows = self._db.execute(
            f"SELECT {', '.join(COLUMNS)} FROM jobs WHERE status = ? "
            "ORDER BY created_at DESC, id DESC", (status,)).fetchall()
        return [dict(r) for r in rows]

    def _decide(self, job_id: int, status: str) -> bool:
        """Bekleyen ilani verilen duruma tasir; karar zamani applied_at'e yazilir."""
        cur = self._db.execute(
            "UPDATE jobs SET status = ?, applied_at = ? "
            "WHERE id = ? AND status = 'bekliyor'",
            (status, _now().isoformat(), job_id))
        self._db.commit()
        return cur.rowcount == 1

    def mark_applied(self, job_id: int) -> bool:
        return self._decide(job_id, "basvuruldu")

    def mark_declined(self, job_id: int) -> bool:
        return self._decide(job_id, "basvurmayacagim")

    def expire(self, now: datetime, hours: int = 72) -> int:
        rows = self._db.execute(
            "SELECT id, created_at FROM jobs WHERE status = 'bekliyor'").fetchall()
        limit = hours * 3600
        ids = [r["id"] for r in rows
               if (now - _parse(r["created_at"])).total_seconds() >= limit]
        self._db.executemany(
            "UPDATE jobs SET status = 'basvurulmadi' WHERE id = ?", [(i,) for i in ids])
        self._db.commit()
        return len(ids)
