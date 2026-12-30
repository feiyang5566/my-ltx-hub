# -*- coding: utf-8 -*-
import json, requests, sys, io, concurrent.futures
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/159.0.0.0 Safari/537.36'
p=r'C:\Users\henry\Desktop\deepseek\handoff\源代码\chunshuge_downloader\data\proxies_builtin.json'
items=[x for x in json.load(open(p,encoding='utf-8')) if x.get('status')=='ok']
print('ok proxies',len(items))
def test(x):
    u=x['url']
    try:
        r=requests.get('http://www.fzhl.net/news/nvdml/mulu_1.html',
                       proxies={'http':u,'https':u},headers={'User-Agent':UA},timeout=15)
        return (x['host'],r.status_code,len(r.content),r.text[:60].replace('\n',' '))
    except Exception as e:
        return (x['host'],'ERR',0,type(e).__name__)
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
    for res in ex.map(test,items[:40]):
        if res[1]==200 or (isinstance(res[1],int) and res[1]!=403):
            print('HIT',res)
        else:
            pass
print('done')
