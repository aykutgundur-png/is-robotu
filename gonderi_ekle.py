"""LinkedIn gönderi taramasının sonuçlarını İş Robotu'na ekler ve Telegram'a özet gönderir.

Zamanlanmış Claude görevi çağırır:
    python gonderi_ekle.py data/gonderiler.json
    python gonderi_ekle.py --hata "LinkedIn oturumu kapalı"      (tarama yapılamadıysa)
Dosya biçimi: gönderi listesi [{name, profile, days, emails, text}, ...]
ya da sorgu başına [{"query": "...", "posts": [...]}, ...].
"""
import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from robot.posts import format_posts_message, import_posts  # noqa: E402
from robot.store import Store  # noqa: E402
from robot.telegram import notify  # noqa: E402


def read_posts(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    posts = []
    for item in data:
        if isinstance(item, dict) and "posts" in item:
            posts.extend(item["posts"])
        else:
            posts.append(item)
    return posts


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dosya", nargs="?")
    ap.add_argument("--hata", action="append", default=[])
    args = ap.parse_args(argv)

    data = ROOT / "data"
    data.mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, force=True,
                        format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(data / "gonderi.log", "a", "utf-8")])
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    cv = json.loads((ROOT / "cv.json").read_text(encoding="utf-8"))
    errors = [f"linkedin gönderi: {h}" for h in args.hata]
    summary = {"new": 0, "skipped": 0, "top": []}
    try:
        if args.dosya:
            posts = read_posts(Path(args.dosya))
            summary = import_posts(posts, config, cv, Store(data / "jobs.db"),
                                   datetime.now(timezone.utc))
            logging.info("Gönderi aktarımı: okunan=%d yeni=%d atlanan=%d",
                         len(posts), summary["new"], summary["skipped"])
    except Exception as e:  # dosya bozuksa da bildirim gitsin
        logging.exception("Gönderi aktarımı hata verdi")
        errors.append(f"linkedin gönderi: aktarım hatası ({type(e).__name__})")
    message = format_posts_message(summary, config.get("panel_url", ""), errors)
    notify(config, message)
    print(message)
    return 1 if errors and not summary["new"] else 0


if __name__ == "__main__":
    sys.exit(main())
