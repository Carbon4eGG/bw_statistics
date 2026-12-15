import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
from datetime import datetime
import os

DB_FILE = "gigs.db"


class GigCounterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Учёт выступлений группы")
        self.root.geometry("900x650")

        self.init_db()
        self.build_ui()
        self.refresh_all()

    # ---------- База данных ----------
    def init_db(self):
        self.conn = sqlite3.connect(DB_FILE)
        self.cur = self.conn.cursor()
        self.cur.executescript("""
            CREATE TABLE IF NOT EXISTS songs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT UNIQUE NOT NULL
            );
            CREATE TABLE IF NOT EXISTS venues (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            );
            CREATE TABLE IF NOT EXISTS gigs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                year INTEGER NOT NULL,
                month INTEGER NOT NULL,
                venue_id INTEGER NOT NULL,
                FOREIGN KEY(venue_id) REFERENCES venues(id)
            );
            CREATE TABLE IF NOT EXISTS gig_songs (
                gig_id INTEGER NOT NULL,
                song_id INTEGER NOT NULL,
                PRIMARY KEY (gig_id, song_id),
                FOREIGN KEY(gig_id) REFERENCES gigs(id) ON DELETE CASCADE,
                FOREIGN KEY(song_id) REFERENCES songs(id) ON DELETE CASCADE
            );
        """)
        self.conn.commit()

    # ---------- Интерфейс ----------
    def build_ui(self):
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)

        self.tab_record = ttk.Frame(notebook)
        self.tab_stats = ttk.Frame(notebook)
        self.tab_manage = ttk.Frame(notebook)

        notebook.add(self.tab_record, text="🎸 Записать выступление")
        notebook.add(self.tab_stats, text="📊 Статистика")
        notebook.add(self.tab_manage, text="⚙️ Песни и заведения")

        self.build_record_tab()
        self.build_stats_tab()
        self.build_manage_tab()

    # ---------- Вкладка "Записать" ----------
    def build_record_tab(self):
        f = self.tab_record

        top = ttk.LabelFrame(f, text="Параметры выступления")
        top.pack(fill="x", padx=10, pady=10)

        ttk.Label(top, text="Год:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
        self.year_var = tk.StringVar(value=str(datetime.now().year))
        self.year_cb = ttk.Combobox(top, textvariable=self.year_var, width=8, state="readonly")
        self.year_cb.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(top, text="Месяц:").grid(row=0, column=2, padx=5, pady=5, sticky="e")
        self.month_var = tk.StringVar()
        self.month_cb = ttk.Combobox(top, textvariable=self.month_var, width=12, state="readonly",
                                     values=[f"{i:02d} — {datetime(2000,i,1).strftime('%B')}"
                                             for i in range(1, 13)])
        self.month_cb.grid(row=0, column=3, padx=5, pady=5)
        self.month_cb.current(datetime.now().month - 1)

        ttk.Label(top, text="Заведение:").grid(row=0, column=4, padx=5, pady=5, sticky="e")
        self.venue_var = tk.StringVar()
        self.venue_cb = ttk.Combobox(top, textvariable=self.venue_var, width=25, state="readonly")
        self.venue_cb.grid(row=0, column=5, padx=5, pady=5)

        ttk.Button(top, text="🔄 Обновить списки", command=self.refresh_combos).grid(
            row=0, column=6, padx=5, pady=5)

        # Список песен с чекбоксами
        songs_frame = ttk.LabelFrame(f, text="Отметь песни, которые сыграли")
        songs_frame.pack(fill="both", expand=True, padx=10, pady=10)

        self.songs_canvas = tk.Canvas(songs_frame, highlightthickness=0)
        scroll = ttk.Scrollbar(songs_frame, orient="vertical", command=self.songs_canvas.yview)
        self.songs_inner = ttk.Frame(self.songs_canvas)
        self.songs_inner.bind(
            "<Configure>",
            lambda e: self.songs_canvas.configure(scrollregion=self.songs_canvas.bbox("all"))
        )
        self.songs_canvas.create_window((0, 0), window=self.songs_inner, anchor="nw")
        self.songs_canvas.configure(yscrollcommand=scroll.set)
        self.songs_canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.song_vars = {}  # id -> BooleanVar

        btn_frame = ttk.Frame(f)
        btn_frame.pack(fill="x", padx=10, pady=10)
        ttk.Button(btn_frame, text="✅ Сохранить выступление",
                   command=self.save_gig).pack(side="left")
        ttk.Button(btn_frame, text="Отменить все отметки",
                   command=self.clear_checks).pack(side="left", padx=10)

    def rebuild_song_checkboxes(self):
        for w in self.songs_inner.winfo_children():
            w.destroy()
        self.song_vars.clear()
        songs = self.cur.execute("SELECT id, title FROM songs ORDER BY title COLLATE NOCASE").fetchall()
        for i, (sid, title) in enumerate(songs):
            var = tk.BooleanVar()
            self.song_vars[sid] = var
            cb = ttk.Checkbutton(self.songs_inner, text=title, variable=var)
            cb.grid(row=i, column=0, sticky="w", padx=5, pady=2)

    def clear_checks(self):
        for v in self.song_vars.values():
            v.set(False)

    def save_gig(self):
        if not self.venue_var.get():
            messagebox.showwarning("Внимание", "Выбери заведение!")
            return
        selected = [sid for sid, v in self.song_vars.items() if v.get()]
        if not selected:
            messagebox.showwarning("Внимание", "Не отмечено ни одной песни!")
            return

        year = int(self.year_var.get())
        month = int(self.month_var.get().split(" ")[0])
        venue_name = self.venue_var.get()
        vid = self.cur.execute("SELECT id FROM venues WHERE name=?", (venue_name,)).fetchone()[0]

        self.cur.execute("INSERT INTO gigs (year, month, venue_id) VALUES (?,?,?)",
                         (year, month, vid))
        gig_id = self.cur.lastrowid
        self.cur.executemany("INSERT INTO gig_songs (gig_id, song_id) VALUES (?,?)",
                             [(gig_id, s) for s in selected])
        self.conn.commit()
        messagebox.showinfo("Готово", f"Записано выступление: {len(selected)} песн(и).")
        self.clear_checks()
        self.refresh_stats()

    # ---------- Вкладка "Статистика" ----------
    def build_stats_tab(self):
        f = self.tab_stats

        filters = ttk.LabelFrame(f, text="Фильтры")
        filters.pack(fill="x", padx=10, pady=10)

        ttk.Label(filters, text="Год:").grid(row=0, column=0, padx=5, pady=5)
        self.f_year = ttk.Combobox(filters, width=8, state="readonly")
        self.f_year.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(filters, text="Месяц:").grid(row=0, column=2, padx=5, pady=5)
        self.f_month = ttk.Combobox(filters, width=12, state="readonly")
        self.f_month.grid(row=0, column=3, padx=5, pady=5)

        ttk.Label(filters, text="Заведение:").grid(row=0, column=4, padx=5, pady=5)
        self.f_venue = ttk.Combobox(filters, width=25, state="readonly")
        self.f_venue.grid(row=0, column=5, padx=5, pady=5)

        ttk.Button(filters, text="Применить", command=self.refresh_stats).grid(
            row=0, column=6, padx=10, pady=5)

        self.stats_frame = ttk.LabelFrame(f, text="Количество сыгранных раз")
        self.stats_frame.pack(fill="both", expand=True, padx=10, pady=10)

        self.stats_canvas = tk.Canvas(self.stats_frame, highlightthickness=0, bg="white")
        scroll = ttk.Scrollbar(self.stats_frame, orient="vertical",
                               command=self.stats_canvas.yview)
        self.stats_canvas.configure(yscrollcommand=scroll.set)
        self.stats_canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.total_label = ttk.Label(f, text="", font=("Arial", 11, "bold"))
        self.total_label.pack(pady=5)

    def refresh_stats(self):
        year = self.f_year.get()
        month = self.f_month.get()
        venue = self.f_venue.get()

        query = """
            SELECT s.title, COUNT(gs.gig_id) AS cnt
            FROM songs s
            LEFT JOIN gig_songs gs ON gs.song_id = s.id
            LEFT JOIN gigs g ON g.id = gs.gig_id
            WHERE 1=1
        """
        params = []
        if year and year != "Все":
            query += " AND g.year = ?"
            params.append(int(year))
        if month and month != "Все":
            query += " AND g.month = ?"
            params.append(int(month.split(" ")[0]))
        if venue and venue != "Все":
            query += " AND g.venue_id = (SELECT id FROM venues WHERE name=?)"
            params.append(venue)
        query += " GROUP BY s.id ORDER BY cnt DESC, s.title"

        rows = self.cur.execute(query, params).fetchall()

        # Отрисовка полосок
        self.stats_canvas.delete("all")
        self.stats_canvas.update_idletasks()

        width = max(self.stats_canvas.winfo_width(), 800)
        label_w = 220
        bar_x = label_w + 10
        max_bar_w = width - bar_x - 80
        row_h = 30

        max_count = max([c for _, c in rows], default=0)

        self.stats_canvas.create_text(label_w - 10, 15, anchor="e",
                                      text="Песня", font=("Arial", 11, "bold"))
        self.stats_canvas.create_text(bar_x, 15, anchor="w",
                                      text="Количество", font=("Arial", 11, "bold"))

        total = 0
        for i, (title, cnt) in enumerate(rows):
            y = 40 + i * row_h
            total += cnt
            self.stats_canvas.create_text(label_w - 10, y + row_h // 2 - 5,
                                          anchor="e", text=title)
            if max_count > 0:
                bar_w = int((cnt / max_count) * max_bar_w)
            else:
                bar_w = 0
            # Полоска
            self.stats_canvas.create_rectangle(
                bar_x, y, bar_x + bar_w, y + row_h - 10,
                fill="#4CAF50", outline=""
            )
            # Число
            self.stats_canvas.create_text(
                bar_x + bar_w + 8, y + (row_h - 10) // 2,
                anchor="w", text=str(cnt), font=("Arial", 10, "bold")
            )

        total_h = 40 + len(rows) * row_h + 20
        self.stats_canvas.configure(scrollregion=(0, 0, width, total_h))
        self.total_label.config(text=f"Всего выступлений (записей песен): {total}")

    # ---------- Вкладка "Управление" ----------
    def build_manage_tab(self):
        f = self.tab_manage

        # Песни
        songs_lf = ttk.LabelFrame(f, text="Песни")
        songs_lf.pack(fill="both", expand=True, padx=10, pady=10)

        left = ttk.Frame(songs_lf)
        left.pack(fill="both", expand=True, side="left")

        self.songs_list = tk.Listbox(left, height=10)
        self.songs_list.pack(fill="both", expand=True, padx=5, pady=5)

        songs_btns = ttk.Frame(left)
        songs_btns.pack(fill="x", padx=5, pady=5)
        ttk.Entry(songs_btns, textvariable=tk.StringVar(), width=25).pack(side="left")
        new_song_entry = songs_btns.winfo_children()[-1]
        ttk.Button(songs_btns, text="➕ Добавить",
                   command=lambda: self.add_song(new_song_entry)).pack(side="left", padx=5)
        ttk.Button(songs_btns, text="🗑 Удалить",
                   command=self.delete_song).pack(side="left")

        # Заведения
        venues_lf = ttk.LabelFrame(f, text="Заведения")
        venues_lf.pack(fill="both", expand=True, padx=10, pady=10)

        right = ttk.Frame(venues_lf)
        right.pack(fill="both", expand=True, side="left")

        self.venues_list = tk.Listbox(right, height=10)
        self.venues_list.pack(fill="both", expand=True, padx=5, pady=5)

        venues_btns = ttk.Frame(right)
        venues_btns.pack(fill="x", padx=5, pady=5)
        ttk.Entry(venues_btns, textvariable=tk.StringVar(), width=25).pack(side="left")
        new_venue_entry = venues_btns.winfo_children()[-1]
        ttk.Button(venues_btns, text="➕ Добавить",
                   command=lambda: self.add_venue(new_venue_entry)).pack(side="left", padx=5)
        ttk.Button(venues_btns, text="🗑 Удалить",
                   command=self.delete_venue).pack(side="left")

    def add_song(self, entry):
        title = entry.get().strip()
        if not title:
            return
        try:
            self.cur.execute("INSERT INTO songs (title) VALUES (?)", (title,))
            self.conn.commit()
            entry.delete(0, tk.END)
            self.refresh_all()
        except sqlite3.IntegrityError:
            messagebox.showwarning("Внимание", "Такая песня уже есть!")

    def delete_song(self):
        sel = self.songs_list.curselection()
        if not sel:
            return
        title = self.songs_list.get(sel[0])
        if messagebox.askyesno("Удалить?", f"Удалить песню «{title}»?"):
            self.cur.execute("DELETE FROM songs WHERE title=?", (title,))
            self.conn.commit()
            self.refresh_all()

    def add_venue(self, entry):
        name = entry.get().strip()
        if not name:
            return
        try:
            self.cur.execute("INSERT INTO venues (name) VALUES (?)", (name,))
            self.conn.commit()
            entry.delete(0, tk.END)
            self.refresh_all()
        except sqlite3.IntegrityError:
            messagebox.showwarning("Внимание", "Такое заведение уже есть!")

    def delete_venue(self):
        sel = self.venues_list.curselection()
        if not sel:
            return
        name = self.venues_list.get(sel[0])
        if messagebox.askyesno("Удалить?", f"Удалить заведение «{name}»?"):
            self.cur.execute("DELETE FROM venues WHERE name=?", (name,))
            self.conn.commit()
            self.refresh_all()

    # ---------- Обновление ----------
    def refresh_all(self):
        # Списки в управлении
        self.songs_list.delete(0, tk.END)
        for (t,) in self.cur.execute("SELECT title FROM songs ORDER BY title COLLATE NOCASE"):
            self.songs_list.insert(tk.END, t)

        self.venues_list.delete(0, tk.END)
        for (n,) in self.cur.execute("SELECT name FROM venues ORDER BY name COLLATE NOCASE"):
            self.venues_list.insert(tk.END, n)

        self.rebuild_song_checkboxes()
        self.refresh_combos()
        self.refresh_stats()

    def refresh_combos(self):
        years = sorted({r[0] for r in self.cur.execute("SELECT DISTINCT year FROM gigs")} |
                       {datetime.now().year}, reverse=True)
        venues = [r[0] for r in self.cur.execute(
            "SELECT name FROM venues ORDER BY name COLLATE NOCASE")]

        # Запись выступления
        self.year_cb["values"] = [str(y) for y in years]
        if not self.year_var.get():
            self.year_var.set(str(datetime.now().year))
        self.venue_cb["values"] = venues

        # Фильтры статистики
        self.f_year["values"] = ["Все"] + [str(y) for y in years]
        if not self.f_year.get():
            self.f_year.set("Все")
        self.f_month["values"] = ["Все"] + [f"{i:02d} — {datetime(2000,i,1).strftime('%B')}"
                                            for i in range(1, 13)]
        if not self.f_month.get():
            self.f_month.set("Все")
        self.f_venue["values"] = ["Все"] + venues
        if not self.f_venue.get():
            self.f_venue.set("Все")


if __name__ == "__main__":
    root = tk.Tk()
    app = GigCounterApp(root)
    root.mainloop()