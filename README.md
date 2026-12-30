# LTX Catalog — LTXLIB 公开目录采集服务

基于 StaG-lab/library-enhancer 的字段合并规则重写成的独立 Python 服务：
把 https://ltxlib.dpdns.org/ 的公开影片目录采集到本地 SQLite，提供 FastAPI 查询接口、Web 管理界面、JSON/CSV 导出与每日增量同步。

## 已定决策（对应上一轮待确认 1–4）

| 项 | 决策 |
|---|---|
| 1 采集路径 | **A+B 双路**：A 公开 SSR（首页首包 / sitemap / 详情页 `__LTX_INIT__`）负责全量与日常；B 加密 API（`ltx_api_client`）在提供浏览器 cookie 后可选使用（分页/筛选/增量更省请求） |
| 2 礼貌参数 | SSR 单线程 **0.6 s/请求**；API 单线程 **0.8 s/请求**、`limit=60`；无并发、不绕验证码/登录/限流 |
| 3 增量与重抓 | `sitemap.xml` 差集 → 新 code 入队即抓；旧条目 **7 天**一轮重抓；`content_hash` 检测变化写 `movie_changes`；失败指数退避 60s×2ⁿ（≤3600s），最多 5 次后落 `failed` |
| 4 字段范围 | 全部保留（含 `comments/people/likers/lists/shot/subtitle/link*`），CSV 导出严格按原项目 `CSV_HEADERS` 16 列 |
| 5 部署 | 先本地程序跑通；`Dockerfile` + `docker-compose.yml` 已备好，DS423+ 上把卷指到 `/volume1/docker/ltx-catalog/data` 即可移植 |

## 目录

```
run.py                      统一入口：init / sync / serve / export / stats
requirements.txt
Dockerfile / docker-compose.yml
ltx_catalog/
  config.py                 环境变量配置
  db.py                     SQLite 建表/迁移（WAL）
  merger.py                 字段映射 + 合并 + 哈希 + CSV 列
  ssr.py                    路径 A 客户端
  api.py                    路径 B 加密 API 客户端（HKDF + AES-GCM + bin-v2）
  sync.py                   同步引擎：队列、重试退避、变更检测、增量、API 拉取
  export.py                 JSON / CSV 导出
  web.py                    FastAPI + 后台任务
  cli.py                    命令行
  static/index.html         Web 管理界面
collect_test.py              首轮小规模试验脚本（保留对照）
REPORT.md                    首轮源码分析报告
data/ltx_catalog.sqlite      本地数据库（当前 72 条试验数据，可继续采集）
```

## 本地运行（Windows）

```powershell
$py = "C:\Users\henry\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"

# 1. 初始化（已有库会做增量列迁移）
& $py run.py init

# 2. 小规模试跑：增量模式 + 只处理 30 条队列
& $py run.py sync --kind incremental --max-items 30

# 3. 全量入队（sitemap 差集）并开始采集；--max-items 0 表示处理完队列
& $py run.py sync --kind full --max-items 0

# 4. 启动 Web 管理界面 + 自动每日增量（LTX_AUTO_SYNC_INTERVAL=86400）
& $py run.py serve --host 0.0.0.0 --port 8000

# 5. 命令行导出
& $py run.py export --format csv --out ltx_movies.csv
& $py run.py export --format json --status ok --out ltx_ok.json
```

断点续传：队列状态在 `crawl_queue` 表。进程中断后重跑 `sync --kind queue` 或 `full` 即可从 pending 继续；`failed` 条目在 Web 点"重置失败重试"或 `POST /api/queue/retry` 重新入队。

### 全量耗时估算

16968 条 × (0.6s 间隔 + ~0.5s 响应) ≈ **5.2 小时**；可随时 Ctrl+C，重跑续传。

### 路径 B（可选，需要您本人浏览器通过 Turnstile）

1. 浏览器打开站点，人工完成验证；
2. DevTools → Application → Cookies 复制整条 `Cookie:` 值（或导出 Netscape `cookies.txt` / Playwright `storage_state.json`）；
3. 保存为 `data/ltx_cookies.txt`（一行 `name=value; name2=value2`）；
4. `python run.py sync --kind api --max-items 5`（`max-items` 是 API 最大页数）或 Web 里调 `POST /api/sync?kind=api`。
   未提供 cookie 时抛 `GateRequired`，不做任何绕过。

实测补充：
- `/api/crypto/session` 会下发 HTTPOnly cookie `ltx_crypto`（Path=/api），后续请求必须带它，否则 428 `cryptoSession`；客户端已把 `ltx_cookies.txt` 与服务端 cookie 合并进同一个 jar。
- 站点约 20 请求/分钟即返回 429 `retry-after: 60`，因此 `LTX_API_DELAY` 默认改为 **3.5 s**；遇 429 自动等待 `retry-after+2s` 后重试同一页（最多 6 次）。
- API 断点存 `sync_state.api_resume`（`offset` + `snapshot`），中断后重跑 `sync --kind api` 从上次 offset 继续。
- 全量 16968 条约 283 页（`limit=60`），按 3.9 s/页 ≈ 18 分钟。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `LTX_BASE_URL` | `https://ltxlib.dpdns.org` | 站点根 |
| `LTX_DB` | `data/ltx_catalog.sqlite` | SQLite 路径 |
| `LTX_DELAY` | `0.6` | SSR 请求间隔秒 |
| `LTX_API_DELAY` | `0.8` | API 请求间隔秒 |
| `LTX_TIMEOUT` | `60` | 请求超时秒 |
| `LTX_MAX_RETRIES` | `5` | 单条重试上限 |
| `LTX_REFRESH_DAYS` | `7` | 旧条目重抓周期 |
| `LTX_MAX_ITEMS_PER_RUN` | `0` | 单次自动运行最多处理条数（0 不限） |
| `LTX_API_PAGE_SIZE` | `60` | API 每页条数 |
| `LTX_COOKIE_FILE` | `data/ltx_cookies.txt` | 路径 B cookie 文件 |
| `LTX_AUTO_SYNC_INTERVAL` | `86400` | 后台自动增量间隔秒（0=关） |

## HTTP 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | Web 管理界面 |
| GET | `/api/stats` | 影片数、目录总数、队列状态、最近同步 |
| GET | `/api/movies?q=&status=&sort=score\|date\|code\|added_at&limit=&offset=` | 查询影片 |
| GET | `/api/movies/{code}` | 单条影片（含 `raw` 原始 JSON） |
| GET | `/api/changes?limit=&code=` | 变更记录 |
| GET | `/api/queue?status=&limit=` | 采集队列 |
| POST | `/api/queue/retry` | 重置 failed/retry 为 pending |
| POST | `/api/sync?kind=full\|incremental\|queue\|api&max_items=` | 后台启动同步（kind=api 时 max_items 为最大页数） |
| GET | `/api/sync/status` | 当前/上次任务状态 |
| GET | `/api/export?format=csv\|json&status=&since=&q=&limit=` | 导出 |

## 表结构（SQLite）

- `movies`：35 列，主键 `code`；含 `title/title_zh/actors_json/date/maker/cover/shot/url/score/votes/pending/missing/waiting/added_at/director/genres_json/subtitle/link/links_json/link_pending/link_type/size/raw_score/comments/people/likers/lists/movie_url/raw_json/content_hash/source/first_seen_at/last_seen_at/last_changed_at`
- `movie_changes`：`code, changed_at, changed_fields, old_hash, new_hash`
- `crawl_queue`：`code, status(pending|retry|done|failed), attempts, last_error, next_retry_at, updated_at`
- `genres(gid, name_zh, name_en, name_ja)`、`actors(name, count)`、`actor_avatars(name, avatar)`、`catalog_snapshots`、`sync_state`、`sync_runs`

## 移植到 Synology DS423+（后续）

1. 把整个目录拷到 NAS（如 `/volume1/docker/ltx-catalog/`）；
2. 编辑 `docker-compose.yml`：`volumes` 保持 `/volume1/docker/ltx-catalog/data:/data`；
3. SSH：`cd /volume1/docker/ltx-catalog && docker compose up -d --build`；
4. 浏览器打开 `http://<NAS_IP>:8000`，点"立即增量同步"或等每日自动增量；
5. 数据在宿主机 `data/ltx_catalog.sqlite`，容器更新不丢。
6. 群晖套件"任务计划"可加一条 `docker exec ltx-catalog python run.py sync --kind incremental` 作为外部调度（此时可把 `LTX_AUTO_SYNC_INTERVAL=0` 关掉内置循环）。
## 本次全量采集结果（2026-12-30）

- 实际走 **路径 B（浏览器 cookie + 加密 API）**：`POST /api/items/query`，`limit=60`，`offset=0..16967`，共 **283 页**，17:28:29Z → 17:47:15Z（约 18.8 分钟），`LTX_API_DELAY=3.5s`。
- 结果：`new=14617, updated=11, unchanged=2340, failed=0`，`catalog_total=16968`。
- 对账：`movies` **16968 条、distinct code 16968**；与 `sitemap.xml` 的 16968 个 `/movie/` 比对 **缺 0、多 0**；`pending=644` 与站点 `statusCounts.pending=644` 一致。
- 源站自身缺字段（API 返回即空，不是采集丢失）：`generes 空 5962、title 空 552、date 空 552、maker 空 632、actors 空 1167、cover 空 1971、score 空 6092`；`link` 原始字段全为空，下载信息在 `resources`（736 条有 resources）与 `linkId/linkName/hasLink`（16968 条 hasLink=true，16946 条 linkName 非空）。
- 字段映射追加：`resources_json`（资源明细列表）、`has_link`、`link_id`、`link_name`；`link` 为空时用 resources 的 name 以 `\n` 拼接。`movies` 现为 **39 列**。
- `content_hash` 排除 `score`：实测同一 votes/rawScore 下站点 score 会漂移（4.7979998 vs 4.7977337），入哈希会每次误报变更；`score` 仍每轮更新为最新值。
- 变更检测有效：间隔 20 分钟的复扫中 6/60 条真实变化（comments/people/lists）。
- API 断点存 `sync_state.api_resume`（offset+snapshot），全量扫完自动清空以便下一次重扫；`crawl_queue` 已对账为 `done=16919`（含历史 sitemap 全部 code）。
- 应用层新增：`cookie_jar()` 把 `ltx_cookies.txt` 与服务端下发的 `ltx_crypto` 合并；`iterate_items` 遇 429 按 `retry-after+2s` 重试（最多 6 次）；`pull_via_api` 遇 snapshot 失效(400/404/409/410)清断点重来。

### 增量同步行为

- 有 cookie：`incremental`/`full` 都会先抓首页元数据 + sitemap 差集，然后**用 API 重扫整个目录**（283 页，约 18 分钟），由 `content_hash` 记录变化；sitemap 里缺的 code 再走 SSR 详情页队列补齐。
- 无 cookie：退回 SSR 队列模式（首页 + sitemap 差集入队 + 7 天重抓）。
- Web 界面「立即增量同步」= `incremental`；「处理队列(30)」= SSR 详情补 30 条；「全量差集入队」= `full`。


## 磁力 / ed2k 链接领取（movie_links）

站点 `/api/items/query` 的 `resources` 只有元数据（id/name/type/size），下载链接需调用站点公开接口
`POST /api/resources/claim`：body `{"items":[{"code":"MIDV-699"}]}`（领默认资源）或
`{"items":[{"code":"X","resourceId":"res:..."}]}`（领指定资源），响应
`results[{code,resourceId,link}]`、`quota{tier,used,limit,remaining,day,resetAt}`、`newlyClaimed[]`。

- 站点每日配额（实测 token 会话 tier=1）：`limit=120` 个 code/日；同一 code 当天重复领取或追加其它
  resourceId 不额外计费；用尽返回 HTTP 429，`payload.reason=dailyQuotaExceeded`。本服务按
  `quota.remaining` 逐个领取、串行限速，不做并发或绕过。
- 表 `movie_links(code, resource_id, link, link_type, size, name, claimed_at)`，主键
  `(code, resource_id)` 去重，磁力与 ed2k 都保存；配额状态写入 `sync_state.claim_quota`。
- Web：影片表格「磁力」按钮 → 面板显示站内资源元数据与已领取链接（可复制）；未领取时显示
  「领取链接（消耗站点配额）」；顶栏「按剩余配额领取磁力」按站点剩余配额从高评分未领取影片批量领取。
  接口：`GET /api/links?code=XXX`、`POST /api/links/claim`（body `{"codes":[...]}` 或 `?limit=N`）。
- CLI：`python run.py claim --codes MIDV-699`、`python run.py claim --code-file codes.txt`、
  `python run.py claim --limit 100 --sort score|date|code`（按剩余配额自动截断）。
- 16968 部全量在 120/日 配额下约需 141 天；建议在 Web 选码领取或每日领满剩余配额。
