**言語 / Language:** [English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-Hant.md) | [日本語](README.ja.md)

# ComiRadar

[![CI](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/dreamnight16/anime-con-radar/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Status](https://img.shields.io/badge/status-beta-orange)](https://github.com/dreamnight16/anime-con-radar)

**今後90日間の全国の同人誌即売会・漫画イベント・アニソンライブなどのイベント情報を自動検出します。**

Bilibili會員購、大麥、秀動、貓眼、票星球、永樂、ChinaJoy、CIEFC、Nyato などのチケット情報と Weibo の投稿をスクレイピングし、統一フォーマットで出力します。公開データセットには、直近の実行で実際にイベントを返したソースのみが含まれます。

以下のスクリーンショットは現在の Astro ビルド（デスクトップ 1440×900、モバイル 390×844）で、コミット済みの 2026-12-06 スナップショットを使用しています。

<img src="./docs/readme/home.png" alt="ComiRadar ホーム：COMIRADAR のワードマーク、次のイベント、30 日間の負荷グリッド" width="880">

*ホーム：コミット済みスナップショットから描画した次のイベントと 30 日間の負荷。*

<img src="./docs/readme/ledger.png" alt="ComiRadar イベント台帳：カテゴリ・ソース・フェーズの絞り込みと日付順の行" width="880">

*台帳：絞り込み状態は URL に残り、各レコードはその場で展開して詳細ページへ移動できます。*

<img src="./docs/readme/detail.png" alt="ComiRadar イベント詳細：レコードの事実、ソース、信頼度、識別子" width="880">

*詳細：1 件のレコードのソース、信頼度、フィールドの根拠。*

<img src="./docs/readme/mobile.png" alt="ComiRadar イベント台帳の 390 ピクセル幅表示。絞り込みパネルは折りたたまれている" width="390">

*390 ピクセル：絞り込みパネルは折りたたまれ、レコードが先に表示されます。*

<img src="./docs/readme/empty.png" alt="ComiRadar の 390 ピクセル幅での空状態。現在の絞り込みに一致するレコードがない" width="390">

*390 ピクセルの空状態：条件に一致するレコードがない場合。絞り込みを解除すると台帳全体に戻ります。*

### データソース

Bilibili (會員購) · Damai (大麥) · Showstart (秀動) · Maoyan (貓眼) · Piaoxingqiu (票星球) · Yongle (永樂) · ChinaJoy · CIEFC (中国国際アニメフェスティバル) · Nyato · Weibo (微博)

### 重複排除戦略

2層の重複排除：SHA256フィンガープリントによる完全一致 + 都市/日付/タイトルによる曖昧マージ。欠落フィールドを補完します。スクレイピングの最後には `compact_duplicates` が実行され、統合されて不要になった行を SQLite から削除し、統合後のフィールドを書き戻すため、実行を重ねてもエクスポートは重複排除されたままです。チケット URL が異なり両方とも非空のレコードは統合せず、DAY1/DAY2 のような別々のチケット商品を保持します。

## 使い方

```bash
pip install -r requirements.txt
python main.py scrape   # 全プラットフォームをスクレイピング
python main.py export   # events.json をエクスポート
python main.py notify   # 通知をプッシュ（キーの設定が必要）
python main.py run      # ワンクリックで全実行
```

任意のモデル抽出を使う場合は `pip install openai`（または `uv sync --extra llm --no-install-project`）を実行し、`DEEPSEEK_API_KEY` を設定してください。SDK またはキーがなければ、投稿をルールで解析します。

`export` は書き込み前に全レコードを検証します：必須フィールド（id、ソース種別、ソース名、タイトル、カテゴリ、開始日）、実在する ISO 日付と終了日が開始日以降であること、会場を設定する場合は都市も必須、チケット URL は宣言されたプラットフォームのものであること。検証に失敗した場合は各レコードのエラーを記録し、終了コード 1 で終了して既存の `events.json` を上書きしません。書き込みはアトミックです。

## Web フロントエンド

`web/` の Astro サイトが `web/src/data/events.json` のデータを表示します：

```bash
cd web
npm ci
npm run build   # 静的出力は web/dist/
npm run dev     # ローカルプレビュー
```

定期ワークフローはエクスポート結果を `web/src/data/events.json` へコピーしてコミットします。ビルドはそのスナップショットから実行してください。ローカル実行時は先に手動でコピーしてください。

### デザイン

フロントエンドは DNDL 3.0（Precision Paper）に従います。`web/public/vendor/dndl3/` に dreamnight-design からそのまま複製した固定層 `tokens.css`、`dndl.css`、`js/dndl.js`、`assets/fonts` を置いています。ページスタイルは `web/src/styles/site.css` にあり、`var(--d3-*)` のみを消費し、製品固有のクラスは `cr-` 接頭辞です。角は直角、フォントは 4 役割、コントロール高は 28/32/40/48、モーションは状態のみを説明します。逸脱事項は [`docs/DNDL-DECISIONS.md`](docs/DNDL-DECISIONS.md) に記録しています。

## Docker

```bash
# ビルドして完全なパイプラインを実行
docker compose run --rm comiradar

# 個別のステップを実行
docker compose run --rm scrape   # スクレイピングのみ
docker compose run --rm export   # エクスポートのみ
docker compose run --rm notify   # 通知のみ

# データは ./data/ に永続化されます
```

## 設定

`config.py` を編集して通知キーを設定します：

```python
NOTIFIERS = {
    "serverchan": {"key": "your-SendKey"},
    "bark": {"url": "https://api.day.app/your-key"},
}
```

## 環境変数

| 変数名 | 説明 |
|--------|------|
| `BILI_BUVID3` | B站 cookies の `buvid3` |
| `BILI_SESSDATA` | B站 cookies の `SESSDATA` |
| `BILI_BILI_JCT` | B站 cookies の `bili_jct` |
| `DAMAI_M_H5_TK` | 大麥 cookies の `m_h5_tk` |
| `DAMAI_COOKIE2` | 大麥 cookies の `cookie2` |
| `DEEPSEEK_API_KEY` | 任意の DeepSeek キー（ソーシャル投稿の構造化抽出用）。未設定時は決定的な解析を使用 |
| `COMI_EXPORT_PATH` | エクスポートパス（オプション、デフォルトはプロジェクトディレクトリ） |

## ブログ連携

このリポジトリは git submodule として [Blog-mizuki](https://github.com/dreamnight16/Blog-mizuki) を導入しており、GitHub Actions で定期的に実行され、データは [イベントページ](https://comi.dreamnight.net.cn) に自動反映されます。

## 技術スタック

- **スクレイピング**: Python 3.11+ · Playwright · HTTPX
- **ストレージ**: SQLite
- **スケジュール**: GitHub Actions (cron)
- **フロントエンド**: Astro 静的サイト（`web/`）
- **連携**: Git submodule → Astro ブログ

## 関連プロジェクト

- [chinese-scraper-utils](https://github.com/dreamnight16/chinese-scraper-utils) — 本プロジェクトから抽出した汎用ユーティリティライブラリ
- [Blog-mizuki](https://github.com/dreamnight16/Blog-mizuki) — イベントデータを dreamnight.net.cn/anime-events で表示（現在）
- [myBlog](https://github.com/dreamnight16/myBlog) — 旧ブログ（アーカイブ済み）

## ライセンス

MIT

---

<div align="center">

**Language / 言語**

[**English**](README.md) | [**简体中文**](README.zh-CN.md) | [**繁體中文**](README.zh-Hant.md) | [**日本語**](README.ja.md)

</div>
