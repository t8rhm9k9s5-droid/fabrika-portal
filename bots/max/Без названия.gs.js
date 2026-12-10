var TM_EVENING_MAILS_20261108 = [
  'user54@example.org', 'user58@example.org',
  'user56@example.org', 'user61@example.org'
];
function tm_eveningCfg20261108_(cfg) {
  var out = {}, base = TM_POLL_DEF.executors || [], configured = cfg.executors || [];
  Object.keys(cfg).forEach(function(k) { out[k] = cfg[k]; });
  out.executors = TM_EVENING_MAILS_20261108.map(function(mail) {
    var original = base.filter(function(p) { return String(p.mail || '').toLowerCase() === mail; });
    var override = configured.filter(function(p) { return p && String(p.mail || '').toLowerCase() === mail; });
    if (original.length !== 1 || override.length > 1) throw Error('evening roster identity ambiguous');
    var p = {}, saved = override.length ? override[0] : {};
    Object.keys(original[0]).forEach(function(k) { p[k] = original[0][k]; });
    Object.keys(saved).forEach(function(k) { if (saved[k] !== null && saved[k] !== '') p[k] = saved[k]; });
    p.mail = mail;
    return p;
  });
  return out;
}
function tm_eveningExecutors20261108_(cfg, names, today, owner, bot) {
  return tm_executors_(tm_eveningCfg20261108_(cfg), {items:{}}, names, today, owner, bot);
}
function tm_eveningStateScope20261108_(st, cfg) {
  var roster = tm_eveningCfg20261108_(cfg).executors;
  Object.keys(st.days || {}).forEach(function(day) {
    var D = st.days[day], rec = D && D.evening;
    if (!rec || !rec.exec) return;
    var keep = {}, keptNames = {};
    Object.keys(rec.exec).forEach(function(key) {
      var e = rec.exec[key];
      if (e && roster.some(function(p) { return tm_matchEntry_(p, e.uid, e.n); })) {
        keep[key] = e; keptNames[e.n] = true;
      }
    });
    rec.exec = keep;
    if (Array.isArray(rec.noans)) rec.noans = rec.noans.filter(function(n) { return keptNames[n] === true; });
    if (D.late && Array.isArray(D.late.evening)) D.late.evening = D.late.evening.filter(function(n) { return keptNames[n] === true; });
  });
  return st;
}
var REGOR_SOURCE_ = '-900000086', REGOR_TARGET_ = '-900000081', REGOR_AUTHOR_ = '900000094', REGOR_BOT_ = '900000085';
var REGOR_SHEET_ = 'rex_egor_receipts_v1';
var REGOR_HEADERS_ = ['source_mid','state','source_ts','target_mid','started_at','finished_at','http_status','payload_sha256','note'];
var REGOR_OLD_ = {
  'mid.REDACTED_MID_1':'mid.REDACTED_MID_2',
  'mid.REDACTED_MID_3':'mid.REDACTED_MID_4'
};
function regor_sheet_(){
  var sh=ss_().getSheetByName(REGOR_SHEET_);
  if(!sh||sh.getLastRow()<1||JSON.stringify(sh.getRange(1,1,1,REGOR_HEADERS_.length).getValues()[0])!==JSON.stringify(REGOR_HEADERS_))throw Error('Egor receipt journal unavailable');
  return sh;
}
function regor_find_(sh,mid){
  var found=sh.getRange(1,1,Math.max(sh.getLastRow(),1),1).createTextFinder(mid).matchEntireCell(true).findNext();
  if(!found)return null;
  var row=found.getRow();if(row===1)throw Error('Egor receipt key invalid');
  return {row:row,values:sh.getRange(row,1,1,REGOR_HEADERS_.length).getValues()[0]};
}
function regor_origin_(){
  var p=PropertiesService.getScriptProperties(),c=rxb_config_(p,true);
  if(c.effects_enabled!==true||c.bot_ids.max!==REGOR_BOT_||['https://platform-api.max.ru','https://platform-api2.max.ru'].indexOf(c.max_origin)<0)throw Error('Egor bot identity unavailable');
  return c.max_origin;
}
function regor_enabled_(){
  var p=PropertiesService.getScriptProperties(),since=Number(p.getProperty('REX_EGOR_SINCE_MS'));
  return p.getProperty('REX_EGOR_ENABLED')==='1'&&Number.isSafeInteger(since)&&since>0?since:0;
}
function regor_escape_(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}
function regor_payload_(m){
  var b=m.body||{},date=Utilities.formatDate(new Date(Number(m.timestamp)),'Europe/Moscow','dd.MM.yyyy HH:mm')+' МСК';
  var title='План машин — Сотрудник3',source='Производство · '+date,head='<b>'+title+'</b>\n<i>'+source+'</i>',raw=String(b.text||'').trim();
  var html=head+'\n\n'+regor_escape_(raw),plain=title+'\n'+source+'\n\n'+raw;
  if((Array.isArray(b.attachments)&&b.attachments.length)||html.length>4000)return {body:{text:head,format:'html',link:{type:'forward',mid:String(b.mid)}},plain:title+'\n'+source,forward:true};
  return {body:{text:html,format:'html'},plain:plain,forward:false};
}
function regor_receipt_(response,payload,mid){
  var code=response.getResponseCode(),j;try{j=JSON.parse(response.getContentText());}catch(ignore){return {state:'uncertain',http:code};}
  var m=j&&j.message,b=m&&m.body,s=m&&m.sender,r=m&&m.recipient,l=m&&m.link;
  var good=code>=200&&code<300&&b&&typeof b.mid==='string'&&/^[A-Za-z0-9_.:-]{1,200}$/.test(b.mid)&&s&&s.is_bot===true&&String(s.user_id)===REGOR_BOT_&&r&&String(r.chat_id)===REGOR_TARGET_;
  if(payload.forward)good=good&&l&&l.type==='forward'&&l.message&&String(l.message.mid)===mid;
  else good=good&&(b.text===payload.plain||b.text===payload.body.text);
  if(good)return {state:'succeeded',http:code,mid:b.mid};
  return {state:code>=400&&code<500&&code!==408&&code!==429?'failed_certain':'uncertain',http:code};
}
function regor_onMessage_(m){
  var b=(m||{}).body||{},s=(m||{}).sender||{},r=(m||{}).recipient||{},mid=String(b.mid||''),ts=Number((m||{}).timestamp);
  if(String(r.chat_id)!==REGOR_SOURCE_||r.chat_type!=='chat'||String(s.user_id)!==REGOR_AUTHOR_||s.is_bot===true||!/машин/i.test(String(b.text||'')))return {state:'not_applicable'};
  if(!/^[A-Za-z0-9_.:-]{1,200}$/.test(mid)||!Number.isSafeInteger(ts)||ts<=0)throw Error('Egor source identity invalid');
  var since=regor_enabled_();if(!since)return {state:'disabled'};
  if(REGOR_OLD_[mid])return {state:'already_copied',mid:REGOR_OLD_[mid]};
  if(ts<since)return {state:'before_cutover'};
  var origin=regor_origin_(),token=tok_(),payload=regor_payload_(m),hash=sha256hex_(JSON.stringify(payload.body));
  var lock=LockService.getScriptLock();if(!lock.tryLock(3000))throw Error('Egor journal busy: no send');
  var row,claimed;
  try{
    var sh=regor_sheet_(),found=regor_find_(sh,mid);
    if(found)return {state:String(found.values[1]),duplicate:true,mid:String(found.values[3]||'')};
    if(regor_enabled_()!==since)return {state:'disabled'};
    claimed=[mid,'executing',ts,'',new Date().toISOString(),'','',hash,''];
    sh.appendRow(claimed);SpreadsheetApp.flush();found=regor_find_(sh,mid);
    if(!found||JSON.stringify(found.values)!==JSON.stringify(claimed))throw Error('Egor reservation unverified: no send');
    row=found.row;
  }finally{lock.releaseLock();}
  var result={state:'uncertain',http:0};
  try{
    result=regor_receipt_(fm_fetch_(origin+'/messages?chat_id='+encodeURIComponent(REGOR_TARGET_)+'&disable_link_preview=true',{method:'post',headers:{Authorization:token,Accept:'application/json'},contentType:'application/json',payload:JSON.stringify(payload.body),muteHttpExceptions:true,followRedirects:false,validateHttpsCertificates:true}),payload,mid);
  }catch(ignore){}
  var saved=false,finish=LockService.getScriptLock();
  if(finish.tryLock(3000)){
    try{
      var journal=regor_sheet_(),current=regor_find_(journal,mid);
      if(current&&JSON.stringify(current.values)===JSON.stringify(claimed)){
        var final=[mid,result.state,ts,result.mid||'',claimed[4],new Date().toISOString(),result.http,hash,payload.forward?'forward':'text'];
        journal.getRange(current.row,1,1,REGOR_HEADERS_.length).setValues([final]);SpreadsheetApp.flush();
        saved=JSON.stringify(regor_find_(journal,mid).values)===JSON.stringify(final);
      }
    }catch(ignore){}finally{finish.releaseLock();}
  }
  console.log(JSON.stringify({kind:'egor_plan_copy',source_mid:mid,target_id:REGOR_TARGET_,state:result.state,target_mid:result.mid||null,http_status:result.http,receipt_saved:saved,no_retry:true}));
  return {state:result.state,mid:result.mid||null,receipt_saved:saved};
}
function rexInstallEgorPlans20261108(){
  rxb_owner_();var origin=regor_origin_(),token=tok_();
  [REGOR_SOURCE_,REGOR_TARGET_].forEach(function(cid){
    var r=fm_fetch_(origin+'/chats/'+encodeURIComponent(cid)+'/members/me',{method:'get',headers:{Authorization:token},muteHttpExceptions:true,followRedirects:false,validateHttpsCertificates:true}),m=JSON.parse(r.getContentText());
    var required=cid===REGOR_SOURCE_?'read_all_messages':'write';
    if(r.getResponseCode()!==200||String(m.user_id)!==REGOR_BOT_||m.is_bot!==true||m.is_admin!==true||(m.permissions||[]).indexOf(required)<0)throw Error('Egor membership/rights unavailable');
  });
  var lock=LockService.getScriptLock();if(!lock.tryLock(5000))throw Error('Egor installation busy');
  try{
    var p=PropertiesService.getScriptProperties(),since=Number(p.getProperty('REX_EGOR_SINCE_MS'));
    if(p.getProperty('REX_EGOR_ENABLED')==='1'){console.log(JSON.stringify({enabled:true,already_installed:true,since_ms:since}));return;}
    var ss=ss_(),sh=ss.getSheetByName(REGOR_SHEET_);
    if(!sh){sh=ss.insertSheet(REGOR_SHEET_);sh.getRange(1,1,1,REGOR_HEADERS_.length).setValues([REGOR_HEADERS_]);SpreadsheetApp.flush();}
    sh=regor_sheet_();
    Object.keys(REGOR_OLD_).forEach(function(mid){if(!regor_find_(sh,mid))sh.appendRow([mid,'already_copied','',REGOR_OLD_[mid],'','','','','Claude ACK 2026-11-08']);});SpreadsheetApp.flush();
    if(!Number.isSafeInteger(since)||since<=0){since=Date.now();p.setProperty('REX_EGOR_SINCE_MS',String(since));}
    p.setProperty('REX_EGOR_ENABLED','1');
    if(regor_enabled_()!==since)throw Error('Egor enable readback failed');
    console.log(JSON.stringify({enabled:true,since_ms:since,source_id:REGOR_SOURCE_,target_id:REGOR_TARGET_,seeded_mids:Object.keys(REGOR_OLD_).length,no_backfill:true}));
  }finally{lock.releaseLock();}
}
function rexDisableEgorPlans20261108(){
  rxb_owner_();var lock=LockService.getScriptLock();if(!lock.tryLock(5000))throw Error('Egor disable busy');
  try{PropertiesService.getScriptProperties().setProperty('REX_EGOR_ENABLED','0');console.log(JSON.stringify({enabled:regor_enabled_()!==0,inflight_may_finish:true}));}finally{lock.releaseLock();}
}
function rexEgorPlansStatus20261108(){
  rxb_owner_();var since=regor_enabled_(),ss=ss_(),sh=ss.getSheetByName(REGOR_SHEET_),out={enabled:!!since,since_ms:since||null,source_id:REGOR_SOURCE_,target_id:REGOR_TARGET_,counts:{}};
  if(sh){sh=regor_sheet_();var rows=sh.getLastRow()>1?sh.getRange(2,1,sh.getLastRow()-1,REGOR_HEADERS_.length).getValues():[];rows.forEach(function(r){var s=String(r[1]);out.counts[s]=(out.counts[s]||0)+1;});out.last_receipts=rows.slice(-5).map(function(r){return {source_mid:r[0],state:r[1],target_mid:r[3],finished_at:r[5],http_status:r[6]};});}
  console.log(JSON.stringify(out));return out;
}
