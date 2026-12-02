# Webデータ自動収集＆クレンジングツール

Webサイトの商品情報を自動で集め、見やすく整えて **Excel** と **データベース（SQLite）** に保存する Windows 用ツールです。
手作業のコピー＆ペーストや表の整形にかかる時間を、ボタン1つで置き換えます。

デモ用に、スクレイピング練習用の公開サイト <https://books.toscrape.com/>（架空の書籍販売サイト）を初期設定にしています。

## Before / After

| | 作業 | 結果 |
|---|---|---|
| **Before** | サイトを開いてタイトル・価格・在庫をコピペ、表に整形、重複を目視確認 | 数十分〜数時間かかり、転記ミスも発生 |
| **After** | ボタン1つ（ページ数を指定して実行） | 価格を数値化（`£51.77` → `51.77`）、重複除去、取得日時付きで **Excel と SQLite に自動保存** |

## 機能概要

| 機能 | 内容 |
|---|---|
| 自動収集 | 指定ページ数ぶん、**タイトル・価格・在庫状況・評価・URL** を取得 |
| 安全な取得 | 1ページごとに0.5秒待機（相手サイトに負荷をかけません）／失敗時は最大3回自動リトライ |
| データ整形 | 価格を数値化（`£51.77` → `51.77`）、**重複データを自動削除**、**取得日時を付与** |
| 自動保存 | 収集が終わると **Excel（.xlsx）** と **SQLite（scraped_data.db）** の両方へ自動保存 |
| 見やすい画面 | 進捗バーとリアルタイムのログ表示。処理中も画面は固まりません |

## 使い方

1. `WebDataCollector.exe`（または `python app.py`）を起動します。
2. 必要に応じて入力します。
   - **対象URL**：初期値のままでデモできます
   - **取得ページ数**：1〜50（1ページ＝約20件）
   - **出力ファイル名**：拡張子（.xlsx）は自動で付きます
3. **「収集開始」** を押します。ログと進捗バーで状況を確認できます。
4. 「すべて完了しました」と表示されたら終了です。
   - **「Excel出力」**：現在のデータを Excel として書き出し直します（ファイル名を変えて保存したい時に便利）
   - **「フォルダを開く」**：保存先の `output` フォルダを開きます

### 困ったときは

- 「保存できません」と出る → 同名の Excel ファイルが開いたままです。閉じてからもう一度実行してください。
- 取得できない → インターネット接続とURLを確認してください。通信エラー時は自動で3回やり直します。
- 本ツールは books.toscrape.com 形式のページ構造に対応しています。他サイトに使う場合は `scraper.py` の `parse_page` を調整します（カスタマイズのご相談を承ります）。

## 動作環境・セットアップ（Python で動かす場合）

- Windows 10 / 11、Python 3.10 以上

```bat
cd portfolio_scraper
python -m pip install -r requirements.txt
python app.py
```

## exe（ワンクリック実行ファイル）の作り方

`build_exe.bat` をダブルクリックするだけです。完成品は `dist\WebDataCollector.exe` に出力されます。
手動で行う場合：

```bat
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --onefile --windowed --name WebDataCollector app.py
```

exe で実行した場合、出力ファイルは **exe と同じ場所の `output` フォルダ** に作られます。

## ディレクトリ構成

```
portfolio_scraper/
├─ app.py            画面（Tkinter）と非同期実行
├─ scraper.py        収集・クレンジング・SQLite/Excel保存のロジック
├─ requirements.txt  必要ライブラリ
├─ build_exe.bat     exe化スクリプト
├─ README.md         このファイル
└─ output/           実行後に自動作成
   ├─ collected_data.xlsx   収集結果（Excel）
   └─ scraped_data.db       収集結果（SQLite）
```

## 技術メモ

- GUI：Tkinter（ttk）／`threading` + キューで非同期化し、画面フリーズを防止
- 収集：Requests + BeautifulSoup4（リトライ・タイムアウト・待機時間つき）
- 整形・出力：pandas / openpyxl（Excel）、sqlite3（URLをキーにUPSERT。再実行しても重複しません）

## 注意事項

アクセス先サイトの利用規約・robots.txt を確認のうえ、適切な間隔で利用してください。
