**語言 / Language:** [English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-Hant.md) | [日本語](README.ja.md)

# ComiRadar

[![CI](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Status](https://img.shields.io/badge/status-beta-orange)](https://github.com/dreamnight16/anime-con-radar)

**自動發現未來 90 天內全國漫展、同人展、二次元演唱會等演出資訊。**

擷取 B站會員購、大麥、秀動、貓眼、票星球、永樂、ChinaJoy、CIEFC、Nyato 等票務來源及微博貼文，統一規範化輸出。公開資料集只包含最近一次實際回傳活動的來源。

以下截圖來自目前 Astro 建置，桌面為 1440×900，行動裝置為 390×844，資料為已提交的 2026-12-06 快照。

<img src="./docs/readme/home.png" alt="ComiRadar 首頁：COMIRADAR 字標、下一場活動與 30 天負荷網格" width="880">

*首頁：從已提交快照渲染的下一場活動與 30 天負荷。*

<img src="./docs/readme/ledger.png" alt="ComiRadar 活動台帳：分類、來源與階段篩選，下方為按日期排列的記錄" width="880">

*台帳：篩選狀態寫回 URL；記錄原位展開，並可進入穩定詳情頁。*

<img src="./docs/readme/detail.png" alt="ComiRadar 活動詳情：記錄事實、來源、置信度與識別碼" width="880">

*詳情：單筆記錄的來源、置信度與欄位證據。*

<img src="./docs/readme/mobile.png" alt="ComiRadar 活動台帳在 390 像素寬度下，篩選面板預設折疊" width="390">

*390 像素：篩選面板預設折疊，記錄優先出現。*

<img src="./docs/readme/empty.png" alt="ComiRadar 390 像素寬度下的空狀態：目前篩選沒有符合記錄" width="390">

*390 像素空狀態：篩選組合沒有命中記錄；清除篩選回到完整台帳。*

### 資料來源

Bilibili (會員購) · Damai (大麥) · Showstart (秀動) · Maoyan (貓眼) · Piaoxingqiu (票星球) · Yongle (永樂) · ChinaJoy · CIEFC (中國國際動漫節) · Nyato · Weibo (微博)

### 去重策略

兩層去重：SHA256 指紋精確匹配 + 城市/日期/標題模糊合併，合併缺失欄位。每次擷取結束都會執行 `compact_duplicates`，把被合併掉的記錄從 SQLite 刪除並回寫合併欄位，因此跨輪次匯出仍保持去重；票務連結不同且都非空的記錄不會合併，DAY1/DAY2 等獨立場次得以保留。

## 使用

```bash
pip install -r requirements.txt
python main.py scrape   # 擷取所有平台
python main.py export   # 匯出 events.json
python main.py notify   # 推送通知（需設定金鑰）
python main.py run      # 一鍵三連
```

需要可選的模型提取時，執行 `pip install openai`（或 `uv sync --extra llm --no-install-project`）並設定 `DEEPSEEK_API_KEY`。沒有 SDK 或金鑰時，社群貼文使用確定性解析。

`export` 寫出前會驗證每筆記錄：必填欄位（id、來源類型、來源名稱、標題、分類、開始日期）、真實 ISO 日期且結束日期不早於開始日期、填寫場館時必須填寫城市、票務連結必須屬於宣告的平台。驗證失敗時會逐筆記錄錯誤，並以退出碼 1 結束且不覆寫舊 `events.json`；寫入是原子的。

## Web 前端

`web/` 是渲染活動資料的 Astro 站點，資料來自 `web/src/data/events.json`：

```bash
cd web
npm ci
npm run build   # 靜態產物在 web/dist/
npm run dev     # 本地預覽
```

定時工作流會把匯出的檔案複製到 `web/src/data/events.json` 並提交；建置由該快照自行執行。本地執行時請先手動複製。

### 設計

前端採用 DNDL 3.0（Precision Paper）。`web/public/vendor/dndl3/` 存放自 dreamnight-design 原樣複製的固定層 `tokens.css`、`dndl.css`、`js/dndl.js` 與 `assets/fonts`；頁面樣式在 `web/src/styles/site.css`，只消費 `var(--d3-*)`，產品類別統一 `cr-` 前綴。介面為直角、四字體角色、控制項高 28/32/40/48，動效只解釋狀態。偏離項目記錄於 [`docs/DNDL-DECISIONS.md`](docs/DNDL-DECISIONS.md)。

## Docker

```bash
# 構建並執行完整管線
docker compose run --rm comiradar

# 單獨執行各步驟
docker compose run --rm scrape   # 僅擷取
docker compose run --rm export   # 僅匯出
docker compose run --rm notify   # 僅通知

# 資料持久化於 ./data/
```

## 設定

編輯 `config.py` 設定通知金鑰：

```python
NOTIFIERS = {
    "serverchan": {"key": "your-SendKey"},
    "bark": {"url": "https://api.day.app/your-key"},
}
```

## 環境變數

| 變數名 | 說明 |
|--------|------|
| `BILI_BUVID3` | B站 cookies 中的 `buvid3` |
| `BILI_SESSDATA` | B站 cookies 中的 `SESSDATA` |
| `BILI_BILI_JCT` | B站 cookies 中的 `bili_jct` |
| `DAMAI_M_H5_TK` | 大麥 cookies 中的 `m_h5_tk` |
| `DAMAI_COOKIE2` | 大麥 cookies 中的 `cookie2` |
| `DEEPSEEK_API_KEY` | 可選的 DeepSeek 金鑰，用於結構化社群內容提取；未設定時使用確定性解析 |
| `COMI_EXPORT_PATH` | 匯出路徑（可選，預設輸出到專案目錄） |

## 與部落格整合

本倉庫透過 git submodule 引入 [Blog-mizuki](https://github.com/dreamnight16/Blog-mizuki)，由 GitHub Actions 定時執行，資料自動更新到 [演出頁面](https://comi.dreamnight.net.cn)。

## 技術棧

- **擷取**: Python 3.11+ · Playwright · HTTPX
- **儲存**: SQLite
- **排程**: GitHub Actions (cron)
- **前端**: Astro 靜態網站（`web/`）
- **整合**: Git submodule → Astro 部落格

## 相關專案

- [chinese-scraper-utils](https://github.com/dreamnight16/chinese-scraper-utils) — 從本專案抽離的通用工具庫
- [Blog-mizuki](https://github.com/dreamnight16/Blog-mizuki) — 演出資料展示在 dreamnight.net.cn/anime-events（當前）
- [myBlog](https://github.com/dreamnight16/myBlog) — 舊部落格（已歸檔）

## 授權條款

MIT

---

<div align="center">

**Language / 語言**

[**English**](README.md) | [**简体中文**](README.zh-CN.md) | [**繁體中文**](README.zh-Hant.md) | [**日本語**](README.ja.md)

</div>
