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
  const ev = async expr => { const r=await send('Runtime.evaluate',{expression:expr,returnByValue:true,awaitPromise:true}); if(r.exceptionDetails) return {err: r.exceptionDetails.text, ex: JSON.stringify(r.exceptionDetails.exception||{})}; return r.result ? r.result.value : null; };

  const t0 = Date.now();
  const vr = await ev("Promise.race([window.CSG.verify('滑块').then(()=>({ok:true})).catch(e=>({err:String(e)})), new Promise(r=>setTimeout(()=>r({timeout:true}),30000))])");
  console.log('CSG.verify result in', Date.now()-t0, 'ms:', vr);

  const base = {
    kindOff:[], q:'', source:'', level:'', ip:'', v2flag:'', screen:'必看', finish:'', status:'', onlyPending:false,
    minSources:0, sort:'heat', month:'', seed:123456, selection:{minWords:'',wordBands:[],wordMissing:'hide',minHeat:'',popJoin:'any',popMissing:'keep',major:{source:'',metric:1,min:'',unit:10000},support:{source:'',metric:1,min:'',unit:10000},tagScope:'main',tagMode:'all',tagValues:[]},
    page:1, pageSize:20, origin:'', originSame:0, lite:true, heatTier:'', titleFirst:1, hitAll:0,
    theme:{setting:[],people:['人妻'],hobby:[],plot:[],orient:[],lei:[],hint:[],no:[],card:[],mode:'main',peek:false}, collection:'main'
  };
  for (let pg = 1; pg <= 4; pg++) {
    const b = Object.assign({}, base, {page: pg});
    const expr = `fetch('/api/query',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(${JSON.stringify(b)})}).then(async r=>({status:r.status, text:(await r.text()).slice(0,140)}))`;
    const res = await ev(expr);
    console.log('after verify page', pg, JSON.stringify(res));
    await sleep(1200);
  }
  ws.close();
})();
