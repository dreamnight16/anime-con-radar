# ComiRadar 对象模型（DNDL 2.0）

> 归档说明：本文记录 DNDL 2.0 迁移阶段的对象模型，保留作历史依据。当前界面使用 DNDL 3.0（Precision Paper），对象映射与验收以 `docs/DNDL-DECISIONS.md`、四语 README 和 `web/public/vendor/dndl3/` 为准。

本文记录 ComiRadar Web 端在 DNDL 2.0 下实际消费的信息对象。对象先于组件：页面与组件只读取下列对象及其派生字段，不各自解释原始 JSON。依据为仓库当前 \`web/src/lib/events.ts\`、\`web/src/data/events.json\` 与 DNDL 2.0 的 LANGUAGE.md / ADOPTION.md / CROSS-PRODUCT.md。

## 1. 对象总表

| 对象 | 属性 | 关系 | 动作 | 空间 |
| --- | --- | --- | --- | --- |
| RECORD 活动记录 | id、sourceType、sourceName、title、category、city、venue、startDate、endDate、priceRange、ticketUrl、imageUrl、status、confidence、canonicalId、scrapedAt | 属于一个 SOURCE；可归入一个 GROUP；可关联 CITY、CATEGORY、DAY_LOAD | 原位展开事实、打开独立记录页、按字段筛选、跳票务外链 | 台账行、记录详情页、首页下一场 |
| GROUP 同源组 | 代表记录、copies、折叠键 | 包含一条或多条 RECORD | 展开/收起组内事实、播报条数 | 只存在于台账，不单独路由 |
| SOURCE 来源 | sourceName、sourceType、显示名、核验说明 | 拥有多条 RECORD | 按来源筛选、查看来源说明、打开源站 | 台账 meta、数据页来源表、记录详情 |
| CITY 城市 | 城市名、slug、记录数、未结束数、最近一场 | 关联多条 RECORD；可为空 | 进入城市索引、按城市筛选、打开城市页 | 城市索引网格、城市页 |
| CATEGORY 分类 | 名称、slug、英文标签、内容色、记录数 | 关联多条 RECORD | 进入分类索引、按分类筛选、打开分类页 | 首页分类索引、分类页、记录 meta |
| QUERY 筛选状态 | category、sourceType、phase、city、q | 作用于 RECORD 集合；与 URL 查询串双向对应 | chip/select/search 修改、重置、深链进入 | 台账筛选面板与 URL |
| SNAPSHOT 数据快照 | total、ongoing、upcoming、past、next30、onSale、forecast、withCity、cityCount、duplicateRecords、抓取时间 | 由全部 RECORD 聚合 | 只读，作为页面事实 | 页头统计、数据页、首页统计 |
| DAY_LOAD 日负荷 | iso、month、day、weekday、count | 统计当天在展/在演的 RECORD 数 | 只读 | 首页 30 日节拍网格 |

### 1.1 RECORD

活动记录是唯一的一等对象。原始记录来自公开票务平台与社交平台，经管道归一、去重、校验后写入 \`web/src/data/events.json\`。页面不请求实时接口，所有数字来自构建快照。

- 稳定标识：\`id\` 同时作为 \`/events/{id}/\` 静态路由。
- 时间：\`startDate\` 必填；\`endDate\` 可空，空时阶段计算按单日处理。
- 地点：\`city\` 可空；空值显示“城市待确认”，不猜测补全。\`venue\` 只作为来源原文中的场地碎片展示，不等于结构化场馆。
- 来源：\`sourceType\` 取 \`ticketing\` 或 \`social\`；\`sourceName\` 是平台标识，不是活动主办方。
- 可信度：\`confidence\` 是管道置信度，不是事实核验结论；界面同时展示来源与置信度，避免把“有记录”误读成“已核验”。
- 票务：\`ticketUrl\` 只在票务来源记录中出现；社交记录不生成购票入口。

### 1.2 GROUP

同源组按 \`sourceName | startDate | category | 折叠后的 title\` 聚合，解决同一来源同一活动被重复抓取时的展示问题。组只折叠展示，不丢弃记录；\`copies\` 大于 1 时显示“同源重复 ×N”。去重持久化在管道侧完成，组折叠是最后一道展示保护，两者不互相替代。

### 1.3 CITY / CATEGORY

城市与分类都是索引对象，不是活动本身。城市由公开文本识别，只有能识别的记录进入城市索引；分类由规则映射到六个固定值。分类颜色只用于标签、日期脊与索引，不用于正文。

### 1.4 QUERY

筛选状态是显式对象：分类、来源类型、阶段、城市、关键词。台账把状态写回 URL，刷新与分享可复现同一视图；重置是清空对象，不是隐藏控件。移动端筛选面板默认折叠，只有用户主动展开才占据首屏。

## 2. 页面与主体对象

每页只有一个主体对象，其余对象为证据、索引或动作。

| 路由 | 主体对象 | 辅助对象 | 主要动作 |
| --- | --- | --- | --- |
| \`/\` | 下一场 RECORD | SNAPSHOT、DAY_LOAD、CITY、CATEGORY | 打开记录、购票、进入台账/城市/数据页 |
| \`/events/\` | RECORD 集合 | QUERY、GROUP、SNAPSHOT | 筛选、重置、展开、打开详情 |
| \`/events/{id}/\` | 单条 RECORD | SOURCE、CATEGORY、同类 RECORD | 返回台账、购票、进入同分类 |
| \`/cities/\` | CITY 集合 | SNAPSHOT | 打开城市页 |
| \`/city/{city}/\` | 该 CITY 下的 RECORD | CITY、SNAPSHOT | 展开、打开详情 |
| \`/category/{category}/\` | 该 CATEGORY 下的 RECORD | CATEGORY、SNAPSHOT | 展开、打开详情 |
| \`/data/\` | SNAPSHOT | SOURCE、字段字典、限制说明 | 只读核对来源与边界 |

## 3. 组件消费关系

| 组件/页面 | 消费对象 | 不负责 |
| --- | --- | --- |
| \`BaseLayout.astro\` | 页面身份、SNAPSHOT 摘要 | 不解释活动字段 |
| \`EventRows.astro\` | GROUP、RECORD | 不计算阶段、不抓取、不去重 |
| 台账筛选面板 | QUERY、CATEGORY、SOURCE、CITY | 不改变记录本身 |
| 首页 30 日节拍 | DAY_LOAD | 不承诺实时库存 |
| 城市索引 | CITY | 不做地理编码、不画地图 |
| 记录详情 | RECORD、SOURCE | 不补造缺失场地/票价 |
| 数据页 | SNAPSHOT、SOURCE、字段字典 | 不执行抓取 |

## 4. Token、材质与动效映射

- SHAPE：控件使用 petal（按钮、chip、输入），内容面板使用 28px 圆角；同一屏不超过两类形状家族。没有自创圆角值。
- TYPE：Dela 用于 COMIRADAR 与记录日期数字，Maru 用于标题，Noto 用于正文，Plex Mono 用于 ID、UTC 时间与证据字段。
- COLOUR：品牌覆盖集中在 \`--sys-*\`（纸面、纸白、深墨、深 teal 主色、深 coral 次色）；分类使用 \`--sys-content-1..5\` 五个深色角色；状态有颜色，正文没有。正文对比度按 WCAG 2.1 AA 扫描通过；skip link 与控件焦点环改用品牌角色，避免 vendor 默认浅粉在纸面上低于 3:1。
- MATERIAL：实色表面、1.5px 墨边、硬偏移阴影、清晰层序；移除 DNDL 1.0 的 acrylic/blur 类，不使用渐变、玻璃、内高光。
- MOTION：记录原位 \`details\` 展开/收起，键盘焦点留在触发点；DNDL reveal 与 camera 由 \`DNDL.init()\` 统一驱动；移动端、reduced-motion 与低性能环境静态降级。
- SPACE：桌面为左侧 rail + 纸面 stage 的非对称布局；移动端 rail 变为底部导航，台账首屏优先露出记录而不是筛选面板。每页只保留一个主体，30 日节拍与统计作为证据区。

## 5. 明确不建模的内容

- **地图**：公开数据没有可靠经纬度，城市名来自文本识别。项目不引入地理编码服务，也不以城市名伪造坐标；城市页只做索引与筛选。
- **实时库存/票价**：站点是构建时快照，不请求票务接口，不显示“余票”或动态价格。
- **账号、通知、收藏**：当前没有用户系统，不建模个人状态。
- **主办方**：来源平台不等于主办方，数据中没有稳定主办方字段。
- **缺失字段的推断值**：城市、场地、票价为空时保持空值并明示，不用“附近”“待定”之类文案伪装完整。

## 6. DNDL 2.0 验收对照

| 验收项 | 证据 |
| --- | --- |
| 去掉 logo/插画仍可辨识产品 | 活动台账、日期脊、来源/置信度、数据页构成 ComiRadar 的信息骨架 |
| 控件统一边线/圆角/硬影 | \`.d-btn\`、\`.d-chip\`、\`.d-input\`、\`.d-card\` 与品牌覆盖一致 |
| 每页一个主体 | 见第 2 节页面表 |
| 点击位展开、关闭原路返回 | 台账行 \`details\` 原位展开；Escape 关闭并把焦点还给 summary |
| 键盘可到 | skip link → main；筛选 chip、select、search、行 summary、详情链接均可 Tab/Enter |
| 390px 无横向溢出 | 首页/台账/详情/空状态实测 \`scrollWidth === innerWidth\` |
| 无渐变/玻璃/模糊/内高光 | 主材质为实色纸面 + 墨边 + 硬影；旧 acrylic 已移除 |
| 无吉祥物装饰 | 无插画与装饰图，分类色只承担索引 |

## 7. 当前数据边界

当前快照 72 条记录，来源为微博与哔哩哔哩会员购；18 个可识别城市，36 条城市待确认；4 条有场地碎片，5 条有结束日期，17 条有票务链接与价格，\`canonicalId\` 全部为空。空字段在页面显式呈现，不用推断值填充。\`events.db\` 当前为空，公开 JSON 是站点唯一数据源，管道可通过 \`python main.py run\` 重建。
