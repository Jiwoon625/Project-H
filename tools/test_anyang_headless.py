"""anyang.html·index.html 헤드리스 검증(playwright chromium). 결과를 test_result.json에 기록."""
import json, sys, time
from playwright.sync_api import sync_playwright

REPO = sys.argv[1] if len(sys.argv) > 1 else '/tmp/fixrepo'
OUT = '/workspace/work/anyang/test_result.json'
res = {}

def collect(page, store):
    page.route("**/cdn.plot.ly/**", lambda r: r.fulfill(path="/tmp/plotly.min.js", content_type="application/javascript"))
    page.on('console', lambda m: store.append(('console.' + m.type, m.text)) if m.type in ('error', 'warning') else None)
    page.on('pageerror', lambda e: store.append(('pageerror', str(e))))

with sync_playwright() as p:
    b = p.chromium.launch()
    # 1) 기존 대시보드: 안양 224단지 입지점수(브라우저 계산값)
    pg = b.new_page(viewport={'width': 1400, 'height': 1000}); log_main = []
    collect(pg, log_main)
    pg.goto(f'file://{REPO}/index.html', wait_until='load', timeout=180000)
    pg.wait_for_timeout(4000)
    main = pg.evaluate("""() => { const o={}; for (const c of DATA.complexes) if (c.si==='경기' && (c.g==='만안구'||c.g==='동안구')) {
        const s=scores.get(c.c); o[c.c]={x:s.x, g59:comparisons.r59.get(c.c)?.gap ?? null, g84:comparisons.r84.get(c.c)?.gap ?? null}; } return o; }""")
    link = pg.evaluate("""() => [...document.querySelectorAll('header a')].map(a=>[a.textContent.trim(), a.getAttribute('href')])""")
    res['main'] = {'errors': [e for e in log_main if e[0] != 'console.warning'], 'warnings': log_main[:5], 'anyang_count': len(main), 'header_links': link}
    pg.close()

    # 2) 안양 전체 보기
    pg = b.new_page(viewport={'width': 1400, 'height': 1000}); log_any = []
    collect(pg, log_any)
    t0 = time.time()
    pg.goto(f'file://{REPO}/anyang.html', wait_until='load', timeout=180000)
    pg.wait_for_timeout(5000)
    res['load_sec'] = round(time.time() - t0, 1)
    info = pg.evaluate("""() => {
      const own = DATA.complexes.filter(c=>!c.peerOnly);
      const kapt = own.filter(c=>c.src==='kapt'), rtms = own.filter(c=>c.src==='rtms');
      const sc = {}; for (const c of own) sc[c.c] = scores.get(c.c).x;
      const cand = (cmp, area) => own.filter(c=>{const x=scores.get(c.c).x, g=cmp['r'+area].get(c.c)?.gap; return x!=null && x>=60 && g!=null && g<=-10;}).map(c=>c.c);
      const gaps = {}; for (const c of own) gaps[c.c] = {k59: CMP_KAPT.r59.get(c.c)?.gap ?? null, k84: CMP_KAPT.r84.get(c.c)?.gap ?? null};
      return {own: own.length, kapt: kapt.length, rtms: rtms.length, rtms_loc: rtms.filter(c=>c.loc).length,
              peerOnly: DATA.complexes.filter(c=>c.peerOnly).length, scores: sc, gaps,
              cand: {kapt59: cand(CMP_KAPT,59), kapt84: cand(CMP_KAPT,84), all59: cand(CMP_ALL,59), all84: cand(CMP_ALL,84)},
              stats: document.getElementById('stats').innerText, hiCount: document.getElementById('hiCount').innerText,
              tblRows: document.querySelectorAll('#anyTable tbody tr').length,
              mapTraces: (document.getElementById('map').data||[]).map(t=>[t.type,t.name,t.lat.length]),
              mapCanvas: !!document.querySelector('#map canvas'),
              guOptions: [...document.querySelectorAll('#gu option')].map(o=>o.value)};
    }""")
    res['anyang'] = {k: v for k, v in info.items() if k not in ('scores', 'gaps')}
    # 기존 224 점수·비교값 대조
    diff_x = [k for k, v in main.items() if (v['x'] is None) != (info['scores'].get(k) is None) or
              (v['x'] is not None and abs(v['x'] - info['scores'][k]) > 1e-9)]
    gap_same = sum(1 for k, v in main.items() if v['g59'] == info['gaps'][k]['k59'] and v['g84'] == info['gaps'][k]['k84'])
    res['existing_check'] = {'compared': len(main), 'score_diff': diff_x, 'gap_identical_kapt_mode': gap_same}
    # 상호작용: 신규 필터·표 클릭·상세
    pg.select_option('#srcSel', 'rtms'); pg.wait_for_timeout(1200)
    res['filter_rtms'] = {'stats': pg.inner_text('#stats'), 'tblRows': pg.evaluate("document.querySelectorAll('#anyTable tbody tr').length")}
    pg.click('#anyTable tbody tr:first-child'); pg.wait_for_timeout(1000)
    res['detail_new'] = pg.inner_text('#detail')[:700]
    pg.select_option('#srcSel', ''); pg.select_option('#hhSel', '500'); pg.wait_for_timeout(1200)
    res['filter_hh500'] = pg.inner_text('#stats')
    pg.select_option('#hhSel', '0'); pg.select_option('#cmpSel', 'all'); pg.wait_for_timeout(1500)
    res['cmp_all'] = {'hiCount': pg.inner_text('#hiCount'), 'tblCaption': pg.inner_text('#tblCaption')}
    pg.select_option('#view', 'r84'); pg.wait_for_timeout(1500)
    res['cmp_all_r84'] = {'hiCount': pg.inner_text('#hiCount')}
    pg.select_option('#cmpSel', 'kapt'); pg.wait_for_timeout(1500)
    res['cmp_kapt_r84'] = {'hiCount': pg.inner_text('#hiCount'), 'tblCaption': pg.inner_text('#tblCaption')}
    pg.screenshot(path='/workspace/work/anyang/anyang_screenshot.png', full_page=False)
    pg.evaluate("document.getElementById('mapCard').scrollIntoView()"); pg.wait_for_timeout(2500)
    pg.screenshot(path='/workspace/work/anyang/anyang_map.png', full_page=False)
    res['errors'] = [e for e in log_any if e[0] != 'console.warning']
    res['warnings'] = [e for e in log_any if e[0] == 'console.warning'][:10]
    b.close()
json.dump(res, open(OUT, 'w'), ensure_ascii=False, indent=1)
print(json.dumps({k: (v if k != 'anyang' else {kk: vv for kk, vv in v.items() if kk != 'cand'}) for k, v in res.items()}, ensure_ascii=False, indent=1)[:6000])
print({k: len(v) for k, v in res['anyang']['cand'].items()})
