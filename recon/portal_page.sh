#!/bin/bash
echo "=== 1. 获取认证页真实地址 ==="
REDIR=$(curl -s --max-time 10 http://connect.rom.miui.com/generate_204 | grep -oE 'http://10\.0\.0\.1:80/eportal/index\.jsp[^"]*' | head -1)
echo "  $REDIR"
echo "$REDIR" > /tmp/portal_url.txt

echo
echo "=== 2. 拉取认证页 ==="
curl -s --max-time 15 -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36" "$REDIR" -o /tmp/portal_index.html
echo "  页面大小: $(wc -c < /tmp/portal_index.html) 字节"

echo
echo "=== 3. 页面内容（前 60 行）==="
sed -n '1,60p' /tmp/portal_index.html

echo
echo "=== 4. 引用的 JS / CSS ==="
grep -oE '(src|href)="[^"]+"' /tmp/portal_index.html | head -20

echo
echo "=== 5. 页面里出现的关键词 ==="
for k in InterFace.do method=login xEncode passwordEncrypt validcode userId queryString service operatorPwd; do
  c=$(grep -c "$k" /tmp/portal_index.html 2>/dev/null)
  echo "  $k : $c"
done
