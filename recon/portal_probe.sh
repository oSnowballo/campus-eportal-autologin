#!/bin/bash
echo "=== 1. HTTP 请求被劫持到哪（看 Location 头）==="
curl -si --max-time 10 http://connect.rom.miui.com/generate_204 2>&1 | head -20
echo
echo "=== 2. 访问百度看跳转 ==="
curl -si --max-time 10 -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64)" http://www.baidu.com 2>&1 | head -15
echo
echo "=== 3. 网关 80 端口 ==="
curl -si --max-time 10 http://10.0.0.254/ 2>&1 | head -20
echo
echo "=== 4. 认证页关键词探测 ==="
PAGE=$(curl -s --max-time 10 -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64)" http://connect.rom.miui.com/generate_204 2>/dev/null)
echo "页面长度: ${#PAGE}"
echo "$PAGE" | grep -ioE 'srun|eportal|drcom|城市热点|深澜|锐捷|ruijie|h3c|huawei|华为|portal|userid|username|login' | sort | uniq -c | sort -rn | head -10
echo
echo "=== 5. 页面里的 URL / 脚本 ==="
echo "$PAGE" | grep -ioE '(https?://[^"'"'"' <>]+|/[a-zA-Z0-9_./-]+\.(js|htm|html|json))' | head -15
echo
echo "=== 6. 页面标题 ==="
echo "$PAGE" | grep -ioE '<title>[^<]*</title>' | head -3
