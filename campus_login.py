#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
锐捷 ePortal 校园网自动认证脚本（多 Portal 自适应版）

- 凭据从 JSON 配置读取：默认 /root/.campus_auth.json（建议 chmod 600），
  可用环境变量 CAMPUS_AUTH_CONF 指定其他路径
- 自动从认证劫持页解析 Portal 地址，支持不同网段 / 端口的 Portal，
  解析不出来时退回配置里的 portal_bases（默认留空，需自行配置）
- 只依赖 Python 3 标准库，不下载任何第三方包
- 退出码：0=成功或已在线，1=登录失败，2=探测异常

配置示例见 config/campus_auth.example.json：
    {"username": "学号或手机号", "password": "校园网密码"}

可选配置项：
    "probe_url":    联网探测地址，默认 http://connect.rom.miui.com/generate_204
    "portal_bases": 兜底 Portal 基地址列表，如 ["http://10.0.0.1:8080/eportal"]

环境变量：CAMPUS_AUTH_CONF（配置路径）、CAMPUS_PROBE_URL（探测地址）。
"""
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from urllib.parse import urlparse

DEFAULT_CONF = "/root/.campus_auth.json"
DEFAULT_PROBE = "http://connect.rom.miui.com/generate_204"
# 兜底 Portal 基地址：默认留空，优先靠劫持页自动解析；
# 如果学校有多个固定门户，在配置 JSON 里用 portal_bases 填上即可。
FALLBACK_BASES = []
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def _safe_stdout():
    """终端编码不是 UTF-8 时（如 Windows 的 GBK 控制台），避免 emoji 导致崩溃。"""
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:  # noqa: BLE001
        pass


def http_request(url, data=None, timeout=8, referer=None):
    headers = {"User-Agent": UA}
    if referer:
        headers["Referer"] = referer
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:  # noqa: BLE001
        return None, str(e).encode()


def enc2(value):
    """URL 编码两次：ePortal 的 InterFace.do 会对参数再解一次码。"""
    return urllib.parse.quote(urllib.parse.quote(value, safe=""), safe="")


def decode(raw):
    for enc in ("utf-8", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def get_portal_redirect(probe_url):
    code, body = http_request(probe_url)
    if code is None:
        return None, "网络探测失败: " + decode(body)[:120]
    if code == 204:
        return None, "ALREADY_ONLINE"
    text = decode(body)
    try:
        with open("/tmp/portal_page.html", "w", encoding="utf-8") as f:
            f.write(text)
    except Exception:  # noqa: BLE001
        pass
    # 1) location.href = "..." 或 '...'
    m = re.search(r"""location\.href\s*=\s*["']([^"']+)["']""", text)
    if m:
        return m.group(1), None
    # 2) 页面里任意 eportal 链接
    m = re.search(r'(https?://[^\s"\'<>]+eportal[^\s"\'<>]*)', text, re.I)
    if m:
        return m.group(1), None
    # 3) 页面里任意 http 链接（取第一个）
    m = re.search(r'(https?://[^\s"\'<>]+)', text)
    if m:
        return m.group(1), None
    return None, "HTTP %s 未发现 Portal 跳转" % code


def portal_base_from(redirect_url):
    """从重定向 URL 推导 /eportal 基地址，如 http://10.0.0.1:80/eportal"""
    u = urlparse(redirect_url)
    path = u.path or "/"
    idx = path.lower().find("/eportal")
    base_path = path[:idx + len("/eportal")] if idx >= 0 else "/eportal"
    netloc = u.netloc
    scheme = u.scheme or "http"
    return "%s://%s%s" % (scheme, netloc, base_path)


def get_default_service(base, query_string):
    url = (base + "/InterFace.do?method=getServices&queryString="
           + urllib.parse.quote(query_string, safe=""))
    code, body = http_request(url)
    if code != 200:
        return "互联网"
    try:
        data = json.loads(decode(body))
        services = json.loads(data.get("services") or "[]")
        for svc in services:
            if str(svc.get("serviceDefault", "")).lower() == "true":
                return svc.get("serviceName") or "互联网"
        if services:
            return services[0].get("serviceName") or "互联网"
    except Exception:  # noqa: BLE001
        pass
    return "互联网"


def load_conf():
    path = os.environ.get("CAMPUS_AUTH_CONF") or DEFAULT_CONF
    try:
        with open(path, "r", encoding="utf-8") as f:
            conf = json.load(f)
    except FileNotFoundError:
        print("找不到配置文件 %s（参考 config/campus_auth.example.json）" % path)
        return None
    except Exception as e:  # noqa: BLE001
        print("读取配置文件 %s 失败: %s" % (path, e))
        return None
    if not conf.get("username") or not conf.get("password"):
        print("配置文件 %s 缺少 username 或 password" % path)
        return None
    return conf


def do_login():
    conf = load_conf()
    if conf is None:
        return 2
    username = conf["username"]
    password = conf["password"]
    probe_url = (os.environ.get("CAMPUS_PROBE_URL")
                 or conf.get("probe_url")
                 or DEFAULT_PROBE)

    redirect, err = get_portal_redirect(probe_url)
    if err == "ALREADY_ONLINE":
        print("已在线（无需认证）")
        return 0
    if not redirect:
        print("无法获取认证地址: %s" % err)
        return 2

    query_string = redirect.split("?", 1)[1] if "?" in redirect else ""
    if "portal_bases" in conf:
        extra_bases = list(conf.get("portal_bases") or [])
    else:
        extra_bases = FALLBACK_BASES
    bases = [portal_base_from(redirect)] + extra_bases
    seen = []
    for b in bases:
        if b not in seen:
            seen.append(b)

    for base in seen:
        service = get_default_service(base, query_string)
        print("  尝试 Portal: %s  服务: %s" % (base, service))
        body = "&".join([
            "userId=" + enc2(username),
            "password=" + enc2(password),
            "service=" + enc2(service),
            "queryString=" + enc2(query_string),
            "operatorPwd=",
            "operatorUserId=",
            "validcode=",
            "passwordEncrypt=" + enc2("false"),
        ]).encode("utf-8")

        url = base + "/InterFace.do?method=login"
        code, raw = http_request(url, data=body, timeout=12, referer=redirect)
        if code is None:
            print("    请求失败: %s" % decode(raw)[:120])
            continue

        resp = decode(raw)
        try:
            data = json.loads(resp)
            ok = str(data.get("result", "")).lower() == "success"
            msg = data.get("message", "")
        except Exception:  # noqa: BLE001
            ok = '"result":"success"' in resp.replace(" ", "")
            msg = resp[:200]

        if ok:
            print("✅ 认证成功（%s）%s" % (base, ("：" + str(msg)) if msg else ""))
            return 0
        print("    返回: %s" % str(msg)[:150])

    print("❌ 所有 Portal 尝试均失败")
    return 1


if __name__ == "__main__":
    _safe_stdout()
    sys.exit(do_login())
