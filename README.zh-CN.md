**语言：** [English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-Hant.md) | [日本語](README.ja.md)

# ComiRadar

[![CI](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Status](https://img.shields.io/badge/status-beta-orange)](https://github.com/dreamnight16/anime-con-radar)

ComiRadar 从票务页面与微博搜索结果采集中国的漫展、同人展及相关 ACG 活动，统一为标准字段，去除重复记录，并导出静态 JSON 数据集供 Astro 站点使用。

公共站点：<https://comi.dreamnight.net.cn>（2026-12-20 返回 HTTP 200）。

<img src="./docs/screenshots/dndl4/home-1440.png" alt="ComiRadar 首页 1440×900：顶栏、统计数据、近期活动与 30 天负载网格" width="880">

*1440×900 首页，使用已提交的快照渲染（DNDL 4.0 构建）。*

## 当前数据快照

仓库中的 `web/src/data/events.json` 来自 2026-12-19 的抓取（UTC 07:23–07:26）：

- 共 85 条：Bilibili 35 条，微博 50 条。
- 50 条状态为“预告”、置信度 0.3（全部为微博）；35 条带票务链接（全部为 Bilibili）；25 条没有城市（全部为微博）。
- 快照是某一时刻的输出，以下计数只描述该次运行，不代表对来源覆盖范围的保证。

## 数据来源

共注册 10 个适配器：9 个票务来源和微博。

| 来源 | 适配器 | 采集方式 | 凭证 | 快照记录数 |
| --- | --- | --- | --- | --- |
| Bilibili 会员购 | `scrapers/ticketing/bilibili.py` → `_bilibili_worker.py` | HTTP JSON API（项目类型 1–4，每类最多 10 页；前 10 条补全详情） | Cookie 可选（`BILI_BUVID3`、`BILI_SESSDATA`、`BILI_BILI_JCT`） | 35 |
| 微博 | `scrapers/social/weibo.py` → `_playwright_worker.py weibo` | Playwright 移动端搜索 8 个关键词；可选 DeepSeek 结构化抽取，否则使用确定性规则 | 无；`DEEPSEEK_API_KEY` 与 `openai` 可选 | 50 |
| 大麦 | `scrapers/ticketing/damai.py` | 签名 mtop API，5 个关键词 × 最多 5 页 | 需要 `DAMAI_APP_KEY`、`DAMAI_COOKIE2`、`DAMAI_M_H5_TK` | 0 |
| 秀动 | `scrapers/ticketing/showstart.py` | HTTP 搜索 API，关键词“漫展”，最多 9 页 | 无 | 0 |
| 猫眼 | `scrapers/ticketing/maoyan.py` | HTTP 列表接口，最多 5 页 | 无 | 0 |
| 票星球 | `scrapers/ticketing/piaoxingqiu.py` | 搜索 HTML，3 个关键词 | 无 | 0 |
| 永乐 | `scrapers/ticketing/yongle.py` | 搜索 HTML，关键词“漫展”，最多 5 页 | 无 | 0 |
| ChinaJoy | `scrapers/chinajoy.py` → `_playwright_worker.py chinajoy` | Playwright 提取 chinajoy.net 文本 | 无 | 0 |
| CIEFC | `scrapers/ciefc.py` → `_ciefc_worker.py` | Playwright 提取 ciefc.com 文本 | 无 | 0 |
| Nyato | `scrapers/nyato.py` → `_playwright_worker.py nyato` | Playwright 解析 nyato.com 卡片 | 无 | 0 |

所有适配器默认都会运行，除非因连续失败进入 24 小时冷却。除 Bilibili 与微博外，其余适配器在最近一次快照中均未返回记录；仓库无法证明这些来源当前可用或选择器有效。已知适配器缺陷（例如猫眼字段映射、票星球/永乐缺少日期）见 [docs/architecture.md](docs/architecture.md#6-known-limitations)。

## 数据管线与去重

流程为：采集 → 标准化/抽取 → 写入 SQLite → 去重并压缩数据库 → 校验导出 → Astro 前端。模块、函数、定时任务、校验规则与限制见 [docs/architecture.md](docs/architecture.md)。

去重在 `pipeline/dedup.py` 中分两步：

1. 对“标准化标题 | 城市 | 开始日期”计算 SHA-256 指纹并取前 16 位十六进制字符；标题标准化会转小写、去标点，并展开 `cp` → `comicup` 等别名。
2. 满足以下条件时模糊合并：城市非空且相同；标题相同或相似（标准化后相同、前 4 个字符相同，或一方包含另一方）；日期相差不超过 3 天；且两条记录不同时拥有非空且不同的票务链接。

合并会补全空字段并合并 `source_name`。抓取结束后 `compact_duplicates` 将合并结果写回并删除 SQLite 中的被合并行。`python scripts/dedupe_events_json.py` 对已提交快照应用同一套规则（`--dry-run` 输出 `85 -> 85, would remove 0`）。

`tests/test_dedup.py` 中的测试夹具覆盖了边界情况：`武汉·BanGDream 同人ONLY 3RD`（2026-12-19，票务链接 `…id=1`）与 `… DAY2`（2026-12-20，票务链接 `…id=2`）保持分开；Bilibili 与微博的同名活动在微博没有票务链接时合并；`CP2026 同人展` 与 `CP2026 漫展` 相差 3 天时合并，相差 9 天时不合并。

## 导出

`python main.py export` 写入 `events.json`（或 `COMI_EXPORT_PATH`）。任何记录写入前都必须通过校验：必填字段、合法的 ISO 日期且 `end_date >= start_date`、填写场馆时必须有城市、http(s) 票务链接且域名属于来源白名单、ISO 格式的 `scraped_at`、置信度在 [0, 1] 内。状态为“已结束”或截止日（有 `end_date` 用 `end_date`，否则 `start_date + 7 天`）早于今天的记录会被丢弃。实现中没有 90 天未来窗口限制。失败时会记录所有问题，保持已有文件不变并以退出码 1 结束；写入是原子的。输出字段列表见 [docs/architecture.md](docs/architecture.md#4-export-and-validation)。

## 安装与使用

需要 Python 3.11+。

```bash
pip install -r requirements.txt
python -m playwright install chromium

python main.py scrape            # 全部来源（等同于 scrape all）
python main.py scrape ticketing  # 仅票务适配器
python main.py scrape social     # 仅微博
python main.py export            # 校验并写入 events.json
python main.py notify            # 推送最多 5 条近期在售/即将开票活动
python main.py run               # 抓取、导出、通知
python main.py stats             # 各来源状态
```

可选：对社交帖子做结构化抽取需 `pip install openai`（或 `uv sync --extra llm --no-install-project`）并设置 `DEEPSEEK_API_KEY`。缺少密钥或 SDK 时按确定性规则解析。

开发与测试（CI 使用 uv）：

```bash
uv sync --locked --extra dev --no-install-project
uv run pytest tests/ -q
python scripts/dedupe_events_json.py --dry-run
```

单元测试使用测试夹具，不访问真实来源网站。

## Web 前端

`web/` 中的 Astro 站点读取 `web/src/data/events.json`：

```bash
cd web
npm ci
npm run build   # 静态输出到 web/dist/
npm run dev     # 本地预览
```

定时工作流会把导出的 `events.json` 复制到 `web/src/data/events.json` 并提交。本地构建前需手动复制。本仓库不包含部署配置；公共站点已核实可访问：<https://comi.dreamnight.net.cn>。

## 定时任务与 CI

- `.github/workflows/schedule.yml` 每天 UTC 02:00 运行，也支持手动触发：安装依赖与 Chromium，执行 `python main.py run`，提交 `web/src/data/events.json`，并将 `events.json`、`events.db`、`comiradar.log` 作为 7 天产物上传。
- `.github/workflows/ci.yml` 在推送到 `main` 或针对 `main` 的 PR 上运行 ruff、mypy、bandit、pip-audit，并在 Python 3.11、3.12、3.13 上运行覆盖率阈值 70% 的 pytest。

## 设计

前端遵循 DNDL 4.0。`web/public/vendor/dndl4/` 存放从 `dreamnight-design` 的 `dndl-4.0` 分支提交 `44ae52b` 复制的固定层（`tokens.css`、`dndl.css`、`js/dndl.js`、`assets/`）。页面样式在 `web/src/styles/site.css`，只使用 `var(--dndl-*)` 令牌；产品类名使用 `cr-` 前缀。实现决策记录在 [docs/DNDL-DECISIONS.md](docs/DNDL-DECISIONS.md)。

### 截图

<img src="./docs/screenshots/dndl4/events-1440.png" alt="ComiRadar 活动列表页 1440×900：筛选条件与按日期排列的活动行" width="880">

*活动列表页：筛选条件保存在 URL 中，行可原地展开。*

<img src="./docs/screenshots/dndl4/event-1440.png" alt="ComiRadar 活动详情页：记录字段、来源摘录与置信度" width="880">

*活动详情页：记录字段、来源摘录与来源置信度。*

<img src="./docs/screenshots/dndl4/data-1440.png" alt="ComiRadar 数据说明页：字段字典、处理流程、来源表与目录" width="880">

*数据说明页：字段字典、处理流程与来源表。*

<img src="./docs/screenshots/dndl4/home-390.png" alt="ComiRadar 首页 390 像素宽度" width="330">

*390 像素宽度首页；导航收进顶栏菜单。*

<img src="./docs/screenshots/dndl4/events-390.png" alt="ComiRadar 活动列表页 390 像素宽度，筛选面板折叠" width="330">

*390 像素宽度活动列表页；筛选面板折叠，活动记录优先显示。*

## Docker

```bash
docker compose run --rm comiradar   # 完整流程（抓取、导出、通知）
docker compose run --rm scrape      # 仅抓取（profile: manual）
docker compose run --rm export      # 仅导出（profile: manual）
docker compose run --rm notify      # 仅通知（profile: manual）
```

镜像由 `Dockerfile` 构建（Python 3.12 + Chromium），入口为 `python main.py`。Compose 将 `./.env` 只读挂载到 `/app/.env`，将 `./data` 挂载到 `/app/data`。只有导出文件（`/app/data/events.json`）写入挂载的数据目录；SQLite 数据库（`/app/events.db`）与 `health.json`（`/app/health.json`）在容器被替换后不会保留。

## 配置与环境变量

`config.py` 读取环境变量并加载仓库根目录的 `.env`。通知密钥通过环境变量配置，不写在 `config.py` 中。

| 变量 | 用途 |
| --- | --- |
| `BILI_BUVID3`、`BILI_SESSDATA`、`BILI_BILI_JCT` | 可选的 Bilibili Cookie，部分接口可能需要 |
| `DAMAI_COOKIE2`、`DAMAI_M_H5_TK` | 大麦 Cookie |
| `DAMAI_APP_KEY` | 大麦 mtop 应用密钥；缺失时大麦适配器会失败 |
| `DEEPSEEK_API_KEY` | 可选的 DeepSeek 密钥，用于社交帖结构化抽取；未设置时使用确定性解析 |
| `SERVERCHAN_KEY` | 可选的 ServerChan SendKey，用于 `notify` |
| `BARK_URL` | 可选的 Bark 基础地址，用于 `notify` |
| `COMI_EXPORT_PATH` | 导出路径；默认为仓库根目录的 `events.json` |

启动时 `validate_config()` 会对缺少 DeepSeek 密钥、Bilibili Cookie、大麦应用密钥和通知配置输出警告。

## 已知限制

- 最近一次快照只包含 Bilibili 与微博的记录；其余 8 个适配器该次没有返回记录，其线上行为未经验证。
- 微博抽取基于启发式规则：50 条微博记录中 25 条没有城市，全部状态为“预告”、置信度 0.3，卡片文本截断到 500 字符。
- `notify` 每次调用都会推送最多 5 条近期在售/即将开票活动，不记录已发送内容。
- 适配器缺陷见 [docs/architecture.md](docs/architecture.md#6-known-limitations)。

## 相关项目

- [chinese-scraper-utils](https://github.com/dreamnight16/chinese-scraper-utils) — `requirements.txt` 中锁定的共享抓取与标准化工具
- [dreamnight-design](https://github.com/dreamnight16/dreamnight-design) — DNDL 4.0 固定层
- [ComiRadar 公共站点](https://comi.dreamnight.net.cn)

## 许可证

[MIT](LICENSE)
