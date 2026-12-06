#!/usr/bin/env python3
"""從教育部統計處「高級中等學校科別資料」重建學校名單。

只取「日間部專業群科」裡的商業與管理群（商科）、電機與電子群（工科），
排除矯正學校與特教學校，套用 data/tiers.json 分 T1–T4，輸出 data/schools_<學年>.json。

用法：
    python3 scripts/fetch_moe.py                      # 下載最新的 base2.csv，取最新學年
    python3 scripts/fetch_moe.py --csv base2.csv      # 用已下載的檔案
    python3 scripts/fetch_moe.py --year 113           # 指定學年
資料集頁面：https://data.gov.tw/dataset/9617
"""
import argparse
import csv
import io
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = "https://stats.moe.gov.tw/files/opendata/base2.csv"
GROUPS = {"電機與電子群": "工科", "商業與管理群": "商科"}
EXCLUDE = ("敦品", "誠正", "勵志", "特殊學校")
COUNTY_ORDER = ["臺北市", "新北市", "基隆市", "桃園市", "新竹市", "新竹縣", "苗栗縣", "臺中市",
                "彰化縣", "南投縣", "雲林縣", "嘉義市", "嘉義縣", "臺南市", "高雄市", "屏東縣",
                "宜蘭縣", "花蓮縣", "臺東縣", "澎湖縣", "金門縣", "連江縣"]

# base2.csv 欄位位置（第一列為表頭，用名稱查找以防教育部調整欄序）
COLS = {
    "year": "學年度", "county": "縣市名稱", "code": "學校代碼", "school": "學校名稱",
    "level": "等級名稱", "daynight": "日夜別名稱", "group": "群別名稱", "dept": "科系名稱",
    "c1": "一年級班級數", "c2": "二年級班級數", "c3": "三年級班級數",
    "m1": "一年級男學生數", "f1": "一年級女學生數", "m2": "二年級男學生數",
    "f2": "二年級女學生數", "m3": "三年級男學生數", "f3": "三年級女學生數",
    "gm": "上學年畢業生數男", "gf": "上學年畢業生數女",
}


def load_rows(path):
    if path:
        raw = Path(path).read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=120) as r:
            raw = r.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("big5")
    rd = csv.reader(io.StringIO(text))
    head = [h.strip() for h in next(rd)]
    idx = {k: head.index(v) for k, v in COLS.items()}
    for r in rd:
        if r:
            yield {k: r[i].strip() for k, i in idx.items()}


def n(v):
    try:
        return int(float(v))
    except ValueError:
        return 0


def tier_of(name, public, cat, tiers):
    if not public:
        return "T4"
    for t in ("T1", "T2"):
        if any(x in name for x in tiers[cat][t]):
            return t
    return "T3"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv")
    ap.add_argument("--year", type=int)
    a = ap.parse_args()
    rows = list(load_rows(a.csv))
    year = a.year or max(n(r["year"]) for r in rows)
    tiers = json.loads((ROOT / "data/tiers.json").read_text(encoding="utf-8"))

    # 上屆三年級：前一學年同校同群的三年級在學人數（國立錄取率的分母）
    seniors = {}
    for r in rows:
        if n(r["year"]) == year - 1 and r["level"] == "專業群科" and r["group"] in GROUPS:
            k = (r["code"], GROUPS[r["group"]])
            seniors[k] = seniors.get(k, 0) + n(r["m3"]) + n(r["f3"])

    S = {}
    for r in rows:
        if n(r["year"]) != year or r["level"] != "專業群科" or r["group"] not in GROUPS:
            continue
        if any(x in r["school"] for x in EXCLUDE):
            continue
        cat = GROUPS[r["group"]]
        k = (r["code"], cat)
        s = S.setdefault(k, {"county": r["county"], "category": cat, "group": r["group"],
                             "school": r["school"], "departments": {}, "graduates": 0,
                             "seniors": seniors.get(k)})
        d = s["departments"].setdefault(r["dept"], {"name": r["dept"], "students": [0, 0, 0], "classes": [0, 0, 0]})
        for i, (m, f, c) in enumerate([("m1", "f1", "c1"), ("m2", "f2", "c2"), ("m3", "f3", "c3")]):
            d["students"][i] += n(r[m]) + n(r[f])
            d["classes"][i] += n(r[c])
        s["graduates"] += n(r["gm"]) + n(r["gf"])

    out = []
    for s in S.values():
        deps = list(s["departments"].values())
        total = sum(sum(d["students"]) for d in deps)
        if total == 0:
            continue
        public = s["school"].startswith(("國立", "市立", "縣立"))
        g1 = sum(d["classes"][0] for d in deps)
        out.append({
            "county": s["county"], "category": s["category"], "group": s["group"],
            "tier": tier_of(s["school"], public, s["category"], tiers),
            "school": s["school"], "public": public, "students": total,
            "grade1_classes": g1, "graduates_prev_year": s["graduates"],
            "seniors_prev_year": s["seniors"],
            "note": f"{year}學年一年級未招生" if g1 == 0 else "",
            "departments": [d for d in deps if sum(d["students"]) > 0],
        })
    order = {c: i for i, c in enumerate(COUNTY_ORDER)}
    out.sort(key=lambda x: (order.get(x["county"], 99), x["category"] != "工科", x["tier"], -x["students"]))
    dest = ROOT / f"data/schools_{year}.json"
    dest.write_text(json.dumps({"year": year, "source": f"教育部統計處 高級中等學校科別資料 base2.csv（{year}學年日間部專業群科）",
                                "schools": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{year} 學年：{len(out)} 筆（{len({x['school'] for x in out})} 校）→ {dest.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
