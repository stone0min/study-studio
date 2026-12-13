#!/bin/zsh
cd "${0:A:h}"
export PATH="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override:/opt/homebrew/bin:/usr/local/bin:$PATH"
STUDY_PYTHON=""
for candidate in "$PWD/.venv/bin/python3" "$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3" "$(command -v python3)"; do
  if [[ -x "$candidate" ]] && "$candidate" -c 'import pypdf' >/dev/null 2>&1; then
    STUDY_PYTHON="$candidate"
    break
  fi
done
if [[ -z "$STUDY_PYTHON" ]]; then
  print 'Python과 pypdf가 필요합니다. README의 설치 방법을 확인해 주세요.'
  read '?Enter를 누르면 닫힙니다. '
  exit 1
fi
if "$STUDY_PYTHON" -c 'import urllib.request,json; r=json.load(urllib.request.urlopen("http://127.0.0.1:8877/api/state",timeout=1)); assert "projects" in r and "config" in r' >/dev/null 2>&1; then
  print 'Study Studio가 이미 실행 중입니다. http://127.0.0.1:8877 을 여세요.'
  read '?Enter를 누르면 이 안내창을 닫습니다. '
  exit 0
fi
print '브라우저에서 http://127.0.0.1:8877 을 여세요.'
print '종료하려면 이 창에서 Ctrl+C를 누르세요.'
"$STUDY_PYTHON" server.py
