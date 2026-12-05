---
description: 做下一批（或指定學校）的升學榜單
argument-hint: [批次編號或校名，留空就做 BATCHES.md 裡下一批]
---

照 CLAUDE.md 的「做一間學校的榜單」流程處理：$ARGUMENTS

- 沒指定的話，打開 BATCHES.md，從最前面還沒打勾的批次挑 5 到 8 間做。
- 每間學校都要在 data/bangdan/results.csv 留下一筆（完整、不完整、部分、無名單、沒找到其中一種），附來源網址。
- 班級正規式寫好後，先把篩到的班級列給我看，確認沒有混進其他群。
- 狀態是「完整」的學校，照 CLAUDE.md「明細檔」存 `data/bangdan/detail/` 的明細（不含姓名）。
- 做完跑 `python3 scripts/build_site.py`，在 BATCHES.md 打勾。
- 最後用一張表回報這批：學校、類別、狀態、國立錄取率、台科、北科，以及找不到的原因。不要寫流程回顧。
