"""スクレイピング・クレンジング・保存のロジック（GUIから独立）"""
import re
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup

# exe化した場合は exe の隣、通常は本ファイルの隣を基準にする
BASE_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
DB_PATH = OUTPUT_DIR / "scraped_data.db"

WAIT_SECONDS = 0.5
MAX_RETRIES = 3
TIMEOUT = 10
HEADERS = {"User-Agent": "Mozilla/5.0 (PortfolioScraper/1.0; educational demo)"}
RATING_MAP = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
COLUMNS = ["タイトル", "価格(£)", "在庫状況", "評価(★)", "URL", "取得日時"]


def fetch(session, url, log):
    """リトライ付きGET。失敗時は RuntimeError を投げる。"""
    last_err = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = session.get(url, headers=HEADERS, timeout=TIMEOUT)
            resp.raise_for_status()
            resp.encoding = "utf-8"
            return resp.text
        except requests.RequestException as e:
            last_err = e
            log(f"  ! 取得失敗 ({attempt}/{MAX_RETRIES}): {e}")
            time.sleep(WAIT_SECONDS * attempt)
    raise RuntimeError(f"{MAX_RETRIES}回リトライしても取得できませんでした: {url}（原因: {last_err}）")


def parse_page(html, page_url):
    """1ページ分の商品リストと次ページURLを返す。"""
    soup = BeautifulSoup(html, "html.parser")
    items = []
    for art in soup.select("article.product_pod"):
        a = art.select_one("h3 a")
        price = art.select_one("p.price_color")
        stock = art.select_one("p.availability")
        rating = art.select_one("p.star-rating")
        classes = rating.get("class", []) if rating else []
        rating_word = next((c for c in classes if c in RATING_MAP), "")
        items.append({
            "タイトル": a.get("title", a.text).strip() if a else "",
            "価格(£)": price.text.strip() if price else "",
            "在庫状況": stock.text.strip() if stock else "",
            "評価(★)": RATING_MAP.get(rating_word),
            "URL": urljoin(page_url, a["href"]) if a else "",
        })
    nxt = soup.select_one("li.next a")
    return items, (urljoin(page_url, nxt["href"]) if nxt else None)


def clean(rows):
    """価格の数値化・重複削除・取得日時の付与。(DataFrame, 削除件数) を返す。"""
    df = pd.DataFrame(rows, columns=COLUMNS[:-1])
    if df.empty:
        df["取得日時"] = []
        return df, 0
    df["価格(£)"] = pd.to_numeric(df["価格(£)"].astype(str).str.replace(r"[^\d.]", "", regex=True), errors="coerce")
    df["在庫状況"] = df["在庫状況"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    before = len(df)
    df = df.drop_duplicates(subset="URL").reset_index(drop=True)
    df["取得日時"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return df, before - len(df)


def scrape(url, pages, log, progress):
    """指定ページ数を収集し、(クレンジング済みDataFrame, 重複削除数) を返す。"""
    rows, session, current = [], requests.Session(), url
    for i in range(1, pages + 1):
        if not current:
            log("次のページがないため終了します。")
            break
        log(f"[{i}/{pages}] 取得中: {current}")
        try:
            html = fetch(session, current, log)
        except RuntimeError as e:
            log(f"  × {e}")
            log("  取得できたところまでで処理を続行します。")
            break
        items, current = parse_page(html, current)
        rows.extend(items)
        log(f"  → {len(items)}件取得（累計 {len(rows)}件）")
        progress(i / pages * 100)
        if i < pages and current:
            time.sleep(WAIT_SECONDS)
    return clean(rows)


def save_db(df, db_path=DB_PATH):
    """URLをキーにUPSERT保存（再実行しても重複しない）。"""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    rec = [(r["URL"], r["タイトル"], None if pd.isna(r["価格(£)"]) else float(r["価格(£)"]),
            r["在庫状況"], None if pd.isna(r["評価(★)"]) else int(r["評価(★)"]), r["取得日時"])
           for _, r in df.iterrows()]
    con = sqlite3.connect(db_path)
    try:
        with con:
            con.execute("""CREATE TABLE IF NOT EXISTS books (
                url TEXT PRIMARY KEY, title TEXT, price REAL, stock TEXT, rating INTEGER, fetched_at TEXT)""")
            con.executemany(
                """INSERT INTO books VALUES (?,?,?,?,?,?)
                   ON CONFLICT(url) DO UPDATE SET title=excluded.title, price=excluded.price,
                   stock=excluded.stock, rating=excluded.rating, fetched_at=excluded.fetched_at""", rec)
    finally:
        con.close()
    return db_path


def safe_name(name):
    name = re.sub(r'[\\/:*?"<>|]', "_", name.strip()) or "collected_data"
    return name if name.lower().endswith(".xlsx") else name + ".xlsx"


def save_excel(df, filename, out_dir=OUTPUT_DIR):
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / safe_name(filename)
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        df.to_excel(w, index=False, sheet_name="収集データ")
        ws = w.sheets["収集データ"]
        ws.freeze_panes = "A2"
        for col, width in zip("ABCDEF", (50, 12, 14, 12, 70, 20)):
            ws.column_dimensions[col].width = width
    return path
