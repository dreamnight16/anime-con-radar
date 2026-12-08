# anime-con-radar · DNDL 3.0 迁移决策

本文件记录从 DNDL 2.0 迁到 DNDL 3.0（Precision Paper）时，偏离固定层或需要解释的实现决定。固定层来源为 dreamnight-design 的 `dndl-3.0.0-rc.1`（commit 2af9962，其后 dndl.css 仅修复按钮焦点覆盖）。

## 固定层

`web/public/vendor/dndl3/` 原样复制，未手改：

| 文件 | SHA256 |
| --- | --- |
| `tokens.css` | `4EF3408F9D963FAD079021F6390D08DB88DDE42802431A79C843B1D48679C087` |
| `dndl.css` | `0313E4BCD9BFA0AACF10AB3C6A98B552AA882D76197F404E6A707D3C534DEA70` |
| `js/dndl.js` | `8005C6BC55CF3697045D6C6D3EBCF8331351B33C98412F987BC7B9C6D48C76A6` |

字体在 `web/public/vendor/dndl3/assets/fonts/`（Noto Serif SC、Noto Sans SC、Oswald、IBM Plex Mono 子集）。旧 `web/public/vendor/dndl/`（LICENSE、VERSION、tokens.json、dndl.css、dndl.js）与 `web/public/vendor/assets/fonts/`（DelaGothicOne、MPLUSRounded1c、NotoSansJP/SC、ZenMaruGothic、mono）全部删除，页面无旧 token 或旧字体引用。

## D-01 外壳

`web/src/layouts/BaseLayout.astro` 使用 DNDL 3.0 的 `d3-app` / `d3-rail` / `d3-frame` / `d3-topbar` / `d3-page` 结构，导航四项保持原有信息架构（总览 / 活动台账 / 城市 / 数据说明）。产品布局类统一加 `cr-` 前缀，写在 `web/src/styles/site.css`，只消费 `var(--d3-*)`，无十六进制色值、渐变、模糊或装饰阴影。

顶栏副标题与导航文字没有使用固定层的 9px 标签类（审计会把 9px 判为 tiny），改用自有 `.cr-brand-sub` 与 `.cr-nav-label`（10px，等宽/无衬线角色）。

## D-02 数据没有经纬度，因此不做地图

抓取结果只有城市与场地文本，没有可靠的经纬度。数据说明页保留原文“没有可靠经纬度，所以不画地图”。城市视图用城市聚合索引（地点 + 数量 + 下一场），不放置任何虚构点位或装饰地图。

## D-03 行宽（审计 lineLength）

首轮 1440 审计仅剩 lineLength 违规：事件摘要 `li.cr-event` 每行 61–92 字、引用块 71 字、城市说明 99 字、详情说明 64 字，均超过 CJK 60 字上限。在 `site.css` 末尾加了测度约束，不改数据与结构：

```css
.cr-event__sum { max-width: 60em; }
.cr-note { max-width: 54em; }
blockquote.cr-event__original p { max-width: 54em; }
.cr-detail__block p { max-width: 54em; }
```

修复后 1440 与 390、paper 与 terminal 全部通过（见验收）。为快速验证，先在 `dist/_astro/*.css` 末尾追加规则跑单路由审计，确认后再回写源码并完整重建。

## D-04 分类色 token

`web/src/lib/events.ts` 的 `CATEGORY_META.color` 原先返回 `var(--sys-content-*)`（2.0 token，3.0 未定义）。页面已不使用 `categoryColor`，但为避免死引用，改为语义 token：漫展/同人展/演唱会/音乐会/展览分别用 `--d3-accent-1`…`--d3-accent-5`，其他用 `--d3-ink-3`。仅颜色映射，无数据或逻辑变更。

## D-05 构建

本机 DSH 沙箱禁止 esbuild JS API 的命名管道子进程，构建使用 `F:\dev\audit\dndl3-migration\esbuild-bridge`（只改 `web/node_modules/esbuild/lib/main.js`，源码零改动，构建后 restore）。构建命令与日志：

```
cd web
$env:ESBUILD_BRIDGE_ROOT='F:\dev\repos\anime-con-radar\web'
node node_modules/astro/bin/astro.mjs build
```

结果：120 page(s) built、`[build] Complete!`、EXIT=0；构建日志 `F:\dev\audit\dndl3-migration\logs\anime-build1.log`。桥接工具不提交进仓库。

## 验收

- 构建：`node node_modules/astro/bin/astro.mjs build`，120 页，EXIT 0，dist 128 文件。
- 测试：`python -m pytest -q`，153 passed（`F:\dev\audit\dndl3-migration\logs\anime-pytest.log`）。
- 审计：1440 与 390、paper 与 terminal 共 28 条结果，tiny / contrast / radius / tap / overflowX / gradient / backdrop / controls / errors 全 0，`pass=true`（`anime-audit-1440b.json`、`anime-audit-390b.json`）；截图在 `F:\dev\audit\dndl3-migration\shots\anime-1440b`、`anime-390b`。
- 焦点：`focus-buttons.mjs` 在主题按钮与“重置”按钮上得到 `outline: 2px solid rgb(10, 98, 102)`，pass=true；截图 `F:\dev\audit\dndl3-shots\anime-*-focus-*.png`。
- README 截图：`docs/readme/{home,ledger,detail,mobile,empty}.png` 全部重拍（1440×900 / 390×844，reduced-motion，无旧数据拼贴）。

## 未改

业务逻辑、抓取与去重、数据文件、URL 结构、筛选参数（`cat` / `source` / `phase` / `city` / `q`）与测试断言均未改动。Git 历史未重写，仅本地提交，不 push。
