**Language:** [English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-Hant.md) | [日本語](README.ja.md)

# ComiRadar

[![CI](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Status](https://img.shields.io/badge/status-beta-orange)](https://github.com/dreamnight16/anime-con-radar)

**Automatically discovers anime cons, doujin fairs, and ACG concerts across China for the next 90 days.**

Scrapes Bilibili (会员购), Damai, Showstart, Maoyan, Piaoxingqiu, Yongle, ChinaJoy, CIEFC and Nyato ticketing sources, plus Weibo posts. Each platform has its own parser, unified into a normalized event schema. The public dataset only contains sources that actually returned events in the latest run.

Screens below are the current Astro build at 1440×900 (mobile at 390×844), rendered from the committed snapshot.

<img src="./docs/screenshots/dndl4/home-1440.png" alt="ComiRadar home page with ink top bar, dark command header, statistic strip, featured event and 30-day load grid" width="880">

*Home: command header, next event and 30-day load grid on the paper surface.*

<img src="./docs/screenshots/dndl4/events-1440.png" alt="ComiRadar event ledger with category, source, phase and city filters above dated record rows" width="880">

*Ledger: filter state stays in the URL; each record expands in place and links to a stable detail page.*

<img src="./docs/screenshots/dndl4/event-1440.png" alt="ComiRadar event detail page with record facts, original excerpt and confidence" width="880">

*Detail: record facts, original excerpt and source confidence for one record.*

<img src="./docs/screenshots/dndl4/data-1440.png" alt="ComiRadar data page with field dictionary, pipeline steps, source table and sticky table of contents" width="880">

*Data: field dictionary, pipeline and known gaps with a sticky table of contents.*

<img src="./docs/screenshots/dndl4/home-390.png" alt="ComiRadar home page at 390 pixels wide: command header, statistics and featured event" width="330">

*390 px: home page with navigation collapsed into the top bar menu.*

<img src="./docs/screenshots/dndl4/events-390.png" alt="ComiRadar event ledger at 390 pixels wide with the filter panel collapsed" width="330">

*390 px: the filter panel is collapsed so records come first.*

### Data Sources

Bilibili (会员购) · Damai (大麦) · Showstart (秀动) · Maoyan (猫眼) · Piaoxingqiu (票星球) · Yongle (永乐) · ChinaJoy · CIEFC (中国国际动漫节) · Nyato · Weibo (微博)

### Deduplication Strategy

Two-layer dedup: SHA256 fingerprint for exact matches + fuzzy merge on city/date/title for near-duplicates. Merged events combine fields from multiple sources, and every scrape ends with `compact_duplicates`, which deletes the merged-away rows from SQLite and writes the combined fields back, so the exported dataset stays deduplicated across runs. Records with distinct non-empty ticket URLs are never merged, which keeps separate ticketing products such as DAY1/DAY2 tickets apart.

## Usage

```bash
pip install -r requirements.txt
python main.py scrape   # Scrape all platforms
python main.py export   # Export events.json
python main.py notify   # Push notifications (configure keys first)
python main.py run      # All three steps
```

For optional model extraction, install `pip install openai` (or `uv sync --extra llm --no-install-project`) and set `DEEPSEEK_API_KEY`. Without the SDK or key, social posts use deterministic parsing.

`export` validates every record before writing: required fields (id, source type, source name, title, category, start date), real ISO dates with the end date not before the start date, a city whenever a venue is set, and ticket URLs that belong to the declared platform. On validation failure it logs each offending record and exits with status 1 without overwriting the previous `events.json`; writes are atomic.

## Web Frontend

The Astro site in `web/` renders the dataset from `web/src/data/events.json`:

```bash
cd web
npm ci
npm run build   # static output in web/dist/
npm run dev     # local preview
```

The scheduled workflow copies the exported file to `web/src/data/events.json` and commits it; build the site from that snapshot. For a local run, copy the export there first.

### Design

The frontend uses DNDL 4.0. `web/public/vendor/dndl4/` holds the fixed layer copied unchanged from dreamnight-design (`dndl-4.0` branch, commit 44ae52b): `tokens.css`, `dndl.css`, `js/dndl.js` and `assets/` (icons, mark, favicon and the Noto Sans SC, Saira and IBM Plex Mono fonts). Page styles live in `web/src/styles/site.css`, consume only `var(--dndl-*)` tokens, and product classes are prefixed `cr-`. Surfaces are square, the default surface is paper with an ink top bar and footer, and motion only explains state. Decisions are recorded in [`docs/DNDL-DECISIONS.md`](docs/DNDL-DECISIONS.md).

## Docker

```bash
# Build and run the full pipeline
docker compose run --rm comiradar

# Run individual steps
docker compose run --rm scrape   # scrape only
docker compose run --rm export   # export only
docker compose run --rm notify   # notifications only

# Data persists in ./data/
```

## Configuration

Edit `config.py` to set notification keys:

```python
NOTIFIERS = {
    "serverchan": {"key": "your-SendKey"},
    "bark": {"url": "https://api.day.app/your-key"},
}
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `BILI_BUVID3` | Bilibili cookie `buvid3` |
| `BILI_SESSDATA` | Bilibili cookie `SESSDATA` |
| `BILI_BILI_JCT` | Bilibili cookie `bili_jct` |
| `DAMAI_M_H5_TK` | Damai cookie `m_h5_tk` |
| `DAMAI_COOKIE2` | Damai cookie `cookie2` |
| `DEEPSEEK_API_KEY` | Optional DeepSeek key for structured social-post extraction; deterministic parsing is used without it |
| `COMI_EXPORT_PATH` | Export path (optional, defaults to project directory) |

## Blog Integration

This repo is included as a git submodule in [Blog-mizuki](https://github.com/dreamnight16/Blog-mizuki). GitHub Actions runs the scraper on schedule, and results auto-sync to the [events page](https://comi.dreamnight.net.cn).

## Tech Stack

- **Scraping**: Python 3.11+ · Playwright · HTTPX
- **Storage**: SQLite
- **Scheduling**: GitHub Actions (cron)
- **Web**: Astro static site (`web/`)
- **Integration**: Git submodule → Astro blog

## Related

- [chinese-scraper-utils](https://github.com/dreamnight16/chinese-scraper-utils) — Shared utilities extracted from this project
- [Blog-mizuki](https://github.com/dreamnight16/Blog-mizuki) — Events data displayed at dreamnight.net.cn/anime-events (current)
- [myBlog](https://github.com/dreamnight16/myBlog) — Previous blog (archived)

## License

MIT

---

<div align="center">

**Language / 语言 / 言語**

[**English**](README.md) | [**简体中文**](README.zh-CN.md) | [**繁體中文**](README.zh-Hant.md) | [**日本語**](README.ja.md)

</div>