**语言 / Language:** [English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-Hant.md) | [日本語](README.ja.md)

# ComiRadar

[![CI](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Status](https://img.shields.io/badge/status-beta-orange)](https://github.com/dreamnight16/anime-con-radar)

**自动发现未来 90 天内全国漫展、同人展、二次元演唱会等演出信息。**

抓取 B站会员购、大麦、秀动、猫眼、票星球、永乐、ChinaJoy、CIEFC、Nyato 等票务来源及微博帖子，统一规范化输出。公开数据集只包含最近一次实际返回活动的来源。

以下截图来自当前 Astro 构建，桌面为 1440×900，移动端为 390×844，数据来自已提交快照。

<img src="./docs/screenshots/dndl4/home-1440.png" alt="ComiRadar 首页：墨色顶栏、深色指令头部、统计条、近期活动与 30 天负荷网格" width="880">

*首页：指令头部、下一场活动与 30 天负荷，纸面表面。*

<img src="./docs/screenshots/dndl4/events-1440.png" alt="ComiRadar 活动台账：类型、来源、阶段与城市筛选，下方为按日期排列的记录" width="880">

*台账：筛选状态写回 URL；记录原位展开，并可进入稳定详情页。*

<img src="./docs/screenshots/dndl4/event-1440.png" alt="ComiRadar 活动详情：记录事实、原始摘录与来源置信度" width="880">

*详情：单条记录的字段事实、原始摘录与来源置信度。*

<img src="./docs/screenshots/dndl4/data-1440.png" alt="ComiRadar 数据说明：字段字典、处理流程、来源表与吸顶目录" width="880">

*数据说明：字段字典、处理流程与已知缺口，右侧为吸顶目录。*

<img src="./docs/screenshots/dndl4/home-390.png" alt="ComiRadar 首页在 390 像素宽度下：指令头部、统计与近期活动" width="330">

*390 像素：首页，导航收纳进顶栏菜单。*

<img src="./docs/screenshots/dndl4/events-390.png" alt="ComiRadar 活动台账在 390 像素宽度下，筛选面板默认折叠" width="330">

*390 像素：筛选面板默认折叠，记录优先出现。*

### 数据来源

Bilibili (会员购) · Damai (大麦) · Showstart (秀动) · Maoyan (猫眼) · Piaoxingqiu (票星球) · Yongle (永乐) · ChinaJoy · CIEFC (中国国际动漫节) · Nyato · Weibo (微博)

### 去重策略

两层去重：SHA256 指纹精确匹配 + 城市/日期/标题模糊合并，合并缺失字段。每次抓取结束都会执行 `compact_duplicates`，把被合并掉的记录从 SQLite 删除并回写合并字段，因此跨轮次导出仍保持去重；票务链接不同且都非空的记录不会合并，DAY1/DAY2 等独立场次得以保留。

## 使用

```bash
pip install -r requirements.txt
python main.py scrape   # 抓取所有平台
python main.py export   # 导出 events.json
python main.py notify   # 推送通知（需配置密钥）
python main.py run      # 一键三连
```

需要可选的模型提取时，执行 `pip install openai`（或 `uv sync --extra llm --no-install-project`）并设置 `DEEPSEEK_API_KEY`。没有 SDK 或密钥时，社交帖文使用确定性解析。

`export` 写出前会校验每条记录：必填字段（id、来源类型、来源名称、标题、分类、开始日期）、真实 ISO 日期且结束日期不早于开始日期、填写场馆时必须填写城市、票务链接必须属于声明的平台。校验失败时会逐条记录错误，并以退出码 1 结束且不覆盖旧 `events.json`；写入是原子的。

## Web 前端

`web/` 是渲染活动数据的 Astro 站点，数据来自 `web/src/data/events.json`：

```bash
cd web
npm ci
npm run build   # 静态产物在 web/dist/
npm run dev     # 本地预览
```

定时工作流会把导出的文件复制到 `web/src/data/events.json` 并提交；构建由该快照自行执行。本地运行时请先手动复制。

### 设计

前端采用 DNDL 4.0。`web/public/vendor/dndl4/` 存放从 dreamnight-design（`dndl-4.0` 分支，提交 5a03c98）原样复制的固定层：`tokens.css`、`dndl.css`、`js/dndl.js` 与 `assets/`（图标、标志、favicon 及 Noto Sans SC、Saira、IBM Plex Mono 字体）。页面样式在 `web/src/styles/site.css`，只消费 `var(--dndl-*)` 语义令牌，产品类统一 `cr-` 前缀。界面为直角，默认纸面表面配墨色顶栏与页脚，动效只解释状态。实现决策记录在 [`docs/DNDL-DECISIONS.md`](docs/DNDL-DECISIONS.md)。

## Docker

```bash
# 构建并运行完整管线
docker compose run --rm comiradar

# 单独运行各步骤
docker compose run --rm scrape   # 仅抓取
docker compose run --rm export   # 仅导出
docker compose run --rm notify   # 仅通知

# 数据持久化于 ./data/
```

## 配置

编辑 `config.py` 设置通知密钥：

```python
NOTIFIERS = {
    "serverchan": {"key": "your-SendKey"},
    "bark": {"url": "https://api.day.app/your-key"},
}
```

## 环境变量

| 变量名 | 说明 |
|--------|------|
| `BILI_BUVID3` | B站 cookies 中的 `buvid3` |
| `BILI_SESSDATA` | B站 cookies 中的 `SESSDATA` |
| `BILI_BILI_JCT` | B站 cookies 中的 `bili_jct` |
| `DAMAI_M_H5_TK` | 大麦 cookies 中的 `m_h5_tk` |
| `DAMAI_COOKIE2` | 大麦 cookies 中的 `cookie2` |
| `DEEPSEEK_API_KEY` | 可选的 DeepSeek 密钥，用于结构化社交内容提取；未设置时使用确定性解析 |
| `COMI_EXPORT_PATH` | 导出路径（可选，默认输出到项目目录） |

## 与博客集成

本仓库通过 git submodule 引入 [Blog-mizuki](https://github.com/dreamnight16/Blog-mizuki)，由 GitHub Actions 定时运行，数据自动更新到 [演出页面](https://comi.dreamnight.net.cn)。

## 技术栈

- **抓取**: Python 3.11+ · Playwright · HTTPX
- **存储**: SQLite
- **调度**: GitHub Actions (cron)
- **前端**: Astro 静态站点（`web/`）
- **集成**: Git submodule → Astro 博客

## 相关项目

- [chinese-scraper-utils](https://github.com/dreamnight16/chinese-scraper-utils) — 从本项目抽离的通用工具库
- [Blog-mizuki](https://github.com/dreamnight16/Blog-mizuki) — 演出数据展示在 dreamnight.net.cn/anime-events（当前）
- [myBlog](https://github.com/dreamnight16/myBlog) — 旧博客（已归档）

## 许可证

MIT

---

<div align="center">

**Language / 语言 / 言語**

[**English**](README.md) | [**简体中文**](README.zh-CN.md) | [**繁體中文**](README.zh-Hant.md) | [**日本語**](README.ja.md)

</div>