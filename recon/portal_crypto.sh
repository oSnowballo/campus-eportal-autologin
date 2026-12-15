#!/bin/bash
cd /tmp/portal_js

echo "=== 1. encryptedPassword 函数完整实现 ==="
grep -n "function encryptedPassword" pc_login_bch.js
start=$(grep -n "function encryptedPassword" pc_login_bch.js | head -1 | cut -d: -f1)
if [ -n "$start" ]; then
  sed -n "${start},$((start+25))p" pc_login_bch.js
fi

echo
echo "=== 2. RSA 公钥相关（指数/模数/encrypt 调用）==="
grep -nE "RSAUtils\.(encrypt|setPublic)|exponent|modulus|setPublic|publicKey" pc_login_bch.js | head -12
echo "  --- 长十六进制串（模数候选）---"
grep -oE '[0-9a-f]{150,}' pc_login_bch.js | head -3

echo
echo "=== 3. getQueryString / macString / ePortalUrl / service ==="
grep -nE "function getQueryString|macString|ePortalUrl|service *=|service=" pc_login_bch.js | head -15

echo
echo "=== 4. 认证页里隐藏字段 & 内联配置 ==="
grep -oE '<input[^>]*id="(passwordEncrypt|service|queryString|userId|pwd)"[^>]*>' /tmp/portal_index.html | head -10
grep -oE 'ePortalUrl[^;]{0,120}' /tmp/portal_index.html | head -5
grep -oE 'service[^;]{0,80}' /tmp/portal_index.html | head -8

echo
echo "=== 5. 页面里的内联 script 片段（含配置）==="
sed -n '/<script/,/<\/script>/p' /tmp/portal_index.html | grep -vE 'src=' | head -40
