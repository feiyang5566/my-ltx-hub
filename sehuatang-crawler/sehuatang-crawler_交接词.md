# 交接词（给接手的 AI）

你接手的是一个已修好并通过实测的项目：**sehuatang-crawler**（色花堂磁力链接爬虫 Web 工具）。

项目目录：`C:\Users\Game\Documents\deepseek-harness\default-workspace\sehuatang-crawler`
交接包：`sehuatang-crawler_交接包_2026-12-25.zip`（源码 + 前端构建产物 + 交接说明 + 对话记录；不含 `.venv`、`chrome_profile`、会话原始日志）

## 先看这两份

1. `交接说明.md`：完整背景、架构、修复细节、安全审计、已知问题、复测判据。
2. `对话记录.md`：本次从测试、修复、过 Cloudflare 到安全审计的完整技术记录。

## 一句话现状

原仓库 `https://github.com/sdars/sehuatang-crawler`（main `6944501`，2025-08-23）今天已无法使用；已在上述目录完成修复并实测：抓取主题 36 第 1 页 → 37 个主题链接、30 条磁力链接，任务 `completed`，下载接口返回 1860 字节 / 30 行。

## 最关键的一条，别改回去

**绝对不要把这项目的浏览器启动逻辑改回 Selenium + ChromeDriver。**

站点启用了 Cloudflare Turnstile 托管挑战。实测 Selenium/ChromeDriver 启动的有界面 Chrome 即使人工点击“请验证您是人类”也永远过不去；改成**普通 Chrome 进程（`subprocess.Popen`）+ DevTools Protocol（`websocket-client`）**后，人工验证可以真实生效，全新配置目录也能自动通过。

当前实现位于 `sehuatang_crawler.py` 的 `ChromeSession`，启动参数不含 `--remote-allow-origins=*`、不含自动化特征，使用持久化 `--user-data-dir=./chrome_profile`。默认有界面（`CRAWLER_HEADLESS=0`）。

## 已修好的清单（不要重复造）

1. 年龄确认页：新版是 `<div class="button enter-btn">确认访问 / Continue</div>`，不再含“满18岁”；`_pass_age_gate()` 点 `.enter-btn` 并写 `_safe=<safeid>` Cookie。
2. Cloudflare 挑战：`fetch_page()` 最多等 180 秒，期间可在弹出的 Chrome 窗口手工完成验证，自动继续。
3. 热门模式翻页：`hot` URL 拼 `&page={page_num}`（原代码每页重复第 1 页）。
4. 每周定时任务：`scheduler.py` 解析 `星期:HH:mm`（如 `5:09:00`），原代码三段解包报 500；非法参数回滚并返 400。
5. 定时任务 ID：UUID，修复同秒创建互相覆盖。
6. API 校验：`/api/crawl`、`/api/scheduled-tasks` 校验主题、模式、页码、调度值，非法返 400。
7. 前端：`frontend` 已 `npm install && npm run build`，产物在 `static/`，`GET /` 返回 200。
8. 任务收尾：不用 `driver.quit()`（会卡住导致任务一直 running），改为 CDP `Browser.close` + `taskkill`。
9. 安全加固：默认 `HOST=127.0.0.1`、CORS 默认关闭（用 `CORS_ORIGINS` 显式白名单）；已清除 `crawler.html` 中硬编码的真实 `cf_clearance` Cookie；移除 `--remote-allow-origins=*`。

## 如何运行

```powershell
cd C:\Users\Game\Documents\deepseek-harness\default-workspace\sehuatang-crawler
.\start_local.bat
# 或
.\.venv\Scripts\python.exe app.py
```

打开 http://localhost:5000。环境变量：`CRAWLER_HEADLESS`、`CHROME_PROFILE_DIR`、`CHROME_BINARY`、`HOST`、`PORT`、`CORS_ORIGINS`。

本机环境：Python 3.7.5（`.venv` 内 Flask 2.2.5 / Werkzeug 2.2.3 / Selenium 4.9.1 / websocket-client 1.6.1 / bs4 4.15.0 / requests 2.31.0），Chrome `159.0.8154.113` 在 `C:\Program Files (x86)\Google\Chrome\Application\chrome.exe`。

## 敏感与不要外泄

- `chrome_profile/`（本机约 103.5 MB，**未放入交接包**）含站点 `cf_clearance` 和浏览数据；不要打包发送给别人。换机器时直接删掉让它重建。
- `proxy_config.json` 明文保存代理地址，若含账号密码会泄露。
- 服务无登录鉴权；默认仅本机监听，不要直接 `HOST=0.0.0.0` 暴露到不可信网络。

## 已知残留问题（可选后续）

- Python 3.7 / Flask 2.2 / Werkzeug 2.2 已停止维护；`npm audit --omit=dev` 报 39 个漏洞，集中在 react-scripts 构建工具链。
- 根目录遗留调试文件 `sehuatang - 副本.py`（第 176 行语法错误）、`debug_version.py`、`debug_page.html`、`crawler.html`（加载 unpkg/Tailwind CDN 且无 SRI），建议删除。
- README/DockerHub 文档仍写第三方镜像 `wyh3210277395/sehuatang-crawler:latest`，建议改为本地 `docker build`。
- 代理配置保存/读取/校验已测；无可用代理，未实测真实代理抓取。定时任务到点执行复用同一爬取逻辑，已测增删改查与 `next_run`，未等真实触发。

请先读 `交接说明.md` 再动手；不要重做已通过的修复，也不要删掉 `chrome_profile` 除非要重新过验证。
