---
description: 重抓教育部資料並重建網頁
---

1. 跑 `python3 scripts/fetch_moe.py`，回報學年、筆數、校數，和上一版相比多了或少了哪些學校。
2. 有學校的 Tier 因此改變（新校、停招、改名），列出來問我要不要調整 data/tiers.json。
3. 跑 `python3 scripts/build_site.py`，回報輸出結果。
