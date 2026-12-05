# 工商科學校 Tier 表

全台開設商業與管理群、電機與電子群的高職分級表，含各科一到三年級人數、實際班級數，以及逐步補齊的升學榜單指標。

```bash
pip install -r requirements.txt
python3 scripts/fetch_moe.py     # 重建學校名單（教育部開放資料）
python3 scripts/build_site.py    # 產生 site/index.html，用瀏覽器打開即可
```

在 Claude Code 裡：
- `/bangdan` 做下一批升學榜單（批次在 `BATCHES.md`）
- `/rebuild` 重抓教育部資料並重建網頁

規則與定義見 `CLAUDE.md`。資料來源：教育部統計處「高級中等學校科別資料」（https://data.gov.tw/dataset/9617）、各校公布的升學榜單。
