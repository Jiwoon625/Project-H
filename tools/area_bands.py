"""면적형 비교군(area_bands.json) 공통 도구.

- load_bands(): 설정을 읽고 구간이 정렬돼 있고 겹치지 않는지 확인한다(반열림 [min, max)).
- band_of(area): 전용면적이 속한 구간 key(없으면 None).
- add_band_prices(complexes, trades, keys): RTMS 거래(aptSeq, 전용면적, 거래금액, 계약년월, 해제여부)로
  단지별 p{key}·n{key}(중위가격 만원·건수)를 채운다. 단지의 RTMS aptSeq 목록은 c["seq"]. 대상 지역(regions) 밖 단지는 건드리지 않는다.
사용(안양 70㎡): python tools/area_bands.py anyang.json <rtms_trades.csv> 70
"""
import csv, json, statistics as st, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_bands(path=ROOT / "area_bands.json"):
    cfg = json.loads(Path(path).read_text())
    bands = sorted(cfg["bands"], key=lambda b: b["min"])
    for a, b in zip(bands, bands[1:]):
        if a["max"] > b["min"]:
            raise SystemExit(f"면적 구간 겹침: {a['label']} [{a['min']},{a['max']}) · {b['label']} [{b['min']},{b['max']})")
    for b in bands:
        if not b["min"] < b["max"]:
            raise SystemExit(f"면적 구간 오류: {b}")
    return cfg, bands


def band_of(area, bands):
    for b in bands:
        if b["min"] <= area < b["max"]:
            return b["key"]
    return None


def in_region(band, c):
    r = band["regions"]
    return r == "*" or f"{c.get('si')} {c.get('g')}" in r


def read_trades(path, months):
    by = {}
    for r in csv.DictReader(open(path, encoding="utf-8")):
        if r.get("cdealType") == "O" or r["ym"] not in months:
            continue
        by.setdefault(r["aptSeq"], []).append((float(r["excluUseAr"]), int(r["dealAmount"].replace(",", "")), r["ym"]))
    return by


def add_band_prices(complexes, trades, keys, bands):
    out = []
    for key in keys:
        b = next(x for x in bands if x["key"] == key)
        for c in complexes:
            if c.get("peerOnly") or not in_region(b, c):
                continue
            x = [(a, p, ym) for s in c.get("seq") or [] for a, p, ym in trades.get(s, []) if b["min"] <= a < b["max"]]
            ps = [p for _, p, _ in x]
            c[f"p{key}"] = float(st.median(ps)) if ps else None
            c[f"n{key}"] = len(ps)
            if ps:
                last = max(x, key=lambda t: t[2])
                c[f"a{key}"] = sorted({a for a, _, _ in x})       # 거래된 전용면적들
                c[f"m{key}"] = last[2]                           # 최근 거래월
            out.append(c)
    return out


if __name__ == "__main__":
    data_path, trades_path, *keys = sys.argv[1:]
    cfg, bands = load_bands()
    D = json.loads(Path(data_path).read_text())
    T = read_trades(trades_path, set(cfg["months"]))
    touched = add_band_prices(D["complexes"], T, [int(k) for k in keys], bands)
    Path(data_path).write_text(json.dumps(D, ensure_ascii=False, separators=(",", ":")))
    print(len(touched), "단지 처리,", sum(1 for c in touched if any(c.get(f"n{k}") for k in keys)), "곳에 가격")
