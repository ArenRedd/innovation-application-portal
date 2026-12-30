"""Interactive Telegram Bot polling runner for AIIC IVP testing reviews.

No ngrok or public URL required — run alongside uvicorn during testing:
    .venv/bin/python scripts/telegram_bot.py

Required env vars in .env:
    TELEGRAM_BOT_TOKEN=...
    TELEGRAM_CHAT_ID=...
"""
from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import settings
from app.database import SessionLocal, init_db
from app.services.notifications import handle_telegram_callback

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("aiic.telegram_bot")


def main() -> None:
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        raise SystemExit(
            "Error: Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env first.\n"
            "Tip: Create a bot with @BotFather, send it /start, then read your chat ID via getUpdates."
        )

    init_db()
    api_base = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    offset = 0
    logger.info("AIIC IVP Telegram polling bot started (authorized chat_id=%s)", settings.telegram_chat_id)

    with httpx.Client(timeout=35) as client:
        while True:
            try:
                resp = client.get(
                    f"{api_base}/getUpdates",
                    params={"offset": offset, "timeout": 25},
                )
                resp.raise_for_status()
                updates = resp.json().get("result", [])
                for upd in updates:
                    offset = upd["update_id"] + 1
                    cq = upd.get("callback_query")
                    if not cq:
                        continue
                    msg = cq.get("message") or {}
                    chat_id = str((msg.get("chat") or {}).get("id", ""))
                    cb_data = cq.get("data", "")
                    cb_id = cq["id"]

                    db = SessionLocal()
                    try:
                        result = handle_telegram_callback(db, chat_id=chat_id, callback_data=cb_data)
                    finally:
                        db.close()

                    client.post(
                        f"{api_base}/answerCallbackQuery",
                        json={"callback_query_id": cb_id, "text": result["toast"], "show_alert": not result["ok"]},
                    )
                    if result.get("status_line") and msg.get("message_id"):
                        edit_payload = {
                            "chat_id": chat_id,
                            "message_id": msg["message_id"],
                            "text": (msg.get("text") or "") + result["status_line"],
                        }
                        if result.get("clear_buttons"):
                            edit_payload["reply_markup"] = {"inline_keyboard": []}
                        client.post(f"{api_base}/editMessageText", json=edit_payload)
            except Exception as exc:
                logger.warning("Polling error: %s", exc)
                time.sleep(3)


if __name__ == "__main__":
    main()
