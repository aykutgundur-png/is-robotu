import json
import logging

import tara


def test_crash_is_logged_and_notified(tmp_path, monkeypatch):
    (tmp_path / "config.json").write_text(json.dumps(
        {"telegram": {"token": "SECRET123", "chat_id": "1"}}), encoding="utf-8")
    (tmp_path / "cv.json").write_text("{}", encoding="utf-8")
    sent = []
    monkeypatch.setattr(tara, "ROOT", tmp_path)
    monkeypatch.setattr(tara, "notify", lambda c, m: sent.append(m))

    def boom(*a, **k):
        raise RuntimeError("kötü SECRET123")
    monkeypatch.setattr(tara, "run_scan", boom)
    try:
        assert tara.main() == 1
    finally:
        for h in list(logging.getLogger().handlers):
            if getattr(h, "baseFilename", "").endswith("tarama.log"):
                logging.getLogger().removeHandler(h)
                h.close()
    assert len(sent) == 1 and "RuntimeError" in sent[0] and "SECRET123" not in sent[0]
    assert "RuntimeError" in (tmp_path / "data" / "tarama.log").read_text(encoding="utf-8")
