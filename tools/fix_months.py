#!/usr/bin/env python3
"""access.js 의 months/snapshot 만 현재 data.json 기준으로 다시 맞춘다(출근·통학 값은 그대로).

1단계 재빌드(2026-12-07 09:27) 뒤 access.js snapshot(00:50)이 data.json generated와 달라
대시보드가 '최근 계약월'을 전부 숨기던 문제를 고친다. months 는 tools/access.py 의
last_months()(sales.db 대조, apt_seq·건수·중위가 3중 일치만 채택)를 그대로 쓴다.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from access import last_months  # noqa: E402


def main():
    data = json.loads((ROOT / "data.json").read_text())
    txt = (ROOT / "access.js").read_text()
    acc = json.loads(txt[txt.index("{"):txt.rindex("}") + 1])
    old = {k: v.get("months") or {} for k, v in acc["homes"].items()}
    new = last_months(data, (ROOT / "inputs" / "sales.db").resolve())
    n_old = sum(1 for v in old.values() if v)
    n_new = sum(1 for v in new.values() if v)
    added = [k for k in new if new[k] and not old.get(k)]
    lost = [k for k in old if old[k] and not new.get(k)]
    changed = [k for k in new if new[k] and old.get(k) and old[k] != new[k]]
    print(f"snapshot {acc['snapshot']} -> {data['generated']}")
    print(f"months 있는 단지 {n_old} -> {n_new} · 새로 {len(added)} · 사라짐 {len(lost)} · 값 변경 {len(changed)}")
    for k in (added[:3] + lost[:3] + changed[:3]):
        print("  ", k, old.get(k), "->", new.get(k))
    acc["snapshot"] = data["generated"]
    for code, h in acc["homes"].items():
        h["months"] = new.get(code, {})
    (ROOT / "access.js").write_text("const ACCESS = " + json.dumps(acc, ensure_ascii=False,
                                                                  separators=(",", ":")) + ";\n")
    print("access.js 저장", round((ROOT / "access.js").stat().st_size / 1e6, 2), "MB")


if __name__ == "__main__":
    main()
