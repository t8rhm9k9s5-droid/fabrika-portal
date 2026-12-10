"""Assemble the main page of the site (the 3D app): shell + data + edits store + scene code + UI.
The scene code (terrain, buildings, fence, mounts, utilities, workshop, floor plans) is taken from the 3D page template,
the UI is app/app.js. Writes /home/claude/site/index.html (a fragment: the artifact tool adds the skeleton)."""
from _cg1_build_io import read_file as _cg1_read_file, read_json as _cg1_read_json
import json, os
B = '/home/claude/build/'
tpl = _cg1_read_file(B + 'site3d_template_v2.html', encoding='utf-8')
script = tpl[tpl.index('(function(){\nif(!window.THREE)'):]

def cut(a, b):
    i = script.index(a); j = script.index(b, i)
    return script[i:j]

seg1 = cut("const canvas=document.getElementById('c')", "// ---------- cameras ----------")
seg1 = seg1.replace("const col=b.kind==='tp'?0xc9443a", "const col=b.kind==='tp'?(b.brick?0xe6dec8:0xc9443a)")   # substations seen on photos: white silicate brick
assert 'b.brick?0xe6dec8' in seg1
seg1 = seg1.replace("gBnew=G('newb'), ", "gBnew=G('newb'), gStage2=G('stage2'), ").replace("(ghost?gBnew:gB).add(m)", "(ghost?gStage2:gB).add(m)").replace("gBnew.clear();", "gBnew.clear(); gStage2.clear();").replace("(b.kind==='tp'||b.kind==='tr'?gTP:isNew?gBnew:gB)", "(b.kind==='tp'||b.kind==='tr'?gTP:b.kind==='stage2'?gStage2:isNew?gBnew:gB)")   # stage 2 of the warehouse: own layer, on by default
assert "gStage2=G('stage2')" in seg1 and '(ghost?gStage2:gB)' in seg1 and 'gStage2.clear()' in seg1 and "'stage2'?gStage2" in seg1
# ground grain: a fine aggregate texture (≈7 m tile) multiplied with the ground colours, so asphalt, gravel and grass read at close range
_old = "const terMat=new THREE.MeshLambertMaterial({vertexColors:true,side:THREE.DoubleSide,transparent:true,opacity:1});"
assert seg1.count(_old) == 1
seg1 = seg1.replace(_old, """function grainTex(){const c=document.createElement('canvas');c.width=c.height=512;const x=c.getContext('2d');x.fillStyle='#ececea';x.fillRect(0,0,512,512);
  let s=7;const rnd=()=>{s=(s*16807)%2147483647;return s/2147483647};
  for(let i=0;i<9;i++){const gx=rnd()*512,gy=rnd()*512,r=40+rnd()*120,g=x.createRadialGradient(gx,gy,0,gx,gy,r);const v=rnd()<.5?200:248;g.addColorStop(0,`rgba(${v},${v},${v-4},.35)`);g.addColorStop(1,'rgba(236,236,234,0)');x.fillStyle=g;x.fillRect(0,0,512,512)}
  for(let i=0;i<26000;i++){const v=150+Math.floor(rnd()*105);x.fillStyle=`rgba(${v},${v},${v-3},${.12+rnd()*.3})`;const w=rnd()<.85?1:2;x.fillRect(Math.floor(rnd()*512),Math.floor(rnd()*512),w,w)}
  const t=new THREE.CanvasTexture(c);t.wrapS=t.wrapT=THREE.RepeatWrapping;t.anisotropy=4;return t}
const terMat=new THREE.MeshLambertMaterial({vertexColors:true,side:THREE.DoubleSide,transparent:true,opacity:1,map:grainTex()});""")
_old = "tg.setIndex(idx); tg.setAttribute('position',new THREE.BufferAttribute(pos,3));"
assert seg1.count(_old) == 1
seg1 = seg1.replace("cAsph=new THREE.Color(0xb9b6ad)", "cAsph=new THREE.Color(0xa3a29d)")   # yard asphalt as on the photos (was a light sand colour)
seg1 = seg1.replace(_old, _old + "{const uv=new Float32Array(nV*2);for(let i=0;i<T.ny;i++)for(let j=0;j<T.nx;j++){const k=i*T.nx+j;uv[k*2]=(T.x0+j*T.step)/7;uv[k*2+1]=(T.y0+i*T.step)/7;}tg.setAttribute('uv',new THREE.BufferAttribute(uv,2));}")
seg1 = seg1.replace(", stage=document.getElementById('stage')", "")   # 15.11.2026 CodeQL: в модели портала переменная stage не нужна (setMove — только в шаблоне)
seg1 = seg1.replace("let EX=3;", "let EX=1;")
seg1 = seg1.replace("renderer.setPixelRatio(Math.min(2,window.devicePixelRatio||1));",
                    "renderer.setPixelRatio(Math.min(matchMedia('(pointer: coarse)').matches?(/Android/i.test(navigator.userAgent)?1.75:(/iPhone|iPad|iPod/.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1))?2:1.5):2,window.devicePixelRatio||1));   // phones: less GPU memory; Android (APK lag, 23.10.2026): 1.25; iPhone/iPad: 2× до perf.js (28.11.2026, было 3×; perf.js ставит 2,25–2,5×)")
assert 'pointer: coarse' in seg1
# fence 17.11.2026: segments seen on camera frames as solid light grey-blue corrugated sheet (S.fence_prof, corr_1117) — profnastil; the rest as before
seg1 = seg1.replace("verts.push(A0,B0,B1,A0,B1,A1); top.push(A1,B1);", "if((S.fence_prof||[]).includes(i)){const L=Math.hypot(b[0]-a[0],b[1]-a[1])/0.24;(gF.userData.pv=gF.userData.pv||[]).push(A0,B0,B1,A0,B1,A1);(gF.userData.fuv=gF.userData.fuv||[]).push(0,0,L,0,L,1,0,0,L,1,0,1);top.push(A1,B1);continue;} verts.push(A0,B0,B1,A0,B1,A1); top.push(A1,B1);")
seg1 = seg1.replace("const g=new THREE.BufferGeometry().setFromPoints(verts); g.computeVertexNormals();", "if(gF.userData.pv){const pg=new THREE.BufferGeometry().setFromPoints(gF.userData.pv);pg.setAttribute('uv',new THREE.Float32BufferAttribute(gF.userData.fuv,2));pg.computeVertexNormals();gF.add(new THREE.Mesh(pg,new THREE.MeshLambertMaterial({color:0xffffff,map:profTex(),side:THREE.DoubleSide})));gF.userData.pv=gF.userData.fuv=null;}\n  const g=new THREE.BufferGeometry().setFromPoints(verts); g.computeVertexNormals();")
seg1 = seg1.replace("const gF=G('fence');\nfunction buildFence(){", "const gF=G('fence');\nfunction profTex(){if(window.__profTex)return window.__profTex;const c=document.createElement('canvas');c.width=64;c.height=8;const x=c.getContext('2d');x.fillStyle='#b7c1c6';x.fillRect(0,0,64,8);x.fillStyle='#98a3a9';x.fillRect(0,0,16,8);x.fillStyle='#d2d9dd';x.fillRect(16,0,6,8);const t=new THREE.CanvasTexture(c);t.wrapS=t.wrapT=THREE.RepeatWrapping;t.anisotropy=4;return window.__profTex=t;}\nfunction buildFence(){")
assert "gF.userData.pv=gF.userData.pv||[]" in seg1 and "map:profTex()" in seg1 and "function profTex()" in seg1
# fence: no fence along building walls that form the boundary; sliding gates drawn as panels
seg1 = seg1.replace("    if(isGate) continue;", "    if(isGate||(S.fence_open||[]).includes(i)||(S.gates2||[]).some(g=>Math.hypot(a[0]-g.a[0],a[1]-g.a[1])<0.6&&Math.hypot(b[0]-g.b[0],b[1]-g.b[1])<0.6)) continue;")
seg1 = seg1.replace("gg.userData={kind:'gate'}; gF.add(gg); pickables.push(gg);\n}", """gg.userData={kind:'gate'}; gF.add(gg); pickables.push(gg);
  for(const sg of (S.gates2||[])){const a2=sg.a,b2=sg.b,L2=Math.hypot(b2[0]-a2[0],b2[1]-a2[1]),g2=gy(zat((a2[0]+b2[0])/2,(a2[1]+b2[1])/2)),ang=Math.atan2(b2[1]-a2[1],b2[0]-a2[0]);
    const pm=new THREE.Mesh(new THREE.BoxGeometry(L2,sg.kind==='swing'?2.2:1.7,0.08),new THREE.MeshLambertMaterial({color:sg.col||(sg.kind==='swing'?0xb8452e:0x6f7c85)}));pm.position.copy(V((a2[0]+b2[0])/2,(a2[1]+b2[1])/2,g2+(sg.kind==='swing'?1.15:0.95)));pm.rotation.y=ang;pm.userData={kind:'gate2',g:sg};gF.add(pm);pickables.push(pm);
    if(sg.kind!=='swing'){const rl=new THREE.Mesh(new THREE.BoxGeometry(L2+1.2,0.08,0.14),new THREE.MeshLambertMaterial({color:0x3d474d}));rl.position.copy(V((a2[0]+b2[0])/2,(a2[1]+b2[1])/2,g2+0.05));rl.rotation.y=ang;gF.add(rl);}
    for(const q of [a2,b2]){const po=new THREE.Mesh(new THREE.BoxGeometry(0.16,2.1,0.16),new THREE.MeshLambertMaterial({color:0x3d474d}));po.position.copy(V(q[0],q[1],gy(zat(q[0],q[1]))+1.05));gF.add(po);}}
}""")
assert "(S.fence_open||[]).includes(i)" in seg1 and "kind:'gate2'" in seg1
# main gate as on the photos of 23.10.2026 (S.gate.look, post_edits.kpp2_photos): solid lower panel, lattice above, steel portal over the drive
seg1 = seg1.replace("gg.userData={kind:'gate'}; gF.add(gg); pickables.push(gg);", """gg.userData={kind:'gate'}; gF.add(gg); pickables.push(gg);
  if(S.gate.look){const Lk=S.gate.look,Lg=Math.hypot(b[0]-a[0],b[1]-a[1]),ang=Math.atan2(b[1]-a[1],b[0]-a[0]),mx=(a[0]+b[0])/2,my=(a[1]+b[1])/2,ux=(b[0]-a[0])/Lg,uy=(b[1]-a[1])/Lg;
    gg.geometry.dispose(); gg.geometry=new THREE.BoxGeometry(Lg,Lk.h1,0.08); gg.material.color.setHex(Lk.col||0xb7c2c8); gg.position.copy(V(mx,my,ga+0.1+Lk.h1/2));
    const gbar=(w,h,d,x,y,z,c)=>{const m=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),new THREE.MeshLambertMaterial({color:c}));m.position.copy(V(x,y,z));m.rotation.y=ang;m.userData={kind:'gate'};gF.add(m);pickables.push(m);return m};
    const c2=Lk.col2||0x9aa6ad; gbar(Lg,.06,.07,mx,my,ga+0.1+Lk.h2,c2); gbar(Lg,.05,.07,mx,my,ga+0.1+Lk.h1+.03,c2);
    for(let s=.12;s<Lg-.05;s+=.24) gbar(.03,Lk.h2-Lk.h1,.03,a[0]+ux*s,a[1]+uy*s,ga+0.1+(Lk.h1+Lk.h2)/2,c2);
    gbar(Lg,.12,.12,mx,my,ga+0.06,0x5b646a);
    if(Lk.portal){const Pp=Lk.portal,pc=Pp.col||0x6b4a39; for(const q of [a,b]){const gq=gy(zat(q[0],q[1])); gbar(.3,Pp.h,.3,q[0],q[1],gq+Pp.h/2,pc);} gbar(Lg+.5,.35,.3,mx,my,ga+Pp.h-.17,pc);}
  }""", 1)
assert "if(S.gate.look)" in seg1
segM = cut("// ---------- camera mounts", "// ---------- utilities ----------")
segM = segM.replace("  }else if(mt.t==='ceil'){",
                    "  }else if(mt.t==='roof'){\n    rod(p,new THREE.Vector3(p.x,p.y-.35,p.z),.06); const rp=new THREE.Mesh(new THREE.BoxGeometry(.4,.06,.4),mountMat); rp.position.set(p.x,p.y-.36,p.z); g.add(rp);\n  }else if(mt.t==='ceil'){")
assert "mt.t==='roof'" in segM
segU = cut("// ---------- utilities ----------", "// ===== правки в 3D")
segP = cut("const PLANS=S.plans||{};", "function relatedObjs(id){")
_old = "  buildUtils(); buildPlans(); updLabTexts(); applyLayers();"
assert segP.count(_old) == 1
segP = segP.replace(_old, "  buildUtils(); buildPlans(); buildParking(); updLabTexts(); applyLayers();")   # TP facades and the camera-011 pole live in gTP/gPow: rebuilt with them
segP = segP.replace("function planTex(src){if(!texCache[src]){texCache[src]=new THREE.TextureLoader().load(src)}return texCache[src]}",
                    "function planTex(src){if(!texCache[src]){texCache[src]=new THREE.TextureLoader().load(window.PLAN_DATA&&PLAN_DATA[src]||src)}return texCache[src]}")
assert 'PLAN_DATA' in segP
segR = cut("let wsBuilt=false;", "// ---------- layers ----------")
segR = segR.replace("buildPlans();updLabTexts();applyLayers();if(sel)reselect()}", "buildPlans();buildParking();updLabTexts();applyLayers();if(sel)reselect()}")
assert 'buildParking()' in segR
# lighting poles from photos (front/front.json) are drawn with their floodlight by buildFront; a camera near one names it in its mount
segM = segM.replace("const poles=S.poles.map(o=>[o.x,o.y])", "const poles=S.poles.map(o=>[o.x,o.y,o.mtxt])")
segM = segM.replace("best={d,a:q,mt:{t:'pole',k:null,zrel:4.5,txt:'на опоре'}}", "best={d,a:q,mt:{t:'pole',k:null,zrel:4.5,txt:q[2]||'на опоре'}}")
assert 'o.mtxt' in segM and "q[2]||'на опоре'" in segM
segU = segU.replace("for(const pl of S.poles){const pole=", "for(const pl of S.poles){if(pl.light)continue;const pole=")
assert 'if(pl.light)continue' in segU
seg1 = seg1.replace("    if((b.kind==='mono'||b.kind==='stage2'||b.kind==='gable')&&b.roof){buildMonoStd(b);continue}",
                    "    if((b.kind==='mono'||b.kind==='stage2'||b.kind==='gable')&&b.roof){buildMonoStd(b);if(b.det)detOverlay(b);continue}\n    if(b.det&&!b.det.overlay){buildDet(b);continue}")
assert 'buildDet(b)' in seg1 and 'detOverlay(b)' in seg1
# networks in detail (app/net_part.js): the original loops for pipes, gas devices, wells, poles, cables and trays are switched off here
for a_, b_ in [("for(const u of S.utils){", "for(const u of []){"), ("for(const g of (S.gasdev||[])){", "for(const g of []){"), ("for(const pw of S.power){", "for(const pw of []){"),
               ("for(const pl of S.poles){if(pl.light)continue;", "for(const pl of []){if(pl.light)continue;"), ("for(const c of S.elec.cables){", "for(const c of []){"),
               ("for(const w of S.elec.wall){", "for(const w of []){"), ("for(const t of S.elec.trays){", "for(const t of []){"), ("for(const h of S.manholes){", "for(const h of []){"), ("for(const t of S.trees){", "for(const t of []){"),
               ("  gPzu.clear();", "  netDetail();\n  gPzu.clear();")]:
    assert segU.count(a_) == 1, a_
    segU = segU.replace(a_, b_)
import sys as _rs; _rs.path.insert(0, B + 'review'); import patches as _RP, apply_review as _RV   # second review of the documents, 22.10.2026
import ui as _UI   # map-like camera controls and the Liquid Glass look
seg1 = _UI.seg1(_RP.seg1(seg1)); segU = _RP.segU(segU)
# 17.11.2026 (Т. В.): автопарк на парковках — грузовые у гаража в фирменной ливрее, легковые у АБК (app/fleet_part.js, fleet/fleet.py)
_FLEET_JS = _cg1_read_file(B + 'app/fleet_part.js', encoding='utf-8').replace("'/*__FLEET_LOGO__*/'", json.dumps(_cg1_read_file('/home/claude/fabrika/src/Исходники/docs_brand/brand/logo-h.svg', encoding='utf-8').strip(), ensure_ascii=False))
assert '__FLEET_LOGO__' not in _FLEET_JS
segP = segP.replace('buildParking();', 'buildParking();buildTraffic();buildFleet();buildLand();buildZones();'); segR = segR.replace('buildParking();', 'buildParking();buildTraffic();buildFleet();buildLand();buildZones();')   # buildZones — app/zone_*.js (09.12.2026, сверка камер по зонам); buildLand — app/land_part.js (09.12.2026)   # 29.11.2026 (noov2911): + схема движения транспорта (27.11, Камаева; buildTraffic — app/app.js) — как на портале
assert 'buildFleet()' in segP and 'buildFleet()' in segR and 'buildLand()' in segP and 'buildLand()' in segR and 'buildZones()' in segP and 'buildZones()' in segR
scene = '\n'.join(['/* ===================== SCENE (from the 3D page) ===================== */', seg1, _cg1_read_file(B + 'app/detail_part.js', encoding='utf-8'), _cg1_read_file(B + 'app/hero_part.js', encoding='utf-8'), _cg1_read_file(B + 'app/land_part.js', encoding='utf-8'), '\n'.join(_cg1_read_file(_f, encoding='utf-8') for _f in sorted(__import__('glob').glob(B + 'app/zone_*.js'))), segM, segU, _RP.net(_cg1_read_file(B + 'app/net_part.js', encoding='utf-8')), _cg1_read_file(B + 'app/review_part.js', encoding='utf-8'), _FLEET_JS, segP, segR])
for bad in ("document.getElementById('card')", "UI.", "setMove(", "showObj("):
    if bad in scene: print('WARNING scene still has', bad)

# three.js comes from the site's own lib/ first: cdnjs and jsDelivr sit behind Cloudflare, which Russian ISPs throttle,
# and a script tag waiting on them never ends. Each source gets a few seconds, then the next one is tried.
LOADER = """window.__T14LIBS=(function(){
function one(src,ms){return new Promise(function(res,rej){var s=document.createElement('script'),t=setTimeout(function(){rej(new Error('timeout '+src))},ms);
s.onload=function(){clearTimeout(t);res()};s.onerror=function(){clearTimeout(t);rej(new Error('fail '+src))};s.src=src;document.head.appendChild(s)})}
function first(list,ok,ms){return list.reduce(function(p,src){return p.then(function(){if(!ok())return one(src,ms).catch(function(){})})},Promise.resolve())}
var V='0.128.0';
return first(['lib/three.min.js'],function(){return !!window.THREE},8000)
.then(function(){return first(['lib/OrbitControls.js'],function(){return !!(window.THREE&&THREE.OrbitControls)},6000)})})();   // 28.10.2026: без запасных CDN (пользователь: «переходы на другие сайты недопустимы») — только свои lib/"""
assert '</script' not in LOADER
import sys as _so; _so.path.insert(0, B + 'admin'); import org_patch as _ORG   # floors and rooms of the admin building, drivers at the garage (board «Компания»)
app = _ORG.app(_UI.app(_RP.app(_cg1_read_file(B + 'app/app.js', encoding='utf-8')))).replace('/*__SCENE__*/', scene)
# one tab bar below instead of the toolbar, the address and the three-row sheet (22.10.2026): at the end of the app's closure
_ti = app.index(";(function(){\n  const btn = document.getElementById('pagesBtn')"); _tj = app.rfind('})();', 0, _ti)
app = app[:_tj] + _cg1_read_file(B + 'app/tabs_part.js', encoding='utf-8') + '\n' + _cg1_read_file(B + 'app/cardc_part.js', encoding='utf-8') + '\n' + app[_tj:]
# time of day and weather (23.10.2026): app/sky_core.js (also assets/sky.js for the plan page) + app/sky_part.js (light, sky, rain and snow in the scene)
_tk = app.index(";(function(){\n  const btn = document.getElementById('pagesBtn')"); _tk = app.rfind('})();', 0, _tk)
app = app[:_tk] + _cg1_read_file(B + 'app/sky_core.js', encoding='utf-8') + '\n' + _cg1_read_file(B + 'app/sky_part.js', encoding='utf-8') + '\n' + _cg1_read_file(B + 'app/batch_part.js', encoding='utf-8') + '\n' + _cg1_read_file(B + 'app/pbr_part.js', encoding='utf-8') + _cg1_read_file(B + 'app/relief_part.js', encoding='utf-8') + _cg1_read_file(B + 'app/speed_part.js', encoding='utf-8') + '\n' + app[_tk:]   # 28.11.2026: 3D этап 2 (рельеф поверхностей, № 399) и этап 4 (тени, № 401) — после pbr_part (29.11 noov2911: части подряд, без пустой строки — как на портале)   # batch_part: glued layers and 60 frames (23.10.2026)
_fr = "if (moved || tween || now < kickUntil || now - lastDraw > 500){ renderer.render(scene, camera);"
assert app.count(_fr) == 1, 'frame'
app = app.replace(_fr, "const skyA = window.__t14skyTick ? window.__t14skyTick(now) : false, bA = window.__t14batch ? window.__t14batch(now, moved || !!tween) : false;\n  if (window.__t14fps) window.__t14fps(now, moved || !!tween);\n  if (moved || tween || skyA || bA || now < kickUntil || now - lastDraw > 500){ if (!(moved || tween) || skyA || bA) renderer.shadowMap.needsUpdate = true; renderer.render(scene, camera);")
_sk = "function setSky(){ scene.background = new THREE.Color(cssv('--scene') || '#dbe5e9'); }"
assert app.count(_sk) == 1, 'setSky'
app = app.replace(_sk, "function setSky(){ if (window.__t14skyTheme && window.__t14skyTheme()) return; scene.background = new THREE.Color(cssv('--scene') || '#dbe5e9'); }")
# Android (the APK lag): glass without the backdrop blur over the 3D canvas, see app/glass.css html.lite
_hdr = ''   # 09.11.2026: шапка ADMIN-RULE (08.11) в начале app.js — снять перед проверкой и вернуть наверх
if app.startswith('/* ADMIN-RULE'): _e = app.index('*/') + 2; _hdr, app = app[:_e] + '\n', app[_e:].lstrip('\n')
assert app.startswith('(async function(){')
app = _hdr + "if (/Android/i.test(navigator.userAgent)) document.documentElement.classList.add('lite');\n" + app
# Android: all layers as on iOS (glued by app/batch_part.js); the idle redraw and the labels less often
_rr = "new THREE.WebGLRenderer({canvas,antialias:true,alpha:false})"
assert app.count(_rr) == 1, 'renderer'
app = app.replace(_rr, "new THREE.WebGLRenderer({canvas,antialias:true,alpha:false,powerPreference:'high-performance'})")
_id = "if (moved || tween || skyA || bA || now < kickUntil || now - lastDraw > 500){"
assert app.count(_id) == 1, 'idle'
app = app.replace(_id, "if (moved || tween || skyA || bA || now < kickUntil || now - lastDraw > (LITE ? 1500 : 500)){")
_lb = "if (moved || now - lastLab > 400){"
assert app.count(_lb) == 1, 'labels'
app = app.replace(_lb, "if (moved || now - lastLab > (LITE ? 900 : 400)){")
_fn = "function frame(now){"
assert app.count(_fn) == 1
app = app.replace(_fn, "const LITE = document.documentElement.classList.contains('lite');\n" + _fn)
# object cards, variant C (23.10.2026): the output plan/fact by production area, when the data is connected (output.json)
_ob = B + 'output.json'
assert app.count('/*__OUTPUT__*/null') == 1
import os as _oso
if _oso.path.exists(_ob): app = app.replace('/*__OUTPUT__*/null', _cg1_read_file(_ob, encoding='utf-8').replace('<', '\\u003c'))
# the warehouse card: today's stock (gen_stock.py writes the brief from the 1С mailings)
import os as _os2
_sb = B + 'stock_brief.json'
assert app.count('/*__STOCK__*/null') == 1
if _os2.path.exists(_sb): app = app.replace('/*__STOCK__*/null', _cg1_read_file(_sb, encoding='utf-8').replace('<', '\\u003c'))
for _a, _b in (('видны в режиме «Под землёй»', 'видны из-под земли: наклоните вид вниз за уровень глаз'), ('видна в режиме «Под землёй»', 'видна из-под земли: наклоните вид вниз за уровень глаз')):
    assert app.count(_a) == 1, _a; app = app.replace(_a, _b)   # the button «Под землёй» is gone: underground by tilting
_lay = "['park','Проезд, газоны и парковка у админ. здания','#7a8084',['parking'],1,'Здания и участок'],"
assert app.count(_lay) == 1, 'fleet layer'
app = app.replace(_lay, _lay + "['traffic','Схема движения транспорта (печать А4 — внизу «Ещё слоёв»)','#d35400',['traffic'],0,'Здания и участок'],['fleet','Автопарк на парковках','#c1121c',['fleet'],1,'Здания и участок'],")   # 29.11.2026 (noov2911): слой «Схема движения транспорта» (27.11) — как на портале
_wsj = "  // panel joints\n"
assert app.count(_wsj) == 1, 'ws joints'
app = app.replace(_wsj, "  // 17.11.2026 (камера 050, кадр 26.10): красно-оранжевая полоса от земли до подоконников по всем фасадам (по проекту — серый профлист цоколя RAL 7043)\n"
  "  {const ro=0xd8431f;[[-0.25,6.75],[9.75,44.735],[45.745,49.75]].forEach(([a,b])=>wbox(g.ws_walls,a,b,-.36,-.33,-.05,1.0,ro,ckInfo));wbox(g.ws_walls,-.25,49.75,W+.33,W+.36,-.05,1.0,ro,ckInfo);"
  "wbox(g.ws_walls,-.36,-.33,-.33,W+.33,-.05,1.0,ro,ckInfo);wbox(g.ws_walls,49.83,49.86,-.33,W+.33,-.05,1.0,ro,ckInfo);}\n" + _wsj)
_crd = "  if (k==='park'){ const p=u.pk;"
assert app.count(_crd) == 1, 'fleet card'
app = app.replace(_crd, """  if (k==='car'){ const c=u.car, f=v=>v==null?'уточняется':typeof v==='number'?nf(v,v<10&&v%1?2:0)+' т':esc(String(v));
    return {k:c.place==='office'?'Автопарк · парковка у АБК':c.place==='dock'?'Автопарк · у рампы склада № 1':'Автопарк · открытая стоянка у гаража', t:c.name, d:`<dl class="kv"><dt>Тип</dt><dd>${esc(c.type)} · ${esc(c.body)}</dd><dt>Марка</dt><dd>${esc(c.make)}</dd><dt>Модель</dt><dd>${esc(c.model)}</dd><dt>Грузоподъёмность</dt><dd>${f(c.payload)}</dd><dt>Мест</dt><dd>${c.seats==null?'уточняется':esc(String(c.seats))}</dd><dt>Габарит</dt><dd>≈ ${nf(c.L,1)} × ${nf(c.W,1)} × ${nf(c.H,1)} м</dd><dt>Топливо</dt><dd>${esc(c.fuel||'—')}</dd><dt>Цвет</dt><dd>${c.livery?'фирменная ливрея':'на модели условно — уточняется'}</dd></dl><p>${c.livery?'Фирменная ливрея: белый кузов, красная полоса RAL 3020, знак «Фабрикант» на бортах. ':''}Госномер и водитель — в справочнике «Гараж».</p><p>Источник: ${esc(c.src)}</p>`}; }
""" + _crd)
assert '</script' not in app.lower()
shell = _UI.shell(_cg1_read_file(B + 'app/shell.html', encoding='utf-8'))
d = _cg1_read_json(B + 'site_app.json', encoding='utf-8')
_RV.apply_pre(d)
import corr_1117 as _C17g; _C17g.gas_snap(d, _RV._zat(d))   # 17.11.2026: газ «по забору»/«по стене» — на забор и стены, без лишних опор
import sys as _sn; _sn.path.insert(0, B + 'net'); import netdet as _ND; _ND.annotate(d)   # pipe sizes from the labels, risers and jogs between pipe ends
d['areas'] = _cg1_read_json(B + 'areas.json', encoding='utf-8')   # production areas (staff page) shown as a layer
_fix = _cg1_read_json(B + 'site_fix.json', encoding='utf-8')
d['parking'] = [{k: v for k, v in pk.items() if not k.endswith('_px')} for pk in _fix.get('parking', [])]
d['company'] = _cg1_read_json(B + 'admin/company.json', encoding='utf-8')
try: d['company']['gsm'] = _cg1_read_json(B + 'admin/garage_gsm.json', encoding='utf-8')   # 26.10.2026 (пользователь): справочник «Гараж» — машина → водитель и контакты → норма → факт → пробег/моточасы
except FileNotFoundError:
    # намеренно: при отсутствии необязательного garage_gsm.json сохраняем данные company без дополнения gsm.
    pass   # board «Компания» 30.09.2026: floors, rooms, people; drivers
d['front'] = _cg1_read_json(B + 'front/front.json', encoding='utf-8')   # driveway, lawns, paths, porch at the admin building (cameras 010–012)
import sys as _s0; _s0.path.insert(0, B + 'sat'); _s0.path.insert(0, B)
from px_geo import px2loc as _px2loc; import post_edits as _PE
# along the north-east wall of the two-storey part of the upholstery shop (photo «дорога у нового склада»): concrete strip at the wall, then a strip of soil and gravel, then the asphalt road
def _strip(A, Bp, n, w0, w1):
    import numpy as _np
    A, Bp, n = _np.array(A, float), _np.array(Bp, float), _np.array(n, float)
    return [[round(float(v), 2) for v in p] for p in (A + n * w0, Bp + n * w0, Bp + n * w1, A + n * w1)]
_bn = {b['k']: b for b in d['buildings']}.get('b37n')
if _bn:
    import numpy as _np
    _P = _np.array(_bn['poly'], float); _i = max(range(len(_P)), key=lambda i: ((_P[i] + _P[(i + 1) % len(_P)]) / 2) @ _np.array([.46, .89]))
    _A, _B = _P[_i], _P[(_i + 1) % len(_P)]; _t = (_B - _A) / _np.linalg.norm(_B - _A); _n = _np.array([_t[1], -_t[0]])
    if _n @ (((_A + _B) / 2) - _P.mean(axis=0)) < 0: _n = -_n
    _src = 'фото 21.10.2026 (О. Сотрудник5, ОМТС), «дорога у нового склада»'
    d['front']['surfaces'] += [
        {'kind': 'concrete', 'h': .15, 'name': 'Бетонная отмостка вдоль стены материального склада', 'src': _src, 'poly': _strip(_A, _B, _n, 0, 1.0),
         'note': 'Бетонная полоса ≈ 1 м вдоль северо-восточной стены двухэтажной части цеха мягкой мебели, с бортом ≈ 15 см. Ширина — по фото, приблизительно.'},
        {'kind': 'soil', 'name': 'Полоса грунта со щебнем', 'src': _src, 'poly': _strip(_A, _B, _n, 1.0, 3.6),
         'note': 'Между отмосткой и асфальтом — полоса грунта со щебнем ≈ 2,5 м, в ней виден люк колодца (на топосъёмке 2016 г. его нет, место по фото не определить). Ширина — по фото, приблизительно.'}]
d['front']['lines'].append({'kind': 'mesh', 'closed': True, 'h': 1.8, 'name': 'Сетчатое ограждение площадки ТП-1', 'src': 'топосъёмка 2016 г. (16/208-и-РАВП-ИГДИ)',
                            'note': 'Огороженная площадка вокруг ТП-1 по топосъёмке 2016 г.; высота ≈1,8 м и сетка-рабица — условно.',
                            'pts': [[round(float(v), 2) for v in _px2loc(p)] for p in _PE.TP1_YARD_PX]})
# literas, official names and areas from the property list (front/registry.json), checked against the survey footprints
import sys as _sys; _sys.path.insert(0, B + 'front')
from registry_apply import enrich as _enrich, REG as _REG
_bk = {b['k']: b for b in d['buildings']}
_items = _enrich(_bk)
for _it in _items:
    for _i, _k in enumerate(_it['parts']):
        if _k not in _bk: continue
        _bk[_k]['lit'] = _it.get('plit', {}).get(_k, _it['lit'])
        _bk[_k]['reg'] = {kk: _it.get(kk) for kk in ('lit', 'title', 'purpose', 'floors', 'area', 'cad', 'value', 'plot', 'owner', 'note', 'conf', 'fp', 'eff', 'status', 'check', 'egrn')}
        _bk[_k]['reg'].update({'parts': [_bk[p]['name'] for p in _it['parts'] if p in _bk], 'main': _i == 0})
d['reg'] = {'doc': _REG['doc'], 'plots': _REG['plots'], 'missing': [{kk: _it.get(kk) for kk in ('lit', 'title', 'area', 'cad', 'plot', 'note')} for _it in _items if not _it['parts']]}
for _b in d['buildings']:                                         # what the photos of 21.10.2026 show of a building
    if _b['k'] in d['front'].get('bnotes', {}): _b['note'] = ((_b.get('note') or '') + ' ' + d['front']['bnotes'][_b['k']]).strip()
# sanitary protection zone project (ООО «Альфа-С», 2019): boundary, design points, emission and noise sources (szz/build_szz.py)
_z = _cg1_read_json(B + 'szz/szz.json', encoding='utf-8'); _z.pop('noise_grid', None)
for _s in _z['sources']: _s.pop('cm', None)
d['szz'] = _z
# 2025: inventory of emission sources, dispersion calculations, НДВ of the galvanic shop (ООО «Экопроект»; ndv/build_ndv.py)
_n = _cg1_read_json(B + 'ndv/ndv.json', encoding='utf-8')
for _b in d['buildings']:
    if _b['k'] in _n['rename'] and _b['name'] == _n['rename'][_b['k']][1]: _b['name'] = _n['rename'][_b['k']][0]
    if _b['k'] in _n['bnote']: _b['note'] = ((_b.get('note') or '') + ' ' + _n['bnote'][_b['k']]).strip()
# canopy project over lit. З (ТЕР14-НК, 10.2026): a cantilever roof from the sewing workshop's axis Б over the roof of lit. З
_W = d.get('ws_frame')
if _W:
    _O, _es, _et = _W['O'], _W['es'], _W['et']; _P = lambda s_, t_: [round(_O[0] + _es[0] * s_ + _et[0] * t_, 2), round(_O[1] + _es[1] * s_ + _et[1] * t_, 2)]
    d['projcanopy'] = {'base': _W['base'], 'v': {'5': [_P(-0.75, 11.45), _P(50.05, 11.45), _P(50.05, 16.55), _P(-0.75, 16.55)], '7': [_P(-0.75, 11.45), _P(50.05, 11.45), _P(50.05, 18.55), _P(-0.75, 18.55)]},
        'top': 7.95, 'edge': {'5': 6.93, '7': 6.936}, 'over': 'bProd',
        'name': 'Навес над лит. З — проект ТЕР14-НК (не построен)',
        'rows': [['Шифр', 'ТЕР14-НК «Навес-консоль», КМ-1…КМ-5, 10.2026'], ['Вариант 5 м', 'кровля 50,8 × 5,1 = 259 м², уклон 1:5; балки 20Б1, прогоны 18П × 3; металл 6,05 т'],
                 ['Вариант 7 м', 'кровля 50,8 × 7,1 = 361 м², уклон 1:7; балки 26Б1, прогоны 18П × 4; металл 7,70 т (пунктир)'],
                 ['Отметки', 'верх у швейного цеха +7,950, на краю +6,930 (от пола швейного цеха, ±0,000 = 106,75); кровля лит. З +5,830'],
                 ['Опоры', 'стойки С-1 по северной стене лит. З и колонны К-1 внутри З; каркас швейного цеха не нагружается'],
                 ['Нагрузки', 'снег III р-н, 2,10 кПа расч.; ветер I р-н'], ['Покрытие', 'профнастил Н60-845-0,7, сталь С255, грунт ГФ-021 + ПФ-115']],
        'note': 'Проект навеса над кровлей лит. З у северной стены швейного цеха по оси Б, два варианта консоли — 5 и 7 м. Положение — по осям швейного цеха 1–10; где именно стоят колонны внутри лит. З, в модели не показано. Файлы — в «Архиве».'}
# facts from the re-review of the documents (docs2025/enrich_*.json): card notes, renames, equipment, surfaces
import glob as _gl
d.setdefault('equip', [])
for _fn in sorted(_gl.glob(B + 'docs2025/enrich_*.json')):
    _E = _cg1_read_json(_fn, encoding='utf-8')
    for _b in d['buildings']:
        if _b['k'] in _E.get('rename', {}): _b['name'] = _E['rename'][_b['k']]
        if _b['k'] in _E.get('bnote', {}): _b['note'] = ((_b.get('note') or '') + ' ' + _E['bnote'][_b['k']]).strip()
    for _g in d.get('gasdev', []):
        for _kk, _tx in _E.get('gas', {}).items():
            if _g['name'].startswith(_kk) and _tx not in _g.get('note', ''): _g['note'] = (_g.get('note', '') + ' ' + _tx).strip()
    d['equip'] += _E.get('equip', [])
    d['front']['surfaces'] += _E.get('surfaces', [])
_norm = lambda c: ':'.join(c.split(':')[:3] + [str(int(c.split(':')[3]))])
for _pk, _pv in d['reg']['plots'].items():
    _u = _n['parcels'].get(_norm(_pk))
    if _u: _pv['use'], _pv['use_doc'] = _u
for _k in ('rename', 'bnote', 'parcels'): _n.pop(_k)
d['ndv'] = _n
_RV.apply_post(d)
import water_v1 as _WV; _WV.wells(d)   # водопровод В1 по исполнительной схеме 2015 г.: колодцы ВК-1…ВК-7, вводы 1–2, пожарный резервуар (24.10.2026)
import trees_1024 as _TR; _TR.apply(d, _RV._zat(d))   # деревья и насаждения у админздания по фото 21.10.2026 (пользователь 24.10.2026)
# the L-shaped workshop лит. С is two production areas (the user, 23.10.2026): the short wing — металлоизделия, the long bar — ГКИ
import split_b43 as _SB; _SB.split(d)
import split_b29 as _SB29; _SB29.split(d)   # лит. И1–И4: транзитный склад и участок операторских кресел, участок ТПА, его пристройка и склад (23.10.2026)
import sys as _sys; _sys.path.insert(0, B + 'detail'); import specs as _DS   # detail of the buildings: materials, roof forms, openings (detail/specs.py)
_det = _DS.specs(d['buildings'])
for _b in d['buildings']:
    if _b['k'] in _det: _b['det'] = _det[_b['k']]
import corr_1026 as _C26; _C26.apply(d, _RV._zat(d))   # 26.10.2026: стык лит. Б–П, погрузочная площадка, эстакада у админздания, остатки «КН», цех директорских кресел, тексты Сотрудник18
import corr_1027 as _C27; _C27.apply(d)   # 27.10.2026: Сотрудник18 B4 (раздевалки — кирпич, скатная кровля), B13 (спуски фидера № 8 к ТП-3 и КТП), B17 (отвод канализации W07)
import corr_1028 as _C28; _C28.apply(d)   # 28.10.2026: бот №17 — часовня лит. Н по фото О. Сотрудник5 (кирпич, арочная кровля, главка с крестом)
import corr_cams_1028 as _CC; _CC.apply(d, _RV._zat(d))   # 28.10.2026: камеры — места, направление, наклон, угол обзора по кадрам 26.10 и скриншотам А. Сотрудник20
import corr_cams_1028b as _CB; _CB.apply(d, _RV._zat(d))   # 28.10.2026, второй заход: ответ А. Сотрудник20 — 053 выше, 042 на забор, 019 и 024 внутрь, 063 с вагончиком, новая 028, склад ТПА вплотную, 10 бытовок
import corr_alex_1106 as _AX; _AX.apply(d, _RV._zat(d))   # 09.11.2026: правки А. В. Сотрудник20 (письмо 06.11, «да» 09.11) — work/alex_0611/plan.md
import corr_tsh_1114 as _TS; _TS.apply(d)   # 14.11.2026: головная секция ТШ-15НМ над бункером «Гефест», описание котла (fabrika/work/tsh15nm/pkg)
_sys.path.insert(0, B + 'fleet'); import fleet as _FLT; _FLT.apply(d)   # 17.11.2026: автопарк — места, ТТХ, ливрея (fleet/fleet.py)
import corr_1117 as _C17; _C17.apply(d)   # 17.11.2026 (ночь): детализация зданий по кадрам камер и фото коллег (review/corr_1117.py)
if _oso.environ.get('FABRIKA_DUMP'):
    _cg1_dump_func = json.dump
    _cg1_dump_value = d
    with open(_oso.environ['FABRIKA_DUMP'], 'w', encoding='utf-8') as _cg1_json_file:
        _cg1_dump_func(_cg1_dump_value, _cg1_json_file, ensure_ascii=False) # 28.10: выгрузка собранных данных модели для правок
# 01.11.2026, пользователь (журнал бота №12): фото зданий в карточках — build/bld_photos.json + build/bld_photos/*.jpg → S.bphotos (data: URI, сайт шифруется целиком)
import base64 as _b64
_BP = _cg1_read_json(B + 'bld_photos.json', encoding='utf-8') if os.path.exists(B + 'bld_photos.json') else {}
d['bphotos'] = {k: [{'src': 'data:image/jpeg;base64,' + _b64.b64encode(_cg1_read_file(B + 'bld_photos/' + x['f'], 'rb')).decode(), 'cap': x.get('cap', ''), 'by': x.get('by', ''), 'date': x.get('date', '')}
                    for x in v if os.path.exists(B + 'bld_photos/' + x['f'])] for k, v in _BP.items() if not k.startswith('_')}
import corr_cams_2811 as _K28; _K28.apply(d)   # 28.11.2026 (агент karta): камеры по ответу Сотрудник45 И. 27.11 (028 «ГКЗ улица», 017/019, 004 → рег. 249, вторые имена 005/016), IP с экрана сняты
import corr_net_2911 as _NET29; _NET29.apply(d)   # 29.11.2026 (Т. В., сверка карты — сети): разрывы сетей закрыты по колодцам/соседним трубам/стенам, кабель к камере 048 (fabrika/work/map2911/networks.xlsx)
import corr_live_2911 as _LV29; _LV29.apply(d)   # 29.11.2026 (noov2911): правки модели 25–28.11 с действующего портала (build/corr_live_2911.json)
import corr_byt_2911 as _BY29; _BY29.apply(d)   # 29.11.2026 (Т. В., снимок с iPad): бытовки у склада лит. Ф — прямоугольные, два ровных яруса, ряд вдоль забора; коробки с перекосом (mM2, nAdmN) — прямоугольники
import corr_0812 as _C0812; _C0812.apply(d)   # 08.12.2026: «ок» Т. В. (опрос) — детализация по кадрам камер, камеры выставлены по кадрам
import corr_0912 as _C0912; _C0912.apply(d)   # 09.12.2026: подробная модель часовни по фото (app/hero_part.js)
for _m in ('corr_0912_land', 'corr_0912_b10', 'corr_0912_roofs'):   # 09.12.2026: озеленение и въезд, админздание, кровли — по фото и спутнику (файл есть — применяется)
    if os.path.exists(B + 'review/' + _m + '.py'): __import__(_m).apply(d)
for _f in sorted(__import__('glob').glob(B + 'review/corr_0912_cam*.py')):   # 09.12.2026: сверка всех камер по зонам (Т. В.: «проверь остальные камеры, внимание на здания»)
    __import__(os.path.basename(_f)[:-3]).apply(d)
__import__('corr_0912_ramp').apply(d)   # 09.12.2026 13:03: пандус вплотную к b25, единый уровень кровли стыка b22–b25 (Т. В., скриншот у камеры 003) — после camZp
#   # 08.12.2026 (Т. В.: «детализация как у Варских, по кадрам камер»): лит. С — кровля, ворота, решётка, навес-курилка; окна бытовок; проёмы рампы склада (review/corr_0812.py)
site_json = json.dumps(d, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
edits_js = _cg1_read_file('/home/claude/site/assets/edits.js', encoding='utf-8')
import perf_hooks as _PH; app = _PH.app(app)   # 26.10.2026: качество отрисовки по силе устройства (app/perf.js)
app = _CC.app(app)   # 28.10.2026: угол обзора камеры из данных и строка «сверено по кадру» в карточке камеры
app = _AX.app(app)   # 09.11.2026: опоры газа (skip/brk), распашные ворота, радиомост, котлы по списку А. В. в карточке отопления
app = _TS.app(app)   # 14.11.2026: nTsh() — деталь ТШ-15НМ в слое оборудования
# 15.11.2026 CodeQL js/unneeded-defensive-code: в собранной модели все части на месте — проверка «typeof F === 'function'» для функции,
#   объявленной на верхнем уровне этого же скрипта, всегда истинна; убирается только здесь (в частях остаётся: часть собирается и без соседей).
import re as _re_ug
_TOP = set(_re_ug.findall(r'(?m)^(?:async )?function (\w+)\(', app))
_ug = [0]
def _ug_if(m):
    if m.group(1) not in _TOP: return m.group(0)
    _ug[0] += 1; return ''
def _ug_q(m):
    if m.group(1) not in _TOP: return m.group(0)
    _ug[0] += 1; return m.group(2)
app = _re_ug.sub(r"if ?\(typeof (\w+) ?=== ?'function'\) ?(?=\{?\1\()", _ug_if, app)
app = _re_ug.sub(r"typeof (\w+) ?=== ?'function' ?\? ?(\1\([^()]*\)) ?: ?(?:''|null)", _ug_q, app)
print('gen_app: лишних проверок typeof убрано', _ug[0])
out = (shell + '\n'
       '<script id="perf-js" src="assets/perf.js"></script>\n'
       '<script id="lib-loader">' + LOADER + '</script>\n'
       # 14.11.2026 (CodeQL js/xss-through-dom): данные сборки — объектом скрипта, а не текстом DOM (JSON.parse(textContent))
       '<script id="site-json">window.T14_SITE=' + site_json + ';</script>\n'
       '<script id="edits-js">' + edits_js + '</script>\n'
       '<script id="app-js">' + app + '</script>\n')
with open('/home/claude/site/index.html', 'w', encoding='utf-8') as _cg1_output_file:
    _cg1_output_file.write(out)
with open(B + 'app/app_full.js', 'w', encoding='utf-8') as _cg1_output_file:
    _cg1_output_file.write(app)
print('index.html', round(len(out) / 1e3), 'KB; app js', round(len(app) / 1e3), 'KB')
