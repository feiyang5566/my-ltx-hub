# 🚀 色花堂磁力链接爬虫工具 v2.1.0

<div align="center">

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)
![React](https://img.shields.io/badge/React-18.0+-61dafb.svg)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ed.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)
![GitHub](https://img.shields.io/badge/GitHub-wyhfx%2Fsehuatang--crawler-brightgreen.svg)

**功能强大的磁力链接爬虫工具，支持多主题爬取、代理设置、定时任务和实时日志监控**

[快速开始](#-快速开始) • [功能特性](#-功能特性) • [使用指南](#-使用指南) • [技术架构](#-技术架构)

</div>

---

## 🎯 项目简介

色花堂磁力链接爬虫工具是一个基于Python + React的现代化Web应用，提供强大的磁力链接爬取功能。支持多主题、多模式、代理设置、定时任务等高级功能，让您轻松获取所需的磁力链接。

### ✨ 主要特性

- 🎭 **多主题支持** - 支持亚洲无码、亚洲有码、国产原创等7个主题
- 🔥 **双模式爬取** - 普通模式 + 热门模式，满足不同需求
- 📄 **批量页面爬取** - 支持指定页面范围，高效批量处理
- 🌐 **代理支持** - 支持HTTP/HTTPS/SOCKS5代理
- 💾 **代理持久化** - 代理设置自动保存，无需重复配置
- ⏰ **定时任务** - 支持每日、每周、间隔执行
- 📊 **实时日志** - 首页实时显示操作日志
- 🎨 **现代化UI** - 基于React + Ant Design的美观界面

## 🚀 快速开始

### 方式一：Docker运行（推荐）

```bash
# 拉取最新镜像
docker pull wyh3210277395/sehuatang-crawler:latest

# 运行容器
docker run -d \
  --name sehuatang-crawler \
  -p 5000:5000 \
  -v ./data:/app/data \
  -v ./logs:/app/logs \
  wyh3210277395/sehuatang-crawler:latest
```

### 方式二：Docker Compose运行

```yaml
# docker-compose.yml
version: '3.8'
services:
  sehuatang-crawler:
    image: wyh3210277395/sehuatang-crawler:latest
    container_name: sehuatang-crawler
    ports:
      - "5000:5000"
    environment:
      - FLASK_ENV=production
      - PYTHONUNBUFFERED=1
    volumes:
      - ./data:/app/data
      - ./logs:/app/logs
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:5000/api/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
```

```bash
# 启动服务
docker-compose up -d
```

### 方式三：本地开发运行

```bash
# 克隆项目
git clone https://github.com/wyhfx/sehuatang-crawler.git
cd sehuatang-crawler

# 安装Python依赖
pip install -r requirements.txt

# 安装前端依赖
cd frontend
npm install
npm run build
# 本地直接运行时，把构建产物放到后端的 static 目录
xcopy /E /I /Y build ..\static   # Windows
# cp -r build/. ../static/       # Linux / macOS
cd ..

# 运行应用
python app.py
```

### 运行环境变量

```bash
CRAWLER_HEADLESS=0                  # 0=有界面 Chrome（默认，可过 Cloudflare），1=无头模式
CHROME_PROFILE_DIR=./chrome_profile # 持久化浏览器配置目录，首次验证后可复用
CHROME_BINARY=C:\Program Files\Google\Chrome\Application\chrome.exe  # 可选，手动指定 Chrome
HOST=127.0.0.1                      # 默认仅本机访问；容器/局域网部署改为 0.0.0.0
PORT=5000
CORS_ORIGINS=                       # 默认关闭跨域；需要时填允许的来源，逗号分隔
```

> 本项目没有登录鉴权。默认只监听 `127.0.0.1`；不要把 `HOST=0.0.0.0` 的实例直接暴露到
> 不可信网络。局域网使用请自行加反向代理和访问控制。

> 站点当前启用了年龄确认页和 Cloudflare 挑战。程序使用普通 Chrome 进程（不通过
> ChromeDriver 自动化启动）+ DevTools Protocol 控制页面，因此手工点击验证可以生效。
> 无头模式通常无法通过，请保持默认的有界面模式，并保留 `chrome_profile` 目录以便复用
> 已通过的验证状态。首次运行如挑战长时间未自动通过，请在打开的 Chrome 窗口中手动完成一次验证。

Windows 上已提供 `start_local.bat`，会直接使用项目内 `.venv` 启动并打开 http://localhost:5000。

## 🌐 访问应用

启动成功后，打开浏览器访问：
```
http://localhost:5000
```

## 📖 使用指南

### 1️⃣ 基本爬取
1. 访问应用首页
2. 选择要爬取的主题
3. 选择爬取模式（普通/热门）
4. 设置页面范围（普通模式）
5. 配置代理（如需要）
6. 点击"开始爬取"

### 2️⃣ 代理设置
1. 点击左侧"设置"菜单
2. 在代理设置区域启用代理
3. 输入代理地址（格式：`http://host:port` 或 `socks5://host:port`）
4. 点击"保存代理设置"

### 3️⃣ 定时任务
1. 在设置页面点击"新建定时任务"
2. 配置任务名称、主题、模式、页面范围
3. 选择调度类型：
   - **每日执行**: 每天固定时间执行
   - **每周执行**: 每周固定时间执行
   - **间隔执行**: 按指定间隔时间执行
4. 设置执行时间
5. 保存任务

### 4️⃣ 任务监控
- **实时日志**: 首页实时显示操作日志
- **任务列表**: 查看所有爬取任务状态
- **下载结果**: 任务完成后可下载磁力链接文件

## 🏗️ 技术架构

### 后端技术栈
- **Python 3.9+**: 主要开发语言
- **Flask 2.0+**: Web框架
- **Selenium 4.0+**: 网页自动化
- **Chrome/ChromeDriver**: 浏览器引擎
- **BeautifulSoup4**: HTML解析

### 前端技术栈
- **React 18.0+**: 前端框架
- **Ant Design 5.0+**: UI组件库
- **dayjs**: 日期处理

### 容器化技术
- **Docker**: 容器化部署
- **多阶段构建**: 优化镜像大小
- **健康检查**: 自动监控服务状态

## 📊 功能对比

| 功能 | v1.0 | v2.0 | v2.1.0 |
|------|------|------|--------|
| 基础爬取 | ✅ | ✅ | ✅ |
| 多主题支持 | ✅ | ✅ | ✅ |
| 热门模式 | ❌ | ✅ | ✅ |
| 代理支持 | ❌ | ✅ | ✅ |
| 多页面爬取 | ❌ | ✅ | ✅ |
| 定时任务 | ❌ | ❌ | ✅ |
| 设置页面 | ❌ | ❌ | ✅ |
| 实时日志 | ❌ | ❌ | ✅ |

## 🔧 配置说明

### 环境变量
```bash
FLASK_ENV=production          # Flask环境
PYTHONUNBUFFERED=1           # Python输出缓冲
HTTP_PROXY=http://host:port  # HTTP代理
HTTPS_PROXY=http://host:port # HTTPS代理
NO_PROXY=localhost,127.0.0.1 # 不使用代理的地址
```

### 数据卷
```bash
./data:/app/data    # 爬取结果文件
./logs:/app/logs    # 应用日志文件
```

## 📝 更新日志

### v2.1.0 (2024-08-23) 🆕
- ✨ 新增设置页面
- ✨ 新增代理配置持久化
- ✨ 新增定时任务管理
- ✨ 新增实时日志显示
- ✨ 新增多页面导航
- 🔧 优化用户界面
- 🔧 修复下载文件名问题

### v2.0.0 (2024-08-23)
- ✨ 新增代理支持
- ✨ 新增多页面爬取
- ✨ 新增热门模式
- 🔧 移除Nginx依赖
- 🔧 优化Docker构建

### v1.0.0 (2024-08-23)
- 🎉 初始版本发布
- ✨ 基础爬取功能
- ✨ Web界面
- ✨ Docker支持

## 🔒 安全说明

<div align="center">

⚠️ **重要提醒**

</div>

- 🎓 本工具仅供学习和研究使用
- 📜 请遵守当地法律法规
- ⚠️ 使用者需自行承担使用风险
- 🚫 请勿用于商业用途

## 🤝 支持与反馈

如果您在使用过程中遇到问题或有改进建议，欢迎：

- 📧 [提交Issue](https://github.com/wyhfx/sehuatang-crawler/issues)
- 🔄 [提交Pull Request](https://github.com/wyhfx/sehuatang-crawler/pulls)
- 💬 参与讨论

## 📄 许可证

本项目采用 [MIT License](LICENSE) 许可证。

---

<div align="center">

**享受爬取之旅！** 🚀

Made with ❤️ by [wyhfx](https://github.com/wyhfx)

[![Docker Hub](https://img.shields.io/badge/Docker%20Hub-wyh3210277395%2Fsehuatang--crawler-blue.svg)](https://hub.docker.com/r/wyh3210277395/sehuatang-crawler)

</div>
