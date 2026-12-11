// Derive metrics from the current snapshot; a missing measurement stays null.
function assessment(home, access) {
  const factors = home.sb;
  const share = value => Math.max(0, Math.min(1, value));
  const times = (access?.times || []).filter(Number.isFinite).sort((a,b) => a-b);
  const trips = times.length >= 2
    ? 24 * share((85 - (times[0] + times[1]) / 2) / 65)
      + 12 * times.filter(t => t <= 45).length / ACCESS.hubs.length : null;
  const rail = 14 * (factors[0] + factors[1] + factors[2]) / 30;
  const schoolRows = access?.schools || [];
  const walkable = schoolRows.filter(row => row[1] != null);
  // Show every linked school; score the longest option, including joint catchments.
  const school = schoolRows.length && walkable.length === schoolRows.length
    ? 18 * share((1800 - Math.max(...walkable.map(row => row[1]))) / 1500) : null;
  const secondary = factors[4] / 2;
  const amenities = 1.4 * (factors[5] + factors[6] + (factors[12] || 0) + (factors[13] || 0));
  const terrain = slopePenalty(home.c);
  const base = trips != null && school != null ? trips + rail + school + secondary + amenities : null;
  const x = base != null ? Math.max(0, base + (terrain.total || 0)) : null;
  return {x, base, trips, rail, school, secondary, amenities, slope: terrain.total, slopeParts: terrain,
    product: 100 * (factors[7] + factors[8] + factors[9]) / 15,
    demand: 100 * (factors[10] + factors[11]) / 15};
}

// 경사 감점(최대 -4점, 2026-12-12). terrain.js(SRTM 30m) 값을 쓴다.
// ① 단지 반경 300m 기복: 10m 미만 0, 10~20m -0.5, 20~40m -1, 40m 이상 -2
// ② 배정 초교까지 표고차(오르막·내리막 무관): 5m 미만 0, 5~15m -0.5, 15m 이상 -1
// ③ 가장 가까운 역까지 표고차: ②와 같은 구간
// 자료가 없는 항목은 감점하지 않고 null로 남긴다(화면에 '경사 미확인').
// 최대 경사(90m 구간)는 건물·언덕 하나에도 튀어서 쓰지 않는다.
function slopePenalty(code) {
  const T = typeof TERRAIN !== 'undefined' && TERRAIN ? TERRAIN : null;
  const row = T && T.d ? T.d[code] : null;
  const pick = key => {
    const i = row ? T.f.indexOf(key) : -1;
    return i >= 0 && Number.isFinite(row[i]) ? row[i] : null;
  };
  const relief = pick('rl'), school = pick('ds'), station = pick('dt');
  const step = v => v == null ? null : (Math.abs(v) < 5 ? 0 : Math.abs(v) < 15 ? -0.5 : -1);
  const parts = {
    relief: relief == null ? null : (relief < 10 ? 0 : relief < 20 ? -0.5 : relief < 40 ? -1 : -2),
    school: step(school),
    station: step(station)
  };
  const known = Object.values(parts).filter(v => v != null);
  return {...parts, reliefM: relief, schoolM: school, stationM: station,
    total: known.length ? known.reduce((a, b) => a + b, 0) : null,
    missing: Object.keys(parts).filter(k => parts[k] == null)};
}

function distanceMeters(a, b) {
  const radians = Math.PI / 180;
  return Math.hypot((a.lat-b.lat)*111195,
    (a.lng-b.lng)*111195*Math.cos((a.lat+b.lat)*radians/2));
}

// 1순위 같은 동(3곳 이상) → 2순위 같은 구(3곳 이상) → 3순위 반경 2km 인접 구·시(참고).
// 3순위는 같은 구에서도 3곳을 못 채운 단지에만 적용하고 화면에서 '참고'로 구분한다.
function peerComparisons(homes, area) {
  const price = 'p'+area, count = 'n'+area;
  const eligible = homes.filter(h => h.stl === 0 && h[price] > 0 && h[count] > 0 && h.y > 0 && h.t &&
    Number.isFinite(h.lat) && Number.isFinite(h.lng));
  const results = new Map();
  for (const h of eligible) {
    const near = eligible.filter(p => p.c !== h.c && p.t === h.t && Math.abs(p.y-h.y) <= 5 &&
      distanceMeters(h,p) <= 2000);
    const local = near.filter(p => h.si === p.si && h.g === p.g && h.d && p.d === h.d);
    const district = near.filter(p => h.si === p.si && h.g === p.g);
    let peers, scope, adjacent = false;
    if (local.length >= 3) { peers = local; scope = '같은 동'; }
    else if (district.length >= 3) { peers = district; scope = '같은 구'; }
    else if (near.length >= 3) { peers = near; scope = '같은 구'; adjacent = true; }
    else { peers = district; scope = '같은 구'; }
    peers = peers.slice().sort((a,b) => a[price]-b[price] || a.c.localeCompare(b.c));
    const n = peers.length;
    const median = n >= 3 ? (peers[(n-1)>>1][price]+peers[n>>1][price])/2 : null;
    const gap = median == null ? null : 100*(h[price]/median-1);
    const trades = peers.reduce((sum,p) => sum+p[count],0);
    const confidence = median == null ? '비교 부족' : h[count] === 1 ? '낮음' :
      (h[count] >= 3 && n >= 5 && trades >= 10 ? '높음' : '보통');
    results.set(h.c,{peers, median, gap, trades, confidence, scope, adjacent,
      crossDistrict: adjacent && peers.some(p => p.si !== h.si || p.g !== h.g)});
  }
  return results;
}
