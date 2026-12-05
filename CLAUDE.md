# 工商科學校 Tier 表

全台開設「商業與管理群」（商科）與「電機與電子群」（工科）的高職分級表，加上各校升學榜單指標。
這個專案會分很多次 session 完成，**每次開始先看 `BATCHES.md` 找下一批，結束前更新它**。

## 怎麼跟使用者說話
- 使用者叫士鈞，繁體中文、直接、不要客套和吹捧。
- 不確定的數字要講清楚是估計或缺資料，不要硬填。

## 名詞定義（不要改，除非使用者說）
- **工科** = 電機與電子群；**商科** = 商業與管理群。其他群（機械、餐旅、外語、設計…）一律不算。
- 只算**日間部專業群科**。綜合高中、實用技能學程、進修部、特教學校、矯正學校（敦品、誠正、勵志）都排除。
- **Tier**：T1 該縣市同類別第一志願；T2 次一級的熱門公立；T3 其他公立（國立、市立、縣立同等）；T4 私立。
  T1/T2 名單在 `data/tiers.json`，是口碑判斷，之後要用榜單和會考分數校正。
- 一間學校兩群都有開，就在兩個類別各算一筆。

## 檔案
| 路徑 | 內容 |
|---|---|
| `data/schools_114.json` | 學校名單：縣市、類別、Tier、在學人數、各科一二三年級人數與班級數 |
| `data/tiers.json` | T1/T2 名單 |
| `data/bangdan/results.csv` | 每校每類別的榜單結果（狀態、畢業生數、錄取國立、台科、北科、來源） |
| `work/` | 各校榜單轉出來的中間檔（不進版控） |
| `BATCHES.md` | 批次清單 |
| `scripts/fetch_moe.py` | 從教育部開放資料重建 `schools_<學年>.json`（含上學年畢業生數） |
| `scripts/bangdan.py` | 榜單抽取與計算 |
| `scripts/build_site.py` | 產生 `site/index.html` |
| `site/template.html` | 網頁模板（佔位符 `/*__DATA__*/[]`、`/*__BANGDAN__*/{}`、`/*__NSCHOOLS__*/`） |

## 第一次跑
```bash
pip install pdfplumber
python3 scripts/fetch_moe.py        # 下載教育部 base2.csv，重建名單並補上 graduates_prev_year
python3 scripts/build_site.py
```
`fetch_moe.py` 跑完的名單應該和現有 `schools_114.json` 一樣（188 校、245 筆），只是多了畢業生數。不一樣就先查原因。

## 做一間學校的榜單（標準流程）
1. **找榜單**：學校官網的「升學榜單／榮譽榜／註冊組」，或搜尋「<校名> 114 升學榜單」。
   要找**全校總榜**（各管道合併）。只有繁星、技優之類單一管道的，算「不完整」。
2. **判斷類型並抽取**成 `work/<校名>.csv`（欄位：班級,姓名,錄取學校）：
   - PDF：`python3 scripts/bangdan.py extract-pdf <檔> -o work/x.csv`，看 stderr 有沒有「沒解析到錄取學校」。
   - 網頁表格：`extract-html <網址>`，再挑出三欄。
   - 公開 Google 試算表：`extract-gsheet <網址> --sheet <分頁名>`。注意有的學校把國立和私立分在不同分頁，要合併。
   - 圖片、海報：不要硬讀，記成「無名單」並寫備註。
3. **確認班級代號**：先列出 CSV 裡所有班級，對照 `schools_114.json` 這校這群有哪些科，寫出 `--class-regex`。
   例：臺中家商商管群 `^(商|貿|會|資)三`；東勢高工電機電子群 `^三(電甲|電乙|電子|資訊)$`。
   **不要把同校其他群的班級算進來**（例如資處科是商管、資訊科是電機電子）。進修部班級排除。
4. **計算並寫入**：`compute ... --write`；找不到或不完整用 `status --state ... --write`。
5. `python3 scripts/build_site.py`，然後在 `BATCHES.md` 打勾。

## 指標定義
- 國立錄取率 = 該群「有任一國立錄取」的學生數 ÷ 該群上學年畢業生數（教育部資料）。
- 同班同遮罩姓名視為同一人；台科、北科算人次。
- 錄取 ≠ 就讀，網頁上已註明。

## 個資
- 榜單有全名的學校，**只存統計數字**，不要把姓名存進 repo。`work/` 已在 `.gitignore`。

## 已知眉角（試點經驗）
- 很多學校網站是同一套 CMS（網址長 `/p/406-xxxx-xxxxx,rxx.php`），附件 PDF 在 `/var/file/...`。
- 學校縮寫網址容易猜錯：臺中家商是 `tchcvs.tc.edu.tw`，`tcvs.tc.edu.tw` 是大甲高工。先用搜尋確認網址。
- 遇到憑證錯誤的網站不要關掉憑證檢查，改用瀏覽器下載檔案後再抽取。
- PDF 排版亂時姓名會被拆成好幾段，`extract-pdf` 是用「遇到班級就開新紀錄」的方式切，比逐列對欄位穩；還是要看沒解析到的筆數。
- 第三方整理可以拿來對照，不要直接當資料來源：
  https://shirley.tw/114y-enroll-top-ut/ （全校台科、北科人數，不分群）。

## 線上版本
- 試算表（claude.ai）：https://claude.ai/artifact/LgBXMDdqcW4qGeYdRF1bPD
- 網頁（claude.ai）：https://claude.ai/artifact/TbugPpeAiKtEqz9EvstEtJ
這兩個是 claude.ai 上的 artifact，Claude Code 不能直接更新。本專案的正式資料以 repo 為準；
要更新線上網頁，把 `site/index.html` 交給 claude.ai 的對話重新發布，或自己部署（例如 GitHub Pages）。
