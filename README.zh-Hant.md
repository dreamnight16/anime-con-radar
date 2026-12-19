**語言：** [English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-Hant.md) | [日本語](README.ja.md)

# ComiRadar

[![CI](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Status](https://img.shields.io/badge/status-beta-orange)](https://github.com/dreamnight16/anime-con-radar)

ComiRadar 從票務頁面與微博搜尋結果收集中國的漫展、同人展及相關 ACG 活動，統一為標準欄位，去除重複記錄，並匯出靜態 JSON 資料集供 Astro 網站使用。

公開網站：<https://comi.dreamnight.net.cn>（2026-12-20 回傳 HTTP 200）。

<img src="./docs/screenshots/dndl4/home-1440.png" alt="ComiRadar 首頁 1440×900：頂欄、統計資料、近期活動與 30 天負載網格" width="880">

*1440×900 首頁，以已提交的快照渲染（DNDL 4.0 建置）。*

## 目前資料快照

儲存庫中的 `web/src/data/events.json` 來自 2026-12-19 的抓取（UTC 07:23–07:26）：

- 共 85 筆：Bilibili 35 筆，微博 50 筆。
- 50 筆狀態為「预告」、信心度 0.3（全為微博）；35 筆含票務連結（全為 Bilibili）；25 筆沒有城市（全為微博）。
- 快照是某一時刻的輸出，以下計數只描述該次執行，不代表對來源涵蓋範圍的保證。

## 資料來源

共註冊 10 個轉接器：9 個票務來源與微博。

| 來源 | 轉接器 | 擷取方式 | 憑證 | 快照記錄數 |
| --- | --- | --- | --- | --- |
| Bilibili 會員購 | `scrapers/ticketing/bilibili.py` → `_bilibili_worker.py` | HTTP JSON API（專案類型 1–4，每類最多 10 頁；前 10 筆補齊詳情） | Cookie 可選（`BILI_BUVID3`、`BILI_SESSDATA`、`BILI_BILI_JCT`） | 35 |
| 微博 | `scrapers/social/weibo.py` → `_playwright_worker.py weibo` | Playwright 行動版搜尋 8 個關鍵字；可選 DeepSeek 結構化擷取，否則使用確定性規則 | 無；`DEEPSEEK_API_KEY` 與 `openai` 可選 | 50 |
| 大麥 | `scrapers/ticketing/damai.py` | 簽章 mtop API，5 個關鍵字 × 最多 5 頁 | 需要 `DAMAI_APP_KEY`、`DAMAI_COOKIE2`、`DAMAI_M_H5_TK` | 0 |
| 秀動 | `scrapers/ticketing/showstart.py` | HTTP 搜尋 API，關鍵字「漫展」，最多 9 頁 | 無 | 0 |
| 貓眼 | `scrapers/ticketing/maoyan.py` | HTTP 列表端點，最多 5 頁 | 無 | 0 |
| 票星球 | `scrapers/ticketing/piaoxingqiu.py` | 搜尋 HTML，3 個關鍵字 | 無 | 0 |
| 永樂 | `scrapers/ticketing/yongle.py` | 搜尋 HTML，關鍵字「漫展」，最多 5 頁 | 無 | 0 |
| ChinaJoy | `scrapers/chinajoy.py` → `_playwright_worker.py chinajoy` | Playwright 擷取 chinajoy.net 文字 | 無 | 0 |
| CIEFC | `scrapers/ciefc.py` → `_ciefc_worker.py` | Playwright 擷取 ciefc.com 文字 | 無 | 0 |
| Nyato | `scrapers/nyato.py` → `_playwright_worker.py nyato` | Playwright 解析 nyato.com 卡片 | 無 | 0 |

所有轉接器預設都會執行，除非因連續失敗進入 24 小時冷卻。除 Bilibili 與微博外，其餘轉接器在最近一次快照中皆未回傳記錄；儲存庫無法證明這些來源目前可用或選擇器有效。已知轉接器缺陷（例如貓眼欄位對應、票星球/永樂缺少日期）見 [docs/architecture.md](docs/architecture.md#6-known-limitations)。

## 資料管線與去重

流程為：擷取 → 標準化/擷取 → 寫入 SQLite → 去重並壓縮資料庫 → 驗證匯出 → Astro 前端。模組、函式、排程、驗證規則與限制見 [docs/architecture.md](docs/architecture.md)。

去重在 `pipeline/dedup.py` 中分兩步：

1. 對「標準化標題 | 城市 | 開始日期」計算 SHA-256 指紋並取前 16 位十六進位字元；標題標準化會轉小寫、去標點，並展開 `cp` → `comicup` 等別名。
2. 符合以下條件時模糊合併：城市非空且相同；標題相同或相似（標準化後相同、前 4 個字元相同，或一方包含另一方）；日期相差不超過 3 天；且兩筆記錄不同時擁有非空且不同的票務連結。

合併會補齊空欄位並合併 `source_name`。擷取結束後 `compact_duplicates` 將合併結果寫回並刪除 SQLite 中的被合併列。`python scripts/dedupe_events_json.py` 對已提交快照套用同一套規則（`--dry-run` 輸出 `85 -> 85, would remove 0`）。

`tests/test_dedup.py` 中的測試資料涵蓋邊界情況：`武汉·BanGDream 同人ONLY 3RD`（2026-12-19，票務連結 `…id=1`）與 `… DAY2`（2026-12-20，票務連結 `…id=2`）保持分開；Bilibili 與微博的同名活動在微博沒有票務連結時合併；`CP2026 同人展` 與 `CP2026 漫展` 相差 3 天時合併，相差 9 天時不合併。

## 匯出

`python main.py export` 寫入 `events.json`（或 `COMI_EXPORT_PATH`）。任何記錄寫入前都必須通過驗證：必填欄位、合法的 ISO 日期且 `end_date >= start_date`、填寫場館時必須有城市、http(s) 票務連結且網域屬於來源白名單、ISO 格式的 `scraped_at`、信心度在 [0, 1] 內。狀態為「已结束」或截止日（有 `end_date` 用 `end_date`，否則 `start_date + 7 天`）早於今天的記錄會被丟棄。實作中沒有 90 天未來視窗限制。失敗時會記錄所有問題，保持既有檔案不變並以退出碼 1 結束；寫入是原子的。輸出欄位清單見 [docs/architecture.md](docs/architecture.md#4-export-and-validation)。

## 安裝與使用

需要 Python 3.11+。

```bash
pip install -r requirements.txt
python -m playwright install chromium

python main.py scrape            # 全部來源（等同 scrape all）
python main.py scrape ticketing  # 僅票務轉接器
python main.py scrape social     # 僅微博
python main.py export            # 驗證並寫入 events.json
python main.py notify            # 推送最多 5 筆近期在售/即將開票活動
python main.py run               # 擷取、匯出、通知
python main.py stats             # 各來源狀態
```

可選：對社群貼文做結構化擷取需 `pip install openai`（或 `uv sync --extra llm --no-install-project`）並設定 `DEEPSEEK_API_KEY`。缺少金鑰或 SDK 時依確定性規則解析。

開發與測試（CI 使用 uv）：

```bash
uv sync --locked --extra dev --no-install-project
uv run pytest tests/ -q
python scripts/dedupe_events_json.py --dry-run
```

單元測試使用測試資料，不存取真實來源網站。

## Web 前端

`web/` 中的 Astro 網站讀取 `web/src/data/events.json`：

```bash
cd web
npm ci
npm run build   # 靜態輸出到 web/dist/
npm run dev     # 本機預覽
```

排程工作流程會把匯出的 `events.json` 複製到 `web/src/data/events.json` 並提交。本機建置前需手動複製。本儲存庫不含部署設定；公開網站已確認可存取：<https://comi.dreamnight.net.cn>。

## 排程與 CI

- `.github/workflows/schedule.yml` 每天 UTC 02:00 執行，也支援手動觸發：安裝相依套件與 Chromium，執行 `python main.py run`，提交 `web/src/data/events.json`，並將 `events.json`、`events.db`、`comiradar.log` 作為 7 天產物上傳。
- `.github/workflows/ci.yml` 在推送至 `main` 或針對 `main` 的 PR 上執行 ruff、mypy、bandit、pip-audit，並在 Python 3.11、3.12、3.13 上執行覆蓋率門檻 70% 的 pytest。

## 設計

前端遵循 DNDL 4.0。`web/public/vendor/dndl4/` 存放從 `dreamnight-design` 的 `dndl-4.0` 分支提交 `44ae52b` 複製的固定層（`tokens.css`、`dndl.css`、`js/dndl.js`、`assets/`）。頁面樣式在 `web/src/styles/site.css`，只使用 `var(--dndl-*)` token；產品類名使用 `cr-` 前綴。實作決策記錄在 [docs/DNDL-DECISIONS.md](docs/DNDL-DECISIONS.md)。

### 截圖

<img src="./docs/screenshots/dndl4/events-1440.png" alt="ComiRadar 活動列表頁 1440×900：篩選條件與依日期排列的活動列" width="880">

*活動列表頁：篩選條件保存在 URL 中，列可原地展開。*

<img src="./docs/screenshots/dndl4/event-1440.png" alt="ComiRadar 活動詳情頁：記錄欄位、來源摘錄與信心度" width="880">

*活動詳情頁：記錄欄位、來源摘錄與來源信心度。*

<img src="./docs/screenshots/dndl4/data-1440.png" alt="ComiRadar 資料說明頁：欄位字典、處理流程、來源表與目錄" width="880">

*資料說明頁：欄位字典、處理流程與來源表。*

<img src="./docs/screenshots/dndl4/home-390.png" alt="ComiRadar 首頁 390 像素寬度" width="330">

*390 像素寬度首頁；導覽收進頂欄選單。*

<img src="./docs/screenshots/dndl4/events-390.png" alt="ComiRadar 活動列表頁 390 像素寬度，篩選面板折疊" width="330">

*390 像素寬度活動列表頁；篩選面板折疊，活動記錄優先顯示。*

## Docker

```bash
docker compose run --rm comiradar   # 完整流程（擷取、匯出、通知）
docker compose run --rm scrape      # 僅擷取（profile: manual）
docker compose run --rm export      # 僅匯出（profile: manual）
docker compose run --rm notify      # 僅通知（profile: manual）
```

映像由 `Dockerfile` 建置（Python 3.12 + Chromium），入口為 `python main.py`。Compose 將 `./.env` 唯讀掛載到 `/app/.env`，將 `./data` 掛載到 `/app/data`。只有匯出檔（`/app/data/events.json`）寫入掛載的資料目錄；SQLite 資料庫（`/app/events.db`）與 `health.json`（`/app/health.json`）在容器被替換後不會保留。

## 設定與環境變數

`config.py` 讀取環境變數並載入儲存庫根目錄的 `.env`。通知金鑰透過環境變數設定，不寫在 `config.py` 中。

| 變數 | 用途 |
| --- | --- |
| `BILI_BUVID3`、`BILI_SESSDATA`、`BILI_BILI_JCT` | 可選的 Bilibili Cookie，部分端點可能需要 |
| `DAMAI_COOKIE2`、`DAMAI_M_H5_TK` | 大麥 Cookie |
| `DAMAI_APP_KEY` | 大麥 mtop 應用金鑰；缺少時大麥轉接器會失敗 |
| `DEEPSEEK_API_KEY` | 可選的 DeepSeek 金鑰，用於社群貼文結構化擷取；未設定時使用確定性解析 |
| `SERVERCHAN_KEY` | 可選的 ServerChan SendKey，用於 `notify` |
| `BARK_URL` | 可選的 Bark 基礎網址，用於 `notify` |
| `COMI_EXPORT_PATH` | 匯出路徑；預設為儲存庫根目錄的 `events.json` |

啟動時 `validate_config()` 會對缺少 DeepSeek 金鑰、Bilibili Cookie、大麥應用金鑰與通知設定輸出警告。

## 已知限制

- 最近一次快照只包含 Bilibili 與微博的記錄；其餘 8 個轉接器該次沒有回傳記錄，其線上行為未經驗證。
- 微博擷取基於啟發式規則：50 筆微博記錄中 25 筆沒有城市，全部狀態為「预告」、信心度 0.3，卡片文字截斷到 500 字元。
- `notify` 每次呼叫都會推送最多 5 筆近期在售/即將開票活動，不記錄已發送內容。
- 轉接器缺陷見 [docs/architecture.md](docs/architecture.md#6-known-limitations)。

## 相關專案

- [chinese-scraper-utils](https://github.com/dreamnight16/chinese-scraper-utils) — `requirements.txt` 中鎖定的共用擷取與標準化工具
- [dreamnight-design](https://github.com/dreamnight16/dreamnight-design) — DNDL 4.0 固定層
- [ComiRadar 公開網站](https://comi.dreamnight.net.cn)

## 授權

[MIT](LICENSE)
