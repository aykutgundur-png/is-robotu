import requests

from robot import telegram


def test_notify_empty_token_returns_false():
    cfg = {"telegram": {"token": "", "chat_id": ""}}
    assert telegram.notify(cfg, "merhaba") is False


def test_notify_missing_telegram_section_returns_false():
    assert telegram.notify({}, "merhaba") is False


def test_notify_post_raises_returns_false(monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("ağ yok")
    monkeypatch.setattr(telegram.requests, "post", boom)
    cfg = {"telegram": {"token": "SECRET", "chat_id": "1"}}
    assert telegram.notify(cfg, "x") is False


def test_notify_success(monkeypatch):
    calls = {}

    class R:
        status_code = 200
        def json(self):
            return {"ok": True}

    def fake_post(url, data=None, timeout=None):
        calls.update(url=url, data=data, timeout=timeout)
        return R()
    monkeypatch.setattr(telegram.requests, "post", fake_post)
    cfg = {"telegram": {"token": "TOK", "chat_id": "42"}}
    assert telegram.notify(cfg, "selam") is True
    assert calls["url"] == "https://api.telegram.org/botTOK/sendMessage"
    assert calls["data"]["chat_id"] == "42" and calls["timeout"] == 15


def test_notify_error_does_not_log_token(monkeypatch, caplog):
    def boom(url, **k):
        raise requests.ConnectionError(f"failed {url}")
    monkeypatch.setattr(telegram.requests, "post", boom)
    cfg = {"telegram": {"token": "SECRET123", "chat_id": "1"}}
    assert telegram.notify(cfg, "x") is False
    assert "SECRET123" not in caplog.text
