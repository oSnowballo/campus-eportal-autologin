#!/bin/bash
cd /tmp/portal_js

echo "=== 1. login_bch.js 登录提交逻辑（690-800 行）==="
sed -n '690,800p' pc_login_bch.js

echo
echo "=== 2. 认证页里的 net_access_type / 隐藏输入 ==="
grep -oE '<input[^>]*id="net_access_type"[^>]*>' /tmp/portal_index.html
grep -oE '<select[^>]*id="net_access_type"[^>]*>' /tmp/portal_index.html
grep -oE 'net_access_type[^;]{0,200}' /tmp/portal_index.html | head -5

echo
echo "=== 3. 页面里和 8080 / setUrl 相关的内联配置 ==="
grep -oE '(setUrl|eportalUrl|ePortalUrl)[^;]{0,150}' /tmp/portal_index.html | head -5
grep -oE '10\.0\.0\.1:8080[^"'"'"' ]*' /tmp/portal_index.html | sort -u | head -5

echo
echo "=== 4. getQueryString / getQueryStringByName 实现 ==="
sed -n '1109,1140p' pc_login_bch.js

echo
echo "=== 5. index.html 里的默认 service 值 ==="
grep -oE 'net_access_type[^>]*>.{0,300}' /tmp/portal_index.html | head -3
