"""Telegram bildirimi. Hata durumunda asla istisna fırlatmaz; token loglanmaz."""
import logging

import requests

log = logging.getLogger(__name__)


def notify(config: dict, text: str) -> bool:
    tg = config.get("telegram") or {}
    token, chat_id = tg.get("token"), tg.get("chat_id")
    if not token or not chat_id:
        log.warning("Telegram token/chat_id boş; bildirim gönderilmedi.")
        return False
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        resp = requests.post(
            url,
            data={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
            timeout=15)
        if resp.status_code == 200 and resp.json().get("ok"):
            return True
        log.warning("Telegram bildirimi başarısız (HTTP %s).", resp.status_code)
    except Exception as e:
        # İstisna metni URL (token) içerebilir; yalnızca tür adı loglanır.
        log.warning("Telegram bildirimi gönderilemedi (%s).", type(e).__name__)
    return False
