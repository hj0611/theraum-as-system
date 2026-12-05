"""푸시된 커밋을 노션 'Claude 도서관 > 작업 일지'에 1건으로 기록합니다.
NOTION_TOKEN 시크릿이 없으면 아무것도 하지 않고 종료합니다."""
import json, os, urllib.request

DATA_SOURCE_ID = "42d78294-5c34-81e6-8681-000b6badb09a"
token = os.environ.get("NOTION_TOKEN", "")
if not token:
    print("NOTION_TOKEN 시크릿이 없어 기록을 건너뜁니다.")
    raise SystemExit(0)

event = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8"))
commits = event.get("commits") or []
if not commits:
    print("새 커밋이 없어 건너뜁니다.")
    raise SystemExit(0)

branch = event.get("ref", "").removeprefix("refs/heads/")
first_lines = [c["message"].splitlines()[0] for c in commits]
title = first_lines[-1] if len(commits) == 1 else f"{first_lines[-1]} 외 {len(commits) - 1}건"
body = "\n".join(f"- {line}" for line in first_lines)
body = f"[{branch}] 커밋 {len(commits)}건\n{body}"[:1900]
date = commits[-1]["timestamp"][:10]
link = event.get("compare") or commits[-1]["url"]

def text(s):
    return [{"type": "text", "text": {"content": s}}]

payload = {
    "parent": {"type": "data_source_id", "data_source_id": DATA_SOURCE_ID},
    "properties": {
        "제목": {"title": text(f"[커밋] {title}"[:200])},
        "날짜": {"date": {"start": date}},
        "작성 AI": {"select": {"name": "GitHub 자동"}},
        "프로젝트": {"select": {"name": os.environ.get("NOTION_PROJECT", "AS 시스템")}},
        "분류": {"select": {"name": "개발"}},
        "상태": {"select": {"name": "완료"}},
        "한 일": {"rich_text": text(body)},
        "링크": {"url": link},
    },
}
req = urllib.request.Request(
    "https://api.notion.com/v1/pages",
    data=json.dumps(payload).encode(),
    headers={
        "Authorization": f"Bearer {token}",
        "Notion-Version": "2025-09-03",
        "Content-Type": "application/json",
    },
    method="POST",
)
with urllib.request.urlopen(req) as r:
    print("노션 기록 완료:", json.load(r).get("url"))
