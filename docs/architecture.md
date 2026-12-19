# Architecture and data pipeline

This document describes how ComiRadar collects, normalizes, deduplicates and exports event data, and how the committed Astro site consumes the result. It reflects the code at the time of writing; module paths are relative to the repository root.

## Data flow

```
source websites / APIs / search pages
        │
        ▼
scrapers/* and workers (_bilibili_worker.py, _playwright_worker.py, _ciefc_worker.py)
        │  raw records per platform
        ▼
pipeline/normalizer.py + pipeline/extractor.py
        │  normalized event fields, confidence, ticket URL
        ▼
pipeline/orchestrator.py
        │  scrape_all → per-platform upsert into SQLite → compact_duplicates
        ▼
events.db (SQLite) ──► pipeline/export.py ──► events.json
                                                │
                                      copied by schedule workflow
                                                ▼
                                    web/src/data/events.json → Astro build
```

## 1. Collection

### Adapters

Ten adapters are registered in `pipeline/orchestrator.py` (`_gather_scraper_classes`):

| Source | Module | Transport | Credentials | Snapshot records |
| --- | --- | --- | --- | --- |
| Bilibili 会员购 | `scrapers/ticketing/bilibili.py` → `_bilibili_worker.py` | HTTP JSON API `show.bilibili.com/api/ticket/project/listV2` (project types 1–4, up to 10 pages each); first 10 records enriched via `/api/ticket/project/get` | Cookies optional (`BILI_BUVID3`, `BILI_SESSDATA`, `BILI_BILI_JCT`) | 35 |
| Weibo | `scrapers/social/weibo.py` → `_playwright_worker.py weibo` | Playwright mobile search for 8 keywords | `DEEPSEEK_API_KEY` optional | 50 |
| Damai 大麦 | `scrapers/ticketing/damai.py` | Signed mtop API (`mtop.alibaba.damai.detail.search.search`); 5 keywords × up to 5 pages | `DAMAI_APP_KEY`, `DAMAI_COOKIE2`, `DAMAI_M_H5_TK` required | 0 |
| Showstart 秀动 | `scrapers/ticketing/showstart.py` | HTTP JSON search API, keyword 漫展, up to 9 pages | none | 0 |
| Maoyan 猫眼 | `scrapers/ticketing/maoyan.py` | `/filtermain/films` (`showType=3`), up to 5 pages | none | 0 |
| Piaoxingqiu 票星球 | `scrapers/ticketing/piaoxingqiu.py` | Search HTML, 3 keywords | none | 0 |
| Yongle 永乐 | `scrapers/ticketing/yongle.py` | Search HTML, keyword 漫展, up to 5 pages | none | 0 |
| ChinaJoy | `scrapers/chinajoy.py` → `_playwright_worker.py chinajoy` | Playwright text extraction from `chinajoy.net` | none | 0 |
| CIEFC | `scrapers/ciefc.py` → `_ciefc_worker.py` | Playwright text extraction from `ciefc.com/cg/zhpq/` | none | 0 |
| Nyato | `scrapers/nyato.py` → `_playwright_worker.py nyato` | Playwright card parsing on `nyato.com/manzhan/p0` | none | 0 |

"Snapshot records" counts the committed `web/src/data/events.json` produced by the 2026-12-19 run (85 records total). An adapter being registered does not mean its upstream returned data in that run or that its selectors currently match the live site. Only Bilibili and Weibo produced records in this snapshot.

### Scheduling

`.github/workflows/schedule.yml` runs daily at 02:00 UTC (`cron: "0 2 * * *"`) and on manual `workflow_dispatch`. It installs dependencies with `uv sync --locked`, installs Chromium for Playwright, runs `uv run --no-sync python main.py run` with the optional secrets above, copies `events.json` to `web/src/data/events.json`, commits only that file with `git-auto-commit-action`, and uploads `events.json`, `events.db` and `comiradar.log` as a 7-day artifact even on failure.

`main.py` exposes `scrape [all|ticketing|social]`, `export`, `notify`, `run` (scrape → export → notify) and `stats`.

### Failure handling and enabling

`scrapers/health.py` stores per-platform state in `health.json`. A platform is disabled for 24 hours after 3 failures within 24 hours (`MAX_FAILURES = 3`, `COOLDOWN_HOURS = 24`); a successful run clears its failure list. `health.json` is not committed, so a fresh checkout enables all adapters.

`scrapers/base.py` provides:

- `AbstractScraper`: base HTTP client (httpx) with a random User-Agent, 3 retries on 429/503/network errors, and per-adapter rate limits (default 2.0 s; Damai, Showstart, Maoyan, Piaoxingqiu, Yongle use 3.0 s).
- `SubprocessScraper`: runs one of the root worker scripts with `sys.executable`, no shell, a timeout, and reads the last non-empty JSON array line from stdout. A non-zero exit or timeout yields no records for that source.

### Weibo extraction

The Playwright worker collects card text (≤500 characters per card) for eight search keywords and returns raw text. If `DEEPSEEK_API_KEY` is set and the optional `openai` package is installed, the pipeline can ask DeepSeek to structure posts; otherwise `pipeline/extractor.py` applies deterministic rules (`is_likely_event_post`, city/date/venue extraction, title heuristics). Weibo records are emitted with `status = 预告` and `confidence = 0.3`.

## 2. Normalization and storage

`pipeline/normalizer.py` maps each platform's raw fields to the shared event model using helpers from `chinese-scraper-utils` (city normalization, date parsing, category guessing, stable IDs). `pipeline/extractor.py` handles free-text Weibo posts.

SQLite storage (`db/schema.py`, `db/store.py`):

- Table `events`, primary key `id`, indexed `start_date`, `fingerprint`, `scraped_at`; WAL journal mode and `synchronous=NORMAL`.
- `upsert_event(session, event, force=False)` ignores a record whose `scraped_at` is not newer than the stored row unless `force=True`.
- `get_all_events` orders by `start_date`, `id`.
- `scraped_at` is written as naive UTC.

## 3. Deduplication

Implemented in `pipeline/dedup.py`; the export path and `compact_duplicates` share the same algorithm.

**Pass 1 — fingerprint.** `make_fingerprint(title, city, start_date)` computes the first 16 hex characters of SHA-256 over `normalized title | city (trailing 市 removed) | start_date`. Title normalization lowercases, strips punctuation/whitespace and expands aliases such as `cp` → `comicup`, `cj` → `chinajoy`, `bw` → `bilibiliworld`, `bml` → `bilibilimacrolink`, `ccg` → `ccgexpo`, `cd` → `comiday`. The truncated digest is a 64-bit grouping key, not a security hash. Within a fingerprint group, the first record wins unless a later record has higher `confidence`, in which case it replaces the earlier one and inherits missing fields.

**Pass 2 — fuzzy matching.** Records sorted by `start_date` are compared; two records merge only when all of the following hold:

- non-empty, equal city (after normalization);
- titles are similar: normalized titles equal, or both have at least 4 characters and share the first 4, or one contains the other;
- they do **not** both have non-empty, different `ticket_url` values;
- both dates parse and differ by at most 3 days.

Merging fills empty fields (`venue`, `end_date`, `price_range`, `ticket_url`, `image_url`) from the other record and unions `source_name` (sorted, comma-separated). The higher-confidence record survives; ties are resolved by the deterministic sort in `export.dedupe_events` (`start_date`, `id`).

**Compact duplicates.** After scraping, `Orchestrator.compact_duplicates` loads all rows, runs `dedupe_events`, force-upserts merged survivors and deletes removed rows, so repeated runs keep SQLite compact and exports deduplicated.

**Real examples from the test suite** (fixtures, not rows from the current snapshot):

- `tests/test_dedup.py::test_deduplicate_keeps_distinct_ticket_products`: `武汉·BanGDream 同人ONLY 3RD` (2026-12-19, ticket URL `…id=1`) and `武汉·BanGDream 同人ONLY 3RD DAY2` (2026-12-20, ticket URL `…id=2`) are not merged because both ticket URLs are present and different.
- `tests/test_dedup.py::test_deduplicate_merges_when_ticket_url_missing`: the same CP2026 Shanghai event from Bilibili (with ticket URL, confidence 1.0) and Weibo (no ticket URL, confidence 0.3) merges, keeping the Bilibili URL.
- `tests/test_dedup.py::test_deduplicate_fuzzy_merge_within_3_days`: `CP2026 同人展` (2026-06-01) and `CP2026 漫展` (2026-06-03) merge; the same pair 9 days apart does not.
- `tests/test_dedup_db.py::test_compact_duplicates_deletes_merged_rows`: two rows titled `同源重复活动` merge in SQLite; `compact_duplicates` returns `(2, 1)`, leaves only the higher-confidence row and fills its empty venue from the removed row.

Against the committed snapshot, `python scripts/dedupe_events_json.py --dry-run` reports `dry-run: 85 -> 85, would remove 0`.

## 4. Export and validation

`pipeline/export.py`:

1. `sanitize_events` strips HTML tags (including `<script>`) from `title`, `venue`, `category` and `city`.
2. `dedupe_events` applies the rules above in deterministic order.
3. `validate_events` checks:
   - required non-empty strings: `id`, `source_type`, `source_name`, `title`, `category`, `start_date`;
   - `source_type` is `ticketing` or `social`;
   - `start_date`/`end_date` are real `YYYY-MM-DD` dates and `end_date >= start_date`;
   - a non-empty `venue` requires a non-empty `city`;
   - `ticket_url` is http(s) and, for ticketing records, its host matches the source's allowlist (`TICKET_HOSTS`);
   - `scraped_at` is ISO 8601 and `confidence` is within [0, 1].
4. Records with `status == "已结束"` or whose cutoff date is before today are dropped. The cutoff is `end_date` when present, otherwise `start_date + 7 days`. There is **no 90-day future window**.
5. Output objects use camelCase keys: `id`, `sourceType`, `sourceName`, `title`, `category`, `city`, `venue`, `startDate`, `endDate`, `priceRange`, `ticketUrl`, `imageUrl`, `status`, `confidence`, `canonicalId`, `scrapedAt`.
6. `write_export` writes to a temporary file and swaps it in with `os.replace`. On any validation error, `export` logs every issue, writes nothing, leaves the previous `events.json` untouched and exits with status 1.

`scripts/dedupe_events_json.py` applies the same sanitize/dedupe/validate pipeline to the committed `web/src/data/events.json`; `--dry-run` only prints the change count.

## 5. Web frontend

`web/` is an Astro site that renders the committed `web/src/data/events.json`:

- `npm ci`, `npm run build` (static output in `web/dist/`), `npm run dev`.
- The scheduled workflow replaces `web/src/data/events.json` with the freshly exported file and commits it. Local runs must copy `events.json` there manually.
- The UI follows DNDL 4.0 with the fixed layer vendored in `web/public/vendor/dndl4/` (from `dreamnight-design` `dndl-4.0` @ `44ae52b`); page styles live in `web/src/styles/site.css`. Decisions are recorded in `docs/DNDL-DECISIONS.md`.
- This repository contains no deployment configuration. The public site at <https://comi.dreamnight.net.cn> was reachable at the time of writing (HTTP 200).

## 6. Known limitations

- Adapter robustness varies. As of the committed snapshot:
  - Maoyan's parser emits `startDate`, while its normalizer reads `showDate`/`date` and passes no city/venue, so any returned record would currently fail export validation for a missing `start_date`.
  - Piaoxingqiu and Yongle parse only title and URL from list HTML and their normalizer leaves `start_date` empty; such records would fail export validation. Their URLs may also be relative.
  - Damai cannot run without `DAMAI_APP_KEY` (it raises on import/use) and requires `DAMAI_COOKIE2` / `DAMAI_M_H5_TK`.
  - ChinaJoy and CIEFC parse a single hardcoded listing page with a hardcoded city/venue (ChinaJoy: Shanghai New International Expo Centre; CIEFC: 广州 / 广交会展馆) and default session dates for ChinaJoy if no date is found.
  - Bilibili cookies are optional but some endpoints may require them; Weibo depends on mobile search page structure, truncates card text at 500 characters and produced 25 records without a city in the last snapshot (all Weibo).
- `notify` sends up to 5 upcoming on-sale events to configured notifiers on each invocation; it does not track previously sent events, so repeated runs can resend the same items.
- In the Compose setup, `./data` is mounted only at `/app/data`, which holds `events.json`. `events.db` (`/app/events.db`) and `health.json` (`/app/health.json`) remain in the container layer and are not persisted across container replacement.
- `web/src/pages/data.astro` contains the sentence "不登录付费平台、不绕过访问限制" ("does not log into paid platforms or bypass access restrictions"), which conflicts with Damai requiring cookies and an app key and Bilibili optionally using cookies. The UI page was not modified in this documentation pass; the pipeline uses ordinary HTTP requests and cookies configured by the user, with no access-control bypass.
- The project description in `pyproject.toml` still mentions "9 ticketing platforms" and blog integration; the implemented set is 9 ticketing adapters plus Weibo, and website integration is through the committed JSON snapshot.

## 7. Verification

Commands used to check the data pipeline and export (Python 3.11+, development dependencies installed):

```bash
python -m pytest tests/ -q
python scripts/dedupe_events_json.py --dry-run
python main.py export
```

The test suite covers deduplication (including the ticket-URL rule), SQLite compaction, export validation and the collectors' pure helpers; it does not call live source websites. Live source availability and the adapters that returned zero records are unverified.
