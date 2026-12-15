#!/bin/bash
B="http://10.0.0.1:8080/eportal/interface/index_files"
mkdir -p /tmp/portal_js && cd /tmp/portal_js

for f in "pc/login_bch.js?version=20210512" "js/AuthInterFace.js?version=20210520" "js/security.js"; do
  name=$(echo "$f" | sed 's|/|_|g; s|?.*||')
  curl -s --max-time 20 -A "Mozilla/5.0" "$B/$f" -o "$name"
  echo "下载: $name  ($(wc -c < "$name") 字节)"
done

echo
echo "================ AuthInterFace.js 关键片段 ================"
grep -oE '.{0,120}(InterFace\.do|method=login|passwordEncrypt|userId|queryString|service).{0,200}' js_AuthInterFace.js 2>/dev/null | head -12

echo
echo "================ login_bch.js 关键片段 ================"
grep -oE '.{0,100}(encrypt|password|base64|md5|xEncode|RSA|encodeURIComponent).{0,150}' pc_login_bch.js 2>/dev/null | head -15

echo
echo "================ security.js 关键片段 ================"
grep -oE '.{0,100}(RSA|publicKey|modulus|exponent|encrypt|setPublic).{0,150}' js_security.js 2>/dev/null | head -12

echo
echo "================ 登录接口地址（所有 JS 里搜）================"
grep -ohE '(InterFace\.do[^"'"'"' ]*|/eportal/[A-Za-z0-9_./?=&-]+)' *.js 2>/dev/null | sort -u | head -20

echo
echo "================ 密码加密相关函数名 ================"
grep -ohE 'function [A-Za-z0-9_]*(encrypt|Encrypt|encode|Encode)[A-Za-z0-9_]*' *.js 2>/dev/null | sort -u | head -15
