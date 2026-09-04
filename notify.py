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


def _log(msg):
    # Render 등에서 stdout 버퍼링으로 진단 로그가 늦게 뜨는 것을 막기 위해 즉시 flush 한다.
    print(f"[알림] {msg}", flush=True)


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
        body = resp.read().decode("utf-8", "replace")
    _log(f"전송 성공 (chat_id={chat_id}): {body[:200]}")


def _worker(token, chat_ids, text):
    for chat_id in chat_ids:
        try:
            _send_one(token, chat_id, text)
        except urllib.error.HTTPError as e:
            # 텔레그램 API 오류 본문에 원인이 담겨 있다(예: "chat not found",
            # "Unauthorized", "chat_id is empty"). 반드시 함께 남긴다.
            detail = ""
            try:
                detail = e.read().decode("utf-8", "replace")
            except Exception:
                pass
            _log(f"전송 실패 (chat_id={chat_id}): HTTP {e.code} {detail[:300]}")
        except Exception as e:  # 알림 실패가 접수를 막지 않도록 로그만 남긴다
            _log(f"전송 실패 (chat_id={chat_id}): {type(e).__name__}: {e}")


def send_telegram_async(text):
    """텍스트 알림을 백그라운드로 전송한다. 미설정 시 아무것도 하지 않는다."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_ids = _chat_ids()
    if not token or not chat_ids:
        _log("TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID 미설정 — 텔레그램 알림을 건너뜁니다.")
        return
    _log(f"전송 시작 — 대상 {len(chat_ids)}건")
    t = threading.Thread(target=_worker, args=(token, chat_ids, text), daemon=True)
    t.start()
