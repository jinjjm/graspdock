#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if curl --noproxy 127.0.0.1 -fsS --max-time 2 http://127.0.0.1:8768/ 2>/dev/null | grep -q '<title>GraspDock'; then
  open http://127.0.0.1:8768/
elif command -v uv >/dev/null; then
  exec uv run --locked graspdock
elif [[ -x .venv/bin/python ]]; then
  exec .venv/bin/python -m graspdock
else
  echo "请先按 README.md 安装 uv 或配置 .venv。"
  exit 1
fi
