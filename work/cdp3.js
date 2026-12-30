// usage: node cdp.js <url> <outPrefix> [waitMs]
const fs = require('fs');
const http = require('http');
const url = process.argv[2];
const out = process.argv[3];
const waitMs = parseInt(process.argv[4] || '15000', 10);
const DEBUG = 'http://127.0.0.1:9335';

function req(method, path, body) {
  return new Promise((resolve, reject) => {
    const data = body ? JSON.stringify(body) : null;
    const r = http.request(DEBUG + path, {method, headers: data ? {'Content-Type':'application/json','Content-Length':Buffer.byteLength(data)} : {}}, res => {
      let b=''; res.on('data', d=>b+=d); res.on('end', ()=>{ try{resolve(JSON.parse(b));}catch(e){resolve(b);} });
    });
    r.on('error', reject); if (data) r.write(data); r.end();
  });
}
function sleep(ms){return new Promise(r=>setTimeout(r,ms));}

(async () => {
  let tab;
  try { tab = await req('PUT', '/json/new?' + encodeURIComponent(url)); }
  catch (e) { console.error('new tab failed', e); process.exit(1); }
  if (!tab.webSocketDebuggerUrl) { console.error('no ws', tab); process.exit(1); }
  const ws = new WebSocket(tab.webSocketDebuggerUrl);
  let id = 0; const pending = new Map();
  const send = (method, params={}) => new Promise((resolve,reject)=>{ const i=++id; pending.set(i,{resolve,reject}); ws.send(JSON.stringify({id:i,method,params})); });
  ws.onmessage = ev => { const m=JSON.parse(ev.data); if (m.id && pending.has(m.id)) { const p=pending.get(m.id); pending.delete(m.id); m.error?p.reject(m.error):p.resolve(m.result); } };
  await new Promise((res,rej)=>{ ws.onopen=res; ws.onerror=rej; });
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');
  await sleep(waitMs);
  const ev = async expr => { const r=await send('Runtime.evaluate',{expression:expr,returnByValue:true,awaitPromise:true}); return r.result ? r.result.value : null; };
  const title = await ev('document.title');
  const href = await ev('location.href');
  const len = await ev('document.body ? document.body.innerText.length : 0');
  const text = await ev('document.body ? document.body.innerText.slice(0,500) : ""');
  const html = await ev('document.documentElement ? document.documentElement.outerHTML : ""');
  const cookies = await send('Network.getAllCookies');
  console.log('TITLE', title);
  console.log('HREF', href);
  console.log('LEN', len);
  console.log('TEXT', JSON.stringify(text));
  fs.writeFileSync(out + '.html', html || '', 'utf8');
  fs.writeFileSync(out + '.cookies.json', JSON.stringify(cookies.cookies || [], null, 1), 'utf8');
  fs.writeFileSync(out + '.meta.json', JSON.stringify({title, href, len, cookies: (cookies.cookies||[]).length}, null, 1), 'utf8');
  ws.close();
})();
