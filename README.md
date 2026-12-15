# 校园网 ePortal 自动认证（campus-eportal-autologin）

一个给 Linux 小主机 / 软路由 / NAS 用的**锐捷 ePortal 校园网自动登录**小工具：
每 60 秒体检一次联网状态，在线就安静退出；被踢回认证页就自动用你的账号重新登录，让设备一直在线。

纯 Python 3 标准库，零第三方依赖；配一个 systemd timer 常驻。

> 实测环境：玩客云（Armbian / Debian 12，armv7l，Python 3.11）+ systemd，某高校的锐捷 ePortal 校园网。
> 同款锐捷 ePortal 的学校，把 `portal_bases` 改成自己的门户地址（或依赖自动解析）即可。

## 为什么需要它

校园网是要认证的：笔记本连上 Wi-Fi 后在网页里填学号密码。玩客云这种没有屏幕的小主机，或者网卡重连、DHCP 租期到了之后，认证会掉，一掉就断网——跑在上面的服务就失联了。

这个工具只干一件事：**每 60 秒确认一次"是不是还通"；不通就自动重新认证。**

## 工作原理

锐捷 ePortal 的登录流程（当时对着学校门户的页面和 JS 逆出来的）：

1. **体检**：请求 `http://connect.rom.miui.com/generate_204`。
   - 返回 `204` → 网络通，退出码 0，什么都不做。
   - 返回 `200`（被劫持到认证页）或其它 → 进入下一步。
2. **找 Portal**：从劫持页 HTML 里正则找 `location.href = "..."`（或 `eportal` 链接），拿到带 `queryString` 的跳转地址；从 URL 推出基地址 `scheme://host/eportal`；跳转页解析不出来时，再试你在配置里填的兜底地址 `portal_bases`（默认没有）。
3. **选服务**：`GET {base}/InterFace.do?method=getServices&queryString=…`，取 `serviceDefault=true` 的 `serviceName`。
4. **登录**：`POST {base}/InterFace.do?method=login`，表单字段 `userId`、`password`、`service`、`queryString`、`operatorPwd=`、`operatorUserId=`、`validcode=`、`passwordEncrypt=false`。返回 JSON 的 `result == "success"` 即成功。

### 三个关键细节（最容易踩的坑）

- **表单值要 URL 编码两次**（`quote(quote(value))`）——锐捷的 `InterFace.do` 会对参数再解一次码，只编码一次会解错（密码含 `&`、`=`、`+` 时尤其明显）。
- **`passwordEncrypt=false`**：这个门户的登录页实际上没走 RSA 加密，密码是明文提交（再经二次 URL 编码）。网上很多旧教程还在讲 `xEncode` / RSA，别照抄。
- **`service` 不能写死**：必须从 `getServices` 的返回里取默认服务，页面下拉框里的服务名和接口返回的可能对不上。

## 仓库内容

| 文件 | 说明 |
| --- | --- |
| `campus_login.py` | 认证主程序：读配置 → 探测 → 解析 Portal → 选服务 → 登录；退出码 0/1/2 |
| `campus-net-check.sh` | 体检 + 调用认证的包装脚本（先 curl 204，再调 `campus_login.py`） |
| `systemd/campus-auth.service` | oneshot 服务，跑一次 `campus-net-check.sh` |
| `systemd/campus-auth.timer` | 定时器：开机 15 秒后首次，之后每 60 秒一次 |
| `install.sh` | 一键安装到 `/opt/campus-auth` 并启用 timer |
| `config/campus_auth.example.json` | 配置模板（学号、密码） |
| `recon/` | 当时逆协议用的只读探测脚本（不含任何凭据，留作记录，见 `recon/README.md`） |
| `tests/test_mock_portal.py` | 本地 Mock 门户测试：已在线 / 登录成功（校验二次编码）/ 密码错误 / 配置缺失 |
| `LICENSE` | CC0 1.0 Universal |

## 安装

要求：Linux、root、systemd、`python3`（3.8+）、`curl`。

```bash
git clone https://github.com/oSnowballo/campus-eportal-autologin.git
cd campus-eportal-autologin
sudo ./install.sh
```

第一次运行发现没有 `/root/.campus_auth.json`，会写一份模板并提示你编辑：

```bash
sudo nano /root/.campus_auth.json   # 填 username / password
sudo ./install.sh                   # 再跑一次：装好 timer 并立即体检
```

装好之后：

```bash
systemctl status campus-auth.timer                     # 定时器是否在跑
systemctl list-timers campus-auth.timer                # 下次触发时间
journalctl -u campus-auth.service -n 30 --no-pager     # 最近几次体检 / 登录日志
```

想手动认证一次：

```bash
sudo /opt/campus-auth/campus_login.py; echo "exit=$?"
```

### 不用 install.sh 的手动部署

（也就是玩客云上实际的样子：脚本放 `/root`）

```bash
sudo install -m 755 campus_login.py /root/campus_login.py
sudo install -m 755 campus-net-check.sh /root/campus-net-check.sh
sudo install -m 600 config/campus_auth.example.json /root/.campus_auth.json
sudo nano /root/.campus_auth.json
# 把 systemd/campus-auth.service 里的 /opt/campus-auth 改成 /root 后装进 /etc/systemd/system
sudo cp systemd/campus-auth.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now campus-auth.timer
```

## 配置

`/root/.campus_auth.json`（权限 600，**不要提交到任何仓库**）：

```json
{
  "username": "你的学号或手机号",
  "password": "你的校园网密码"
}
```

可选字段：

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| `probe_url` | `http://connect.rom.miui.com/generate_204` | 联网探测地址，任何"在线返回 204"的地址都行 |
| `portal_bases` | `[]`（只用跳转页自动解析） | 跳转页解析失败时的兜底 Portal 基地址列表，如 `["http://10.0.0.1:8080/eportal"]` |

环境变量：`CAMPUS_AUTH_CONF`（配置路径）、`CAMPUS_PROBE_URL`（覆盖探测地址）。

退出码：`0` 在线或认证成功；`1` 登录失败（账号/密码错、门户返回非 success）；`2` 探测异常（拿不到跳转地址、读不了配置、断网）。

## 适配你的学校

1. 连上校园网，浏览器随便开个 http 网站，看被跳到哪；或直接 `bash recon/portal_probe.sh`，看页面里是 srun / eportal / drcom / 深澜 / 锐捷 / H3C…
2. 如果是**锐捷 ePortal**：直接跑 `python3 campus_login.py`，看它能不能从跳转页里自动解析出 Portal 地址；不行就把 `portal_bases` 填成你的门户基地址（形如 `http://x.x.x.x:port/eportal`）。
3. 如果是别的认证系统（深澜 srun、Dr.COM、城市热点…），这个脚本不适用，协议完全不同。

`recon/` 记录了当时如何一步步确认参数：`portal_probe.sh`（是什么系统）→ `portal_page.sh`（认证页）→ `portal_js.sh`（拉 JS）→ `portal_params.sh` / `portal_crypto.sh`（登录提交与加密方式）→ `portal_services.sh`（getServices）。

> 它们只是只读探测脚本，里面没有任何账号密码；部分脚本假设了本套环境的路径（`/tmp/portal_url.txt` 等），按需修改。

## 实测环境与已知坑

- **玩客云（Armbian，armv7l，Python 3.11）**：2026-11-26 起长期运行，timer 每 60 秒体检一次。
- **只服务跑脚本的那台机器**：认证绑定 IP / MAC，笔记本、手机还要自己登。想全屋自动，得把脚本放到出口设备（软路由 / 旁路由）上，或者每台设备各跑一份。
- **断网早期可能报 `Errno 16 Device or resource busy`**：没有 IP / 路由时去连门户，内核回 `EBUSY`，这是网络层还没就绪，等下一次 timer 触发即可；`campus-net-check.sh` 不会因此停下。
- **会话会掉**：学校侧有空闲超时 / 踢下线策略，所以需要 timer 常驻重登，而不是登一次就完事。
- **不要把 `/root/.campus_auth.json` 提交到公共仓库**（已 `.gitignore`），也不要贴带账号的 `journalctl` 日志。
- 脚本会把最近一次被劫持的页面存到 `/tmp/portal_page.html` 方便排查，里面可能带你的内网 IP / MAC，别乱发。
- 只支持 IPv4 内网门户；IPv6 环境下没验证过。

## 开发与原创声明

- 本项目全部源代码、文档、探测脚本与 Mock 测试均由 **AI（DeepSeek）** 从零编写，未复制任何第三方项目的代码。
- 设计时只借鉴了公开的常识：锐捷 Ruijie ePortal 的登录接口大致长什么样（`InterFace.do?method=login` / `getServices`，网上有大量同类脚本和公开讨论）。具体到门户的参数、**二次 URL 编码**、**`passwordEncrypt=false`（明文）**、默认 `service` 取值等，都是当时在校园网内对门户页面及其 JS 做只读探测后确认的，过程保留在 `recon/`。
- 背景：2026-11-26 为一台常驻 Linux 小主机配置校园网自动认证时编写并部署，之后整理成这个仓库。
- 没有任何第三方依赖，没有遥测，没有联网上报（除了访问你自己配置的探测地址和认证门户）。

## 许可协议

[CC0 1.0 Universal](LICENSE) — 公有领域贡献，可自由使用、修改、分发，无需署名。

## 免责声明

仅供**本人设备自动认证本人账号**、省去手动点网页之用。请遵守所在学校的网络使用规定；因使用本工具导致的账号异常、网络中断或违规后果由使用者自行承担。
