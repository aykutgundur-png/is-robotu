"""Giriş noktası: tek tarama çalıştırır (Görev Zamanlayıcı günde 4 kez çağırır)."""
import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from robot.scan import format_message, run_scan  # noqa: E402
from robot.store import Store  # noqa: E402
from robot.telegram import notify  # noqa: E402


def load_json(name: str, example: str):
    path = ROOT / name
    if not path.exists():
        print(f"{name} bulunamadı. {example} dosyasını {name} olarak kopyalayıp düzenleyin.")
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    config = load_json("config.json", "config.ornek.json")
    cv = load_json("cv.json", "cv.ornek.json")
    if config is None or cv is None:
        return 1
    data = ROOT / "data"
    data.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(data / "tarama.log", mode="a", encoding="utf-8")])
    store = Store(data / "jobs.db")
    summary = run_scan(config, cv, store)
    message = format_message(summary, config.get("panel_url", ""))
    logging.info("Tarama bitti: yeni=%s taşınan=%s hata=%s",
                 summary["new"], summary["expired"], len(summary["errors"]))
    notify(config, message)
    try:
        print(message)
    except UnicodeEncodeError:
        print(message.encode("ascii", "replace").decode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
