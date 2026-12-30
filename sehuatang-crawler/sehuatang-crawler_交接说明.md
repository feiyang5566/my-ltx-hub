# sehuatang-crawler · 交接说明

导出时间：2026-12-25 21:14（Europe/London）
项目目录：`C:\Users\Game\Documents\deepseek-harness\default-workspace\sehuatang-crawler`
来源仓库：`https://github.com/sdars/sehuatang-crawler`，main 分支，最新提交 `6944501b4f0b5e016d60e302de97c33096919c52`（2025-08-23），GitHub 原仓库未改动。
交接包：`sehuatang-crawler_交接包_2026-12-25.zip`

## 1. 任务目标与最终结果

目标：测试原仓库所有功能今天（2026-12-24）能否正常使用，修复不可用项并复测，随后做安全审计与交接打包。

结论：
- 原仓库**完全不能用于实际抓取**（ChromeDriver 版本错配、年龄确认页改版、Cloudflare 挑战、前端无构建产物、每周定时任务 500、热门模式翻页重复）。
- 已全部修复并实测通过：通过 Web API 抓取主题 36 第 1 页，得到 **37 个主题链接、30 条磁力链接**，任务 `completed`，`/api/download/<task_id>` 返回 200 / 1860 字节 / 30 行。
- 安全审计：未发现后门；修复了 CORS 全开 + 监听 `0.0.0.0`、遗留 Cookie 泄露、CDP Origin 通配三项高风险配置。

## 2. 目录结构

```
sehuatang-crawler/
├─ app.py                    Flask API（445 行）：主题、爬取任务、下载、日志、代理、定时任务、静态托管
├─ sehuatang_crawler.py      核心爬虫（21557 字节）：ChromeSession(CDP) + SehuatangCrawler
├─ scheduler.py              定时任务调度器（11864 行字节）：daily/weekly/interval、持久化、UUID
├─ proxy_config.py           代理配置持久化（proxy_config.json）
├─ static/                   前端生产构建产物（5.9 MB），Flask 直接托管
├─ frontend/                 React 18 + Ant Design 5 源码与 package-lock.json
│  ├─ src/App.js, components/CrawlForm.js, Settings.js, TaskList.js
│  └─ public/index.html
├─ .venv/                    Python 3.7.5 虚拟环境（57.3 MB，未放入交接包，可用 start_local.bat 重建）
├─ chrome_profile/           持久化 Chrome 配置（103.5 MB，含 cf_clearance，**未放入交接包**）
├─ start_local.bat           一键启动（自动建 .venv 并打开 http://localhost:5000）
├─ requirements.txt          按 Python 版本分流的依赖
├─ .gitignore                已忽略 .venv/、chrome_profile/、.drivers/、_st/
├─ proxy_config.json         当前为空：{"proxy_enabled": false, ...}
├─ scheduled_tasks.json      当前为空：{"tasks": []}
└─ 遗留文件（建议删除）：
   sehuatang - 副本.py（第 176 行语法错误）、debug_version.py、debug_page.html、
   crawler.html（已清除硬编码 Cookie，仍加载 unpkg/Tailwind CDN 无 SRI）、
   start.bat / start.sh（Docker 启动）、DEPLOY.md、DockerHub_*.md、PROJECT_SUMMARY.md
```

交接包内包含：`源代码/`（不含 `.venv`、`chrome_profile`、`__pycache__`、`frontend/node_modules`、`frontend/build`）、`交接词.md`、`交接说明.md`、`对话记录.md`。**不包含** `_session_raw.jsonl`（含其他项目的账号与 Cookie）与 `chrome_profile/`（含 `cf_clearance`）。

## 3. 运行环境与启动

本机：
- Python 3.7.5（系统），项目 `.venv` 内：Flask 2.2.5、Werkzeug 2.2.3、Flask-Cors 3.0.10、Selenium 4.9.1（已不再用于抓取）、websocket-client 1.6.1、beautifulsoup4 4.15.0、requests 2.31.0、lxml 5.4.0、webdriver-manager 3.8.6（不再使用）。
- Chrome `159.0.8154.113`：`C:\Program Files (x86)\Google\Chrome\Application\chrome.exe`。
- Node 26.15.1 / npm 11.21.3（仅构建前端时需要）。

启动：

```powershell
cd C:\Users\Game\Documents\deepseek-harness\default-workspace\sehuatang-crawler
.\start_local.bat
# 或
.\.venv\Scripts\python.exe app.py
```

访问 http://localhost:5000，健康检查 http://localhost:5000/api/health。
注意：交接时刻服务**未在运行**（上次会话启动的进程已退出），按上面命令重启即可。

环境变量（见 README.md 第 105 行起）：

| 变量 | 默认 | 说明 |
|---|---|---|
| `CRAWLER_HEADLESS` | `0` | 0=有界面 Chrome（可通过 Cloudflare），1=无头（通常过不了） |
| `CHROME_PROFILE_DIR` | `./chrome_profile` | 持久化浏览器配置，首次验证后复用 |
| `CHROME_BINARY` | 自动探测 | 手动指定 chrome.exe 路径 |
| `HOST` | `127.0.0.1` | 默认仅本机；容器部署设 `0.0.0.0` |
| `PORT` | `5000` | 监听端口 |
| `CORS_ORIGINS` | 空 | 默认关闭跨域；需要时用逗号分隔白名单 |

## 4. 核心架构：为什么不用 Selenium

### 4.1 根因

站点启用了 Cloudflare Turnstile 托管挑战（`cType: 'managed'`）。实测：
- Selenium + ChromeDriver 启动的有界面 Chrome：进入“请稍候…” / “正在进行安全验证”，**即使人工点击验证也不通过**，浏览器控制台出现 `No available adapters`；
- 普通方式启动的 Chrome（同样带 `--remote-debugging-port`、同样的 `chrome_profile`，只是没有 ChromeDriver 自动化启动链）：同一个全新配置目录可以自动通过年龄确认与 Cloudflare，也可以在窗口里手工完成验证。

结论：Cloudflare 识别的是 ChromeDriver 的自动化启动特征，不是 IP 或点击动作。GitHub 上近期维护项目也走同一路线：
- `sakana9826/new-movie-tracker-skill`（2026-12-16）：Playwright `launch_persistent_context` 启动本机 Chrome + 持久化 `chrome_profile/`，遇挑战人工点击最多等 180 秒。
- `Idealisten/sehuatang-autosign`（2026-12-10）：从本地 Chrome 提取含 `cf_clearance` 的 Cookie。
- `mistquay/sehuatang` README 已写“跑路了”；`super-upup/98tang` 停止维护；均不采用。

### 4.2 当前实现（sehuatang_crawler.py）

`ChromeSession`：
- `_find_chrome_binary()`：注册表 `App Paths\chrome.exe` → 常见路径 → PATH；可用 `CHROME_BINARY` 覆盖。
- `start()`：`subprocess.Popen` 启动 Chrome，参数 `--remote-debugging-port=<随机空闲端口>`、`--user-data-dir=<profile>`、`--no-first-run`、`--no-default-browser-check`、`--window-size=1366,900`、`--lang=zh-CN`；**不含** `--remote-allow-origins=*`；Linux 无 DISPLAY 时加 `--headless=new`。
- 轮询 `http://127.0.0.1:<port>/json` 取 page target，`websocket.create_connection(..., suppress_origin=True)` 连 CDP，启用 Page/Runtime/Network。
- `_cmd()` / `navigate()` / `reload()` / `evaluate()` / `set_cookie()` / `close()`（CDP `Browser.close` + `taskkill /F /T /PID`）。

`SehuatangCrawler`：
- `themes`：7 个板块（36 亚洲无码、37 亚洲有码、2 国产原创、103 高清中文字幕、104 素人原创、39 动漫原创、152 韩国主播）。
- `_pass_age_gate()`：适配新版 `<div class="button enter-btn">确认访问 / Continue</div>`，写 `_safe=<safeid>` Cookie 并点击 `.enter-btn`。
- `fetch_page(url, retries=3)`：导航后最多等 180 秒，循环处理年龄门 / “请稍候…” / “Just a moment” / “SEHUATANG.ORG”标题；首次遇挑战打 WARNING 提示用户可在窗口手工点一次。
- `extract_thread_urls()`：BeautifulSoup 提取 `thread-N-N-N.html` 与 `tid=`，归一为 `thread-{tid}-1-1.html` 去重。
- `extract_magnet_links()`：正则 `magnet:\?xt=urn:[a-z0-9]+:[a-z0-9+/=]{16,}`，扫描 `div.blockcode, div.t_msgfont, div.postcontent, div.message, p` 和 `a[href]`。
- `crawl()`：`CRAWL_LOCK` 串行锁；热门 URL 拼 `&page={page_num}`，普通 URL 替换 `-1.html`；遍历主题页，每页间隔 `random.uniform(2.0, 4.0)` 秒；结果排序写入 `magnet_links_{task_id}.txt`；finally 调 `_close_driver()` 并释放锁。

## 5. API 一览（app.py）

- `GET /api/health`、`GET /api/themes`
- `POST /api/crawl`：`{theme_id, mode:"1"|"2", start_page, end_page, proxy}`，校验后启后台线程，返回 `task_id`；输出 `magnet_links_task_{n}_{ts}.txt`
- `GET /api/tasks`、`GET /api/tasks/<task_id>`、`DELETE /api/tasks/<task_id>`（同时删结果文件）
- `GET /api/download/<task_id>`：`send_file`，下载名 `magnet_links_{theme}_{mode}_{start}-{end}.txt`
- `GET /api/logs`：最近 50 条任务日志
- `GET/POST /api/proxy/config`：代理开关与地址（`proxy_config.json`）
- `GET/POST /api/scheduled-tasks`、`PUT/DELETE /api/scheduled-tasks/<id>`、`POST .../enable|disable`
- `GET /` 及通配：`static/index.html` 回退

`scheduler.py`：`daily` 用 `HH:mm`，`weekly` 用 `星期:HH:mm`（如 `5:09:00`），`interval` 用分钟数；`task_id = scheduled_{uuid4().hex[:12]}`；`update_task` 非法参数回滚；每分钟检查一次到期任务并在线程中执行 `SehuatangCrawler`。

## 6. 已修复的问题与证据

| 项 | 原症状 | 修复 | 实测 |
|---|---|---|---|
| 驱动 | `ChromeDriverManager().install()` 返回 114，Chrome 159 报错 | 已弃用 Selenium，改 CDP 直连普通 Chrome | 10:59–11:03 全程抓取正常 |
| 年龄门 | 只找 `a.enter-btn`、判断“满18岁”，返回空 | `.enter-btn` + `_safe` Cookie | 全新 profile 自动通过 |
| Cloudflare | 无头与 Selenium 有界面均卡“请稍候…” | 普通 Chrome + 持久化 profile + 180s 人工兜底 | 88,780 字节板块页、37 主题 |
| 热门翻页 | 每页重复同一个 `hot` URL | `&page={page_num}` | 单元测试生成 `page=1`、`page=2` |
| 每周任务 | 500 `invalid literal for int(): '5:09:00'` | 三段解析 + 范围校验 | `5:09:00` → 周六 09:00 |
| 任务 ID | 同秒创建互相覆盖 | UUID | 同秒 5 个 ID 全唯一 |
| API 校验 | 无效主题先 200 建任务后失败 | 参数校验返 400 | 主题 999 / 99:99 均 400 |
| 前端 | `GET /` 404（无 static） | `npm run build` → `static/` | `GET /` 200 |
| 任务收尾 | `driver.quit()` 卡死，任务长期 running | CDP `Browser.close` + taskkill | `completed`，残留 Chrome 进程 0 |
| 端到端 | — | — | 37 主题 / 30 磁力 / 下载 200 1860B 30 行 |

参考测试判据（复测时照此执行）：
1. `GET /` 200；`/api/health` healthy；`/api/themes` 7 项。
2. `POST /api/crawl {"theme_id":"36","mode":"1","start_page":1,"end_page":1}` → 轮询 `/api/tasks/<id>` 到 `completed` 且 `found_links > 0`。
3. `GET /api/download/<id>` 200 且行数 = `found_links`。
4. 热门 `mode:"2"` 的 `page=1` 与 `page=2` URL 不同；每周任务 `5:09:00` 创建成功且 `next_run` 为周六 09:00。

## 7. 安全审计结果

无后门：无 `eval`/`exec`/`pickle`/`base64` 执行、无反弹 Shell、无键盘记录/剪贴板/邮件外传；Python 外联仅 `https://sehuatang.org` 与本地 `127.0.0.1:<随机端口>` CDP；前端构建产物无 `eval`/`new Function`，外部域名仅 `www.w3.org`、`reactjs.org` 与占位符；`package-lock.json` 1573 包全部来自 `registry.npmjs.org`。

本次已修复：
1. `app.py`：原 `CORS(app)` 反射任意 Origin + `app.run(host='0.0.0.0')` → 默认关闭 CORS（`CORS_ORIGINS` 白名单）、默认 `HOST=127.0.0.1`；`docker-compose.yml` 显式设 `HOST=0.0.0.0`。
2. `crawler.html`：清除遗留的完整 `cf_clearance` / `cPNj_2132_*` / `_safe` Cookie（现为 `"Cookie": ""`）。
3. `sehuatang_crawler.py`：移除 `--remote-allow-origins=*`，实测 CDP 仍可用。
4. `.gitignore`：补充 `.venv/`、`_st/`。
5. 清理测试残留：`_st/`、`__pycache__`、`.drivers/`、`magnet_links_*.txt`、`proxy_config.json` 与 `scheduled_tasks.json` 恢复空配置。

复验：`netstat` 只监听 `127.0.0.1:5000`；带 `Origin: http://evil.example` 的请求不再返回 `Access-Control-Allow-Origin`；移除 origins 参数后抓取正常（88,780 字节 / 37 主题）。

尚未处理（接手者按需）：
- 服务没有登录鉴权；不要直接暴露到不可信网络，局域网使用需反代 + 鉴权或 API Token。
- `chrome_profile/` 含站点登录态与 `cf_clearance`，属敏感数据，勿外发。
- Python 3.7.5 / Flask 2.2.5 / Werkzeug 2.2.3 已 EOL；`npm audit --omit=dev` 报 39 个漏洞（9 low / 9 moderate / 20 high / 1 critical），集中在 react-scripts 构建工具链，生产静态页面不直接暴露。
- 代理配置明文保存；API 多处回传 `str(e)` 可能泄露本地路径；无任务频率/页码上限；`task_counter` 自增无锁。
- README / DockerHub_*.md 仍推广第三方镜像 `wyh3210277395/sehuatang-crawler:latest`，建议改为本地 `docker build`。
- 遗留调试文件建议删除（见第 2 节）。

## 8. 交接包清单

`sehuatang-crawler_交接包_2026-12-25.zip`：
- `源代码/`：项目源码 + `static/` + `frontend/src` + `package.json`/`package-lock.json` + `start_local.bat` + 配置文件
- `交接词.md`：给下一个 AI 的短交接词
- `交接说明.md`：本文件
- `对话记录.md`：本次工作完整技术时间线

未打包：`chrome_profile/`（103.5 MB，含敏感 Cookie）、`.venv/`（57.3 MB，可重建）、`frontend/node_modules`、`_session_raw.jsonl`（含其他项目凭据）。
