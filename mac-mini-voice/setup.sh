#!/bin/bash
# =====================================================================
#  맥미니 "운전 중 Claude 개발 지시" 1회 설정 스크립트
#  - iMessage 채널(공식 플러그인)로 Claude Code에 지시
#  - 노션 연결(브레인스토밍 결과 전달용)
#  - Auto 권한 모드, 로그인 시 자동 실행, 잠자기 방지 (모든 설정은 터미널 앱에서 실행)
#  실행: bash setup.sh
# =====================================================================
set -u

say()  { printf "\n\033[1;34m▶ %s\033[0m\n" "$1"; }
ok()   { printf "  \033[1;32m✓ %s\033[0m\n" "$1"; }
warn() { printf "  \033[1;33m! %s\033[0m\n" "$1"; }

HERE="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$HOME/.claude-imessage"
WORK_DIR_DEFAULT="$HOME/dev/theraum-as-system"
REPO_URL="https://github.com/hj0611/theraum-as-system.git"

export PATH="$HOME/.local/bin:$HOME/.bun/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

# ---------------------------------------------------------------------
say "1/7 Homebrew 확인"
if ! command -v brew >/dev/null 2>&1; then
  warn "Homebrew가 없어 설치합니다. 맥 로그인 비밀번호를 물으면 입력해 주세요."
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  eval "$(/opt/homebrew/bin/brew shellenv)"
fi
ok "Homebrew 준비 완료"

# ---------------------------------------------------------------------
say "2/7 필요한 프로그램 설치 (tmux, Bun, Claude Code)"
command -v tmux >/dev/null 2>&1 || brew install tmux
ok "tmux"
if ! command -v bun >/dev/null 2>&1; then
  curl -fsSL https://bun.sh/install | bash
  export PATH="$HOME/.bun/bin:$PATH"
fi
ok "Bun $(bun --version)"
if ! command -v claude >/dev/null 2>&1; then
  curl -fsSL https://claude.ai/install.sh | bash
  export PATH="$HOME/.local/bin:$PATH"
fi
ok "Claude Code $(claude --version 2>/dev/null | head -1)"

# ---------------------------------------------------------------------
say "3/7 작업 폴더 준비"
WORK_DIR="$WORK_DIR_DEFAULT"
if [ ! -d "$WORK_DIR/.git" ]; then
  mkdir -p "$(dirname "$WORK_DIR")"
  if git clone "$REPO_URL" "$WORK_DIR"; then
    ok "저장소를 내려받았습니다: $WORK_DIR"
  else
    warn "저장소를 내려받지 못했습니다. GitHub 로그인이 필요합니다."
    warn "  brew install gh && gh auth login  을 실행한 뒤 setup.sh를 다시 실행해 주세요."
    exit 1
  fi
else
  ok "기존 폴더 사용: $WORK_DIR"
fi
mkdir -p "$APP_DIR"
echo "WORK_DIR=\"$WORK_DIR\"" > "$APP_DIR/config.sh"
cp "$HERE/start-claude-imessage.sh" "$APP_DIR/start.sh"
cp "$HERE/driving-prompt.txt" "$APP_DIR/driving-prompt.txt"
chmod +x "$APP_DIR/start.sh"
ok "설정 파일 저장: $APP_DIR"

# ---------------------------------------------------------------------
say "4/7 Claude 로그인"
warn "로그인은 7단계에서 Claude 화면이 열릴 때 함께 진행합니다."

# ---------------------------------------------------------------------
say "5/7 Auto 권한 모드 + iMessage 플러그인 + 노션 연결"
SETTINGS="$HOME/.claude/settings.json"
mkdir -p "$HOME/.claude"
[ -f "$SETTINGS" ] || echo '{}' > "$SETTINGS"
cp "$SETTINGS" "$SETTINGS.bak.$(date +%Y%m%d%H%M%S)"
bun -e '
const f = process.argv[1];
const s = JSON.parse(await Bun.file(f).text() || "{}");
s.permissions = s.permissions || {};
s.permissions.defaultMode = "auto";
await Bun.write(f, JSON.stringify(s, null, 2) + "\n");
' "$SETTINGS"
ok "기본 권한 모드: auto (기존 설정은 .bak 파일로 백업)"

claude plugin marketplace add anthropics/claude-plugins-official >/dev/null 2>&1 || true
if claude plugin install imessage@claude-plugins-official --scope user; then
  ok "iMessage 플러그인 설치"
else
  warn "플러그인 설치 실패. 아래 7단계의 '수동 확인'에서 /plugin 으로 설치해 주세요."
fi

if claude mcp list 2>/dev/null | grep -qi notion; then
  ok "노션 이미 연결됨"
else
  claude mcp add --transport http --scope user notion https://mcp.notion.com/mcp \
    && ok "노션 추가 (로그인은 7단계에서 1회)" || warn "노션 추가 실패"
fi

# ---------------------------------------------------------------------
say "6/7 맥 잠자기 방지 + 로그인 시 자동 실행"
warn "맥 로그인 비밀번호를 물으면 입력해 주세요 (전원 연결 시 잠자기 끔)."
sudo pmset -c sleep 0 disksleep 0 && ok "잠자기 끔 (화면 끄기는 그대로 허용)"

# 로그인 시 '터미널' 앱에서 자동 실행합니다.
# (launchd로 직접 띄우면 '전체 디스크 접근 권한'을 터미널이 아닌 bash에 줘야 해서 보안상 이 방식을 씁니다.)
LAUNCHER="$APP_DIR/Claude-iMessage-시작.command"
cat > "$LAUNCHER" <<'CMDEOF'
#!/bin/bash
bash "$HOME/.claude-imessage/start.sh"
CMDEOF
chmod +x "$LAUNCHER"
osascript -e "tell application \"System Events\" to delete (every login item whose name is \"Claude-iMessage-시작.command\")" >/dev/null 2>&1 || true
if osascript -e "tell application \"System Events\" to make login item at end with properties {path:\"$LAUNCHER\", hidden:true}" >/dev/null 2>&1; then
  ok "로그인 시 자동 실행 등록 (Claude가 꺼지면 5초 뒤 자동 재시작)"
else
  warn "자동 실행 등록 실패: 시스템 설정 > 일반 > 로그인 항목 에서 $LAUNCHER 를 추가해 주세요."
fi
warn "정전·재부팅 후에도 켜지려면: 시스템 설정 > 사용자 및 그룹 > 자동 로그인 을 켜 두세요."

# ---------------------------------------------------------------------
say "7/7 수동 확인 (최초 1회, 약 5분) — 아래 안내를 따라 주세요"
cat <<GUIDE

  지금 Claude 화면이 열립니다. 다음을 순서대로 해 주세요.

  ⓪ 로그인 화면이 나오면 → Claude 계정(claude.ai)으로 로그인
  ① "이 폴더를 신뢰하시겠습니까?" 가 나오면 → Yes 선택 후 Enter
  ② 입력창에  /mcp  입력 → notion 선택 → Authenticate → 브라우저에서 노션 허용
  ③ 아이폰에서 "나에게" iMessage 보내기:  테스트
     - 맥에 "전체 디스크 접근" 허용 창이 뜨면 → 허용
       (안 뜨면: 시스템 설정 > 개인정보 보호 및 보안 > 전체 디스크 접근 권한 > '터미널' 켜기)
     - "터미널이 '메시지'를 제어하려고 합니다" 창이 뜨면 → 확인
  ④ 아이폰에 Claude 답장이 오면 성공입니다.
  ⑤ 화면에서 나오기: Ctrl+b 를 누른 뒤 d  (Claude는 계속 실행됩니다)

  Enter를 누르면 시작합니다.
GUIDE
read -r _
bash "$APP_DIR/start.sh"
tmux attach -t claude-imessage

say "설정 완료! 이제 아이폰 Siri로 '나에게 메시지 보내기'로 지시하시면 됩니다."
