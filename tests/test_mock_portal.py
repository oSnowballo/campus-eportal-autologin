#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地 Mock ePortal 测试：不需要真实校园网。

启动一个 127.0.0.1 的假门户，模拟「劫持页 → getServices → login」全流程，
验证 campus_login.py 的四种情况：已在线 / 登录成功（并校验二次 URL 编码）/
密码错误 / 配置缺失。

用法：
    python3 tests/test_mock_portal.py
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
LOGIN_SCRIPT = os.path.join(os.path.dirname(HERE), "campus_login.py")

USERNAME = "20260001"
PASSWORD = "p@ss word&x=1+2=3"
QUERY = ("wlanuserip=192.168.1.2&wlanacname=AC&ssid=test-wifi"
         "&wlanacip=192.168.0.1&mac=AA-BB-CC-DD-EE-FF")


class MockState:
    def __init__(self):
        self.online = False
        self.password = PASSWORD
        self.login_requests = []
        self.service_requests = 0
        self.port = None
        self.lock = threading.Lock()


class MockPortal(BaseHTTPRequestHandler):
    state = None

    def log_message(self, *args):  # 静默
        pass

    def _send(self, code, body=b"", ctype="text/html; charset=utf-8", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query, keep_blank_values=True)
        if u.path == "/generate_204":
            if self.state.online:
                self._send(204)
            else:
                url = "http://127.0.0.1:%d/eportal/index.jsp?%s" % (self.state.port, QUERY)
                html = ('<html><head><script>location.href = "%s";</script></head>'
                        '<body>校园网认证</body></html>' % url)
                self._send(200, html.encode("utf-8"))
            return
        if u.path == "/eportal/InterFace.do" and q.get("method", [""])[0] == "getServices":
            self.state.service_requests += 1
            services = [
                {"serviceName": "校内", "serviceDefault": "false"},
                {"serviceName": "互联网", "serviceDefault": "true"},
            ]
            self._json(200, {"services": json.dumps(services, ensure_ascii=False)})
            return
        self._send(404, b"not found")

    def do_POST(self):
        u = urlparse(self.path)
        q = parse_qs(u.query, keep_blank_values=True)
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        if u.path == "/eportal/InterFace.do" and q.get("method", [""])[0] == "login":
            form = parse_qs(raw, keep_blank_values=True)
            # 门户自己会解一次 URL 编码；脚本里编码了两次，所以这里再解一次
            fields = {k: unquote(v[0]) for k, v in form.items()}
            with self.state.lock:
                self.state.login_requests.append(fields)
            if fields.get("password") == self.state.password:
                self._json(200, {"result": "success", "message": "登录成功"})
            else:
                self._json(200, {"result": "fail", "message": "密码错误"})
            return
        self._send(404, b"not found")


class MockPortalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = MockState()
        handler = type("BoundHandler", (MockPortal,), {"state": cls.state})
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.state.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.probe_url = "http://127.0.0.1:%d/generate_204" % cls.state.port

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def setUp(self):
        self.state.online = False
        self.state.password = PASSWORD
        self.state.login_requests = []
        self.state.service_requests = 0
        self.tmpdir = tempfile.mkdtemp(prefix="campus-test-")

    def _write_conf(self, **overrides):
        conf = {
            "username": USERNAME,
            "password": PASSWORD,
            "probe_url": self.probe_url,
            "portal_bases": [],
        }
        conf.update(overrides)
        path = os.path.join(self.tmpdir, "campus_auth.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(conf, f, ensure_ascii=False)
        return path

    def _env(self, conf_path):
        env = dict(os.environ)
        for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
                  "http_proxy", "https_proxy", "all_proxy"):
            env.pop(k, None)
        env["NO_PROXY"] = "127.0.0.1,localhost"
        env["no_proxy"] = env["NO_PROXY"]
        env["CAMPUS_AUTH_CONF"] = conf_path
        # 固定子进程输出为 UTF-8，避免 Windows 的 GBK 控制台影响断言
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        return env

    def _run(self, conf_path, extra_env=None):
        env = self._env(conf_path)
        env.update(extra_env or {})
        return subprocess.run(
            [sys.executable, LOGIN_SCRIPT], env=env,
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=30,
        )

    def test_already_online(self):
        self.state.online = True
        r = self._run(self._write_conf())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("已在线", r.stdout)
        self.assertEqual(self.state.login_requests, [])

    def test_login_success_double_encoded(self):
        r = self._run(self._write_conf())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("认证成功", r.stdout)
        self.assertEqual(len(self.state.login_requests), 1)
        f = self.state.login_requests[0]
        self.assertEqual(f.get("userId"), USERNAME)
        self.assertEqual(f.get("password"), PASSWORD)
        self.assertEqual(f.get("service"), "互联网")
        self.assertEqual(f.get("queryString"), QUERY)
        self.assertEqual(f.get("passwordEncrypt"), "false")
        self.assertEqual(f.get("operatorPwd"), "")
        self.assertGreaterEqual(self.state.service_requests, 1)

    def test_wrong_password_fails(self):
        self.state.password = "another-password"
        r = self._run(self._write_conf())
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("认证成功", r.stdout)
        self.assertEqual(len(self.state.login_requests), 1)

    def test_env_probe_override(self):
        conf = self._write_conf()
        with open(conf, "r", encoding="utf-8") as f:
            data = json.load(f)
        data.pop("probe_url", None)
        with open(conf, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        self.state.online = True
        r = self._run(conf, {"CAMPUS_PROBE_URL": self.probe_url})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("已在线", r.stdout)

    def test_missing_config(self):
        r = self._run(os.path.join(self.tmpdir, "nope.json"))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("找不到配置文件", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
