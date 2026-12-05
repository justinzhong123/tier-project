#!/usr/bin/env python3
"""升學榜單工具：把各校榜單轉成統一的 rows CSV，再算出該群的錄取指標寫進 data/bangdan/results.csv。

統一格式（work/<學校>.csv）：班級,姓名,錄取學校（可多其他欄，compute 只用這三欄）

子指令
  extract-pdf   PDF → rows CSV（需要 `pip install pdfplumber`）
  extract-html  網頁表格 → rows CSV（每個 <table> 全部輸出，之後自己挑欄）
  extract-gsheet  公開 Google 試算表的某個分頁 → rows CSV
  compute       依班級正規式篩出該群學生，算指標；加 --write 就寫進 results.csv
  status        只記錄狀態（不完整／部分／無名單／沒找到），不算數字

例：
  python3 scripts/bangdan.py extract-pdf 榜單.pdf -o work/臺中家商.csv
  python3 scripts/bangdan.py compute work/臺中家商.csv --county 臺中市 --school 市立臺中家商 \\
      --category 商科 --class-regex '^(商|貿|會|資)三' --source <網址> --write
  python3 scripts/bangdan.py status --county 臺中市 --school 市立新社高中 --category 商科 \\
      --state 沒找到 --note "找不到商科的升學榜單" --write

指標定義（與網頁一致）
  - 只算班級符合 --class-regex 的學生；同一班同一（遮罩後）姓名視為同一人，錄取多校只算一次。
  - 錄取國立：錄取學校以「國立」開頭，或含「市立」（例如臺北市立大學）。
  - 國立錄取率 = 錄取國立的學生數 ÷ 該群上學年畢業生數（教育部資料）。
  - 台科、北科：錄取「人次」，同一人錄兩系算兩次。
  - 錄取 ≠ 就讀。
"""
import argparse
import csv
import datetime as dt
import json
import re
import sys
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "data/bangdan/results.csv"
FIELDS = ["縣市", "學校", "類別", "學年", "狀態", "畢業生數", "有錄取學生", "錄取國立", "台科", "北科", "備註", "來源", "查核日期"]
CLASS_RE = re.compile(r"^[一-鿿]{1,4}三[甲乙丙丁1-9]?$|^[一-鿿]{1,2}三\d$|^三[一-鿿]{1,3}$")
SCHOOL_RE = re.compile(r"(大學|學院|專科學校|警察|軍.*學校|學校)$")
NAT_RE = re.compile(r"^國立|市立")
TK_RE = re.compile(r"(臺|台)灣科技大學")
BK_RE = re.compile(r"(臺|台)北科技大學")


def write_rows(rows, out):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["班級", "姓名", "錄取學校"])
        w.writerows(rows)
    print(f"{len(rows)} 筆 → {out}")


# ---------- extract ----------

def tokens_to_records(tokens):
    """把依閱讀順序排好的文字片段切成紀錄：遇到班級就開新紀錄，之後第一個像學校名的片段當錄取學校。
    PDF 排版亂時姓名常被拆開，這個方法比逐列對欄位穩。"""
    recs, cur = [], None
    for t in tokens:
        t = t.strip()
        if not t:
            continue
        if CLASS_RE.match(t):
            cur = [t, "", ""]
            recs.append(cur)
        elif cur is not None and not cur[2]:
            if SCHOOL_RE.search(t):
                cur[2] = t
            elif not t.isdigit():
                cur[1] += t
    return recs


def cmd_extract_pdf(a):
    try:
        import pdfplumber
    except ImportError:
        sys.exit("需要 pdfplumber：pip install pdfplumber")
    tokens = []
    with pdfplumber.open(a.pdf) as pdf:
        for page in pdf.pages:
            words = page.extract_words(keep_blank_chars=False, use_text_flow=False, x_tolerance=2, y_tolerance=3)
            lines = {}
            for w in words:
                lines.setdefault(round(w["top"] / 4), []).append(w)
            for k in sorted(lines):
                tokens += [w["text"] for w in sorted(lines[k], key=lambda w: w["x0"])]
    recs = tokens_to_records(tokens)
    miss = sum(1 for r in recs if not r[2])
    if miss:
        print(f"注意：{miss}/{len(recs)} 筆沒解析到錄取學校，請開 PDF 對一下", file=sys.stderr)
    write_rows(recs, a.out)


class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables, self.row, self.cell, self.in_cell = [], None, "", False

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self.row = []
            self.tables[-1].append(self.row)
        elif tag in ("td", "th"):
            self.in_cell, self.cell = True, ""

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.row is not None:
            self.row.append(re.sub(r"\s+", "", self.cell))
            self.in_cell = False

    def handle_data(self, d):
        if self.in_cell:
            self.cell += d


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    for enc in ("utf-8", "big5", "cp950"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("utf-8", "replace")


def cmd_extract_html(a):
    src = a.src
    html = Path(src).read_text(encoding="utf-8") if Path(src).exists() else fetch(src)
    p = Tables()
    p.feed(html)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for i, t in enumerate(p.tables):
            for r in t:
                w.writerow([i] + r)
    print(f"{len(p.tables)} 個表格、{sum(len(t) for t in p.tables)} 列 → {out}（第一欄是表格編號，請挑出 班級/姓名/錄取學校 三欄）")


def cmd_extract_gsheet(a):
    m = re.search(r"/d/([\w-]+)", a.url)
    if not m:
        sys.exit("看不出試算表 id")
    url = f"https://docs.google.com/spreadsheets/d/{m.group(1)}/gviz/tq?tqx=out:csv&sheet={urllib.parse.quote(a.sheet)}"
    text = fetch(url)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"→ {out}（原始欄位，請挑出 班級/姓名/錄取學校 三欄）")


# ---------- compute ----------

def graduates(county, school, category):
    for p in sorted((ROOT / "data").glob("schools_*.json"), reverse=True):
        for s in json.loads(p.read_text(encoding="utf-8"))["schools"]:
            if s["county"] == county and s["school"] == school and s["category"] == category:
                return s.get("graduates_prev_year")
    return None


def upsert(row):
    rows = []
    if RESULTS.exists():
        with RESULTS.open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    key = lambda r: (r["縣市"], r["學校"], r["類別"], str(r["學年"]))
    rows = [r for r in rows if key(r) != key(row)] + [row]
    with RESULTS.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"已寫入 {RESULTS.relative_to(ROOT)}")


def cmd_compute(a):
    with open(a.rows, encoding="utf-8") as f:
        rd = csv.DictReader(f)
        cols = rd.fieldnames
        c_cls, c_name, c_sch = a.class_col or cols[0], a.name_col or cols[1], a.school_col or cols[2]
        rows = [r for r in rd]
    rx = re.compile(a.class_regex)
    sel = [r for r in rows if rx.search(re.sub(r"\s", "", r[c_cls] or "")) and (r[c_sch] or "").strip()]
    no_school = sum(1 for r in rows if rx.search(re.sub(r"\s", "", r[c_cls] or "")) and not (r[c_sch] or "").strip())
    stu = {}
    for r in sel:
        k = (r[c_cls].strip(), re.sub(r"\s", "", r[c_name] or ""))
        s = stu.setdefault(k, {"nat": False})
        if NAT_RE.search(r[c_sch]):
            s["nat"] = True
    tk = sum(1 for r in sel if TK_RE.search(r[c_sch]))
    bk = sum(1 for r in sel if BK_RE.search(r[c_sch]))
    nat = sum(1 for s in stu.values() if s["nat"])
    classes = sorted({r[c_cls].strip() for r in sel})
    g = a.graduates or graduates(a.county, a.school, a.category)
    print(json.dumps({"班級": classes, "人次": len(sel), "學生": len(stu), "錄取國立": nat, "台科": tk, "北科": bk,
                      "沒解析到學校": no_school, "畢業生數": g,
                      "國立錄取率": f"{nat / g:.1%}" if g else None}, ensure_ascii=False, indent=1))
    if not g:
        print("找不到畢業生數：先跑 scripts/fetch_moe.py，或用 --graduates 指定", file=sys.stderr)
    if a.write:
        if not g:
            sys.exit("沒有畢業生數，不寫入")
        note = a.note or ""
        if no_school:
            note = (note + "；" if note else "") + f"{no_school} 筆解析不到錄取學校，數字可能略低"
        upsert({"縣市": a.county, "學校": a.school, "類別": a.category, "學年": a.year, "狀態": "完整",
                "畢業生數": g, "有錄取學生": len(stu), "錄取國立": nat, "台科": tk, "北科": bk,
                "備註": note, "來源": a.source or "", "查核日期": dt.date.today().isoformat()})


def cmd_status(a):
    row = {"縣市": a.county, "學校": a.school, "類別": a.category, "學年": a.year, "狀態": a.state,
           "畢業生數": a.graduates or graduates(a.county, a.school, a.category) or "", "有錄取學生": "", "錄取國立": "",
           "台科": "", "北科": "", "備註": a.note or "", "來源": a.source or "", "查核日期": dt.date.today().isoformat()}
    print(json.dumps(row, ensure_ascii=False))
    if a.write:
        upsert(row)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("extract-pdf"); p.add_argument("pdf"); p.add_argument("-o", "--out", required=True)
    p.set_defaults(f=cmd_extract_pdf)
    p = sp.add_parser("extract-html"); p.add_argument("src", help="網址或本機 .html"); p.add_argument("-o", "--out", required=True)
    p.set_defaults(f=cmd_extract_html)
    p = sp.add_parser("extract-gsheet"); p.add_argument("url"); p.add_argument("--sheet", required=True)
    p.add_argument("-o", "--out", required=True); p.set_defaults(f=cmd_extract_gsheet)
    for name, f in (("compute", cmd_compute), ("status", cmd_status)):
        p = sp.add_parser(name)
        if name == "compute":
            p.add_argument("rows")
            p.add_argument("--class-regex", required=True)
            p.add_argument("--class-col"); p.add_argument("--name-col"); p.add_argument("--school-col")
        else:
            p.add_argument("--state", required=True, choices=["不完整", "部分", "無名單", "沒找到"])
        p.add_argument("--county", required=True); p.add_argument("--school", required=True)
        p.add_argument("--category", required=True, choices=["工科", "商科"])
        p.add_argument("--year", type=int, default=114); p.add_argument("--graduates", type=int)
        p.add_argument("--source"); p.add_argument("--note"); p.add_argument("--write", action="store_true")
        p.set_defaults(f=f)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
