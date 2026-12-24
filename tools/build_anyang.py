"""안양 전체 보기(anyang.html)를 기존 대시보드 템플릿에서 만든다.

입력: anyang.json(단지·출퇴근·통학·지형·공원을 한 파일에 담은 안양 전용 데이터), index_template.html, model.js
기존 대시보드(index.html·data.json)는 건드리지 않고, 템플릿의 화면 코드를 그대로 재사용하면서 아래만 바꾼다.
- 데이터: data.json 대신 anyang.json, access/terrain/parks 대신 anyang.json 안의 같은 구조
- 첫 화면: 안양 전체(만안·동안), 비교군 계산용 인접 시·구 단지(peerOnly)는 목록·차트에서 숨김
- 필터: 단지 구분(기존 K-apt · 신규 RTMS · 위치 미확인), 세대수(미확인 제외)
- 추가: 지도, 전체 단지 표, 신규 단지 안내 문구
사용: python tools/build_anyang.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from area_bands import load_bands
load_bands()   # 면적 구간 겹침 검사


def sub(html, old, new, count=1):
    n = html.count(old)
    if n != count:
        raise SystemExit(f"템플릿 치환 실패({n}회 발견): {old[:70]!r}")
    return html.replace(old, new)


EXTRA_CSS = """
  .srcbadge{display:inline-block;font-size:11px;padding:1px 7px;border-radius:9px;margin-left:4px;vertical-align:1px}
  .src-kapt{background:#e8eef6;color:#36506f} .src-rtms{background:#fdf0dc;color:#8a5a12} .src-noloc{background:#f4e3e3;color:#8a2f2f}
  .anynote{background:#fff8ec;border:1px solid #f0dcb8;border-radius:10px;padding:8px 10px;font-size:12.5px;line-height:1.7;margin:4px 0 10px}
  #mapCard,#tableCard{margin-top:16px;padding:16px}
  #map{height:540px;border-radius:10px;overflow:hidden}
  .tblwrap{max-height:640px;overflow:auto;border:1px solid var(--line);border-radius:10px}
  table.anyt{border-collapse:collapse;width:100%;font-size:12.5px}
  table.anyt th{position:sticky;top:0;background:#f3f5f8;text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);white-space:nowrap;cursor:pointer}
  table.anyt td{padding:5px 8px;border-bottom:1px solid #eef1f4;white-space:nowrap}
  table.anyt tr.cand td{background:#eef8f5} table.anyt tr:hover td{background:#f7f9fb;cursor:pointer}
  table.anyt td.num{text-align:right;font-variant-numeric:tabular-nums}
"""

CONTROLS = """    <div class="grp">
      <label for="srcSel">단지 구분</label>
      <select id="srcSel"><option value="">전체</option><option value="kapt">기존 단지(K-apt)</option><option value="rtms">신규 단지(실거래)</option><option value="noloc">위치 미확인</option></select>
    </div>
    <div class="grp">
      <label for="cmpSel">가격 비교군</label>
      <select id="cmpSel"><option value="kapt">기존 단지만(수도권 대시보드와 같음)</option><option value="all">신규 단지까지 포함</option></select>
    </div>
    <div class="grp">
      <label for="hhSel">세대수</label>
      <select id="hhSel"><option value="0">전체(미확인 포함)</option><option value="100">100세대 이상</option><option value="300">300세대 이상</option><option value="500">500세대 이상</option><option value="1000">1,000세대 이상</option></select>
    </div>
    <div class="grp">
      <label>건축연도</label>"""

SECTIONS = """
  <section class="card" id="mapCard"><div class="chart-heading" style="padding:0 0 8px"><div><h2>안양 단지 지도</h2><span id="mapCaption">진한 초록은 현재 면적 보기 기준 임장 후보(입지 60점 이상 · 비교군 대비 −10% 이하)입니다.</span></div></div><div id="map"></div></section>
  <section class="card" id="tableCard"><div class="chart-heading" style="padding:0 0 8px"><div><h2>안양 전체 단지 표</h2><span id="tblCaption"></span></div></div><div class="tblwrap"><table class="anyt" id="anyTable"></table></div></section>

  <div class="foot" id="foot"></div>"""

CMP_JS = r"""// 가격 비교군 두 가지: kapt=기존 단지(+인접 시·구)만 비교군으로 써서 기존 단지 값이 수도권 대시보드와 같음,
// all=신규 단지까지 비교군에 넣음. 신규 단지 자신의 비교값은 두 경우 모두 계산한다(kapt는 신규 단지 1곳 + 기존 단지로 계산).
const CMP_ALL = comparisons;
const CMP_KAPT = (()=>{
  const base = DATA.complexes.filter(c=>c.src!=="rtms");
  const r = Object.fromEntries(ACTIVE_BANDS.map(b=>["r"+b.key, peerComparisons(bandHomes(base,b), b.key)]));
  for (const c of DATA.complexes) {
    if (c.src!=="rtms" || !Number.isFinite(c.lat)) continue;
    const near = base.filter(p=>Number.isFinite(p.lat) && distanceMeters(c,p) <= 2100);
    for (const b of ACTIVE_BANDS) { if (!bandInRegion(b,c)) continue;
      const v = peerComparisons(bandHomes([c, ...near],b), b.key).get(c.c); if (v) r["r"+b.key].set(c.c, v); }
  }
  return r;
})();
comparisons = CMP_KAPT;"""

ANY_JS = r"""
/* ---------- 안양 전체 보기 전용 ---------- */
const srcOf = c => c.src==="rtms" ? (c.loc ? "rtms" : "noloc") : "kapt";
const SRC_LABEL = {kapt:"기존", rtms:"신규", noloc:"위치 미확인"};
const srcBadge = c => `<span class="srcbadge src-${srcOf(c)}">${SRC_LABEL[srcOf(c)]}</span>`;
function anyNote(c){
  if (c.src!=="rtms") {
    const fix = c.p59fix ? " 이번에 실거래 단지와 새로 맞춰 59㎡ 가격(전용 57 이상 61 미만)을 다시 계산했습니다." : "";
    return `<div class="anynote">${srcBadge(c)} 기존 대시보드 단지입니다. 입지점수는 기존 대시보드와 같습니다.${fix}</div>`;
  }
  const dup = c.dup ? ` 기존 단지 <b>${esc(c.dup)}</b>와 위치가 겹쳐 같은 단지의 다른 이름일 수 있습니다.` : "";
  return `<div class="anynote">${srcBadge(c)} 실거래(RTMS)에만 있는 단지입니다 · ${esc(c.addr||"")}${c.loc? " (지번 좌표)" : " · 위치 미확인"}.<br>`+
    `세대수·난방·관리 등 K-apt 항목과 상품성·환금성은 미확인입니다. 입지점수는 기존과 같은 산식이며, 공원 4점은 인접 기존 단지 값을 거리 가중 보간한 근사, 의료는 건강보험심사평가원 의원 좌표, 역·마트·학교는 기존 단지 자료에서 역산한 카카오 좌표를 씁니다. 지형은 표고·300m 기복·초교·역 표고차만 계산했고 보행 안전 항목은 미산출입니다.${dup}</div>`;
}
const gapOf = (c,area) => comparisons["r"+area].get(c.c)?.gap ?? null;
const isCand = (c,area) => { const x=scores.get(c.c)?.x, g=gapOf(c,area); return x!=null && x>=60 && g!=null && g<=-10; };
let tblSort = {k:"cand", dir:-1};
function renderTable(){
  const list = filtered();
  const cols = [
    ["src","구분",c=>SRC_LABEL[srcOf(c)]],["g","구",c=>c.g],["d","동",c=>c.d],["n","단지명",c=>c.n],
    ["y","준공",c=>c.y==null?null:Math.round(c.y)],["h","세대수",c=>c.h],["x","입지",c=>scores.get(c.c)?.x],
    ...ACTIVE_BANDS.flatMap(b=>[["p"+b.key,b.label+" 중위(억)",c=>c["p"+b.key]],["g"+b.key,b.key+" 비교",c=>gapOf(c,b.key)]]),
    ["cand","후보",c=>ACTIVE_BANDS.reduce((s,b,i)=>s+(isCand(c,b.key)?2**(ACTIVE_BANDS.length-1-i):0),0)]];
  const isP = k => ACTIVE_BANDS.some(b=>k==="p"+b.key), isG = k => ACTIVE_BANDS.some(b=>k==="g"+b.key);
  const anyCand = c => ACTIVE_BANDS.some(b=>isCand(c,b.key));
  const get = Object.fromEntries(cols.map(([k,,f])=>[k,f]));
  const f = get[tblSort.k];
  const rows = list.slice().sort((a,b)=>{
    const va=f(a), vb=f(b);
    if (va==null && vb==null) return a.c.localeCompare(b.c);
    if (va==null) return 1; if (vb==null) return -1;
    const r = (typeof va==="string" ? va.localeCompare(vb,"ko") : va-vb)*tblSort.dir;
    return r || ((scores.get(b.c)?.x??-1)-(scores.get(a.c)?.x??-1));
  });
  document.getElementById("tblCaption").textContent =
    `현재 필터 ${fmt(list.length)}곳 · 임장 후보 ${ACTIVE_BANDS.map(b=>b.label+" "+list.filter(c=>isCand(c,b.key)).length+"곳").join(" · ")}(입지 60점 이상 · 비교군 대비 −10% 이하). 머리글을 누르면 정렬됩니다.`;
  const cell = (k,c)=>{
    const v=get[k](c);
    if (k==="src") return `<td>${srcBadge(c)}</td>`;
    if (k==="x") return `<td class="num">${v==null?"보류":v.toFixed(1)}</td>`;
    if (isP(k)) { const n=c["n"+k.slice(1)]||0; return `<td class="num">${v==null?"–":(v/10000).toFixed(2)+" · "+n+"건"}</td>`; }
    if (isG(k)) return `<td class="num">${v==null?"–":gapText(v)}</td>`;
    if (k==="h") return `<td class="num">${v==null?"미확인":fmt(v)}</td>`;
    if (k==="cand") return `<td>${ACTIVE_BANDS.filter(b=>isCand(c,b.key)).map(b=>b.key).join("·")}</td>`;
    return `<td>${esc(v==null?"–":v)}</td>`;
  };
  document.getElementById("anyTable").innerHTML =
    `<thead><tr>${cols.map(([k,l])=>`<th data-k="${k}">${l}${tblSort.k===k?(tblSort.dir>0?" ▲":" ▼"):""}</th>`).join("")}</tr></thead><tbody>`+
    rows.map(c=>`<tr data-code="${esc(c.c)}" class="${anyCand(c)?"cand":""}">${cols.map(([k])=>cell(k,c)).join("")}</tr>`).join("")+`</tbody>`;
}
document.getElementById("anyTable").addEventListener("click", e=>{
  const th = e.target.closest("th[data-k]");
  if (th){ const k=th.dataset.k; tblSort = {k, dir: tblSort.k===k ? -tblSort.dir : (k==="n"||k==="g"||k==="d"||k==="src"?1:-1)}; renderTable(); return; }
  const tr = e.target.closest("tr[data-code]"); if (tr) { selectComplex(tr.dataset.code); document.getElementById("side").scrollIntoView({behavior:"smooth",block:"start"}); }
});
const mapEl = document.getElementById("map");
let mapBound = false;
function renderMap(){
  if (typeof Plotly === "undefined") return;
  const area = areaOf();
  const list = filtered().filter(c=>Number.isFinite(c.lat) && Number.isFinite(c.lng));
  const groups = [
    ["기존 단지", list.filter(c=>srcOf(c)==="kapt" && !isCand(c,area)), "#6f86a6", 7],
    ["신규 단지", list.filter(c=>srcOf(c)==="rtms" && !isCand(c,area)), "#e08a1e", 7],
    [`임장 후보(${area}㎡)`, list.filter(c=>isCand(c,area)), "#0f6b5e", 12]];
  const type = Plotly.PlotSchema && Plotly.PlotSchema.get().traces.scattermap ? "scattermap" : "scattermapbox";
  const sub = type==="scattermap" ? "map" : "mapbox";
  const traces = groups.map(([name,g,color,size])=>({type, name:`${name} (${g.length})`, lat:g.map(c=>c.lat), lon:g.map(c=>c.lng),
    mode:"markers", marker:{size, color, opacity:0.85},
    customdata:g.map(c=>[c.c]),
    text:g.map(c=>`<b>${esc(c.n)}</b> · ${SRC_LABEL[srcOf(c)]}<br>${esc(c.g)} ${esc(c.d)} · 입지 ${scores.get(c.c)?.x==null?"보류":scores.get(c.c).x.toFixed(1)} · ${area}㎡ ${gapText(gapOf(c,area))}`),
    hovertemplate:"%{text}<extra></extra>"}));
  const lay = {margin:{l:0,r:0,t:0,b:0}, legend:{x:0.01,y:0.99,bgcolor:"rgba(255,255,255,.85)"}, showlegend:true};
  lay[sub] = {style:"open-street-map", center:{lat:37.395,lon:126.935}, zoom:12};
  Plotly.react(mapEl, traces, lay, {responsive:true, displaylogo:false, scrollZoom:true});
  if (!mapBound && typeof mapEl.on==="function"){
    mapBound = true;
    mapEl.on("plotly_click", e=>{ const p=e.points&&e.points[0]; const code=p&&p.customdata&&p.customdata[0]; if(code) selectComplex(code); });
  }
}
document.getElementById("srcSel").onchange = e=>{ state.src = e.target.value; render(); };
document.getElementById("cmpSel").onchange = e=>{ comparisons = e.target.value==="all" ? CMP_ALL : CMP_KAPT; render(); };
document.getElementById("hhSel").onchange = e=>{ state.hh = +e.target.value; render(); };
"""


def render():
    html = (ROOT / "index_template.html").read_text()
    data = (ROOT / "anyang.json").read_text().strip().replace("</", "<\\/")
    model = (ROOT / "model.js").read_text().replace("</script", "<\\/script")
    html = sub(html, "<title>서울·수도권 아파트 입지 × 시세 9분면 대시보드</title>",
               "<title>안양 전체 단지 · 입지 × 시세 (Project H)</title>")
    html = sub(html, "</style>", EXTRA_CSS + "</style>")
    html = sub(html, '<a class="method-link" href="https://github.com/Jiwoon625/Project-H#평가기준"',
               '<a class="method-link" href="./">수도권 대시보드</a>\n  <a class="method-link" href="https://github.com/Jiwoon625/Project-H#평가기준"')
    html = sub(html, "<div><h1>다음 집의 가능성을 찾다</h1><p>입지와 가격을 함께 보고, 직접 가볼 단지를 골라보세요.</p></div>",
               "<div><h1>안양 전체 단지 보기</h1><p>K-apt 등록 단지에 실거래가 있는 단지를 모두 더해, 같은 입지 산식과 가격 기준으로 비교합니다.</p></div>")
    html = sub(html, '<script src="access.js"></script>\n<script src="terrain.js"></script>\n<script src="parks.js?v=20261207"></script>\n<script src="model.js"></script>',
               f'<script>\nconst ANY = {data};\nconst ACCESS = ANY.access, TERRAIN = ANY.terrain, PARKS = ANY.parks;\n</script>\n<script>\n{model}\n</script>')
    html = sub(html, "const DATA = /*__DATA__*/;", "const DATA = ANY;")
    html = sub(html, "/*__BANDS__*/", (ROOT / "area_bands.json").read_text().strip())
    html = sub(html, 'const state = {view:"r59", preset:"metro", period:10, sido:"서울",',
               'const state = {src:"", hh:0, view:"r59", preset:"metro", period:10, sido:"",')
    html = sub(html, "for (const c of DATA.complexes) scores.set(c.c,assessment(c,accessFor(c)));",
               "for (const c of DATA.complexes){ if (c.peerOnly) continue; const s = assessment(c,accessFor(c));\n"
               "  if (c.src===\"rtms\"){ s.product = null; s.demand = null; }   // K-apt 항목(세대수·설비·전세가율)이 없어 미확인\n"
               "  scores.set(c.c,s); }")
    line = 'const comparisons = Object.fromEntries(ACTIVE_BANDS.map(b => ["r"+b.key, peerComparisons(bandHomes(DATA.complexes,b), b.key)]));'
    html = sub(html, line, "let" + line[5:] + "\n" + CMP_JS)
    html = sub(html, "  const gs = DATA.complexes.filter(c=>!state.sido || c.si===state.sido).map(c=>c.g);",
               "  const gs = DATA.complexes.filter(c=>!c.peerOnly && (!state.sido || c.si===state.sido)).map(c=>c.g);")
    html = sub(html, "  return DATA.complexes.filter(c=>{\n    if (state.sido && c.si !== state.sido) return false;",
               "  return DATA.complexes.filter(c=>{\n    if (c.peerOnly) return false;\n"
               "    if (state.src && srcOf(c) !== state.src) return false;\n"
               "    if (state.hh && !(c.h >= state.hh)) return false;\n"
               "    if (state.sido && c.si !== state.sido) return false;")
    html = sub(html, "  DATA.complexes.forEach(c=>(c.ln||[]).forEach(l=>{ cnt[l] = (cnt[l]||0)+1; }));",
               "  DATA.complexes.forEach(c=>!c.peerOnly && (c.ln||[]).forEach(l=>{ cnt[l] = (cnt[l]||0)+1; }));")
    html = sub(html, "    <div class=\"grp\">\n      <label>건축연도</label>", CONTROLS)
    html = sub(html, "\n  <div class=\"foot\" id=\"foot\"></div>", SECTIONS)
    html = sub(html, "  return `<h3>면적형별 가격 비교</h3>${ACTIVE_BANDS",
               "  return `${anyNote(c)}<h3>면적형별 가격 비교</h3>${ACTIVE_BANDS")
    html = sub(html, "  updateStats();\n  renderHiList();",
               "  updateStats();\n  renderHiList();\n  renderTable();\n  renderMap();")
    html = sub(html, "    `<span class=\"pill\">단지 <b>${fmt(list.length)}</b></span>`+",
               "    `<span class=\"pill\">단지 <b>${fmt(list.length)}</b> (기존 ${fmt(list.filter(c=>srcOf(c)===\"kapt\").length)} · 신규 ${fmt(list.filter(c=>srcOf(c)!==\"kapt\").length)})</span>`+")
    html = sub(html, "/* ---------- boot ---------- */", ANY_JS + "\n/* ---------- boot ---------- */")
    html = sub(html, """  document.getElementById("scope").textContent =
    `서울 ${gu.size}개 구` + (gi.length ?
      ` · 경기 ${giCity.length}개 시${giGu ? `·${giGu}개 구` : ""}` : "") +
    (ic.length ? ` · 인천 ${ic.length}개 구` : "");""",
               """  document.getElementById("scope").textContent = "안양시 만안구 · 동안구";""")
    html = sub(html, """  `기준 ${DATA.generated} · 단지 ${fmt(DATA.complexes.length)}개 · ` +""",
               """  `기준 ${DATA.generated} · 안양 단지 ${fmt(DATA.complexes.filter(c=>!c.peerOnly).length)}개(기존 ${fmt(DATA.complexes.filter(c=>c.src==="kapt").length)} · 신규 ${fmt(DATA.complexes.filter(c=>c.src==="rtms").length)}) · ` +""")
    html = sub(html, "  출처 · 국토교통부 실거래가, K-apt, 카카오 로컬,",
               "  안양 전체 보기 · 신규 단지는 국토교통부 RTMS 아파트 매매 상세자료(2024-01~2026-11) 거래 단지이며 위치는 지번 주소 좌표(카카오맵 주소 검색)입니다. 면적형은 area_bands.json 한 곳에서 정합니다: 59㎡형 전용 57㎡ 이상 61㎡ 미만, 70㎡형 61㎡ 이상 75㎡ 미만(안양만), 84㎡형 75㎡ 이상 86㎡ 미만(신규 단지 기준, 기존 단지는 수도권 대시보드 값). 70㎡형은 2026-09에서 11 해제 제외 거래 중위가격이며 실거래 단지와 매칭되지 않은 기존 단지 14곳은 빈칸입니다. 의원 위치는 건강보험심사평가원 전국 병의원 현황(2026.9.)입니다.<br>\n"
               "  출처 · 국토교통부 실거래가, K-apt, 카카오 로컬,")
    (ROOT / "anyang.html").write_text(html)


if __name__ == "__main__":
    render()
