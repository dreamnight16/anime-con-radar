**Language:** [English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-Hant.md) | [日本語](README.ja.md)

# ComiRadar

[![CI](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Status](https://img.shields.io/badge/status-beta-orange)](https://github.com/dreamnight16/anime-con-radar)

ComiRadar collects anime conventions, doujin fairs and related ACG events in China from ticketing pages and Weibo search results, normalizes them into one schema, removes duplicates, and exports a static JSON dataset for an Astro site.

Public site: <https://comi.dreamnight.net.cn> (HTTP 200 on 2026-12-20).

<img src="./docs/screenshots/dndl4/home-1440.png" alt="ComiRadar home page at 1440 by 900 pixels: top bar, statistics, upcoming events and a 30-day load grid" width="880">

*Home page at 1440×900, rendered from the committed snapshot (DNDL 4.0 build).*

## Current data snapshot

The committed `web/src/data/events.json` was produced by the scrape on 2026-12-19 (07:23–07:26 UTC):

- 85 records: 35 from Bilibili and 50 from Weibo.
- 50 records have status 预告 with confidence 0.3 (all Weibo); 35 have a ticket URL (all Bilibili). 25 records have no city (all Weibo).
- Snapshots are point-in-time output. Counts below describe that run, not guaranteed coverage.

## Data sources

Ten adapters are registered: nine ticketing sources and Weibo.

| Source | Adapter | Collection | Credentials | Records in snapshot |
| --- | --- | --- | --- | --- |
| Bilibili 会员购 | `scrapers/ticketing/bilibili.py` → `_bilibili_worker.py` | HTTP JSON API (project types 1–4, up to 10 pages each; first 10 detail records enriched) | Cookies optional (`BILI_BUVID3`, `BILI_SESSDATA`, `BILI_BILI_JCT`) | 35 |
| Weibo | `scrapers/social/weibo.py` → `_playwright_worker.py weibo` | Playwright mobile search over 8 keywords; optional DeepSeek extraction, deterministic rules otherwise | None; `DEEPSEEK_API_KEY` and `openai` optional | 50 |
| Damai 大麦 | `scrapers/ticketing/damai.py` | Signed mtop API, 5 keywords × up to 5 pages | `DAMAI_APP_KEY`, `DAMAI_COOKIE2`, `DAMAI_M_H5_TK` required | 0 |
| Showstart 秀动 | `scrapers/ticketing/showstart.py` | HTTP search API, keyword 漫展, up to 9 pages | None | 0 |
| Maoyan 猫眼 | `scrapers/ticketing/maoyan.py` | HTTP listing endpoint, up to 5 pages | None | 0 |
| Piaoxingqiu 票星球 | `scrapers/ticketing/piaoxingqiu.py` | Search HTML, 3 keywords | None | 0 |
| Yongle 永乐 | `scrapers/ticketing/yongle.py` | Search HTML, keyword 漫展, up to 5 pages | None | 0 |
| ChinaJoy | `scrapers/chinajoy.py` → `_playwright_worker.py chinajoy` | Playwright text extraction from chinajoy.net | None | 0 |
| CIEFC | `scrapers/ciefc.py` → `_ciefc_worker.py` | Playwright text extraction from ciefc.com | None | 0 |
| Nyato | `scrapers/nyato.py` → `_playwright_worker.py nyato` | Playwright card parsing on nyato.com | None | 0 |

All adapters run by default unless disabled by the 24-hour failure cooldown. Except for Bilibili and Weibo, no adapter returned records in the latest snapshot; upstream availability and selector validity for the other sources are not verified by the repository. Known adapter defects (for example, Maoyan field mapping and missing dates for Piaoxingqiu/Yongle) are listed in [docs/architecture.md](docs/architecture.md#6-known-limitations).

## Data pipeline and deduplication

The pipeline is: collect → normalize/extract → SQLite upsert → deduplicate and compact → validate export → Astro frontend. [docs/architecture.md](docs/architecture.md) documents modules, functions, schedules, validation rules and limitations.

Deduplication has two passes in `pipeline/dedup.py`:

1. SHA-256 fingerprint (first 16 hex characters) of normalized title | city | start date; normalized titles lowercase, strip punctuation and expand aliases such as `cp` → `comicup`.
2. Fuzzy merge when city is equal and non-empty, titles are equal or similar (same normalized form, shared first 4 characters, or containment), dates differ by at most 3 days, and the records do not both have non-empty different ticket URLs.

Merging fills empty fields and joins `source_name`. After scraping, `compact_duplicates` writes merged rows back and deletes removed SQLite rows. `python scripts/dedupe_events_json.py` applies the same rules to the committed snapshot (`--dry-run` reported `85 -> 85, would remove 0`).

Test fixtures in `tests/test_dedup.py` cover the boundaries: `武汉·BanGDream 同人ONLY 3RD` (2026-12-19, ticket URL `…id=1`) and `… DAY2` (2026-12-20, ticket URL `…id=2`) stay separate; the same event listed by Bilibili and Weibo without a Weibo ticket URL merges; `CP2026 同人展` and `CP2026 漫展` three days apart merge, nine days apart do not.

## Export

`python main.py export` writes `events.json` (or `COMI_EXPORT_PATH`). Every record must pass validation before anything is written: required fields, valid ISO dates with `end_date >= start_date`, venue only with a city, http(s) ticket URLs whose host matches the source allowlist, ISO `scraped_at` and confidence in [0, 1]. Records with status `已结束` or whose cutoff (`end_date`, otherwise `start_date + 7 days`) is before today are dropped. There is no 90-day future window. On failure, all issues are logged, the existing file is left unchanged and the process exits with code 1; writes are atomic. The output field list is in [docs/architecture.md](docs/architecture.md#4-export-and-validation).

## Installation and usage

Requires Python 3.11+.

```bash
pip install -r requirements.txt
python -m playwright install chromium

python main.py scrape            # all sources (equivalent to: scrape all)
python main.py scrape ticketing  # ticketing adapters only
python main.py scrape social     # Weibo only
python main.py export            # validate and write events.json
python main.py notify            # push up to 5 upcoming on-sale events
python main.py run               # scrape, export and notify
python main.py stats             # per-source state
```

Optional structured extraction for social posts: `pip install openai` (or `uv sync --extra llm --no-install-project`) and set `DEEPSEEK_API_KEY`. Without the key or SDK, posts are parsed by deterministic rules.

Development and tests (the CI workflow uses uv):

```bash
uv sync --locked --extra dev --no-install-project
uv run pytest tests/ -q
python scripts/dedupe_events_json.py --dry-run
```

Unit tests use fixtures and do not call live source websites.

## Web frontend

The Astro site in `web/` renders `web/src/data/events.json`:

```bash
cd web
npm ci
npm run build   # static output in web/dist/
npm run dev     # local preview
```

The scheduled workflow copies the exported `events.json` to `web/src/data/events.json` and commits it. Copy it manually before a local build. This repository contains no deployment configuration; the public site was verified at <https://comi.dreamnight.net.cn>.

## Scheduling and CI

- `.github/workflows/schedule.yml` runs at 02:00 UTC daily and on manual dispatch: installs dependencies, Chromium, runs `python main.py run`, commits `web/src/data/events.json`, and uploads `events.json`, `events.db`, `comiradar.log` as a 7-day artifact.
- `.github/workflows/ci.yml` runs ruff, mypy, bandit and pip-audit, and pytest with coverage ≥70% on Python 3.11, 3.12 and 3.13 for pushes and pull requests targeting `main`.

## Design

The frontend follows DNDL 4.0. `web/public/vendor/dndl4/` holds the fixed layer copied from `dreamnight-design` branch `dndl-4.0` at commit `44ae52b` (`tokens.css`, `dndl.css`, `js/dndl.js`, `assets/`). Page styles live in `web/src/styles/site.css` and consume `var(--dndl-*)` tokens; product classes use the `cr-` prefix. Decisions are recorded in [docs/DNDL-DECISIONS.md](docs/DNDL-DECISIONS.md).

### Screenshots

<img src="./docs/screenshots/dndl4/events-1440.png" alt="ComiRadar events page at 1440 by 900 pixels: filters and chronological event rows" width="880">

*Events page: filters are stored in the URL and rows expand in place.*

<img src="./docs/screenshots/dndl4/event-1440.png" alt="ComiRadar event detail page with record fields, source excerpt and confidence" width="880">

*Event detail page: record fields, source excerpt and source confidence.*

<img src="./docs/screenshots/dndl4/data-1440.png" alt="ComiRadar data page: field dictionary, pipeline steps, source table and table of contents" width="880">

*Data page: field dictionary, pipeline description and source table.*

<img src="./docs/screenshots/dndl4/home-390.png" alt="ComiRadar home page at 390 px width" width="330">

*Home page at 390 px; navigation moves into the top bar menu.*

<img src="./docs/screenshots/dndl4/events-390.png" alt="ComiRadar events page at 390 px width with the filter panel collapsed" width="330">

*Events page at 390 px; the filter panel is collapsed and records appear first.*

## Docker

```bash
docker compose run --rm comiradar   # full pipeline (scrape, export, notify)
docker compose run --rm scrape      # scrape only (profile: manual)
docker compose run --rm export      # export only (profile: manual)
docker compose run --rm notify      # notify only (profile: manual)
```

The image is built from `Dockerfile` (Python 3.12 + Chromium) with `python main.py` as entrypoint. Compose mounts `./.env` read-only at `/app/.env` and `./data` at `/app/data`. Only the export file (`/app/data/events.json`) is written to the mounted data directory; the SQLite database (`/app/events.db`) and `health.json` (`/app/health.json`) are not persisted across container replacement.

## Configuration and environment variables

`config.py` reads environment variables and loads `.env` from the repository root. Notification keys are environment variables, not values in `config.py`.

| Variable | Purpose |
| --- | --- |
| `BILI_BUVID3`, `BILI_SESSDATA`, `BILI_BILI_JCT` | Optional Bilibili cookies; some endpoints may require them |
| `DAMAI_COOKIE2`, `DAMAI_M_H5_TK` | Damai cookies |
| `DAMAI_APP_KEY` | Damai mtop app key; the Damai adapter fails without it |
| `DEEPSEEK_API_KEY` | Optional DeepSeek key for structured extraction of social posts; deterministic parsing is used when absent |
| `SERVERCHAN_KEY` | Optional ServerChan send key for `notify` |
| `BARK_URL` | Optional Bark base URL for `notify` |
| `COMI_EXPORT_PATH` | Export path; defaults to `events.json` in the repository root |

At startup `validate_config()` logs warnings for missing DeepSeek key, Bilibili cookies, Damai app key and notifiers.

## Limitations

- The latest snapshot contains only Bilibili and Weibo records; the other eight adapters returned nothing in that run and their live behavior is unverified.
- Weibo extraction is heuristic: 25 of 50 Weibo records have no city, all Weibo records have status 预告 and confidence 0.3, and card text is truncated at 500 characters.
- `notify` sends up to 5 upcoming on-sale events on each call; it does not track what was already sent.
- See [docs/architecture.md](docs/architecture.md#6-known-limitations) for adapter defects.

## Related

- [chinese-scraper-utils](https://github.com/dreamnight16/chinese-scraper-utils) — shared scraping and normalization helpers pinned in `requirements.txt`
- [dreamnight-design](https://github.com/dreamnight16/dreamnight-design) — DNDL 4.0 fixed layer
- [ComiRadar public site](https://comi.dreamnight.net.cn)

## License

[MIT](LICENSE)
