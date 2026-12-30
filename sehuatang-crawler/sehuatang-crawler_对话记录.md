# sehuatang-crawler · 工作记录（2026-12-24 → 12-25）

只记录本项目的技术排查与结论，不含任何 Cookie、令牌或账号数据。

## 阶段 1：原仓库全量测试（2026-12-24 08:51–09:46）

- 下载 `https://github.com/sdars/sehuatang-crawler` main 分支（提交 `6944501`，2025-08-23）。GitHub 可达，默认分支 main，master 为 404。
- 本机环境：Windows、Python 3.7.5、Chrome `159.0.8154.113`（`C:\Program Files (x86)\Google\Chrome\Application\chrome.exe`）、Node 26.15.1 / npm 11.21.3。
- `requirements.txt` 中 `flask>=2.3.0` 要求 Python ≥3.8；建 `.venv` 装 Flask 2.2.5 / Werkzeug 2.2.3 / Selenium 4.9.1 / webdriver-manager 3.8.6 等兼容版本。
- 站点连通：`sehuatang.org` 返回 200（Cloudflare IP），首页与 `forum-36-1.html` 均为年龄确认页；用 Chrome headless `--dump-dom` 得到 `<title>SEHUATANG.ORG</title>` 与 `<div class="button enter-btn">确认访问 / Continue</div>`。
- 年龄门脚本 `static/safe/js/mainv2.js`：点击后写 `_safe=<safeid>` Cookie 并刷新。
- 原代码年龄检测找 `a.enter-btn` 且判断“满18岁”，兜底 `"SEHUATANG.ORG" in title` 直接返回空 → 必然失败。
- `webdriver-manager 3.8.6` 拉回 ChromeDriver `114.0.5735.90`，与 Chrome 159 报 `session not created: This version of ChromeDriver only supports Chrome version 114`。手动下载匹配驱动 `159.0.8154.112` 后可建会话。
- Flask API 测试：`/api/health`、`/api/themes`、代理配置 GET/POST、任务列表/状态/删除、下载、日志正常；`GET /` 404（无 `static/`）；每周定时任务创建 500 `invalid literal for int() with base 10: '5:09:00'`；同秒创建定时任务 ID 覆盖。
- 前端 `npm install` + `npm run build` 成功，把 `build` 复制成 `static` 后 `GET /` 200。
- 站点真实内容（有界面 Chrome 带持久化 profile）：7 个板块第 1/2 页与热门 `&page=2` 均能打开；`extract_thread_urls()` 单页提取 37 个链接；`extract_magnet_links()` 主题页提取 1 条 `magnet:?xt=urn:btih:...`。

## 阶段 2：第一轮修复与实测（2026-12-24 10:10–10:35）

- 改 `sehuatang_crawler.py`：自动识别 Chrome 主版本并从 Chrome for Testing 下载/缓存匹配驱动；适配 `.enter-btn` + `_safe`；增加 Cloudflare 检测与等待；热门 URL 加 `&page=N`；串行锁、放慢请求、超时强制关闭浏览器。
- 改 `scheduler.py`：每周 `星期:HH:mm` 三段解析、范围校验、UUID 任务 ID、更新失败回滚。
- 改 `app.py`：主题/模式/页码/调度参数校验，非法返 400。
- 改 `requirements.txt`（按 Python 版本分流）、`.gitignore`、README（环境变量）。
- 实测：有界面 Chrome + 通过验证的 `chrome_profile` 可完成整页抓取；`POST /api/crawl` 主题 36 第 1 页 → 37 主题、30 磁力、任务 `completed`、下载 200 / 1860 字节 / 30 行；单元测试覆盖热门 `page=1`/`page=2` 与调度器。
- 修复 `driver.quit()` 卡住导致任务长期 running 的问题（10 秒超时后 `taskkill`）。
- 部署到 `sehuatang-crawler/`，加 `start_local.bat` 与项目内 `.venv`。

## 阶段 3：Cloudflare 无法验证的根因与彻底解决（2026-12-24 10:50–11:04）

- 复现：Selenium 有界面 Chrome 显示“正在进行安全验证 / 本网站使用安全服务防护恶意自动程序”，控制台 `No available adapters`，DOM 有隐藏 `input[name=cf-turnstile-response]`，脚本加载 `challenges.cloudflare.com/turnstile/v0/g/.../api.js`，`_cf_chl_opt.cType = 'managed'`；人工点击也无法通过。
- 查 GitHub（API 搜索 `sehuatang`、`98tang`）：
  - `sakana9826/new-movie-tracker-skill`（2026-12-16）：Playwright `launch_persistent_context` 启动本机 Chrome + 持久化 `chrome_profile`；遇 CF 等 180 秒人工点一次；`sehuatang_common.py` 用 `.enter-btn` 过年龄门。
  - `Idealisten/sehuatang-autosign`（2026-12-10）：从本地 Chrome 提取含 `cf_clearance` 的 Cookie。
  - `mistquay/sehuatang`：README “跑路了”，公共 MongoDB 停服；`super-upup/98tang`：停止维护。
- 关键对比实验：用 `subprocess.Popen` 直接启动普通 Chrome（无 Selenium/ChromeDriver 自动化启动），仅加 `--remote-debugging-port` + `--user-data-dir`，CDP 控制页面 → 全新配置目录自动通过年龄门与 Cloudflare，`PASSED`，拿到 88,850 字节论坛页。
- 结论：Turnstile 判定的是 ChromeDriver 自动化启动链；手工验证在 Selenium 下无效，在普通 Chrome 下有效。
- 重写 `sehuatang_crawler.py`：删除 Selenium/ChromeDriver 依赖路径，新增 `ChromeSession`（`subprocess` + `websocket-client` CDP）；`fetch_page` 等待上限 180 秒并提示可在窗口手工点一次；`_close_driver` 用 CDP `Browser.close` + `taskkill`。`requirements.txt` 新增 `websocket-client`。
- 实测（10:59–11:03）：全新 `chrome_profile`，`POST /api/crawl` 主题 36 第 1 页 → 37 主题、30 磁力、`completed`、下载 200 / 1860 字节 / 30 行；API 回归全通过；残留 Chrome 进程 0。

## 阶段 4：安全审计与加固（2026-12-24 11:22–11:30）

- 全量 grep `eval/exec/os.system/subprocess/base64/pickle/socket` 与全部外联 URL：无后门、无恶意外传；前端构建产物无 `eval`/`new Function`，外链仅 `www.w3.org`、`reactjs.org` 与占位符；`package-lock.json` 1573 包全部来自 `registry.npmjs.org`。
- 发现并修复三项高风险：
  1. `app.py` `CORS(app)` 反射任意 Origin（实测 `http://evil.example` 被回显）+ `host='0.0.0.0'` → 默认关闭 CORS（`CORS_ORIGINS`）、默认 `HOST=127.0.0.1`；`docker-compose.yml` 显式 `HOST=0.0.0.0`。
  2. `crawler.html` 第 54 行硬编码真实完整 Cookie（含 `cf_clearance`、`cPNj_2132_*`、`_safe`）→ 清空为 `"Cookie": ""`（旧值 2025 年）。
  3. `ChromeSession` 启动参数 `--remote-allow-origins=*` → 移除；实测无此参数 CDP 仍可用，抓取正常（88,780 字节 / 37 主题）。
- `.gitignore` 补充 `.venv/`、`_st/`；清理 `_st/`、`.drivers/`、`__pycache__`、测试结果与空配置。
- `npm audit --omit=dev`：39 个漏洞（9 low / 9 moderate / 20 high / 1 critical），集中在 react-scripts 构建链；Python 3.7 / Flask 2.2 / Werkzeug 2.2 已 EOL。
- 遗留建议：删除 `sehuatang - 副本.py`（176 行语法错误）、`debug_version.py`、`debug_page.html`、`crawler.html`；README 第三方 Docker 镜像改为本地构建；服务无鉴权勿暴露公网；`chrome_profile/` 含 `cf_clearance` 勿外发。

## 阶段 5：交接打包（2026-12-25 21:14）

- 生成 `sehuatang-crawler_交接词.md`、`sehuatang-crawler_交接说明.md`、`sehuatang-crawler_对话记录.md` 与 `sehuatang-crawler_交接包_2026-12-25.zip`。
- 交接包排除 `.venv/`、`chrome_profile/`、`frontend/node_modules`、`_session_raw.jsonl`（含其他项目凭据），保留源码、`static/`、配置与三份交接文档。
