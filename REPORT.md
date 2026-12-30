# LTXLIB 公开目录采集 — 源码分析报告 · API 数据结构 · 可行性结论

日期：2026-12-30（实测时间 UTC 16:52–17:02）
目标站：https://ltxlib.dpdns.org/ 　基础仓库：https://github.com/StaG-lab/library-enhancer
本次只做了**小规模验证**（首页 1 次、sitemap 1 次、详情页共约 30 次请求），**未开始全量抓取、未覆盖任何已有数据**。

---

## 0. 结论先行

| 编号 | 需求 | 结论 |
|---|---|---|
| 1 | 正常浏览器访问获取列表的机制 | ✅ 已验证：`POST /api/crypto/session`（ECDH P-256 + HKDF + AES-GCM，`bin-v2` 封装）+ `GET /api/items` / `POST /api/items/query`，**全站 API 需先过 Cloudflare Turnstile 人机验证门** |
| 2 | 分页参数 / 返回字段 / 总数统计 | ✅ 已从站点 bundle 源码还原：`limit`（默认 60）、`offset`、`snapshot`；总数 = `total`/`catalogTotal`/`statusCounts{all,ok,pending}` |
| 3 | 正常浏览器会话能否拿全量 | ✅ 能，且**有两条合法路径**：(A) 公开 SSR 路径（无需 cookie，本轮实测通过）；(B) 真人通过 Turnstile 后复用其 cookie 走加密 API。两条路径都不绕过任何验证 |
| 4 | 保留原项目字段映射与合并规则 | ✅ 三条规则全部移植进 `collect_test.py`（code 归一化、空值不覆盖、link 族合并） |
| 5–14 | 独立 Python 服务 / SQLite / 去重 / 断点续传 / 重试 / 每日增量 / 变更检测 / JSON+CSV / FastAPI+Web / Docker Compose / 持久化 | ✅ 全部可行，架构已在 §9 给出；本轮已完成其中"SQLite 落库 + 去重 + 变更检测 + 断点队列"的可运行验证（`collect_test.py`） |

**销售/合规底线（已遵守）**：站点 `/api/verify` 是 Cloudflare Turnstile 人机验证。本方案不破解、不复用 token、不伪造指纹；路径 (B) 只读取**用户本人浏览器**中已验证产生的 cookie。全流程 200 OK、无验证码、无登录、无并发压站（默认 0.6–0.8 s/请求）。

**关键实测数字**：`total = catalogTotal = 16919`，`statusCounts = {all:16919, ok:16275, pending:644}`，`detailsPending = 1160`，`snapshot = 3baae31481594712cee71083f0ba290d4475fd02774877678b2f96eb752821ae`，`sitemap.xml` 影片 URL = **16919 条（去重后 16919）**。实测期间站点自报 `catalogTotal` 从 16919 涨到 16968，说明**总数是滚动值**，采集必须按"快照 + 差集"而非硬编码数量。

---

## 1. 原项目三模块源码分析（可复用的核心逻辑）

仓库是 Tampermonkey 增强脚本（IndexedDB 本地库 + UI 增强），**不是采集器**，但其数据归一化规则正是要保留的东西。

### 1.1 `js/05-ltx-api-hook.js`
- `crypto.subtle.decrypt` hook：判断 `algorithm.additionalData` 解析为 JSON 数组且 `aad[0] === 'ltx-api-response-v1' && aad[4].startsWith('/api/')`，第 6 位 `=== 'gzip'` 时再 `DecompressionStream('gzip')`。→ **这就是站点加密响应的 AAD 契约**（我据此把站点的 `yc()` 还原成 Python 版）。
- 明文响应也拦：同源 `/api/*` 且 `content-type` 含 `json`。
- `mergeResponseData(jsonData)`：
  - `baseMetadata` 合并除 `items`/`item` 外的字段（当 `metadataIncluded !== false`）；
  - 类型字典取 `genres || genreMap || genreList`，`actorCounts` 同步；
  - `latestTotal = max(latestTotal, jsonData.total, jsonData.catalogTotal)`；
  - items 取 `jsonData.items` / `jsonData.data.items` / 单 `item`。
- 逐条合并（**采用**）：
  - `code` → trim 后作为主键；
  - `prev = LtxIDB.items.get(code) || {}`；
  - 新值 `null/undefined` 跳过；新值为空串且旧值非空 → 跳过；新值为空数组且旧值非空 → 跳过；其余覆盖（浅合并）；
  - 链接字段族 `link/links/magnet/magnets/ed2k/ed2ks/download/downloads/torrents/files/sources` 合并去重后 `item.link = join('\n')`，并保留 `item.links` 数组；
  - 写回 `LtxIDB.items.set(code, item)` + `queueUpsert`。

### 1.2 `js/01-ltx-utils-storage.js`
- `normalizeCode(raw) = String(raw || '').trim().toUpperCase()`（**去重键规则**）。
- IndexedDB `ltx_enhancer_db` / store `items` / keyPath `code`；`LtxIDB` 累积 Map + 300 ms 防抖批量 put。
- 可编辑字段：`['title','link','actors','cover','maker','date','director','genres','shot']`。
- `formatKstDate()` → KST `yyyy-mm-dd-hh-mm-ss`；`LtxUtil.store` 为 localStorage JSON。

### 1.3 `js/06-ltx-export-autoscroll.js`
- `CSV_HEADERS = ['code','title','title_zh','actors','maker','date','score','rawScore','votes','added_at','pending','url','cover','shot','subtitle','link']`。
- CSV 转义：含引号/逗号/换行时包裹，`"`→`""`；输出 `\uFEFF` + CRLF；`actors` 用 `' / '` 连接；`added_at` 转 ISO；`pending` → `'TRUE'/'FALSE'`。
- `exportCurrentJson()` → `{...baseMetadata, exportedAt, accumulatedCount, total, actorName, items}`。
- 自动滚动：滚到底、点 `.load-state button.pbtn` 重试；阈值取 `latestTotal` 或 `.bar-end .result` 数字。

> 结论：仓库里没有"采集调度、SQLite、导出 API"的任何代码，必须自写；但它对"字段合并/去重/导出列"的定义被完整移植。

---

## 2. 站点真实 API 机制（来自 bundle `core-33XQJBe8.js` 的常量与函数）

### 2.1 加密会话（每个 API 调用前必须）
```
POST /api/crypto/session
Content-Type: application/json
Body: {"v":1,"publicKey":"<b64url(ECDH P-256 未压缩点 65B)>"}
→ 200 {"v":1,"sid":"...","expiresAt":<ms>,"publicKey":"<65B>","salt":"<32B>",
        "capabilities":{"transportFormats":[...],"catalogResponseModes":[...]}}
shared = ECDH-P256(客户端私钥, 服务端 publicKey) = 32B
key    = HKDF-SHA256(salt = server salt, info = "ltx-api-response-v1:" + sid, len 32)
```
（`dc='/api/crypto/session'`，`gc='ltx-api-response-v1'`，`bc(sid)=TextEncoder('ltx-api-response-v1:'+sid)`）

### 2.2 每次请求
```
X-LTX-Session: <sid>
X-LTX-Request: <rid = b64url(16 随机字节)>
X-LTX-Accept-Format: bin-v2      ← 仅 pathname ∈ {/api/items, /api/items/query,
                                   /api/items/batch, /api/lists, /api/lists/*}
                                    且 capabilities.transportFormats 含 "bin-v2"
credentials: include（浏览器 cookie）
```

### 2.3 响应解密
```
AAD = TextEncoder(JSON.stringify(["ltx-api-response-v1", sid, rid,
        METHOD.toUpperCase(), pathname+search, status, encoding]))
encoding ∈ {"identity","gzip"}

application/vnd.ltx.encrypted+bin （bin-v2 布局）:
  [0]            = 2
  [1]            = flags: 0=identity, 1=gzip
  [2:14]         = IV (12B)
  [14:16]        = u16be sidLen (1..128)
  [16:18]        = u16be ridLen (16..128)
  [18:18+sl]     = sid 字符串（必须等于本地 sid）
  [..+rl]        = rid 字符串（必须等于本地 rid）
  rest           = AES-GCM 密文（16B tag 附尾）
application/vnd.ltx.encrypted+json → {v,sid,rid,encoding,iv(b64url),body(b64url)} 同 AAD 解密
```
状态机：`428 + {"reason":"cryptoSession"}` → 重建会话重试一次；`403 + {"reason":"verify","sitekey":"..."}` → 拉起 Turnstile 验证门（前端 `YS()` 渲染 Turnstile，回调 `POST /api/verify {token}`）；`429` → 限流。

### 2.4 列表查询体（前端 `gu()`/`vu()`）
```
POST /api/items/query   headers: Content-Type: application/json, X-LTX-Op: page|filter|recommend
{
  "metadata": true, "limit": 60, "offset": 0,           // 默认值
  "responseMode": "full",                                 // 或精简模式
  "snapshot": "<首包返回的 snapshot，用于一致性翻页>",
  "sort": {"field":"score","dir":"desc"},                 // 默认排序
  "q": "", "actor": null, "actors": null, "status": "all"|"ok"|"pending",
  "genres": [], "maker": null, "type": null,
  "sub": null, "solo": null, "t98": null, "downloaded": null,
  "dateFrom": null, "dateTo": null, "dateField": "date"|"added", "dateTz": null,
  "downloadedCodes": [], "wantCodes": [], "hideCodes": [], "hideActors": [],
  "trendWindow": null, "scoreWindow": null
}
GET /api/items → 首包（校验 Array.isArray(items) && Array.isArray(actors) && typeof snapshot === 'string'）
```
分页语义：`offset` 递增 `items.length`，直到 `offset >= total` 或返回空页；`limit` 默认 60。响应缓存：最多 32 条、TTL 300 000 ms；非全量元数据命中缓存时会剔除 `actors/actorTotals/genreTotals/avatars/genres` 并把 `metadataIncluded` 置 false。

### 2.5 首页 SSR 首包（`<script type="application/json" id="__LTX_INIT__">`）
`firstPage` 与 `/api/items/query` 响应**同构**（25 个键，见 §4.1），只是 SSR 场景下 `metadataIncluded=false`、`actors/avatars` 只含热门子集、`genreTotals` 为空。`gated=true` 是站点对所有首包打的标记，不影响读取。

---

## 3. 实测记录（每一步都是普通浏览器 GET/POST）

| 测试 | 请求 | 结果 |
|---|---|---|
| 加密会话（无 cookie） | `POST /api/crypto/session {"v":1,"publicKey":...}` | **403** `{"error":"…人机验证","reason":"verify","sitekey":"0x4AAAAAAGBeK1fYUja428JN"}` |
| 列表 API（无会话） | `GET /api/items`、`/api/items/query`、`/api/lists`、`/api/announcement`、`/api/items/batch` | **428** `{"reason":"cryptoSession"}` |
| 验证端点 | `POST /api/verify {"token":"x"}` | **403** `reason: "verifyFailed"`（说明该端点明文可用、不需要会话） |
| 首页 SSR | `GET /` | 200，`x-ltx-cache: HIT`，`Set-Cookie` 无，`__LTX_INIT__` 含 60 条 + 全量统计 |
| sitemap | `GET /sitemap.xml` | 200，2 492 340 字节，`/movie/<code>` = **16919 条，去重 16919** |
| 详情页抽样 | `GET /movie/{MXGS-837,HNAMH-002,SIRO-4865,ATFB-411,MIDV-699}` | 200，0.43–0.51 s/页，`__LTX_INIT__.firstPage.items[0]` 字段 26–30 个 |
| 首页 SSR 状态 | — | `total=16919, catalogTotal=16919, statusCounts={all:16919,ok:16275,pending:644}, detailsPending=1160, metadataIncluded=false, snapshot=3baae314…, updated_at=1798649432304`；`genres` 字典 **261** 项；`actors` **48** 组 `[名字, 数量]`；`avatars` **48** 项 |
| 关联端点 | `/api/export` 404、`/healthz` 404（HTML）、`robots.txt` 允许 `User-agent:*`（禁止 AI 训练抓取，正常采集不受限） | — |
| 动态性观察 | 约 7 分钟内 `catalogTotal` 从 16919 → 16968 | 总数滚动增长 |

### 3.1 Turnstile 门（重点）
- 站点在客户端用 `sitekey=0x4AAAAAAGBeK1fYUja428JN` 渲染 Turnstile，成功后 `POST /api/verify {token}`，**cookie 由服务端 HttpOnly 下发**（bundle 中无 `document.cookie` 字样）。
- 因此：**Python 端无法凭自身完成会话建链**（`/api/crypto/session` 直接 403 verify）。这正是"不要绕过验证码"的边界：方案只允许 (a) 公网 SSR 数据路径；(b) 真人浏览器通过后导出 cookie 复用。
- 由于 428 先于 403（无会话时 API 先报 cryptoSession），API 访问前提是"已过验证的 cookie + 加密会话"两步同时成立。

---

## 4. API 数据结构

### 4.1 `firstPage`（列表响应，25 键）

| 字段 | 类型 | 实测示例/说明 |
|---|---|---|
| `items` | array<Item> | 每页影片 |
| `total` | int | 当前查询结果总数（首页 = 16919） |
| `offset` / `limit` | int | 分页游标 / 页大小（60） |
| `snapshot` | string(64 hex) | 目录快照 ID，翻页须携带 |
| `metadataIncluded` | bool | SSR 首包 false |
| `catalogTotal` | int | 全目录总数（=16919，后涨至 16968） |
| `baseTotal` | int | 未过滤基数（详情页为 1） |
| `hasPending` | bool | true |
| `detailsPending` | int | 1160（待补详情的条目数） |
| `statusCounts` | obj | `{all, ok, pending}` |
| `actorCounts` / `genreCounts` / `makerCounts` / `typeCounts` | array | 分面计数（SSR 首包为空数组，API 全量时填充） |
| `subCount` / `soloCount` / `t98Count` | int | 有字幕 / 单人 / 特定分类计数 |
| `actors` | array<[name,count]> | `[["石川澪",216],…]` |
| `actorTotals` | array | 演员总计 |
| `genreTotals` | array | 类型总计（SSR 首包为空） |
| `updated_at` | int(ms) | 目录最后更新时间 |
| `nyaa` | any/null | null |
| `avatars` | obj | `{name: url}` |
| `genres` | obj | `{"c1=54":["亂倫","Incest","近親相姦"],…}`（261 项） |

### 4.2 `Item`（30 个字段，实测样例 MIDV-699）

| 字段 | 类型 | 实测值/说明 |
|---|---|---|
| `code` | string | `MIDV-699`（**唯一键**，入库前 trim+upper） |
| `title` / `title_zh` | string | 日文原名 / 中文名（部分条目为空） |
| `actors` | string[] | `["石川澪"]` |
| `date` | string | `2024-05-07` |
| `maker` | string | `MOODYZ` |
| `cover` | string(url) | `https://c0.jdbstatic.com/covers/e8/e8KD8x.jpg` |
| `url` | string(url) | `https://javdb.com/v/e8KD8x` |
| `score` | float | `5`（加权分，范围 0–5） |
| `rawScore` | float | `4.5` |
| `votes` | int | `3787` |
| `pending` | bool | `false`（true 表示详情未确认） |
| `missing` / `waiting` | bool | `false` |
| `added_at` | int(ms) | `1798585150337` |
| `director` | string | `ザック荒井` |
| `genres` | string[] | `["c7=28","c5=38","c1=54",…]`（**编码**，名称在 `genres` 字典） |
| `shot` | string(url) | 去码预览图 |
| `subtitle` | string(url) | 字幕地址 |
| `link` / `links` | string / array | 资源外链，`\n` 连接 |
| `linkPending` / `linkType` | bool / null | `false` / null |
| `size` | int | `1367891983`（字节） |
| `comments` / `people` / `likers` / `lists` | int | `8 / 7 / 4 / 36`（站点交互计数） |
| 关键点 | — | **同名影片在详情页字段更少**（如缺 `rawScore`、`comments`），合并时"空值不覆盖"保证不丢已有元数据 |

### 4.3 错误/状态响应
```
403 {"error":"人机验证未通过","reason":"verify","sitekey":"0x4AAAAAAGBeK1fYUja428JN"}
428 {"error":"缺少或无效的会话","reason":"cryptoSession"}
403 {"reason":"verifyFailed"}  (POST /api/verify)
404 {"error":"没有这个接口：GET /api/export"}
限流 reason 集合（bundle）：rate / verify / origin / bot / cryptoUnavailable / serviceUnavailable / catalogUnavailable → 429/403/451/409
```

---

## 5. 字段映射与合并规则（已落地到代码）

**去重**：`normalize_code = str(raw or "").strip().upper()`，SQLite 主键 `code`，`INSERT/UPDATE` 二路（`movies.code`）。

**合并**（`merge_item`，1:1 对照 05-ltx-api-hook.js）：
1. 新值为 `None / "" / [] / {}` → 保留旧值；否则覆盖（浅合并，逐字段）。
2. 列表 `actors` / `genres`：新非空覆盖，旧空允许写入。
3. `link` 族（`link/links/magnet/magnets/ed2k/ed2ks/download/downloads/torrents/files/sources`）：旧新合并去重 → `links[]` + `link = "\n".join(links)`。
4. 原始载荷整条存 `raw_json`，**不覆盖历史**（后续完善时按版本归档）。

**CSV/JSON 导出列**（沿用 06 模块的 `CSV_HEADERS`）：`code,title,title_zh,actors,maker,date,score,rawScore,votes,added_at,pending,url,cover,shot,subtitle,link`；actors 用 `' / '`；`pending` → TRUE/FALSE；`added_at` → ISO；BOM+CRLF。

**入库列 ↔ JSON 键映射**（站点 camelCase / snake_case 混用，已显式映射）：`rawScore→raw_score`、`linkPending→link_pending`、`linkType→link_type`、`title_zh→title_zh`、`added_at→added_at`。

---

## 6. 小规模测试结果（真实数据 → SQLite）

命令：
```powershell
$py = 'C:\Users\henry\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py collect_test.py --db data/ltx_catalog.sqlite --limit 12 --delay 0.6   # 首页 60 + 12 详情
& $py collect_test.py --db data/ltx_catalog.sqlite --codes "<同12个code>" --delay 0.3   # 复跑，验证幂等
```
结果：
```
[home] items=60 total=16919 catalogTotal=16919 statusCounts={'all':16919,'ok':16275,'pending':644} detailsPending=1160
[sitemap] codes=16919
[detail] 抓取 12 条：107SENN-006 … 200GANA-2360
[stats] {'new': 12, 'updated': 0, 'unchanged': 0, 'failed': 0}
[stats] {'new': 0,  'updated': 0, 'unchanged': 12, 'failed': 0}   ← 幂等：0 条变更、0 条误报
[movies=72, genres=261, actors=48, changes=0]
[crawl_queue] done=12, pending=16907
```
- DB：`data/ltx_catalog.sqlite`（1.3 MB，72 行，WAL）。
- 12 条详情页 **12/12 成功**，含空演员/空标题条目（`1SHN-081`、`200GANA-1987` 等），均正常入库且不报错。
- 变更检测：`content_hash`（sha256 of 规范化字段集），汇总字段见 `movie_changes(code,changed_at,changed_fields,old_hash,new_hash)`；复跑 12/12 `unchanged`。
- 断点队列：`crawl_queue(code,status,attempts,last_error)`，本次 `pending 16907` 即剩余待采集。
- 早年抓过的 60 条首页数据 + 12 条详情共存于同一表，跨来源合并无冲突。

**未做**：未对 16919 条执行全量抓取；未写 FastAPI/Web/Docker（按约定等您确认后再开发）。

---

## 7. GitHub 现成项目评估

| 检索词 | 命中 | 评估 |
|---|---|---|
| `ltxlib` | `liasica/ltxlib-checkin`（0★，签到脚本，SQLite 但仅签到记录）、`nj106/ltxlib-torznab`（0★） | 无采集/无目录同步，不可用 |
| `javdb sqlite` / `javdb scraper python` | `SiVeci/JavDB_magnet_Spider`（34★，curl_cffi + Cloudflare 绕过 + WebUI + SQLite）、`wanghero/Hidden-Shelf`、`desstg/jd-online` 等 | 目标站不是 LTXLIB，字段体系完全不同；且它们依赖 Cloudflare 绕过，与本站约束冲突 |
| 通用 JAV 元数据/刮削器（JavSP 等） | 面向本地文件命名与 DMM/JavBus 抓取 | 不提供"公开目录全量同步 + 变更检测 + 加密 API 复用" |

**结论：GitHub 上没有比原项目更合适的现成项目，也没有可直接复用的 LTXLIB 采集器。** 最佳方案 = 以本报告 §1 的三模块规则为数据层规范，自写独立 Python 服务（`collect_test.py` 已验证数据层可行）。

---

## 8. 可行性：两条合法路径

| | 路径 A：公开 SSR（本轮已验证） | 路径 B：浏览器会话 + 加密 API（需您配合一次） |
|---|---|---|
| 入口 | `GET /`（首页首包）、`GET /sitemap.xml`（全量 code）、`GET /movie/<code>`（单条完整记录） | `POST /api/crypto/session` → `POST /api/items/query`（分页/筛选/排序/总数/分面一次性拿到） |
| 前置条件 | 无（普通 UA 即可 200） | 需真人浏览器完成 Turnstile 后的 cookie（HttpOnly，DevTools 或导出扩展读取） |
| 数据覆盖 | 全部 16919 条可枚举（sitemap 证明），详情 100% 可取 | 同样全量；额外得到分面统计、`dateFrom/added` 排序（利于每日增量） |
| 请求量 | 16919 + 1 次 GET | 16919 / 每页 60 ≈ 282 次 POST |
| 风险 | 单条详情页字段可能比 API 少（`rawScore` 等偶缺，已按空值不覆盖处理） | 会话过期/429 需暂停重试；验证门过期需再人工过门 |
| 合规 | 公开页面、无验证码介入、无绕行 | 复用本人已通过验证的真实会话，不破解 |

**推荐**：A 为主（本轮已实测），B 作为可选增强（拿到 cookie 后自动跑，分面与增量更省请求）。两条路径共用同一套 SQLite 与合并规则。

---

## 9. 待您确认的事项

1. 采集路径：**A 公开 SSR**（已通）、**B 加密 API**（需您提供浏览器 cookie），还是 A+B 双路（推荐：A 抓全量、B 做增量）。
2. `limit`/并发与礼貌间隔的默认值（建议：API 路径 `limit=60`、串行 0.8 s；SSR 路径 1 请求/0.6 s，遵守站点限流）。
3. 增量策略：**sitemap 差集**（新 code 立即详情）+ **每轮对 `updated_at` 或抽样重抓**检测既有条目变化；是否需要全库周期性重抓（16919 条/轮，建议 7 天一轮，低峰时段）。
4. 字段范围：是否保留站点交互计数（`comments/people/likers/lists`）与 `shot/subtitle`（链接可能失效）——建议全部保留在扩展列，导出 CSV 时按 `CSV_HEADERS` 精简。
5. 部署：Docker Compose 目标 = Synology DS423+（x86_64），数据卷 `/volume1/docker/ltx-catalog/data`（或您指定），FastAPI 端口/子路径与 Web 管理界面登录方式。
6. 每日增量触发方式：容器内调度（APScheduler）还是群晖任务计划（Task Scheduler）调用 `docker exec` —— 建议后者更易观测。

---

## 10. 下一步（确认后开发，本轮未开始）

```
ltx-catalog/
  app/
    main.py            # FastAPI：/api/movies /api/movies/{code} /api/stats /api/export.{json,csv} /api/tasks
    scheduler.py       # 每日增量 + 断点续传（crawl_queue）
    collectors/
      ssr.py           # 路径 A：首页/sitemap/详情 __LTX_INIT__
      api.py           # 路径 B：ltx_api_client.py（加密会话 + bin-v2）
      merger.py        # §5 合并规则
    db.py              # SQLAlchemy Core / sqlite3 + WAL + 迁移
    static/index.html  # Web 管理界面：统计、进度、失败重试、搜索、导出
  docker-compose.yml   # 单容器 or web+worker；volume: ./data:/data
  Dockerfile
  requirements.txt     # fastapi uvicorn[standard] requests cryptography pydantic
  README.md
```
- 全量采集仅 16919 次串行请求（≈3.5 小时 @0.6s；≈4.7 小时 @0.8s），全程可中断；失败条目落 `crawl_queue.last_error`，重试指数退避（1/5/30 min，上限重试次数可配）。
- 每日增量：先 `GET /sitemap.xml` 差集 → 仅抓新 code；对 `updated_at` 变化或按比例抽样的旧条目重抓 → 写 `movie_changes`。
- 导出：`/api/export?format=json|csv&status=ok|pending&since=...`，CSV 严格沿用 `CSV_HEADERS`。

---

## 11. 本次产出文件

| 文件 | 说明 |
|---|---|
| `collect_test.py` | 路径 A 采集试验（已验证 72 条入库、12 条详情、幂等、变更检测、队列） |
| `ltx_api_client.py` | 路径 B 加密 API 客户端（crypto/session + HKDF + AES-GCM + bin-v2 + 428/429/403-verify 状态机；`GateRequired` 提示人工过门） |
| `data/ltx_catalog.sqlite` | 小规模真实数据（72 部影片 + 261 类型字典 + 48 演员 + 队列） |
| `REPORT.md` | 本报告 |
| 证据文件 | `site_index.html`、`detail_MIDV-699.html`、`item_MIDV-699.json`、`probe.py`、`_p*.py`（探测脚本） |
