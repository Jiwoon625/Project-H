"""Collect RTMS apartment sale trades for the dashboard's districts (data.json) into rtms_trades.csv."""
import urllib.error, csv, json, os, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
import socket
_gai = socket.getaddrinfo
socket.getaddrinfo = lambda h, *a, **k: [r for r in _gai(h, *a, **k) if r[0] == socket.AF_INET] or _gai(h, *a, **k)
KEY = os.environ.get("DATA_GO_KR_KEY", "").strip()
print("key length", len(KEY), "has %", "%" in KEY)
KQ = KEY if "%" in KEY else urllib.parse.quote(KEY, safe="")
MONTHS = sys.argv[1].split(",") if len(sys.argv) > 1 else ["202609", "202610", "202611"]
URL = "https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev"
dists = json.load(open("data.json"))["districts"]
if len(sys.argv) > 2:
    want = sys.argv[2].split(",")
    dists = [{"c": c, "n": c} for c in want]
F = ["sggCd","umdNm","jibun","aptNm","aptSeq","excluUseAr","dealAmount","dealYear","dealMonth","dealDay","floor","buildYear","cdealType","cdealDay"]
rows, log = [], []
import subprocess
def get(lawd, ym, page):
    q = urllib.parse.urlencode({"LAWD_CD": lawd, "DEAL_YMD": ym, "numOfRows": 1000, "pageNo": page})
    err = None
    for t in range(3):
        p = subprocess.run(["curl", "-s", "-m", "60", "-w", "\n%{http_code}", f"{URL}?serviceKey={KQ}&{q}"], capture_output=True)
        body, _, code = p.stdout.rpartition(b"\n")
        code = code.decode()
        if code == "200":
            try:
                return ET.fromstring(body)
            except Exception as e:
                err = e
        else:
            err = RuntimeError(f"curl rc={p.returncode} http={code} {body[:120].decode('utf-8','replace')}")
            if code in ("401", "403"):
                print("AUTH", code, body[:300].decode("utf-8", "replace").replace(KEY, "***")); raise err
        time.sleep(3 * (t + 1))
    return err
failed = []
from concurrent.futures import ThreadPoolExecutor
import threading
lock = threading.Lock()
def one(job):
    d, ym = job
    loc_rows, loc_log = [], []
    if True:
        page, got, total, st = 1, 0, None, "OK"
        while True:
            x = get(d["c"], ym, page)
            if isinstance(x, Exception):
                loc_log.append([d["c"], ym, "FAIL", repr(x)[:120], got]); st = "FAIL"; print("FAILREASON", repr(x)[:200].replace(KEY,"***"), flush=True); break
            code = x.findtext(".//resultCode")
            if code not in ("00", "000"):
                loc_log.append([d["c"], ym, "ERR", code, x.findtext(".//resultMsg")]); st = "ERR"; break
            total = int(x.findtext(".//totalCount") or 0)
            items = x.findall(".//item")
            for it in items:
                loc_rows.append({k: (it.findtext(k) or "").strip() for k in F} | {"lawd": d["c"], "ym": ym})
            got += len(items)
            if got >= total or not items: break
            page += 1
        if st == "OK":
            loc_log.append([d["c"], ym, "OK", total, got])
    with lock:
        rows.extend(loc_rows); log.extend(loc_log)
        print(d["c"], d["n"], ym, st, len(loc_rows), flush=True)
jobs = [(d, ym) for d in dists for ym in MONTHS]
with ThreadPoolExecutor(6) as ex:
    list(ex.map(one, jobs))
retry = [(d, ym) for d in dists for ym in MONTHS if any(l[0] == d["c"] and l[1] == ym and l[2] == "FAIL" for l in log)]
if retry:
    log[:] = [l for l in log if l[2] != "FAIL"]
    rows[:] = [r for r in rows if (r["lawd"], r["ym"]) not in {(d["c"], ym) for d, ym in retry}]
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(one, retry))
with open("rtms_trades.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=F + ["lawd", "ym"]); w.writeheader(); w.writerows(rows)
with open("rtms_log.csv", "w", newline="", encoding="utf-8") as f:
    csv.writer(f).writerows([["lawd","ym","status","total","got"]] + log)
print(len(rows), "rows;", sum(1 for l in log if l[2] != "OK"), "errors")
