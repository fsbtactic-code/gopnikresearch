#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
banana_launcher.py
🍌 Banana Mass Analyzer — Premium GUI for batch Telegram analysis.

Usage:
    python banana_launcher.py
"""

import sys, io, os, json, threading, subprocess, webbrowser, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

if sys.platform == 'win32':
    import ctypes
    try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except: pass

SCRIPT_DIR = Path(__file__).parent

# ── Color palette ──────────────────────────────────────────────────────────────
BG       = '#080613'
BG2      = '#0f0a1e'
BG3      = '#1a1030'
BORDER   = '#1e1740'
ACCENT   = '#a78bfa'
ACCENT2  = '#60a5fa'
ACCENT3  = '#f472b6'
ACCENT4  = '#34d399'
TEXT     = '#e2e8f0'
MUTED    = '#64748b'
RED      = '#f87171'


class BananaLauncher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('🍌 Banana Mass Analyzer')
        self.configure(bg=BG)
        self.geometry('860x680')
        self.minsize(700, 560)
        self.resizable(True, True)

        self.files: list[str] = []
        self.output_dir = tk.StringVar(value=str(Path.home() / 'Desktop'))
        self.mode = tk.StringVar(value='audience')   # 'audience' | 'persona'
        self.running = False
        self.result_path: str | None = None

        self._setup_styles()
        self._build_ui()
        self.protocol('WM_DELETE_WINDOW', self.on_close)

    # ── Styles ─────────────────────────────────────────────────────────────────
    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use('clam')

        style.configure('TFrame', background=BG)
        style.configure('Card.TFrame', background=BG2, relief='flat')

        style.configure('TLabel', background=BG, foreground=TEXT,
                        font=('Segoe UI', 10))
        style.configure('Title.TLabel', foreground=ACCENT,
                        font=('Segoe UI', 22, 'bold'))
        style.configure('Sub.TLabel', foreground=MUTED,
                        font=('Segoe UI', 10))
        style.configure('H2.TLabel', foreground=TEXT,
                        font=('Segoe UI', 12, 'bold'))
        style.configure('Muted.TLabel', foreground=MUTED,
                        font=('Segoe UI', 9))
        style.configure('Accent.TLabel', foreground=ACCENT,
                        font=('Segoe UI', 10, 'bold'))
        style.configure('Green.TLabel', foreground=ACCENT4,
                        font=('Segoe UI', 10, 'bold'))
        style.configure('Red.TLabel', foreground=RED,
                        font=('Segoe UI', 10))

        style.configure('TRadiobutton', background=BG2, foreground=TEXT,
                        font=('Segoe UI', 10), indicatorcolor=ACCENT,
                        selectcolor=ACCENT)

        style.configure('Horizontal.TProgressbar',
                        troughcolor=BG3, background=ACCENT,
                        thickness=6, borderwidth=0)

    # ── UI ─────────────────────────────────────────────────────────────────────
    def _build_ui(self):
        # ── Header ──
        hdr = tk.Frame(self, bg=BG, pady=18)
        hdr.pack(fill='x', padx=24)

        tk.Label(hdr, text='🍌 Banana Mass Analyzer',
                 bg=BG, fg=ACCENT,
                 font=('Segoe UI', 20, 'bold')).pack(side='left')
        tk.Label(hdr, text=' v1.0',
                 bg=BG, fg=MUTED,
                 font=('Segoe UI', 12)).pack(side='left', pady=4)

        # ── Divider ──
        tk.Frame(self, bg=BORDER, height=1).pack(fill='x')

        # ── Body ──
        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=24, pady=16)

        # Left column
        left = tk.Frame(body, bg=BG)
        left.pack(side='left', fill='both', expand=True, padx=(0, 10))

        # Mode selector
        mode_frm = self._card(left, '⚙️  Режим анализа')
        tk.Radiobutton(mode_frm, text='  🎭  Аудиторный отчёт (один HTML на всех)',
                       variable=self.mode, value='audience',
                       bg=BG2, fg=TEXT, selectcolor=BG3,
                       activebackground=BG2, activeforeground=ACCENT,
                       font=('Segoe UI', 10),
                       command=self._on_mode).pack(anchor='w', pady=3)
        tk.Radiobutton(mode_frm, text='  👤  Индивидуальные отчёты (по одному на каждого)',
                       variable=self.mode, value='persona',
                       bg=BG2, fg=TEXT, selectcolor=BG3,
                       activebackground=BG2, activeforeground=ACCENT,
                       font=('Segoe UI', 10),
                       command=self._on_mode).pack(anchor='w', pady=3)
        self.mode_hint = tk.Label(mode_frm, text='Генерирует один общий HTML-отчёт по аудитории',
                                  bg=BG2, fg=MUTED, font=('Segoe UI', 9))
        self.mode_hint.pack(anchor='w', pady=(4, 0))

        # File list
        files_frm = self._card(left, '📂  Файлы для анализа')

        btn_row = tk.Frame(files_frm, bg=BG2)
        btn_row.pack(fill='x', pady=(0, 8))
        self._btn(btn_row, '+ Файлы', self.add_files, ACCENT).pack(side='left', padx=(0, 6))
        self._btn(btn_row, '📁 Папка', self.add_folder, ACCENT2).pack(side='left', padx=(0, 6))
        self._btn(btn_row, '✕ Очистить', self.clear_files, MUTED).pack(side='left')
        self.file_count = tk.Label(btn_row, text='0 файлов',
                                   bg=BG2, fg=MUTED, font=('Segoe UI', 9))
        self.file_count.pack(side='right')

        # Listbox
        list_frame = tk.Frame(files_frm, bg=BG3, bd=1, relief='flat')
        list_frame.pack(fill='both', expand=True)
        sb = tk.Scrollbar(list_frame, bg=BG3, troughcolor=BG3,
                          relief='flat', bd=0)
        self.listbox = tk.Listbox(list_frame, bg=BG3, fg=TEXT,
                                  font=('Segoe UI', 9), selectbackground=ACCENT,
                                  selectforeground=BG, activestyle='none',
                                  relief='flat', bd=0, highlightthickness=0,
                                  yscrollcommand=sb.set)
        sb.config(command=self.listbox.yview)
        self.listbox.pack(side='left', fill='both', expand=True, padx=6, pady=6)
        sb.pack(side='right', fill='y')

        # Remove selected
        tk.Label(files_frm, text='(Del — удалить выбранный)',
                 bg=BG2, fg=MUTED, font=('Segoe UI', 8)
                 ).pack(anchor='e', pady=(4, 0))
        self.listbox.bind('<Delete>', self._remove_selected)
        self.listbox.bind('<BackSpace>', self._remove_selected)

        # Right column
        right = tk.Frame(body, bg=BG, width=240)
        right.pack(side='right', fill='y')
        right.pack_propagate(False)

        # Output folder
        out_frm = self._card(right, '💾  Папка сохранения')
        tk.Label(out_frm, textvariable=self.output_dir,
                 bg=BG2, fg=ACCENT2, font=('Segoe UI', 8),
                 wraplength=200, justify='left').pack(anchor='w', pady=(0, 6))
        self._btn(out_frm, '📂 Выбрать папку', self.pick_output, ACCENT2).pack(fill='x')

        # Stats
        stats_frm = self._card(right, '📊  Статистика')
        self.stat_files = self._stat_row(stats_frm, 'Файлов:', '0')
        self.stat_mode  = self._stat_row(stats_frm, 'Режим:', 'Аудитория')
        self.stat_est   = self._stat_row(stats_frm, 'Оценка:', '~0 сек')

        # Run / status
        ctrl_frm = self._card(right, '🚀  Запуск')
        self.run_btn = self._btn(ctrl_frm, '▶  Запустить анализ', self.run, ACCENT4)
        self.run_btn.pack(fill='x', pady=(0, 8))

        self.progress = ttk.Progressbar(ctrl_frm, mode='indeterminate',
                                        style='Horizontal.TProgressbar')
        self.progress.pack(fill='x', pady=(0, 8))

        self.status_lbl = tk.Label(ctrl_frm, text='Готов к запуску',
                                   bg=BG2, fg=MUTED,
                                   font=('Segoe UI', 9), wraplength=200, justify='left')
        self.status_lbl.pack(anchor='w')

        self.open_btn = self._btn(ctrl_frm, '🌐 Открыть отчёт', self.open_result, ACCENT2)
        self.open_btn.pack(fill='x', pady=(8, 0))
        self.open_btn.config(state='disabled')

        # ── Log ──
        tk.Frame(self, bg=BORDER, height=1).pack(fill='x')
        log_outer = tk.Frame(self, bg=BG, pady=10)
        log_outer.pack(fill='x', padx=24)
        tk.Label(log_outer, text='Лог', bg=BG, fg=MUTED,
                 font=('Segoe UI', 9, 'bold')).pack(anchor='w')
        log_frm = tk.Frame(log_outer, bg=BG3, height=80)
        log_frm.pack(fill='x', pady=(4, 0))
        log_frm.pack_propagate(False)
        log_sb = tk.Scrollbar(log_frm, bg=BG3, troughcolor=BG3, relief='flat', bd=0)
        self.log = tk.Text(log_frm, bg=BG3, fg=MUTED, font=('Consolas', 8),
                           relief='flat', bd=0, highlightthickness=0,
                           state='disabled', yscrollcommand=log_sb.set)
        log_sb.config(command=self.log.yview)
        self.log.pack(side='left', fill='both', expand=True, padx=6, pady=4)
        log_sb.pack(side='right', fill='y')

    # ── Widgets factory ────────────────────────────────────────────────────────
    def _card(self, parent, title: str) -> tk.Frame:
        outer = tk.Frame(parent, bg=BG)
        outer.pack(fill='both', expand=True, pady=(0, 12))
        tk.Label(outer, text=title, bg=BG, fg=MUTED,
                 font=('Segoe UI', 9, 'bold')).pack(anchor='w', pady=(0, 4))
        inner = tk.Frame(outer, bg=BG2, bd=0,
                         highlightbackground=BORDER, highlightthickness=1)
        inner.pack(fill='both', expand=True)
        pad = tk.Frame(inner, bg=BG2)
        pad.pack(fill='both', expand=True, padx=12, pady=10)
        return pad

    def _btn(self, parent, text: str, cmd, color: str) -> tk.Button:
        return tk.Button(parent, text=text, command=cmd,
                         bg=BG3, fg=color, activebackground=BORDER,
                         activeforeground=color, relief='flat', bd=0,
                         font=('Segoe UI', 10, 'bold'),
                         padx=12, pady=6, cursor='hand2')

    def _stat_row(self, parent, label: str, value: str) -> tk.Label:
        row = tk.Frame(parent, bg=BG2)
        row.pack(fill='x', pady=2)
        tk.Label(row, text=label, bg=BG2, fg=MUTED,
                 font=('Segoe UI', 9)).pack(side='left')
        lbl = tk.Label(row, text=value, bg=BG2, fg=TEXT,
                       font=('Segoe UI', 9, 'bold'))
        lbl.pack(side='right')
        return lbl

    # ── Actions ────────────────────────────────────────────────────────────────
    def add_files(self):
        paths = filedialog.askopenfilenames(
            title='Выбери JSON-файлы', initialdir=str(Path.home() / 'Downloads'),
            filetypes=[('Telegram JSON', 'user-*-messages.json'),
                       ('JSON files', '*.json'), ('All', '*.*')])
        for p in paths:
            if p not in self.files:
                self.files.append(p)
        self._refresh_list()

    def add_folder(self):
        folder = filedialog.askdirectory(title='Выбери папку с JSON-файлами',
                                         initialdir=str(Path.home() / 'Downloads'))
        if folder:
            found = sorted(Path(folder).glob('user-*-messages.json'))
            if not found:
                found = sorted(Path(folder).glob('*.json'))
            for f in found:
                p = str(f)
                if p not in self.files:
                    self.files.append(p)
                    self.output_dir.set(folder)
            self._refresh_list()

    def clear_files(self):
        self.files.clear()
        self._refresh_list()

    def pick_output(self):
        d = filedialog.askdirectory(title='Папка для сохранения отчёта')
        if d:
            self.output_dir.set(d)

    def _remove_selected(self, _event=None):
        sel = self.listbox.curselection()
        for i in reversed(sel):
            self.files.pop(i)
        self._refresh_list()

    def _refresh_list(self):
        self.listbox.delete(0, 'end')
        for f in self.files:
            self.listbox.insert('end', Path(f).name)
        n = len(self.files)
        self.file_count.config(text=f'{n} файл{"ов" if n!=1 else ""}')
        self.stat_files.config(text=str(n))
        est = max(1, n * 2)
        self.stat_est.config(text=f'~{est} сек')

    def _on_mode(self):
        mode = self.mode.get()
        self.stat_mode.config(text='Аудитория' if mode == 'audience' else 'Персоны')
        self.mode_hint.config(
            text='Генерирует один общий HTML-отчёт по аудитории'
            if mode == 'audience'
            else 'Генерирует отдельный HTML-отчёт для каждого пользователя')

    # ── Run ────────────────────────────────────────────────────────────────────
    def run(self):
        if self.running:
            return
        if not self.files:
            messagebox.showwarning('Нет файлов', 'Добавь хотя бы один JSON-файл.')
            return
        self.running = True
        self.result_path = None
        self.run_btn.config(state='disabled')
        self.open_btn.config(state='disabled')
        self.progress.start(12)
        self.status('⏳ Анализ запущен...', ACCENT)
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        try:
            out_dir = self.output_dir.get()
            mode    = self.mode.get()

            if mode == 'audience':
                self._log('▶ Запуск audience_report.py...')
                out_file = str(Path(out_dir) / 'audience_report.html')
                cmd = [sys.executable,
                       str(SCRIPT_DIR / 'audience_report.py'),
                       *self.files,
                       '--out', out_file]
                result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
                self._log(result.stderr.strip())
                if result.stdout.strip():
                    self.result_path = result.stdout.strip().split('\n')[-1]
                else:
                    self.result_path = out_file
                self.after(0, lambda: self.status(f'✅ Готово! {Path(self.result_path).name}', ACCENT4))

            else:  # persona — one report per file
                paths = []
                for i, f in enumerate(self.files):
                    self._log(f'[{i+1}/{len(self.files)}] {Path(f).name}')
                    self.after(0, lambda n=i+1: self.status(f'⏳ Файл {n}/{len(self.files)}...', ACCENT))
                    out_file = str(Path(out_dir) / (Path(f).stem + '_report.html'))
                    cmd = [sys.executable,
                           str(SCRIPT_DIR / 'persona_report.py'),
                           f, '--out', out_file]
                    result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
                    self._log(result.stderr.strip())
                    paths.append(out_file)
                self.result_path = paths[0] if paths else None
                self.after(0, lambda: self.status(f'✅ {len(paths)} отчётов готово!', ACCENT4))

        except Exception as e:
            self._log(f'ERROR: {e}')
            self.after(0, lambda: self.status(f'❌ Ошибка: {e}', RED))
        finally:
            self.running = False
            self.after(0, self._done)

    def _done(self):
        self.progress.stop()
        self.run_btn.config(state='normal')
        if self.result_path:
            self.open_btn.config(state='normal')

    def open_result(self):
        if self.result_path and Path(self.result_path).exists():
            webbrowser.open(Path(self.result_path).as_uri())
        else:
            out = Path(self.output_dir.get())
            reports = list(out.glob('*_report.html')) + list(out.glob('audience_report.html'))
            if reports:
                webbrowser.open(reports[-1].as_uri())

    def status(self, msg: str, color: str = MUTED):
        self.status_lbl.config(text=msg, fg=color)

    def _log(self, msg: str):
        def _do():
            self.log.config(state='normal')
            self.log.insert('end', msg + '\n')
            self.log.see('end')
            self.log.config(state='disabled')
        self.after(0, _do)

    def on_close(self):
        if self.running:
            if not messagebox.askyesno('Выход', 'Анализ ещё идёт. Всё равно выйти?'):
                return
        self.destroy()


if __name__ == '__main__':
    app = BananaLauncher()
    app.mainloop()
