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
  const list = await req('GET', '/json');
  const page = list.find(t => t.type === 'page' && t.url.includes('chunshuge.com'));
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0; const pending = new Map();
  const send = (method, params={}) => new Promise((resolve,reject)=>{ const i=++id; pending.set(i,{resolve,reject}); ws.send(JSON.stringify({id:i,method,params})); });
  ws.onmessage = ev => { const m=JSON.parse(ev.data); if (m.id && pending.has(m.id)) { const p=pending.get(m.id); pending.delete(m.id); m.error?p.reject(m.error):p.resolve(m.result); } };
  await new Promise((res,rej)=>{ ws.onopen=res; ws.onerror=rej; });
  await send('Runtime.enable');
  const ev = async expr => { const r=await send('Runtime.evaluate',{expression:expr,returnByValue:true,awaitPromise:true, timeout: 90000}); if(r.exceptionDetails) return {err: r.exceptionDetails.text}; return r.result ? r.result.value : null; };

  const base = {
    kindOff:[], q:'', source:'', level:'', ip:'', v2flag:'', screen:'必看', finish:'', status:'', onlyPending:false,
    minSources:0, sort:'heat', month:'', seed:123456, selection:{minWords:'',wordBands:[],wordMissing:'hide',minHeat:'',popJoin:'any',popMissing:'keep',major:{source:'',metric:1,min:'',unit:10000},support:{source:'',metric:1,min:'',unit:10000},tagScope:'main',tagMode:'all',tagValues:[]},
    page:1, pageSize:20, origin:'', originSame:0, lite:true, heatTier:'', titleFirst:1, hitAll:0,
    theme:{setting:[],people:['人妻'],hobby:[],plot:[],orient:[],lei:[],hint:[],no:[],card:[],mode:'main',peek:false}, collection:'main'
  };
  for (let pg = 1; pg <= 9; pg++) {
    const b = Object.assign({}, base, {page: pg});
    const expr = `(async()=>{for(let i=0;i<4;i++){const r=await fetch('/api/query',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(${JSON.stringify(b)})}); const t=await r.text(); if(r.status===200) return {status:200, total:JSON.parse(t).total, n:JSON.parse(t).books.length}; if(r.status===403&&t.includes('needPass')){await window.CSG.getPass(true); continue;} return {status:r.status, text:t.slice(0,120)};} return {giveup:true};})()`;
    const t = Date.now();
    const res = await ev(expr);
    console.log('page', pg, 'ms', Date.now()-t, JSON.stringify(res));
    await sleep(800);
  }
  ws.close();
})();
