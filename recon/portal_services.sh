#!/bin/bash
# 1) 页面转 UTF-8 后找 service 选择器
iconv -f GBK -t UTF-8 /tmp/portal_index.html > /tmp/portal_utf8.html 2>/dev/null || cp /tmp/portal_index.html /tmp/portal_utf8.html

echo "=== 1. 页面里的 select / net_access_type / 服务相关 ==="
grep -nE 'net_access_type|selectDisname|<select|<option|service' /tmp/portal_utf8.html | head -20

echo
echo "=== 2. 页面中的服务名称候选（option value/text）==="
grep -oE '<option[^>]*>[^<]*</option>' /tmp/portal_utf8.html | head -10
grep -oE 'net_access_type[^>]{0,200}' /tmp/portal_utf8.html | head -5

echo
echo "=== 3. 调用 getServices 接口 ==="
QS=$(cat /tmp/portal_url.txt | sed 's/.*?//')
echo "  queryString: $QS"
echo "--- POST 方式 ---"
curl -s --max-time 10 -X POST \
  "http://10.0.0.1:80/eportal/InterFace.do?method=getServices&queryString=$(python3 -c "import urllib.parse,sys;print(urllib.parse.quote(sys.argv[1],safe=''))" "$QS")" \
  -H "Content-Type: application/x-www-form-urlencoded; charset=UTF-8" \
  -H "User-Agent: Mozilla/5.0" -H "Referer: http://10.0.0.1:80/eportal/index.jsp?$QS"
echo
echo "--- GET 方式 ---"
curl -s --max-time 10 \
  "http://10.0.0.1:80/eportal/InterFace.do?method=getServices&queryString=$(python3 -c "import urllib.parse,sys;print(urllib.parse.quote(sys.argv[1],safe=''))" "$QS")" \
  -H "User-Agent: Mozilla/5.0" -H "Referer: http://10.0.0.1:80/eportal/index.jsp?$QS"
echo
