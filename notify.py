"""
텔레그램 알림 어댑터 — 별도 pip 패키지 없이 표준 라이브러리(urllib)만으로 동작.

신규 AS 접수가 들어오면 담당자(헤드관리자)에게 텔레그램으로 즉시 알린다.
알림 전송은 고객에게 돌아가는 접수 응답을 지연시키지 않도록 백그라운드 스레드에서
처리하며, 어떤 이유로든 전송이 실패해도 접수 자체에는 영향을 주지 않는다
(모든 예외를 잡아 로그만 남긴다).

환경변수
  TELEGRAM_BOT_TOKEN : @BotFather 로 발급받은 봇 토큰
  TELEGRAM_CHAT_ID   : 알림을 받을 채팅 ID. 쉼표로 여러 개 지정 가능
                       (그룹방 ID 1개 또는 개인 채팅 ID 여러 개)

두 값 중 하나라도 비어 있으면 알림 기능은 조용히 비활성화된다
(로컬 개발 및 미설정 배포에서도 접수는 정상 동작).
"""
import os
import json
import threading
import urllib.request
import urllib.error

_API = "https://api.telegram.org/bot{token}/sendMessage"
_TIMEOUT = 5  # 초


def _chat_ids():
    raw = os.environ.get("TELEGRAM_CHAT_ID", "")
    return [c.strip() for c in raw.split(",") if c.strip()]


def _send_one(token, chat_id, text):
    payload = json.dumps({
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": True,
    }).encode("utf-8")
    req = urllib.request.Request(
        _API.format(token=token),
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
        resp.read()


def _worker(token, chat_ids, text):
    for chat_id in chat_ids:
        try:
            _send_one(token, chat_id, text)
        except Exception as e:  # 알림 실패가 접수를 막지 않도록 로그만 남긴다
            print(f"[알림] 텔레그램 전송 실패 (chat_id={chat_id}): {e}")


def send_telegram_async(text):
    """텍스트 알림을 백그라운드로 전송한다. 미설정 시 아무것도 하지 않는다."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_ids = _chat_ids()
    if not token or not chat_ids:
        print("[알림] TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID 미설정 — 텔레그램 알림을 건너뜁니다.")
        return
    t = threading.Thread(target=_worker, args=(token, chat_ids, text), daemon=True)
    t.start()
