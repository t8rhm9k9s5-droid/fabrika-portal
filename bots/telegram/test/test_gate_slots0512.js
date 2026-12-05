// ревью №1: слоты 10:30 → 15:00 → 19:00 в один день срабатывают все, повтор в слоте — нет, смена дня — да
const fs=require('fs'), vm=require('vm');
const src=fs.readFileSync(process.argv[2],'utf8');
let P={}, NOW, fired=[];
const ctx={fired, console, JSON, Number, String, Date:{now:()=>NOW}, props:()=>({getProperty:k=>P[k]||null,setProperty:(k,v)=>{P[k]=v}}),
  b2Get_:()=>[], b2Set_:()=>{}, gateLock_:f=>f(), keepBytes_:x=>x, log_:()=>{}, uaOwnerChats_:()=>[], b2LiveLb_:()=>null, tgRaw_:()=>({ok:true}), tgToken_:()=>'x',
  Utilities:{formatDate:(d,tz,f)=>{const t=new Date(d.getTime()+3*3600e3);const p=n=>String(n).padStart(2,'0');return ''+t.getUTCFullYear()+p(t.getUTCMonth()+1)+p(t.getUTCDate())+' '+p(t.getUTCHours())+':'+p(t.getUTCMinutes())}}};
vm.createContext(ctx); vm.runInContext(src+';gateLock_=function(f){return f()};gateFlyHeal_=function(){};gateTake_=function(){return []};\n;gateFlush_=function(l){fired.push(l)};gateArchive_=function(){fired.push("Вечер")};', ctx);
const at=(d,h,m)=>Date.UTC(2026,11,d,h-3,m);
for (const [d,h,m] of [[5,10,31],[5,10,40],[5,15,1],[5,15,30],[5,19,1],[5,19,20],[6,10,31]]) { NOW=at(d,h,m); ctx.Date=Object.assign(function(x){return new Date(x)},{now:()=>NOW}); vm.runInContext('gateTick_()',ctx); }
console.log(JSON.stringify(fired));
const ok=JSON.stringify(fired)===JSON.stringify(['Утро 10:30','День 15:00','Вечер','Утро 10:30']);
console.log(ok?'OK':'FAIL'); process.exit(ok?0:1);
