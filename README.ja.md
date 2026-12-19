**言語：** [English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-Hant.md) | [日本語](README.ja.md)

# ComiRadar

[![CI](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Status](https://img.shields.io/badge/status-beta-orange)](https://github.com/dreamnight16/anime-con-radar)

ComiRadar は中国の漫展・同人誌即売会・関連する ACG イベントをチケットページと Weibo の検索結果から収集し、共通スキーマに正規化して重複を除去し、Astro サイト向けの静的 JSON データセットとしてエクスポートします。

公開サイト：<https://comi.dreamnight.net.cn>（2026-12-20 時点で HTTP 200）。

<img src="./docs/screenshots/dndl4/home-1440.png" alt="ComiRadar ホームページ 1440×900：トップバー、統計、直近のイベント、30 日間の負荷グリッド" width="880">

*1440×900 のホームページ。コミット済みスナップショットを DNDL 4.0 ビルドで描画したもの。*

## 現在のデータスナップショット

リポジトリの `web/src/data/events.json` は 2026-12-19 のスクレイピング（UTC 07:23–07:26）で生成されました。

- 全 85 件：Bilibili 35 件、Weibo 50 件。
- 50 件はステータスが「预告」、信頼度 0.3（すべて Weibo）。35 件にチケット URL があり（すべて Bilibili）、25 件は都市が空です（すべて Weibo）。
- スナップショットはある時点の出力であり、以下の件数はその実行時点の値で、収集範囲を保証するものではありません。

## データソース

10 個のアダプターが登録されています：9 個のチケット系ソースと Weibo です。

| ソース | アダプター | 収集方法 | 認証情報 | スナップショット件数 |
| --- | --- | --- | --- | --- |
| Bilibili 会员购 | `scrapers/ticketing/bilibili.py` → `_bilibili_worker.py` | HTTP JSON API（プロジェクト種別 1–4、各最大 10 ページ、先頭 10 件は詳細を取得） | Cookie 任意（`BILI_BUVID3`、`BILI_SESSDATA`、`BILI_BILI_JCT`） | 35 |
| Weibo | `scrapers/social/weibo.py` → `_playwright_worker.py weibo` | Playwright でモバイル検索を 8 キーワード実行。DeepSeek による構造化抽出は任意、それ以外は決定論的ルール | なし。`DEEPSEEK_API_KEY` と `openai` は任意 | 50 |
| 大麦 | `scrapers/ticketing/damai.py` | 署名付き mtop API、5 キーワード × 最大 5 ページ | `DAMAI_APP_KEY`、`DAMAI_COOKIE2`、`DAMAI_M_H5_TK` が必要 | 0 |
| 秀动 | `scrapers/ticketing/showstart.py` | HTTP 検索 API、キーワード「漫展」、最大 9 ページ | なし | 0 |
| 猫眼 | `scrapers/ticketing/maoyan.py` | HTTP 一覧エンドポイント、最大 5 ページ | なし | 0 |
| 票星球 | `scrapers/ticketing/piaoxingqiu.py` | 検索 HTML、3 キーワード | なし | 0 |
| 永乐 | `scrapers/ticketing/yongle.py` | 検索 HTML、キーワード「漫展」、最大 5 ページ | なし | 0 |
| ChinaJoy | `scrapers/chinajoy.py` → `_playwright_worker.py chinajoy` | Playwright で chinajoy.net のテキストを抽出 | なし | 0 |
| CIEFC | `scrapers/ciefc.py` → `_ciefc_worker.py` | Playwright で ciefc.com のテキストを抽出 | なし | 0 |
| Nyato | `scrapers/nyato.py` → `_playwright_worker.py nyato` | Playwright で nyato.com のカードを解析 | なし | 0 |

すべてのアダプターは、連続失敗による 24 時間のクールダウンに入っていない限り既定で実行されます。直近のスナップショットで記録を返したのは Bilibili と Weibo のみで、他のソースの稼働状況やセレクターの有効性はこのリポジトリでは検証されていません。既知の不具合（猫眼のフィールド対応、票星球・永乐の日付欠落など）は [docs/architecture.md](docs/architecture.md#6-known-limitations) を参照してください。

## データパイプラインと重複排除

処理の流れは、収集 → 正規化・抽出 → SQLite への書き込み → 重複排除とデータベース圧縮 → エクスポート検証 → Astro フロントエンドです。モジュール、関数、スケジュール、検証ルール、制限は [docs/architecture.md](docs/architecture.md) に記載しています。

重複排除は `pipeline/dedup.py` で 2 段階に行います。

1. 「正規化タイトル | 都市 | 開始日」の SHA-256 フィンガープリント先頭 16 桁（16 進数）を計算します。タイトルは小文字化、句読点除去、`cp` → `comicup` などの別名展開を行います。
2. 次の条件をすべて満たす場合にファジー統合します：都市が空でなく一致する、タイトルが同一または類似（正規化後に同一、先頭 4 文字が同一、または一方が他方を含む）、日付差が 3 日以内、さらに両方に空でない異なるチケット URL が存在しないこと。

統合時は空のフィールドを補完し、`source_name` を結合します。スクレイピング後に `compact_duplicates` が統合結果を書き戻し、SQLite から不要になった行を削除します。`python scripts/dedupe_events_json.py` はコミット済みスナップショットに同じルールを適用します（`--dry-run` の出力は `85 -> 85, would remove 0`）。

`tests/test_dedup.py` のテストフィクスチャは境界条件を扱っています：`武汉·BanGDream 同人ONLY 3RD`（2026-12-19、チケット URL `…id=1`）と `… DAY2`（2026-12-20、チケット URL `…id=2`）は統合されません。Bilibili と Weibo の同名イベントは、Weibo 側にチケット URL がなければ統合されます。`CP2026 同人展` と `CP2026 漫展` は 3 日差なら統合され、9 日差なら統合されません。

## エクスポート

`python main.py export` は `events.json`（または `COMI_EXPORT_PATH`）を書き込みます。書き込み前にすべてのレコードが検証されます：必須フィールド、実在する ISO 日付と `end_date >= start_date`、会場を設定する場合は都市が必須、http(s) のチケット URL とソース別ホスト許可リスト、ISO 形式の `scraped_at`、[0, 1] 内の信頼度。ステータスが「已结束」のレコード、または締切日（`end_date` があればそれ、なければ `start_date + 7 日`）が今日より前のレコードは除外されます。90 日先までのウィンドウ制限は実装されていません。検証に失敗した場合はすべての問題をログに記録し、既存のファイルを変更せず終了コード 1 で終了します。書き込みはアトミックです。出力フィールド一覧は [docs/architecture.md](docs/architecture.md#4-export-and-validation) にあります。

## インストールと使い方

Python 3.11 以上が必要です。

```bash
pip install -r requirements.txt
python -m playwright install chromium

python main.py scrape            # すべてのソース（scrape all と同じ）
python main.py scrape ticketing  # チケット系アダプターのみ
python main.py scrape social     # Weibo のみ
python main.py export            # 検証して events.json を書き込む
python main.py notify            # 近日の販売中・販売開始予定イベントを最大 5 件通知
python main.py run               # 収集、エクスポート、通知
python main.py stats             # ソース別の状態
```

任意：ソーシャル投稿の構造化抽出には `pip install openai`（または `uv sync --extra llm --no-install-project`）と `DEEPSEEK_API_KEY` の設定が必要です。キーや SDK がない場合は決定論的ルールで解析します。

開発とテスト（CI は uv を使用）：

```bash
uv sync --locked --extra dev --no-install-project
uv run pytest tests/ -q
python scripts/dedupe_events_json.py --dry-run
```

単体テストはフィクスチャを使用し、実際のソースサイトにはアクセスしません。

## Web フロントエンド

`web/` の Astro サイトは `web/src/data/events.json` を読み込みます。

```bash
cd web
npm ci
npm run build   # 静的出力は web/dist/
npm run dev     # ローカルプレビュー
```

スケジュールされたワークフローがエクスポート結果の `events.json` を `web/src/data/events.json` にコピーしてコミットします。ローカルビルドの前には手動でコピーしてください。このリポジトリにデプロイ設定はありません。公開サイトは <https://comi.dreamnight.net.cn> でアクセス可能であることを確認済みです。

## スケジュールと CI

- `.github/workflows/schedule.yml` は毎日 UTC 02:00 および手動実行で動作します：依存関係と Chromium をインストールし、`python main.py run` を実行し、`web/src/data/events.json` をコミットし、`events.json`、`events.db`、`comiradar.log` を 7 日間の成果物としてアップロードします。
- `.github/workflows/ci.yml` は `main` への push と `main` 向け PR で ruff、mypy、bandit、pip-audit を実行し、Python 3.11・3.12・3.13 でカバレッジ閾値 70% の pytest を実行します。

## デザイン

フロントエンドは DNDL 4.0 に従います。`web/public/vendor/dndl4/` に、`dreamnight-design` の `dndl-4.0` ブランチ（コミット `44ae52b`）からそのまま複製した固定層（`tokens.css`、`dndl.css`、`js/dndl.js`、`assets/`）を置いています。ページスタイルは `web/src/styles/site.css` にあり、`var(--dndl-*)` トークンのみを使用します。製品固有のクラスは `cr-` 接頭辞です。実装判断は [docs/DNDL-DECISIONS.md](docs/DNDL-DECISIONS.md) に記録しています。

### スクリーンショット

<img src="./docs/screenshots/dndl4/events-1440.png" alt="ComiRadar イベント一覧 1440×900：フィルターと日付順のイベント行" width="880">

*イベント一覧：フィルター条件は URL に保持され、行はその場で展開できます。*

<img src="./docs/screenshots/dndl4/event-1440.png" alt="ComiRadar イベント詳細：レコードのフィールド、ソース抜粋、信頼度" width="880">

*イベント詳細：レコードのフィールド、ソース抜粋、ソースの信頼度。*

<img src="./docs/screenshots/dndl4/data-1440.png" alt="ComiRadar データ説明ページ：フィールド辞書、処理フロー、ソース表、目次" width="880">

*データ説明：フィールド辞書、処理フロー、ソース表。*

<img src="./docs/screenshots/dndl4/home-390.png" alt="ComiRadar ホームページ 390 ピクセル幅" width="330">

*390 ピクセル幅のホームページ。ナビゲーションはトップバーのメニューにまとまります。*

<img src="./docs/screenshots/dndl4/events-390.png" alt="ComiRadar イベント一覧 390 ピクセル幅、フィルターパネルは折りたたみ" width="330">

*390 ピクセル幅のイベント一覧。フィルターパネルは折りたたまれ、レコードが先に表示されます。*

## Docker

```bash
docker compose run --rm comiradar   # 全処理（収集、エクスポート、通知）
docker compose run --rm scrape      # 収集のみ（profile: manual）
docker compose run --rm export      # エクスポートのみ（profile: manual）
docker compose run --rm notify      # 通知のみ（profile: manual）
```

イメージは `Dockerfile`（Python 3.12 + Chromium）からビルドされ、エントリーポイントは `python main.py` です。Compose は `./.env` を `/app/.env` に読み取り専用で、`./data` を `/app/data` にマウントします。マウントされたデータディレクトリに書き込まれるのはエクスポートファイル（`/app/data/events.json`）のみです。SQLite データベース（`/app/events.db`）と `health.json`（`/app/health.json`）はコンテナを置き換えると保持されません。

## 設定と環境変数

`config.py` は環境変数を読み込み、リポジトリルートの `.env` をロードします。通知キーは環境変数で設定し、`config.py` には書きません。

| 変数 | 用途 |
| --- | --- |
| `BILI_BUVID3`、`BILI_SESSDATA`、`BILI_BILI_JCT` | 任意の Bilibili Cookie。一部エンドポイントで必要な場合があります |
| `DAMAI_COOKIE2`、`DAMAI_M_H5_TK` | 大麦 Cookie |
| `DAMAI_APP_KEY` | 大麦 mtop アプリキー。ない場合大麦アダプターは失敗します |
| `DEEPSEEK_API_KEY` | ソーシャル投稿の構造化抽出用の任意キー。未設定時は決定論的解析を使用 |
| `SERVERCHAN_KEY` | `notify` 用の任意の ServerChan SendKey |
| `BARK_URL` | `notify` 用の任意の Bark ベース URL |
| `COMI_EXPORT_PATH` | エクスポート先。既定値はリポジトリルートの `events.json` |

起動時に `validate_config()` が、DeepSeek キー、Bilibili Cookie、大麦アプリキー、通知設定の欠落を警告としてログ出力します。

## 既知の制限

- 直近のスナップショットに含まれるのは Bilibili と Weibo のレコードのみです。他の 8 アダプターはその回にレコードを返しておらず、オンラインでの動作は未検証です。
- Weibo の抽出はヒューリスティックです。Weibo 50 件のうち 25 件は都市がなく、全件のステータスが「预告」、信頼度 0.3、カードテキストは 500 文字で切り詰められます。
- `notify` は呼び出しごとに販売中・販売開始予定のイベントを最大 5 件送信します。送信済みの記録は保持しません。
- アダプターの不具合は [docs/architecture.md](docs/architecture.md#6-known-limitations) を参照してください。

## 関連プロジェクト

- [chinese-scraper-utils](https://github.com/dreamnight16/chinese-scraper-utils) — `requirements.txt` で固定している共通のスクレイピング・正規化ユーティリティ
- [dreamnight-design](https://github.com/dreamnight16/dreamnight-design) — DNDL 4.0 固定層
- [ComiRadar 公開サイト](https://comi.dreamnight.net.cn)

## ライセンス

[MIT](LICENSE)
