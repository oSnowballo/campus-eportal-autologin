# recon/ — 当时逆认证协议用的探测脚本

这些脚本是 2026-11-26 在校园网里对着门户页面和 JS 做**只读探测**时用的，留作记录，方便后人照着再确认一遍自己的学校：

| 脚本 | 作用 |
| --- | --- |
| `portal_probe.sh` | 看 HTTP 被劫持到哪、页面是什么认证系统（锐捷/深澜/Dr.COM…） |
| `portal_page.sh` | 拉认证页、列出引用的 JS |
| `portal_js.sh` | 下载 `pc/login_bch.js`、`js/AuthInterFace.js`、`js/security.js` 等 |
| `portal_params.sh` | 看登录提交逻辑、隐藏字段、`net_access_type` |
| `portal_crypto.sh` | 确认有没有走 RSA / `encryptedPassword`（本门户结论：`passwordEncrypt=false`，明文） |
| `portal_services.sh` | 调 `getServices` 看服务列表和默认服务 |

说明：

- 脚本里**没有任何账号密码**，只是 `curl` 门户页面与 JS。
- 部分脚本假设了本套环境的临时路径（`/tmp/portal_url.txt`、`/tmp/portal_page.html`、`/tmp/portal_js/`）；脚本里的 `10.0.0.1` / `10.0.0.254` 是**示例地址**，请替换成你所在校园网的门户 / 网关地址后再运行。
- 执行顺序：`portal_probe.sh` → `portal_page.sh` → `portal_js.sh` → `portal_params.sh` / `portal_crypto.sh` / `portal_services.sh`。
