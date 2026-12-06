#!/usr/bin/env python3
"""把 data/ 裡的學校資料與榜單結果填進 site/template.html，產生 site/index.html。

用法：
    python3 scripts/build_site.py                 # 預設讀 data/schools_114.json
    python3 scripts/build_site.py --year 115
"""
import argparse
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def page_rows(schools):
    """轉成網頁用的精簡陣列：
    [縣市, 類別, Tier, 顯示校名, 備註, 群內學生數, "科 人數、…", [[一,二,三年級人數]…], [[一,二,三年級班數]…]]
    """
    rows = []
    for s in schools:
        deps = [d for d in s["departments"] if sum(d["students"]) > 0]
        rows.append([
            s["county"],
            s["category"],
            s["tier"],
            re.sub(r"^(私立|財團法人)", "", s["school"]),
            s.get("note") or "",
            s["students"],
            "、".join(f'{d["name"]} {sum(d["students"])}' for d in deps),
            [d["students"] for d in deps],
            [d["classes"] for d in deps],
        ])
    return rows


def to_int(v):
    v = (v or "").strip()
    return int(v) if v else None


def bangdan(path):
    """results.csv → {"縣市|學校|類別": {s, g, n, tk, bk, note}}；同一校同類別有多個學年時取最新的。"""
    out, years = {}, {}
    if not path.exists():
        return out
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            k = f'{r["縣市"]}|{r["學校"]}|{r["類別"]}'
            y = int(r["學年"])
            if k in years and years[k] > y:
                continue
            years[k] = y
            item = {"s": r["狀態"]}
            g, n = to_int(r["上屆三年級"]), to_int(r["錄取國立"])
            if r["狀態"] in ("完整", "只列國立") and g and n is not None:
                item.update(g=g, n=n, tk=to_int(r["台科"]) or 0, bk=to_int(r["北科"]) or 0)
            note = r["備註"].strip()
            # 完整榜單的一般說明不上網頁，只有提醒數字可能失真的才顯示
            if note and (r["狀態"] not in ("完整", "只列國立") or "略低" in note or "可能" in note):
                item["note"] = note
            out[k] = item
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=114)
    a = ap.parse_args()
    data = json.loads((ROOT / f"data/schools_{a.year}.json").read_text(encoding="utf-8"))
    schools = data["schools"]
    rows = page_rows(schools)
    b = bangdan(ROOT / "data/bangdan/results.csv")
    html = (ROOT / "site/template.html").read_text(encoding="utf-8")
    dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    for ph, val in [
        ("/*__DATA__*/[]", dump(rows)),
        ("/*__BANGDAN__*/{}", dump(b)),
        ("/*__NSCHOOLS__*/", str(len({s["school"] for s in schools}))),
    ]:
        if ph not in html:
            raise SystemExit(f"template 少了佔位符 {ph}")
        html = html.replace(ph, val)
    out = ROOT / "site/index.html"
    out.write_text(html, encoding="utf-8")
    print(f"寫入 {out.relative_to(ROOT)}：{len(rows)} 列、{len(b)} 筆榜單結果")


if __name__ == "__main__":
    main()
