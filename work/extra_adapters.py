# -*- coding: utf-8 -*-
"""Extra adapters for UAA, Banshanren, Senhuang, and sxsy attachments."""
from __future__ import annotations
import base64, io, json, os, re, sys, time, threading, hashlib
from concurrent.futures import ThreadPoolExecutor
import requests
from lxml import html as LH
from PIL import Image, ImageDraw, ImageFont

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36')
UA143 = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
         '(KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36')

def atomic_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)

def atomic_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8-sig', newline='\r\n') as f:
        f.write(text)
    os.replace(tmp, path)

class AdapterError(Exception):
    pass

# ---------------------------------------------------------------- UAA
class UaaAdapter:
    name = 'UAA'
    def __init__(self, cache_root, cookie_file, browser_cookie_file, log=print, workers=2):
        self.root = os.path.join(cache_root, 'uaa')
        os.makedirs(self.root, exist_ok=True)
        self.log = log
        self.workers = workers
        self._rate_lock = threading.Lock()
        self._last_req = 0.0
        self.min_interval = 1.0
        # UAA labels each chapter either "游客" (guest-readable) or "注册会员"
        # (requires login). Sending login cookies to a guest chapter hides its
        # body, and omitting them on a member chapter hides its body too. Keep
        # two separate cookie sets and pick by the catalog label.
        raw = open(cookie_file, encoding='utf-8', errors='replace').read().strip()
        saved = {}
        for part in raw.replace('\n', ';').split(';'):
            if '=' in part:
                k, v = part.split('=', 1)
                saved[k.strip()] = v.strip()
        browser = {}
        try:
            for c in json.load(open(browser_cookie_file, encoding='utf-8')):
                if 'uaa' in c.get('domain', ''):
                    browser[c['name']] = c['value']
        except Exception as e:
            self.log('UAA browser cookies load failed: %s' % e)
        self.guest_cookies = {'cf_clearance': browser.get('cf_clearance') or saved.get('cf_clearance')}
        self.member_cookies = dict(saved, **browser)
        self.quota_exhausted = False
        self._local = threading.local()

    def _s(self, member=False):
        key = 's_member' if member else 's_guest'
        if not hasattr(self._local, key):
            s = requests.Session()
            s.headers.update({'User-Agent': UA, 'Accept-Language': 'zh-CN,zh;q=0.9',
                              'Referer': 'https://www.uaa.com/'})
            for k, v in (self.member_cookies if member else self.guest_cookies).items():
                s.cookies.set(k, v)
            setattr(self._local, key, s)
        return getattr(self._local, key)

    def _get(self, url, member=False, **kw):
        with self._rate_lock:
            now = time.time()
            wait = self.min_interval - (now - self._last_req)
            if wait > 0:
                time.sleep(wait)
            self._last_req = time.time()
        return self._s(member).get(url, **kw)

    def get_catalog(self, display_id, force=False):
        path = os.path.join(self.root, 'meta', '%s.json' % display_id)
        if not force and os.path.exists(path):
            try:
                m = json.load(open(path, encoding='utf-8'))
                if m.get('chapters'):
                    return m
            except Exception:
                pass
        r = self._get('https://www.uaa.com/novel/intro?id=%s' % display_id, timeout=30)
        if r.status_code != 200:
            raise AdapterError('UAA intro HTTP %s' % r.status_code)
        doc = LH.fromstring(r.text)
        title = doc.xpath('string(//title)')
        links = []
        seen = set()
        for a in doc.xpath('//a[contains(@href,"/novel/chapter?id=")]'):
            href = a.get('href')
            cid = href.split('id=', 1)[-1].split('&')[0]
            if not cid or cid in seen:
                continue
            seen.add(cid)
            t = ''.join(a.itertext()).strip()
            t = re.split(r'\d+字', t)[0].strip()
            links.append({'cid': cid, 'title': t, 'member': '注册会员' in t})
        if not links:
            raise AdapterError('UAA catalog empty: %s' % title[:80])
        meta = {'display_id': str(display_id), 'title': title, 'chapters': links}
        atomic_json(path, meta)
        return meta

    def _fetch_one(self, cid, title, force=False, member=False):
        path = os.path.join(self.root, 'chapters', '%s.json' % cid)
        if not force and os.path.exists(path):
            try:
                j = json.load(open(path, encoding='utf-8'))
                if j.get('content'):
                    return j
            except Exception:
                pass
        r = None
        order = [member, not member]
        for attempt in range(6):
            if self.quota_exhausted:
                raise AdapterError('UAA 每日免费观看额度已用完，请明日再试或开通 VIP')
            use_member = order[attempt % 2]
            r = self._get('https://www.uaa.com/novel/chapter?id=%s' % cid,
                          member=use_member, timeout=40)
            if r.status_code == 200 and '以下正文内容已隐藏' not in r.text:
                break
            if r.status_code == 200 and '免费观看额度' in r.text:
                self.quota_exhausted = True
                raise AdapterError('UAA 每日免费观看额度已用完，请明日再试或开通 VIP')
            time.sleep(1 + attempt)
        if r is None or r.status_code != 200:
            raise AdapterError('UAA chapter HTTP %s' % (getattr(r, 'status_code', '-')))
        if '以下正文内容已隐藏' in r.text:
            raise AdapterError('UAA chapter still hidden after retries: %s' % cid)
        doc = LH.fromstring(r.text)
        h1 = doc.xpath('string(//h1[contains(@class,"reader-chap")])').strip()
        ps = doc.xpath('//div[contains(@class,"reader-body")]/p')
        paras = []
        for p in ps:
            txt = ''.join(p.itertext()).strip()
            if not txt:
                continue
            if '以下正文内容已隐藏' in txt:
                continue
            paras.append(txt)
        content = '\n'.join(paras)
        if not content:
            raise AdapterError('UAA chapter empty: %s' % cid)
        obj = {'cid': cid, 'title': h1 or title, 'content': content}
        atomic_json(path, obj)
        return obj

    def download(self, display_id, progress=None, stop_event=None):
        meta = self.get_catalog(display_id)
        chapters = meta['chapters']
        n = len(chapters)
        results = [None] * n
        lock = threading.Lock()
        state = {'done': 0, 'err': ''}
        def work(i):
            if stop_event is not None and stop_event.is_set():
                return
            try:
                obj = self._fetch_one(chapters[i]['cid'], chapters[i]['title'],
                                      member=chapters[i].get('member', False))
                results[i] = obj
                with lock:
                    state['done'] += 1
                    d = state['done']
                if progress:
                    progress(d, n)
            except Exception as e:
                with lock:
                    state['err'] = str(e)
                    if '额度已用完' in str(e):
                        self.quota_exhausted = True
        with ThreadPoolExecutor(max_workers=self.workers) as ex:
            list(ex.map(work, range(n)))
        blocks = []
        for i, r in enumerate(results):
            if not r:
                continue
            blocks.append('%s\n%s' % (r.get('title') or chapters[i]['title'], r['content'].strip()))
        missing = n - len(blocks)
        return {'source': 'uaa', 'source_name': 'UAA', 'chapters': blocks,
                'expected': n, 'got': len(blocks), 'chars': sum(len(b) for b in blocks),
                'complete': missing == 0,
                'reason': (state['err'] + ' ' if state['err'] else '') + ('缺 %d/%d 章' % (missing, n) if missing else '')}

# ---------------------------------------------------------------- Banshanren
class BanshanrenAdapter:
    name = '搬山人'
    def __init__(self, cache_root, log=print, workers=2):
        self.root = os.path.join(cache_root, 'banshanren')
        os.makedirs(self.root, exist_ok=True)
        self.log = log
        self.workers = workers
        self._local = threading.local()
    def _s(self):
        if not hasattr(self._local, 's'):
            s = requests.Session()
            s.headers.update({'User-Agent': UA143, 'Accept-Language': 'zh-CN,zh;q=0.9',
                              'Referer': 'https://www.banshanren.com/'})
            self._local.s = s
        return self._local.s
    def get_catalog(self, slug, force=False):
        path = os.path.join(self.root, 'meta', '%s.json' % slug)
        if not force and os.path.exists(path):
            try:
                m = json.load(open(path, encoding='utf-8'))
                if m.get('chapters'):
                    return m
            except Exception:
                pass
        r = self._s().get('https://www.banshanren.com/novel/%s' % slug, timeout=30)
        if r.status_code != 200:
            raise AdapterError('Banshanren intro HTTP %s' % r.status_code)
        doc = LH.fromstring(r.text)
        links = []
        seen = set()
        for a in doc.xpath('//a[contains(@href,"/novel/%s/")]' % slug):
            href = a.get('href')
            m = re.search(r'/novel/%s/(\d+)$' % re.escape(slug), href)
            if not m:
                continue
            cid = m.group(1)
            if cid in seen:
                continue
            t = ''.join(a.itertext()).strip()
            if t in ('开始阅读', '阅读全文 >') or not t:
                continue
            seen.add(cid)
            links.append({'cid': cid, 'title': t})
        if not links:
            raise AdapterError('Banshanren catalog empty: %s' % slug)
        meta = {'slug': slug, 'title': doc.xpath('string(//title)'), 'chapters': links}
        atomic_json(path, meta)
        return meta
    def _fetch_one(self, slug, cid, title, force=False):
        path = os.path.join(self.root, 'chapters', '%s_%s.json' % (slug, cid))
        if not force and os.path.exists(path):
            try:
                j = json.load(open(path, encoding='utf-8'))
                c = j.get('content') or ''
                if len(c) >= 800 and c[:80] not in c[80:]:
                    return j
            except Exception:
                pass
        content = ''
        for attempt in range(6):
            r = self._s().get('https://www.banshanren.com/novel/%s/%s' % (slug, cid), timeout=40)
            if r.status_code != 200:
                time.sleep(1 + attempt)
                continue
            doc = LH.fromstring(r.content.decode('utf-8', 'replace'))
            box = doc.xpath('//div[contains(@class,"chapter_content_box")]')
            if not box:
                time.sleep(1 + attempt)
                continue
            h2 = box[0].xpath('string(.//h2)').strip()
            paras = []
            for p in box[0].xpath('.//p'):
                for sp in p.xpath('.//span'):
                    sp.drop_tree()
                txt = ''.join(p.itertext()).strip()
                if txt:
                    paras.append(txt)
            candidate = '\n'.join(paras)
            if len(candidate) > len(content):
                content = candidate
            if len(content) >= 800 and content[:80] not in content[80:]:
                break
            time.sleep(1 + attempt)
        if not content:
            raise AdapterError('Banshanren chapter empty: %s' % cid)
        obj = {'cid': cid, 'title': h2 or title, 'content': content}
        atomic_json(path, obj)
        return obj
    def download(self, slug, progress=None, stop_event=None):
        meta = self.get_catalog(slug)
        chapters = meta['chapters']
        n = len(chapters)
        results = [None] * n
        lock = threading.Lock()
        state = {'done': 0, 'err': ''}
        def work(i):
            if stop_event is not None and stop_event.is_set():
                return
            try:
                obj = self._fetch_one(slug, chapters[i]['cid'], chapters[i]['title'])
                results[i] = obj
                with lock:
                    state['done'] += 1
                    d = state['done']
                if progress:
                    progress(d, n)
            except Exception as e:
                with lock:
                    state['err'] = str(e)
        with ThreadPoolExecutor(max_workers=self.workers) as ex:
            list(ex.map(work, range(n)))
        blocks = []
        for i, r in enumerate(results):
            if not r:
                continue
            blocks.append('%s\n%s' % (r.get('title') or chapters[i]['title'], r['content'].strip()))
        missing = n - len(blocks)
        return {'source': 'banshanren', 'source_name': '搬山人', 'chapters': blocks,
                'expected': n, 'got': len(blocks), 'chars': sum(len(b) for b in blocks),
                'complete': missing == 0,
                'reason': (state['err'] + ' ' if state['err'] else '') + ('缺 %d/%d 章' % (missing, n) if missing else '')}

# ---------------------------------------------------------------- Senhuang glyph decoder
import numpy as np

class IbbsAdapter:
    name = 'iBBS'
    def __init__(self, cache_root, log=print, workers=2):
        self.root = os.path.join(cache_root, 'ibbs')
        os.makedirs(self.root, exist_ok=True)
        self.log = log
        self.workers = workers
        self._lock = threading.Lock()
        self._last = 0.0
        self._local = threading.local()
    def _s(self):
        if not hasattr(self._local, 's'):
            s = requests.Session()
            s.headers.update({'User-Agent': UA143, 'Accept-Language': 'zh-CN,zh;q=0.9',
                              'Referer': 'https://www.ibbs.pro/'})
            self._local.s = s
        return self._local.s
    def get_catalog(self, tid, force=False):
        path = os.path.join(self.root, 'meta', '%s.json' % tid)
        if not force and os.path.exists(path):
            try:
                m = json.load(open(path, encoding='utf-8'))
                if m.get('chapters'):
                    return m
            except Exception:
                pass
        r = self._s().get('https://www.ibbs.pro/thread/%s?view=catalog' % tid, timeout=30)
        if r.status_code != 200:
            raise AdapterError('iBBS catalog HTTP %s' % r.status_code)
        doc = LH.fromstring(r.text)
        m = re.search(r'全部章节\s*·\s*(\d+)', doc.text_content())
        total = int(m.group(1)) if m else 0
        chapters = [{'cid': str(i), 'title': '第 %d 章' % i} for i in range(1, total + 1)]
        if not chapters:
            raise AdapterError('iBBS catalog empty: %s' % tid)
        meta = {'tid': tid, 'title': doc.xpath('string(//title)'), 'chapters': chapters}
        atomic_json(path, meta)
        return meta
    def _fetch_one(self, tid, cid, title, force=False):
        path = os.path.join(self.root, 'chapters', '%s_%s.json' % (tid, cid))
        if not force and os.path.exists(path):
            try:
                j = json.load(open(path, encoding='utf-8'))
                if j.get('content'):
                    return j
            except Exception:
                pass
        r = None
        for attempt in range(6):
            with self._lock:
                wait = 1.2 - (time.time() - self._last)
                if wait > 0:
                    time.sleep(wait)
                self._last = time.time()
            r = self._s().get('https://www.ibbs.pro/thread/%s?chapter=%s' % (tid, cid), timeout=40)
            if r.status_code == 200:
                break
            time.sleep(3 + attempt * 3)
        if r is None or r.status_code != 200:
            raise AdapterError('iBBS chapter HTTP %s' % (getattr(r, 'status_code', '-')))
        doc = LH.fromstring(r.text)
        h1 = doc.xpath('string(//h1)').strip()
        box = doc.xpath('//div[contains(@class,"novel-chapter-content")]')
        if not box:
            raise AdapterError('iBBS chapter body missing: %s' % cid)
        txt = re.sub(r'[\u3000\xa0]+', '', box[0].text_content())
        paras = [x.strip() for x in txt.replace('\r', '').split('\n') if x.strip()]
        content = '\n'.join(paras)
        if not content:
            raise AdapterError('iBBS chapter empty: %s' % cid)
        obj = {'cid': cid, 'title': h1 or title, 'content': content}
        atomic_json(path, obj)
        return obj
    def download(self, tid, progress=None, stop_event=None):
        meta = self.get_catalog(tid)
        chapters = meta['chapters']
        n = len(chapters)
        results = [None] * n
        lock = threading.Lock()
        state = {'done': 0, 'err': ''}
        def work(i):
            if stop_event is not None and stop_event.is_set():
                return
            try:
                obj = self._fetch_one(tid, chapters[i]['cid'], chapters[i]['title'])
                results[i] = obj
                with lock:
                    state['done'] += 1
                    d = state['done']
                if progress:
                    progress(d, n)
            except Exception as e:
                with lock:
                    state['err'] = str(e)
        with ThreadPoolExecutor(max_workers=self.workers) as ex:
            list(ex.map(work, range(n)))
        blocks = []
        for i, r in enumerate(results):
            if not r:
                continue
            blocks.append('%s\n%s' % (r.get('title') or chapters[i]['title'], r['content'].strip()))
        missing = n - len(blocks)
        return {'source': 'ibbs', 'source_name': 'iBBS', 'chapters': blocks,
                'expected': n, 'got': len(blocks), 'chars': sum(len(b) for b in blocks),
                'complete': missing == 0,
                'reason': (state['err'] + ' ' if state['err'] else '') + ('缺 %d/%d 章' % (missing, n) if missing else '')}

class GlyphDecoder:
    def __init__(self, cache_file=None):
        self.cache_file = cache_file or os.path.join('work', 'glyph_map.json')
        self.map = {}
        if os.path.exists(self.cache_file):
            try:
                self.map = json.load(open(self.cache_file, encoding='utf-8'))
            except Exception:
                self.map = {}
        self.font_path = 'C:/Windows/Fonts/msyh.ttc'
        self.size = 16
        self._matrix = None
        self._chars = None
        self._lock = threading.Lock()
    def _charset(self):
        chars = set()
        for i in range(32, 127):
            chars.add(chr(i))
        chars.update('，。！？；：、“”‘’（）《》〈〉【】—…·～「」『』〔〕＋－×÷％℃')
        for hi in range(0xB0, 0xF8):
            for lo in range(0xA1, 0xFF):
                try:
                    ch = bytes([hi, lo]).decode('gb2312')
                    if len(ch) == 1:
                        chars.add(ch)
                except Exception:
                    pass
        return ''.join(sorted(chars))
    def _build(self):
        if self._matrix is not None:
            return
        chars = self._charset()
        f = ImageFont.truetype(self.font_path, self.size)
        vecs = []
        good = []
        for ch in chars:
            im = Image.new('L', (28, 28), 255)
            d = ImageDraw.Draw(im)
            d.text((4, 4), ch, font=f, fill=0)
            a = 255 - np.array(im, dtype=np.float32)
            ys, xs = np.where(a > 8)
            if len(xs) == 0:
                continue
            crop = a[ys.min():ys.max()+1, xs.min():xs.max()+1]
            if crop.shape[0] > 24 or crop.shape[1] > 24:
                continue
            v = np.zeros((24, 24), dtype=np.float32)
            v[:crop.shape[0], :crop.shape[1]] = crop
            v = v.ravel()
            v -= v.mean()
            n = np.sqrt((v * v).sum())
            if n < 1e-6:
                continue
            vecs.append(v / n)
            good.append(ch)
        self._matrix = np.stack(vecs)
        self._chars = good
    def decode_bytes(self, data):
        im = Image.open(io.BytesIO(data)).convert('L')
        a = 255 - np.array(im, dtype=np.float32)
        ys, xs = np.where(a > 8)
        if len(xs) == 0:
            return ''
        crop = a[ys.min():ys.max()+1, xs.min():xs.max()+1]
        if crop.shape[0] > 24 or crop.shape[1] > 24:
            return ''
        v = np.zeros((24, 24), dtype=np.float32)
        v[:crop.shape[0], :crop.shape[1]] = crop
        v = v.ravel(); v -= v.mean()
        n = np.sqrt((v * v).sum())
        if n < 1e-6:
            return ''
        v = v / n
        with self._lock:
            self._build()
            scores = self._matrix @ v
            idx = int(scores.argmax())
            score = float(scores[idx])
            return self._chars[idx] if score >= 0.85 else ''
    def decode_file(self, path):
        if path in self.map:
            return self.map[path]
        r = requests.get('http://136.243.15.95:2323' + path, headers={'User-Agent': UA143}, timeout=20)
        if r.status_code != 200:
            return ''
        ch = self.decode_bytes(r.content)
        self.map[path] = ch
        try:
            atomic_json(self.cache_file, self.map)
        except Exception:
            pass
        return ch

import numpy as np

class SenhuangAdapter:
    name = '森煌'
    def __init__(self, cache_root, log=print, workers=2, glyph_decoder=None):
        self.root = os.path.join(cache_root, 'senhuang')
        os.makedirs(self.root, exist_ok=True)
        self.log = log
        self.workers = workers
        self.decoder = glyph_decoder or GlyphDecoder()
        self._local = threading.local()
    def _s(self):
        if not hasattr(self._local, 's'):
            s = requests.Session()
            s.headers.update({'User-Agent': UA143, 'Accept-Language': 'zh-CN,zh;q=0.9'})
            self._local.s = s
        return self._local.s
    def get_catalog(self, book_id, force=False):
        path = os.path.join(self.root, 'meta', '%s.json' % book_id)
        if not force and os.path.exists(path):
            try:
                m = json.load(open(path, encoding='utf-8'))
                if m.get('chapters'):
                    return m
            except Exception:
                pass
        r = self._s().get('http://136.243.15.95:2323/book/%s/' % book_id, timeout=30)
        if r.status_code != 200:
            raise AdapterError('Senhuang intro HTTP %s' % r.status_code)
        doc = LH.fromstring(r.text)
        links = []
        seen = set()
        for a in doc.xpath('//a[contains(@href,"/read/%s/")]' % book_id):
            href = a.get('href')
            m = re.search(r'/read/%s/(\d+)\.html$' % re.escape(book_id), href)
            if not m:
                continue
            cid = m.group(1)
            if cid in seen:
                continue
            t = ''.join(a.itertext()).strip()
            if t in ('开始阅读', '最近阅读') or not t:
                continue
            seen.add(cid)
            num = None
            mm = re.search(r'第\s*(\d+)', t)
            if mm:
                num = int(mm.group(1))
            links.append({'cid': cid, 'title': t, 'num': num})
        if not links:
            raise AdapterError('Senhuang catalog empty: %s' % book_id)
        links.sort(key=lambda x: (x['num'] if x['num'] is not None else 10**9, x['cid']))
        meta = {'book_id': str(book_id), 'title': doc.xpath('string(//title)'), 'chapters': links}
        atomic_json(path, meta)
        return meta
    def _page_text(self, book_id, cid, page=1):
        url = 'http://136.243.15.95:2323/read/%s/%s%s.html' % (book_id, cid, '' if page == 1 else '_%d' % page)
        r = self._s().get(url, timeout=40)
        if r.status_code != 200:
            raise AdapterError('Senhuang chapter HTTP %s' % r.status_code)
        doc = LH.fromstring(r.content.decode('utf-8', 'replace'))
        art = doc.xpath('//article[@id="article"]')
        if not art:
            raise AdapterError('Senhuang article missing: %s' % cid)
        paras = []
        for p in art[0].xpath('./p'):
            style = (p.get('style') or '').replace(' ', '').lower()
            txt = ''.join(p.itertext()).strip()
            if 'color:red' in style and ('Loading' in txt or '内容未加载' in txt or '推荐使用' in txt):
                continue
            parts = []
            for el in p.iter():
                if el.tag == 'img':
                    src = el.get('src') or ''
                    if src.startswith('/wenzi/'):
                        ch = self.decoder.decode_file(src)
                        if ch:
                            parts.append(ch)
                elif el.text:
                    parts.append(el.text)
                if el.tail:
                    parts.append(el.tail)
            txt2 = ''.join(parts).strip()
            if txt2:
                paras.append(txt2)
        next_url = doc.xpath('string(//a[@id="next_url"]/@href)')
        return '\n'.join(paras), next_url
    def _fetch_one(self, book_id, cid, title, force=False):
        book_id = str(book_id)
        path = os.path.join(self.root, 'chapters', '%s_%s.json' % (book_id, cid))
        if not force and os.path.exists(path):
            try:
                j = json.load(open(path, encoding='utf-8'))
                if j.get('content'):
                    return j
            except Exception:
                pass
        page_url = 'http://136.243.15.95:2323/read/%s/%s.html' % (book_id, cid)
        r = self._s().get(page_url, timeout=40)
        if r.status_code != 200:
            raise AdapterError('Senhuang chapter page HTTP %s' % r.status_code)
        h = r.content.decode('utf-8', 'replace')
        m = re.search(r'\$\.get\("([^"]+)"\+"([^"]+)"', h)
        if not m:
            raise AdapterError('Senhuang content token missing: %s' % cid)
        ajax_path = m.group(1) + m.group(2)
        ar = self._s().get('http://136.243.15.95:2323' + ajax_path,
                           headers={'Referer': page_url}, timeout=40)
        if ar.status_code != 200:
            raise AdapterError('Senhuang content HTTP %s' % ar.status_code)
        if '请求已过期' in ar.text:
            raise AdapterError('Senhuang content token expired: %s' % cid)
        frag = LH.fragment_fromstring(ar.text, create_parent='div')
        paras = []
        for p in frag.xpath('.//p'):
            txt = ''.join(p.itertext()).strip()
            if not txt:
                continue
            if 'Loading' in txt or '内容未加载' in txt or '推荐使用' in txt:
                continue
            paras.append(txt)
        content = '\n'.join(paras).strip()
        if not content:
            raise AdapterError('Senhuang chapter empty: %s' % cid)
        obj = {'cid': cid, 'title': title, 'content': content}
        atomic_json(path, obj)
        return obj
    def download(self, book_id, progress=None, stop_event=None):
        book_id = str(book_id)
        meta = self.get_catalog(book_id)
        chapters = meta['chapters']
        n = len(chapters)
        results = [None] * n
        lock = threading.Lock()
        state = {'done': 0, 'err': ''}
        def work(i):
            if stop_event is not None and stop_event.is_set():
                return
            try:
                obj = self._fetch_one(book_id, chapters[i]['cid'], chapters[i]['title'])
                results[i] = obj
                with lock:
                    state['done'] += 1
                    d = state['done']
                if progress:
                    progress(d, n)
            except Exception as e:
                with lock:
                    state['err'] = str(e)
        with ThreadPoolExecutor(max_workers=self.workers) as ex:
            list(ex.map(work, range(n)))
        blocks = []
        for i, r in enumerate(results):
            if not r:
                continue
            blocks.append('%s\n%s' % (r.get('title') or chapters[i]['title'], r['content'].strip()))
        missing = n - len(blocks)
        return {'source': 'senhuang', 'source_name': '森煌', 'chapters': blocks,
                'expected': n, 'got': len(blocks), 'chars': sum(len(b) for b in blocks),
                'complete': missing == 0,
                'reason': (state['err'] + ' ' if state['err'] else '') + ('缺 %d/%d 章' % (missing, n) if missing else '')}
