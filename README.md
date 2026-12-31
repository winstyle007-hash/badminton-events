# 全台國小羽球賽事情報網（第二層：全自動）
## 部署只要做一次，之後不用人管
1. GitHub 建一個新 repo（Public），把本資料夾所有檔案上傳（注意 .github 資料夾也要上傳；網頁上傳看不到隱藏資料夾時，用 GitHub Desktop 或 git push）。
2. Repo → Settings → Pages → Source 選 Deploy from a branch → main / (root) → Save。
3. Repo → Actions → 若出現提示按「I understand my workflows, enable them」。
4. Actions → 每日自動更新國小羽球賽事 → Run workflow 先手動跑一次驗證。
5. 之後每天台灣早上 06:30 自動抓取 → 更新 events.json → Pages 自動重新發布。把 Pages 網址丟 LINE 群即可。

## 它自動做什麼
- 抓 12 組查詢（國小羽球/國小盃/南高嘉屏雲中等）公開公告與新聞
- 只留國小相關、排除營隊招生、民國年自動轉西元、偵測縣市與報名截止
- 去重、已結束自動下架、依距離台南排序（前端）
- events.json 裡 keep:true 的精選賽事不會被洗掉；想永久保留某場就加 keep

## 擴充官方來源
把羽協/體育局/教育局公告的 RSS 網址加進 crawler/sources.json 的 rss 陣列，下次排程自動納入，不用改程式。
## 注意
自動抓取的是公開公告標題與摘要，費用/場地/組別一律以簡章原文為準；卡片按鈕連回原文。
