"""Giriş noktası: tek tarama çalıştırır (Görev Zamanlayıcı günde 4 kez çağırır)."""
import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from robot.scan import format_message, is_sample_cv, run_scan  # noqa: E402
from robot.store import Store  # noqa: E402
from robot.telegram import notify  # noqa: E402


def load_json(name: str, example: str):
    path = ROOT / name
    if not path.exists():
        logging.error("%s bulunamadı. %s dosyasını %s olarak kopyalayıp düzenleyin.",
                      name, example, name)
        print(f"{name} bulunamadı. {example} dosyasını {name} olarak kopyalayıp düzenleyin.")
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    data = ROOT / "data"
    data.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, force=True, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(data / "tarama.log", mode="a", encoding="utf-8")])
    config = None
    try:
        config = load_json("config.json", "config.ornek.json")
        cv = load_json("cv.json", "cv.ornek.json")
        if config is None or cv is None:
            return 1
        store = Store(data / "jobs.db")
        summary = run_scan(config, cv, store)
        sample_path = ROOT / "cv.ornek.json"
        sample = json.loads(sample_path.read_text(encoding="utf-8")) if sample_path.exists() else None
        summary["sample_cv"] = is_sample_cv(cv, sample)
        message = format_message(summary, config.get("panel_url", ""))
        logging.info("Tarama bitti: yeni=%s taşınan=%s hata=%s",
                     summary["new"], summary["expired"], len(summary["errors"]))
        notify(config, message)
        try:
            print(message)
        except UnicodeEncodeError:
            print(message.encode("ascii", "replace").decode())
        return 0
    except Exception as e:
        logging.exception("Tarama başarısız")
        if isinstance(config, dict):
            try:
                notify(config, f"⚠️ İş Robotu taraması hata verdi: {type(e).__name__}: "
                               f"{_short(e, config)}")
            except Exception:
                logging.exception("Hata bildirimi gönderilemedi")
        return 1


def _short(e: Exception, config: dict) -> str:
    msg = str(e)
    for secret in ((config.get("telegram") or {}).get("token"), config.get("linkedin_cookie")):
        if secret:
            msg = msg.replace(secret, "***")
    return msg[:200]


if __name__ == "__main__":
    sys.exit(main())
