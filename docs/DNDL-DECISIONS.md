# anime-con-radar · DNDL 4.0 迁移决策

本文件记录 Web 端从旧固定层迁移到 DNDL 4.0 的实现决定。固定层来源为 dreamnight-design 的 `dndl-4.0` 分支提交 `44ae52b45343494d5b753aaa8998d95a7e852852`（在 `5a03c98` 基础上仅修复 `dndl.css` 中 ink 抽屉头部关闭按钮样式），只读复制，未手改。

## 固定层

`web/public/vendor/dndl4/` 原样复制，未改数值：

| 文件 | SHA256 |
| --- | --- |
| `tokens.css` | `211673D5C41E0CCF4B546F543DA29C0EF545FFD0CB921155BA00BD0A17AC8F92` |
| `dndl.css` | `CDA01DD2A4ED6D01903EBDD8DBE315F8796F58C682C1B96A26F600B6B605042D` |
| `js/dndl.js` | `C8F1EF54DA518A1460E7A276F2950AF12F0931C38D8F42AFB0E36B30C9631072` |
| `assets/icons.svg` | `C6A77DF5D0B39CB6FB1B8E24C5A587D76E7739EDA8D99EEACB05C2939380B96B` |
| `assets/mark.svg` | `81618F582BB6B98E4CD802165E7B9FC94C03370322F2F91BC2694F05E08AD8D7` |

字体在 `web/public/vendor/dndl4/assets/fonts/`：Noto Sans SC（`noto-sans-sc-sub.woff2`）、Saira（`saira-var.ttf`）、IBM Plex Mono（`plex-mono.woff2`），另含 `Saira-OFL.txt`。`favicon.svg` 与 `mark.svg` 一并复制。旧固定层目录已删除，业务代码中无旧前缀、旧 Token 或旧字体引用。

固定层只加载一次 `/vendor/dndl4/js/dndl.js`（defer，自初始化），页面不写第二份运行时。

## 结构与信息架构

路由与 URL 保持不变，仍为 7 类页面：`/`、`/events/`、`/events/{id}/`、`/category/{category}/`、`/cities/`、`/city/{city}/`、`/data/`。

`web/src/layouts/BaseLayout.astro` 重写为 DNDL 4.0 外壳：`dndl-topbar[data-surface="ink"]` 顶栏（内联品牌标志、四项导航、快照标注、移动端抽屉触发按钮）、`dialog.dndl-drawer#mobile-menu` 移动端导航、`.dndl-skip-link` 跳过链接、`.dndl-footer[data-surface="ink"]` 三栏页脚与底栏。脚本保留两项行为：跳过链接把焦点移到 `#main`；Esc 关闭当前展开的 `details[data-expand]` 并把焦点归还到其 `summary`。旧外壳（侧栏、顶栏、主题切换按钮）已删除。

各页面按内容类型选择构图，不套同一张模板：

- 首页：`data-surface="ink"` 深色指令头部（标题、摘要、两个入口、快照时间）+ 4 项统计条 + 近期活动与 30 日负荷并排 + 阶段入口、类型条、城市索引、来源与可信度说明。
- 活动台账：纸面页头 + 指标；`details[data-filter-panel]` 筛选面板（类型、来源、阶段、城市、搜索、计数与重置），结果按进行中 / 即将开始 / 已结束（归档折叠）分组，再按月份分节，记录用 `EventRows` 渲染。筛选脚本与 URL 参数 `cat` / `source` / `phase` / `city` / `q` 保持原逻辑，仅替换选择器与空状态结构。
- 活动详情：文档式页头（分类与阶段、标题、摘录、指标标签、日期块），正文为记录事实、来源与原文、下一步与同类活动，右侧为记录 ID 与字段。
- 类型页 / 城市页：页头指标 + 未结束活动分节 + 已结束归档折叠，沿用原有月份分组与统计规则。
- 城市索引：索引页头指标 + 城市卡片网格（数量、未结束场次、最近一场、占比条）+ 未解析城市说明。
- 数据说明：档案式页头指标 + 长文分节（数据基础、字段字典、处理流程、当前来源、边界与缺口）+ 右侧吸顶目录 `dndl-doc-nav[data-dndl-doc-nav]` 与快照面板，表格包在 `.dndl-table-wrap` 内。

## 令牌与样式

`web/src/styles/site.css` 全部重写为仅消费 `var(--dndl-*)` 语义令牌与自有 `cr-` 前缀布局类：页面 CSS 无十六进制 / rgb / hsl 颜色、无 `!important`、无渐变、无模糊或阴影、无圆角，间距取自 `--dndl-space-*`，控件高度取自固定层按钮与表单组件。响应式断点 900px 与 639px，`prefers-reduced-motion` 下关闭过渡与动画。状态同时用文字与色块表达，图标全部来自 `assets/icons.svg` 符号，装饰性英文与箭头字符已移除。

`web/src/lib/events.ts` 仅把 `CATEGORY_META.color` 从旧 Token 改为语义 Token，其余逻辑与导出不变：

| 分类 | 颜色令牌 |
| --- | --- |
| 漫展 | `--dndl-accent` |
| 同人展 | `--dndl-link` |
| 演唱会 | `--dndl-primary` |
| 音乐会 | `--dndl-info` |
| 展览 | `--dndl-yellow` |
| 其他 | `--dndl-ink-subtle` |

`categoryColor` 的兜底值同样改为 `--dndl-ink-subtle`。

## 未改动

业务逻辑、数据文件 `web/src/data/events.json`、抓取与导出管线、Python 测试、URL 结构与筛选参数均未改动。旧设计说明文档与旧截图已删除，旧固定层目录已移除；Git 历史未重写，仅本地提交，不推送。

## 验收

- 构建：源文件在 `C:\dev\m-astro-build\anime` 做逐文件哈希比对，`src/` 与 `public/` 与仓库一致（0 差异）；`npm ci` 后执行 `npm run build`，退出码 0，生成 124 页（Astro 7.3.7，`Complete!`）。固定层更新到 44ae52b 后重新构建，退出码 0，仍为 124 页。
- 真实浏览器：本地静态服务（4411 端口）访问构建产物，`F:/dev/tools/shot.mjs` 在 1440×900 与 390×844 下逐页取证。共 9 张：`home-1440`、`events-1440`、`event-1440`、`data-1440`、`cities-1440`、`category-1440`、`home-390`、`events-390`、`event-390`（图片均在 `docs/screenshots/dndl4/`）。每页 `document.documentElement.scrollWidth` 等于视口宽度、无横向溢出，Noto Sans SC / Saira / IBM Plex Mono 三个字体均为 loaded，404 与 console error 均为 0，超宽元素列表为空。已逐张打开检查构图、裁切、字重与移动端折叠。
- 交互与无障碍：移动端抽屉可打开，关闭按钮在 ink 抽屉头部透明可见（固定层 44ae52b 修复，本仓库未写覆盖样式）；筛选面板在 390 宽默认折叠，`details[data-filter-panel]` 的展开与筛选脚本保留。
- 静态审计：`node F:/dev/tools/audit-dndl4.mjs F:/dev/repos/anime-con-radar` 退出码 0，error 0、warning 0；旧前缀、旧固定层目录与旧设计文档引用的手工检索结果均为 0。
- 脚本回归：`node scripts/check-phase-note.mjs`（在 `web/` 下执行）退出码 0，输出 `phaseNote regression OK: 85 records, one phase label each`。
- 未验证项：本仓库 Python 管线与测试未改动，未在本次迁移中重跑；F: 盘本地 `node_modules` 安装受环境限制，构建在字节一致的 C: 镜像目录执行。
