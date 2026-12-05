#!/bin/bash
# 맥미니에서 iMessage로 지시받는 Claude Code 세션을 tmux 안에서 실행합니다.
# launchd(로그인 시 자동 실행)와 수동 실행 모두 이 스크립트를 사용합니다.
set -u

export PATH="$HOME/.local/bin:$HOME/.bun/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"

CONFIG="$HOME/.claude-imessage/config.sh"
[ -f "$CONFIG" ] && source "$CONFIG"
WORK_DIR="${WORK_DIR:-$HOME/dev/theraum-as-system}"
SESSION="claude-imessage"
PROMPT_FILE="$HOME/.claude-imessage/driving-prompt.txt"

# 이미 실행 중이면 아무것도 하지 않습니다.
if tmux has-session -t "$SESSION" 2>/dev/null; then
  echo "이미 실행 중입니다. 화면 보기: tmux attach -t $SESSION"
  exit 0
fi

cd "$WORK_DIR" || { echo "작업 폴더가 없습니다: $WORK_DIR"; exit 1; }

# caffeinate: Claude가 켜져 있는 동안 맥이 잠들지 않게 합니다.
# Claude가 종료되면 5초 뒤 자동으로 다시 시작합니다.
tmux new-session -d -s "$SESSION" -c "$WORK_DIR" \
  "while true; do caffeinate -is claude --permission-mode auto --channels plugin:imessage@claude-plugins-official --append-system-prompt \"\$(cat '$PROMPT_FILE')\"; echo '5초 뒤 다시 시작합니다...'; sleep 5; done"

echo "시작했습니다. 화면 보기: tmux attach -t $SESSION  (나올 때: Ctrl+b 누른 뒤 d)"
