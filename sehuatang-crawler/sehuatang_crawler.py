import json
import logging
import os
import random
import re
import shutil
import socket
import subprocess
import sys
import threading
import time

import requests
import websocket
from bs4 import BeautifulSoup

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CRAWL_LOCK = threading.Lock()


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _find_chrome_binary():
    """定位本机 Chrome；可用 CHROME_BINARY 环境变量覆盖。"""
    env_path = os.environ.get("CHROME_BINARY") or os.environ.get("CHROME_PATH")
    if env_path and os.path.isfile(env_path):
        return env_path

    if os.name == "nt":
        try:
            import winreg
            locations = [
                (winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"),
                (winreg.HKEY_CURRENT_USER,
                 r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"),
            ]
            for root, path in locations:
                try:
                    with winreg.OpenKey(root, path) as key:
                        value, _ = winreg.QueryValueEx(key, None)
                    value = str(value).strip('"')
                    if value and os.path.isfile(value):
                        return value
                except OSError:
                    continue
        except ImportError:
            pass

    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate

    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found

    raise RuntimeError("未找到 Chrome 浏览器，请安装 Google Chrome 或设置 CHROME_BINARY")


class ChromeSession:
    """用普通 Chrome 进程 + DevTools Protocol 控制页面。

    不使用 Selenium/ChromeDriver 的自动化启动参数，避免被 Cloudflare
    判定为自动程序；人工在窗口里点击验证也能真实生效。
    """

    def __init__(self, profile_dir, headless=False, proxy=None):
        self.profile_dir = profile_dir
        self.headless = headless
        self.proxy = proxy
        self.process = None
        self.port = None
        self.ws = None
        self._msg_id = 0

    def start(self):
        chrome = _find_chrome_binary()
        self.port = _free_port()
        args = [
            chrome,
            f"--remote-debugging-port={self.port}",
            f"--user-data-dir={self.profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--window-size=1366,900",
            "--lang=zh-CN",
        ]
        if self.headless:
            args.append("--headless=new")
        if os.name != "nt":
            args.extend(["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        if self.proxy:
            args.append(f"--proxy-server={self.proxy}")
        args.append("about:blank")

        self.process = subprocess.Popen(
            args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )

        target = None
        deadline = time.time() + 40
        while time.time() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError(
                    "Chrome 启动后立即退出，可能 chrome_profile 正被另一个 Chrome 使用"
                )
            try:
                pages = requests.get(
                    f"http://127.0.0.1:{self.port}/json", timeout=2
                ).json()
                pages = [
                    item for item in pages
                    if item.get("type") == "page" and item.get("webSocketDebuggerUrl")
                ]
                if pages:
                    target = pages[0]
                    break
            except Exception:
                pass
            time.sleep(1)

        if not target:
            raise RuntimeError("Chrome 调试端口未就绪")

        self.ws = websocket.create_connection(
            target["webSocketDebuggerUrl"], timeout=20, suppress_origin=True
        )
        self._cmd("Page.enable")
        self._cmd("Runtime.enable")
        self._cmd("Network.enable")

    def _cmd(self, method, params=None, timeout=30):
        self._msg_id += 1
        msg_id = self._msg_id
        self.ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
        deadline = time.time() + timeout
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                raise TimeoutError(f"CDP 命令超时: {method}")
            self.ws.settimeout(max(0.5, remaining))
            try:
                raw = self.ws.recv()
            except websocket.WebSocketTimeoutException:
                raise TimeoutError(f"CDP 命令超时: {method}")
            if not raw:
                continue
            data = json.loads(raw)
            if data.get("id") != msg_id:
                continue
            if "error" in data:
                raise RuntimeError(f"CDP {method} 失败: {data['error']}")
            return data.get("result", {})

    def navigate(self, url):
        self._cmd("Page.navigate", {"url": url})

    def reload(self):
        self._cmd("Page.reload")

    def evaluate(self, expression, timeout=15):
        result = self._cmd(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True, "awaitPromise": True},
            timeout=timeout,
        )
        if "exceptionDetails" in result:
            return None
        return result.get("result", {}).get("value")

    def title(self):
        return self.evaluate("document.title") or ""

    def html(self):
        return self.evaluate("document.documentElement.outerHTML") or ""

    def set_cookie(self, name, value, domain):
        self._cmd("Network.setCookie", {
            "name": name,
            "value": value,
            "domain": domain,
            "path": "/",
        })

    def close(self):
        ws = self.ws
        self.ws = None
        if ws is not None:
            try:
                self._msg_id += 1
                ws.send(json.dumps({"id": self._msg_id, "method": "Browser.close"}))
            except Exception:
                pass
            try:
                ws.close()
            except Exception:
                pass

        process = self.process
        self.process = None
        if process is not None and process.poll() is None:
            try:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(process.pid)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=10,
                    )
                else:
                    process.terminate()
                    process.wait(timeout=5)
            except Exception:
                try:
                    process.kill()
                except Exception:
                    pass


class SehuatangCrawler:
    def __init__(self, proxy=None):
        self.driver = None
        self.session = None
        self.progress_callback = None
        self.proxy = proxy
        self.logs = []
        self.themes = {
            "36": {"name": "亚洲无码", "url": "https://sehuatang.org/forum-36-1.html", "hot": "https://sehuatang.org/forum.php?mod=forumdisplay&fid=36&filter=heat&orderby=heats"},
            "37": {"name": "亚洲有码", "url": "https://sehuatang.org/forum-37-1.html", "hot": None},
            "2": {"name": "国产原创", "url": "https://sehuatang.org/forum-2-1.html", "hot": "https://sehuatang.org/forum.php?mod=forumdisplay&fid=2&filter=heat&orderby=heats"},
            "103": {"name": "高清中文字幕", "url": "https://sehuatang.org/forum-103-1.html", "hot": "https://sehuatang.org/forum.php?mod=forumdisplay&fid=103&filter=heat&orderby=heats"},
            "104": {"name": "素人原创", "url": "https://sehuatang.org/forum-104-1.html", "hot": None},
            "39": {"name": "动漫原创", "url": "https://sehuatang.org/forum-39-1.html", "hot": None},
            "152": {"name": "韩国主播", "url": "https://sehuatang.org/forum-152-1.html", "hot": "https://sehuatang.org/forum.php?mod=forumdisplay&fid=152&filter=heat&orderby=heats"},
        }
        # 默认有界面模式：Cloudflare 的 Turnstile 自动化检测在无头模式下无法稳定通过
        self.headless = os.environ.get("CRAWLER_HEADLESS", "0") == "1"
        if (sys.platform.startswith("linux") and not os.environ.get("DISPLAY")
                and not self.headless):
            self.headless = True
        self.profile_dir = os.environ.get(
            "CHROME_PROFILE_DIR", os.path.join(BASE_DIR, "chrome_profile")
        )

    def add_log(self, message, level="INFO"):
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] {level}: {message}"
        self.logs.append(log_entry)
        logging.info(message)

    def get_logs(self):
        return self.logs

    def set_progress_callback(self, callback):
        self.progress_callback = callback

    def setup_driver(self):
        """启动普通 Chrome 进程并连接 CDP。"""
        if self.headless:
            self.add_log("使用无头模式；该模式可能无法通过 Cloudflare 挑战", "WARNING")
        else:
            self.add_log("使用有界面 Chrome（可人工完成年龄确认/Cloudflare 验证）")

        if self.proxy:
            self.add_log(f"使用代理: {self.proxy}")

        try:
            chrome_binary = _find_chrome_binary()
        except Exception as exc:
            self.add_log(str(exc), "ERROR")
            raise

        self.add_log(f"Chrome 路径: {chrome_binary}")
        self.add_log(f"浏览器配置目录: {self.profile_dir}")
        session = ChromeSession(
            self.profile_dir, headless=self.headless, proxy=self.proxy
        )
        session.start()
        self.session = session
        self.driver = session
        return session

    def _pass_age_gate(self):
        """处理“确认访问 / Continue”年龄确认页。"""
        source = self.session.html()
        match = re.search(r"safeid\s*=\s*'([^']+)'", source)
        if match:
            try:
                self.session.set_cookie("_safe", match.group(1), "sehuatang.org")
            except Exception as exc:
                self.add_log(f"写入 _safe Cookie 失败: {exc}", "WARNING")

        clicked = self.session.evaluate(
            "(function(){var b=document.querySelector('.enter-btn');"
            "if(b){b.click();return true;}return false;})()"
        )
        if clicked:
            self.add_log("已点击年龄确认按钮")
        else:
            self.session.reload()
            self.add_log("已刷新年龄确认页")

    @staticmethod
    def _is_challenge_title(title):
        title = title or ""
        return (
            "请稍候" in title
            or "Just a moment" in title
            or "Attention Required" in title
        )

    def _close_driver(self):
        session = self.session
        self.session = None
        self.driver = None
        if session is not None:
            try:
                session.close()
            except Exception:
                pass

    def fetch_page(self, url: str, retries: int = 3) -> str:
        """抓取页面并处理年龄确认与 Cloudflare 挑战。"""
        for attempt in range(retries):
            try:
                self.add_log(f"尝试抓取 {url} (第 {attempt + 1}/{retries} 次)")
                self.session.navigate(url)
                time.sleep(2)

                deadline = time.time() + 180
                gate_handled = False
                challenge_logged = False
                source = ""

                while time.time() < deadline:
                    try:
                        title = self.session.title()
                        source = self.session.html()
                    except Exception:
                        time.sleep(2)
                        continue

                    if len(source) < 15000 and (
                        "确认访问" in source or "enter-btn" in source
                    ):
                        if not gate_handled:
                            self._pass_age_gate()
                            gate_handled = True
                        time.sleep(3)
                        continue

                    if self._is_challenge_title(title):
                        if not challenge_logged:
                            self.add_log(
                                "检测到 Cloudflare 挑战，等待自动通过；"
                                "如长时间未通过，请在打开的浏览器窗口中手动完成验证",
                                "WARNING",
                            )
                            challenge_logged = True
                        time.sleep(2)
                        continue

                    if "SEHUATANG.ORG" in title.upper():
                        time.sleep(1)
                        continue

                    self.add_log(f"成功抓取 {url}")
                    return source

                if self._is_challenge_title(self.session.title()):
                    raise RuntimeError("Cloudflare 挑战未通过")
                if len(source) < 15000 and (
                    "确认访问" in source or "enter-btn" in source
                ):
                    raise RuntimeError("年龄确认页未通过")
                raise RuntimeError("等待页面内容超时")

            except Exception as e:
                self.add_log(
                    f"抓取 {url} 失败 (第 {attempt + 1}/{retries} 次): {str(e)}",
                    "ERROR",
                )
                if attempt < retries - 1:
                    wait_time = 2 ** (attempt + 1)
                    self.add_log(f"等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                else:
                    self.add_log(f"达到最大重试次数，跳过 {url}", "ERROR")
                    return ""
        return ""

    def extract_thread_urls(self, html: str) -> list:
        """从主页面提取所有主题的第一页链接，去重。"""
        soup = BeautifulSoup(html, 'html.parser')
        thread_urls = set()
        thread_base = {}

        patterns = [
            r'thread-\d+-\d+-\d+\.html',
            r'thread-\d+\.html',
            r'thread\.php\?tid=\d+',
            r'forum\.php\?mod=viewthread&tid=\d+'
        ]

        for a_tag in soup.find_all('a', href=True):
            href = a_tag.get('href', '')

            for pattern in patterns:
                if re.search(pattern, href):
                    if href.startswith('/'):
                        href = f"https://sehuatang.org{href}"
                    elif not href.startswith('http'):
                        href = f"https://sehuatang.org/{href}"

                    if 'thread-' in href and '.html' in href:
                        match = re.match(r'.*?(thread-\d+)-\d+-\d+\.html', href)
                        if match:
                            thread_id = match.group(1)
                            if thread_id not in thread_base:
                                full_url = f"https://sehuatang.org/{thread_id}-1-1.html"
                                thread_urls.add(full_url)
                                thread_base[thread_id] = full_url
                                self.add_log(f"找到主题第一页链接: {full_url}")
                    elif 'tid=' in href:
                        match = re.search(r'tid=(\d+)', href)
                        if match:
                            tid = match.group(1)
                            thread_id = f"thread-{tid}"
                            if thread_id not in thread_base:
                                full_url = f"https://sehuatang.org/{thread_id}-1-1.html"
                                thread_urls.add(full_url)
                                thread_base[thread_id] = full_url
                                self.add_log(f"找到主题第一页链接: {full_url}")
                    break

        if not thread_urls:
            self.add_log("未找到任何主题链接，检查HTML结构或选择器", "WARNING")

        return list(thread_urls)

    def extract_magnet_links(self, html: str) -> list:
        """从二级页面提取磁力链接（支持 btih 十六进制与 Base64 形式）。"""
        soup = BeautifulSoup(html, 'html.parser')
        magnet_links = []
        seen = set()
        pattern = r'magnet:\?xt=urn:[a-z0-9]+:[a-z0-9+/=]{16,}'

        for tag in soup.select('div.blockcode, div.t_msgfont, div.postcontent, div.message, p'):
            text = tag.get_text()
            for link in re.findall(pattern, text, re.IGNORECASE):
                if link not in seen:
                    seen.add(link)
                    magnet_links.append(link)

        for a_tag in soup.select('a'):
            href = a_tag.get('href', '').replace('&amp;', '&')
            match = re.match(pattern, href, re.IGNORECASE)
            if match and match.group(0) not in seen:
                seen.add(match.group(0))
                magnet_links.append(match.group(0))
        return magnet_links

    def crawl(self, theme_id: str, mode: str = '1', start_page: int = 1, end_page: int = 1, output_file: str = "magnet_links.txt"):
        """执行爬取任务，支持多页爬取。"""
        if theme_id not in self.themes:
            return {"success": False, "error": f"无效的主题ID: {theme_id}"}

        theme_info = self.themes[theme_id]
        self.add_log(f"开始爬取主题: {theme_info['name']} (ID: {theme_id})")
        self.add_log(f"爬取模式: {'热门' if mode == '2' else '普通'}")
        self.add_log(f"爬取页数: 第{start_page}页到第{end_page}页")

        if not CRAWL_LOCK.acquire(timeout=1800):
            return {
                "success": False,
                "error": "已有其他爬取任务正在运行，请稍后再试",
                "logs": self.logs,
            }

        try:
            self.setup_driver()

            all_magnet_links = set()
            total_threads = 0
            processed_threads = 0

            for page_num in range(start_page, end_page + 1):
                self.add_log(f"开始处理第 {page_num} 页")

                if mode == "2" and theme_info["hot"]:
                    start_url = f'{theme_info["hot"]}&page={page_num}'
                else:
                    start_url = theme_info["url"].replace("-1.html", f"-{page_num}.html")

                main_html = self.fetch_page(start_url)
                if not main_html:
                    self.add_log(f"无法访问第 {page_num} 页: {start_url}", "ERROR")
                    continue

                thread_urls = self.extract_thread_urls(main_html)
                if not thread_urls:
                    self.add_log(f"第 {page_num} 页未找到任何主题链接", "WARNING")
                    continue

                total_threads += len(thread_urls)
                self.add_log(f"第 {page_num} 页找到 {len(thread_urls)} 个主题")

                for i, thread_url in enumerate(thread_urls, 1):
                    self.add_log(f"处理第 {page_num} 页 {i}/{len(thread_urls)}: {thread_url}")
                    thread_html = self.fetch_page(thread_url)
                    if thread_html:
                        magnet_links = self.extract_magnet_links(thread_html)
                        if magnet_links:
                            all_magnet_links.update(magnet_links)
                            self.add_log(f"从 {thread_url} 提取到 {len(magnet_links)} 个磁力链接")

                    processed_threads += 1

                    if self.progress_callback:
                        self.progress_callback(processed_threads, total_threads, len(all_magnet_links))

                    # 放慢访问速度，降低触发 Cloudflare 的概率
                    time.sleep(random.uniform(2.0, 4.0))

            if all_magnet_links:
                with open(output_file, "w", encoding="utf-8") as f:
                    for link in sorted(all_magnet_links):
                        f.write(link + "\n")
                self.add_log(f"总共找到 {len(all_magnet_links)} 个磁力链接，已保存到 {output_file}")

                return {
                    "success": True,
                    "magnet_count": len(all_magnet_links),
                    "output_file": output_file,
                    "theme_name": theme_info["name"],
                    "logs": self.logs
                }
            else:
                return {"success": False, "error": "未找到任何磁力链接", "logs": self.logs}

        except Exception as e:
            self.add_log(f"爬取过程中发生错误: {str(e)}", "ERROR")
            return {"success": False, "error": str(e), "logs": self.logs}
        finally:
            self._close_driver()
            CRAWL_LOCK.release()
