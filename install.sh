#!/bin/bash
# 一键安装：把程序装到 /opt/campus-auth，并启用 systemd timer（每 60 秒体检一次）
#
# 用法：
#   sudo ./install.sh
#
# 可用环境变量：
#   PREFIX=/opt/campus-auth                     安装目录
#   CAMPUS_AUTH_CONF=/root/.campus_auth.json    配置文件路径
set -eu

SRC="$(cd "$(dirname "$0")" && pwd)"
PREFIX="${PREFIX:-/opt/campus-auth}"
CONF="${CAMPUS_AUTH_CONF:-/root/.campus_auth.json}"

if [ "$(id -u)" != "0" ]; then
  echo "请用 root 运行：sudo ./install.sh" >&2
  exit 1
fi

echo "==> 安装程序到 $PREFIX"
install -d -m 755 "$PREFIX"
install -m 755 "$SRC/campus_login.py" "$PREFIX/campus_login.py"
install -m 755 "$SRC/campus-net-check.sh" "$PREFIX/campus-net-check.sh"

if [ ! -f "$CONF" ]; then
  echo "==> 没找到配置 $CONF，已写入模板"
  CONF_DIR="$(dirname "$CONF")"
  [ -d "$CONF_DIR" ] || install -d -m 700 "$CONF_DIR"
  install -m 600 "$SRC/config/campus_auth.example.json" "$CONF"
fi
chmod 600 "$CONF" 2>/dev/null || true

if grep -q '你的学号' "$CONF" 2>/dev/null; then
  echo
  echo "!! 请先编辑 $CONF，把 username / password 换成你的校园网账号，再重新运行："
  echo "     sudo nano $CONF"
  echo "     sudo $SRC/install.sh"
  exit 0
fi

echo "==> 安装 systemd 单元"
sed "s|/opt/campus-auth|$PREFIX|g" "$SRC/systemd/campus-auth.service" > /etc/systemd/system/campus-auth.service
chmod 644 /etc/systemd/system/campus-auth.service
install -m 644 "$SRC/systemd/campus-auth.timer" /etc/systemd/system/campus-auth.timer
systemctl daemon-reload
systemctl enable --now campus-auth.timer

echo "==> 立即体检一次"
systemctl start campus-auth.service || true
sleep 2
systemctl --no-pager --lines=0 status campus-auth.timer | head -5 || true
echo "==> 最近日志："
journalctl -u campus-auth.service -n 8 --no-pager || true

echo
echo "安装完成。常用命令："
echo "  systemctl list-timers campus-auth.timer"
echo "  journalctl -u campus-auth.service -n 30 --no-pager"
echo "  $PREFIX/campus_login.py; echo exit=\$?"
