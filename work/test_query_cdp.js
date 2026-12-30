// Test /api/query inside real Chrome via CDP
const fs = require('fs');
const http = require('http');
const PORT = 9333;

function req(method, path) {
  return new Promise((resolve, reject) => {
    const r = http.request('http://127.0.0.1:' + PORT + path, {method}, res => {
      let b=''; res.on('data', d=>b+=d); res.on('end', ()=>{ try{resolve(JSON.parse(b));}catch(e){resolve(b);} });
    });
    r.on('error', reject); r.end();
  });
}
const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  const tab = await req('PUT', '/json/new?' + encodeURIComponent('https://chunshuge.com/04%E9%80%89%E4%B9%A6%E5%8F%B0.html'));
  const ws = new WebSocket(tab.webSocketDebuggerUrl);
  let id = 0; const pending = new Map();
  const send = (method, params={}) => new Promise((resolve,reject)=>{ const i=++id; pending.set(i,{resolve,reject}); ws.send(JSON.stringify({id:i,method,params})); });
  ws.onmessage = ev => { const m=JSON.parse(ev.data); if (m.id && pending.has(m.id)) { const p=pending.get(m.id); pending.delete(m.id); m.error?p.reject(m.error):p.resolve(m.result); } };
  await new Promise((res,rej)=>{ ws.onopen=res; ws.onerror=rej; });
  await send('Page.enable'); await send('Runtime.enable');
  await sleep(8000);
  const ev = async expr => { const r=await send('Runtime.evaluate',{expression:expr,returnByValue:true,awaitPromise:true}); if(r.exceptionDetails) return {err: r.exceptionDetails.text + ' ' + JSON.stringify(r.exceptionDetails.exception||{})}; return r.result ? r.result.value : null; };
  console.log('title:', await ev('document.title'));
  console.log('url:', await ev('location.href'));

  const mkBody = (lei, no) => ({
    kindOff:[], q:'', source:'', level:'', ip:'', v2flag:'', screen:'必看', finish:'', status:'', onlyPending:false,
    minSources:0, sort:'heat', month:'', seed:123456, selection:{minWords:'',wordBands:[],wordMissing:'hide',minHeat:'',popJoin:'any',popMissing:'keep',major:{source:'',metric:1,min:'',unit:10000},support:{source:'',metric:1,min:'',unit:10000},tagScope:'main',tagMode:'all',tagValues:[]},
    page:1, pageSize:20, origin:'', originSame:0, lite:true, heatTier:'', titleFirst:1, hitAll:0,
    theme:{setting:[],people:lei,hobby:[],plot:[],orient:[],lei:[],hint:[],no:no,card:[],mode:'main',peek:false}, collection:'main'
  });
  for (const [label, body] of [
    ['人妻(people) 必看', mkBody(['人妻'], [])],
    ['母子 lei 87', (()=>{const b=mkBody([], ['父女','姐弟兄妹','其他乱伦','母系长辈','父系其他']); b.theme.lei=['母子']; return b;})()],
  ]) {
    const expr = `fetch('/api/query', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(${JSON.stringify(body)})}).then(async r => ({status:r.status, text:(await r.text()).slice(0,300)})).catch(e=>({err:String(e)}))`;
    const t = Date.now();
    const res = await ev(expr);
    console.log(label, 'in', Date.now()-t, 'ms ->', JSON.stringify(res));
  }
  ws.close();
})();
