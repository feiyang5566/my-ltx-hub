# -*- coding: utf-8 -*-
import json, sys, io, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
fn=r'C:\Users\henry\Desktop\deepseek\handoff\session_raw.jsonl'
for line in open(fn,encoding='utf-8',errors='replace'):
    if 'uaa' not in line.lower(): continue
    try: j=json.loads(line)
    except Exception: continue
    t=j.get('type')
    if t=='tool/call':
        args=j.get('arguments','')
        if 'uaa' in args.lower():
            print('CALL',j.get('seq'),j.get('name'),args[:1200].replace('\\n','\n'))
    elif t=='tool/result':
        msg=j.get('data',{}).get('message',{})
        content=msg.get('content',[])
        txt=''.join(c.get('text','') for c in content if isinstance(c,dict))
        if 'uaa' in txt.lower() and ('chapters' in txt or 'novel/intro' in txt or '200' in txt):
            print('RESULT',j.get('seq'),txt[:1500])
