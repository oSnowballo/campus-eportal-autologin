#!/bin/bash
# 联网体检：204 直接退出；否则调用 campus_login.py 尝试校园网认证
# 退出码：0=已在线或认证成功，1=认证失败，2=探测异常
set -u

DIR="$(cd "$(dirname "$0")" && pwd)"
PY="${CAMPUS_PYTHON:-$(command -v python3 || echo /usr/bin/python3)}"
PROBE="${CAMPUS_PROBE_URL:-http://connect.rom.miui.com/generate_204}"

code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 6 "$PROBE" 2>/dev/null)
if [ "$code" = "204" ]; then
  exit 0
fi

echo "[$(date '+%F %T')] 网络不可用(HTTP=$code)，尝试校园网认证"
"$PY" "$DIR/campus_login.py"
ret=$?
if [ $ret -ne 0 ]; then
  echo "[$(date '+%F %T')] 认证失败，退出码 $ret"
fi
exit $ret
