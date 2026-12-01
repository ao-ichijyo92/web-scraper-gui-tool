"""Webデータ自動収集＆クレンジングツール（Tkinter GUI）"""
import os
import queue
import threading
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

import scraper

FONT = "Yu Gothic UI"
BG, CARD, ACCENT, TEXT = "#f4f6fa", "#ffffff", "#2f6fed", "#1f2937"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Webデータ自動収集＆クレンジングツール")
        self.geometry("820x640")
        self.minsize(700, 560)
        self.configure(bg=BG)
        self.q = queue.Queue()
        self.df = None
        self._style()
        self._build()
        self.after(100, self._poll)

    def _style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("TFrame", background=BG)
        s.configure("Card.TFrame", background=CARD)
        s.configure("TLabel", background=CARD, foreground=TEXT, font=(FONT, 10))
        s.configure("Title.TLabel", background=BG, font=(FONT, 16, "bold"), foreground=TEXT)
        s.configure("Sub.TLabel", background=BG, font=(FONT, 9), foreground="#6b7280")
        s.configure("TButton", font=(FONT, 10), padding=(14, 8))
        s.configure("Accent.TButton", background=ACCENT, foreground="white", font=(FONT, 10, "bold"))
        s.map("Accent.TButton", background=[("active", "#1f56c4"), ("disabled", "#a9bff0")])
        s.configure("Horizontal.TProgressbar", troughcolor="#e5e7eb", background=ACCENT, thickness=14)

    def _build(self):
        head = ttk.Frame(self, padding=(20, 16, 20, 4))
        head.pack(fill="x")
        ttk.Label(head, text="Webデータ自動収集＆クレンジングツール", style="Title.TLabel").pack(anchor="w")
        ttk.Label(head, text="商品データを自動で集め、整えて、SQLite / Excel に保存します", style="Sub.TLabel").pack(anchor="w")

        card = ttk.Frame(self, style="Card.TFrame", padding=16)
        card.pack(fill="x", padx=20, pady=10)
        card.columnconfigure(1, weight=1)
        self.url = tk.StringVar(value="https://books.toscrape.com/")
        self.pages = tk.StringVar(value="2")
        self.fname = tk.StringVar(value="collected_data")
        rows = [("対象URL", self.url, None), ("取得ページ数", self.pages, 8), ("出力ファイル名", self.fname, 30)]
        for r, (label, var, w) in enumerate(rows):
            ttk.Label(card, text=label).grid(row=r, column=0, sticky="w", pady=6, padx=(0, 12))
            e = ttk.Entry(card, textvariable=var, font=(FONT, 10), width=w or 50)
            e.grid(row=r, column=1, sticky="ew" if w is None else "w", pady=6)
        ttk.Label(card, text=".xlsx は自動で付きます").grid(row=2, column=1, sticky="e")

        bar = ttk.Frame(self, padding=(20, 0))
        bar.pack(fill="x")
        self.btn_start = ttk.Button(bar, text="▶ 収集開始", style="Accent.TButton", command=self.start)
        self.btn_start.pack(side="left")
        self.btn_excel = ttk.Button(bar, text="Excel出力", command=self.export_excel, state="disabled")
        self.btn_excel.pack(side="left", padx=8)
        ttk.Button(bar, text="フォルダを開く", command=self.open_folder).pack(side="left")
        self.status = ttk.Label(bar, text="待機中", style="Sub.TLabel")
        self.status.pack(side="right")

        self.pb = ttk.Progressbar(self, maximum=100)
        self.pb.pack(fill="x", padx=20, pady=(12, 6))

        box = ttk.Frame(self, padding=(20, 0, 20, 16))
        box.pack(fill="both", expand=True)
        self.logbox = tk.Text(box, font=("Consolas", 10), bg="#111827", fg="#d1d5db", relief="flat",
                              state="disabled", wrap="word", padx=10, pady=8)
        sb = ttk.Scrollbar(box, command=self.logbox.yview)
        self.logbox.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.logbox.pack(side="left", fill="both", expand=True)
        self.log("準備完了。「収集開始」を押してください。")

    # --- ログ・進捗（ワーカースレッドからはキュー経由で更新）---
    def log(self, msg):
        self.q.put(("log", f"[{datetime.now():%H:%M:%S}] {msg}"))

    def _poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "log":
                    self.logbox.configure(state="normal")
                    self.logbox.insert("end", val + "\n")
                    self.logbox.see("end")
                    self.logbox.configure(state="disabled")
                elif kind == "progress":
                    self.pb["value"] = val
                elif kind == "done":
                    self._finish(val)
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _finish(self, ok):
        self.btn_start.configure(state="normal")
        self.btn_excel.configure(state="normal" if self.df is not None and len(self.df) else "disabled")
        self.status.configure(text="完了" if ok else "エラー／データなし")

    # --- 操作 ---
    def start(self):
        url = self.url.get().strip()
        if not url.startswith(("http://", "https://")):
            return messagebox.showwarning("入力エラー", "URLは http:// または https:// から入力してください。")
        try:
            pages = int(self.pages.get())
            if not 1 <= pages <= 50:
                raise ValueError
        except ValueError:
            return messagebox.showwarning("入力エラー", "取得ページ数は1〜50の整数で入力してください。")
        self.btn_start.configure(state="disabled")
        self.btn_excel.configure(state="disabled")
        self.pb["value"] = 0
        self.status.configure(text="収集中…")
        threading.Thread(target=self._run, args=(url, pages, self.fname.get()), daemon=True).start()

    def _run(self, url, pages, fname):
        ok = False
        try:
            self.log(f"収集を開始します（{pages}ページ）")
            df, dups = scraper.scrape(url, pages, self.log, lambda v: self.q.put(("progress", v)))
            if df.empty:
                self.log("データを取得できませんでした。URLを確認してください。")
                return
            self.log(f"クレンジング完了: {len(df)}件（重複 {dups}件を削除）")
            self.df = df
            self.log(f"SQLite保存: {scraper.save_db(df)}")
            self.log(f"Excel保存: {scraper.save_excel(df, fname)}")
            self.log("✔ すべて完了しました。")
            ok = True
        except PermissionError:
            self.log("× 保存できません。同名のExcelファイルを閉じてから再実行してください。")
        except Exception as e:
            self.log(f"× エラー: {e}")
        finally:
            self.q.put(("done", ok))

    def export_excel(self):
        if self.df is None:
            return
        try:
            self.log(f"Excel出力: {scraper.save_excel(self.df, self.fname.get())}")
        except PermissionError:
            messagebox.showerror("保存エラー", "ファイルが開かれている可能性があります。Excelを閉じて再実行してください。")
        except Exception as e:
            messagebox.showerror("保存エラー", str(e))

    def open_folder(self):
        scraper.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(scraper.OUTPUT_DIR)


if __name__ == "__main__":
    App().mainloop()
