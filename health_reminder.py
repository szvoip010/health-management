# -*- coding: utf-8 -*-
"""
健康提醒 v2 - Windows桌面健康提醒软件
功能: 喝水/运动/护眼/久坐提醒 + 每日活动打卡
窗口可缩放 | 大字体 | 深色主题
"""
import os, sys

_tcl_base = os.path.join(os.path.dirname(sys.executable), "tcl")
if os.path.isdir(_tcl_base):
    _tcl = os.path.join(_tcl_base, "tcl8.6")
    _tk  = os.path.join(_tcl_base, "tk8.6")
    if os.path.isdir(_tcl): os.environ["TCL_LIBRARY"] = _tcl
    if os.path.isdir(_tk):  os.environ["TK_LIBRARY"]  = _tk

import tkinter as tk
from tkinter import ttk, messagebox
import json, time, threading
from datetime import datetime

APP_NAME   = "健康提醒"
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

C = dict(
    bg    = "#1e1e2e",
    card  = "#313244",
    card2 = "#45475a",
    text  = "#cdd6f4",
    dim   = "#a6adc8",
    sub   = "#6c7086",
    blue  = "#89b4fa",
    grn   = "#a6e3a1",
    yel   = "#f9e2af",
    red   = "#f38ba8",
    pink  = "#f5c2e7",
    peach = "#fab387",
    teal  = "#94e2d5",
    border= "#585b70",
    input = "#181825",
)

DEF_INTERVALS = dict(
    water   = dict(enabled=True,  minutes=30, label="💧 喝水提醒"),
    exercise= dict(enabled=True,  minutes=60, label="🏃 运动提醒"),
    eye     = dict(enabled=True,  minutes=20, label="👁 眼保健操"),
    sit     = dict(enabled=True,  minutes=45, label="🪑 久坐提醒"),
)
DEF_ACTIVITIES = [
    dict(id="pushup",   name="俯卧撑",  unit="个",   target=30,  icon="💪"),
    dict(id="dumbbell", name="哑铃",    unit="分钟", target=10,  icon="🏋"),
    dict(id="study",    name="学习",    unit="分钟", target=50,  icon="📚"),
]
DEF_CFG = dict(
    intervals   = DEF_INTERVALS,
    activities  = DEF_ACTIVITIES,
    auto_start  = False,
    stats       = dict(water_today=0, exercise_today=0,
                      eye_today=0, sit_breaks_today=0, last_reset_date=""),
    activity_log= dict(),
)


# ──────────────────────────────────────────────
class HealthReminderApp:
    def __init__(self):
        self.cfg = self._load_cfg()
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.geometry("900x950")
        self.root.minsize(750, 600)
        self.root.configure(bg=C["bg"])
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        try:
            from ctypes import windll, c_int, byref
            windll.shcore.SetProcessDpiAwareness(1)
            hwnd = windll.user32.GetParent(self.root.winfo_id())
            windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, byref(c_int(2)), 4)
        except Exception:
            pass

        self.root.update_idletasks()
        x = (self.root.winfo_screenwidth()  - 900) // 2
        y = (self.root.winfo_screenheight() - 950) // 2
        self.root.geometry(f"900x950+{x}+{y}")

        self.timers  = {}
        self.running = True
        self._build()
        self._reset_daily()
        self._start_all_timers()
        self._refresh_stats()

    # ── 构建界面 ─────────────────────────────
    def _build(self):
        # 标题栏
        hdr = tk.Frame(self.root, bg=C["bg"])
        hdr.pack(fill=tk.X, padx=30, pady=(18, 8))
        tk.Label(hdr, text="🏥 健康提醒",
                 font=("Microsoft YaHei UI", 28, "bold"),
                 fg=C["text"], bg=C["bg"]).pack(side=tk.LEFT)
        dnames = ["周一","周二","周三","周四","周五","周六","周日"]
        ds = datetime.now().strftime(f"%Y年%m月%d日  {dnames[datetime.now().weekday()]}")
        tk.Label(hdr, text=ds, font=("Microsoft YaHei UI", 13),
                 fg=C["sub"], bg=C["bg"]).pack(side=tk.RIGHT, pady=(14,0))

        # 标签页
        st = ttk.Style()
        st.theme_use("default")
        st.configure("TNotebook", background=C["bg"], borderwidth=0)
        st.configure("TNotebook.Tab",
                     font=("Microsoft YaHei UI", 14, "bold"),
                     padding=[20, 10],
                     background=C["card"], foreground=C["dim"])
        st.map("TNotebook.Tab",
               background=[("selected", C["bg"])],
               foreground=[("selected", C["blue"])])
        st.configure("TFrame", background=C["bg"])

        nb = ttk.Notebook(self.root, style="TNotebook")
        nb.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

        self.tab_remind  = tk.Frame(nb, bg=C["bg"])
        self.tab_activity = tk.Frame(nb, bg=C["bg"])
        nb.add(self.tab_remind,  text="  ⏱ 提醒设置  ")
        nb.add(self.tab_activity, text="  📋 每日活动  ")

        self._build_remind_tab()
        self._build_activity_tab()

    # ── Tab1：提醒设置 ───────────────────────
    def _build_remind_tab(self):
        tab = self.tab_remind
        canvas = tk.Canvas(tab, bg=C["bg"], highlightthickness=0)
        vbar   = ttk.Scrollbar(tab, orient=tk.VERTICAL, command=canvas.yview)
        canvas.configure(yscrollcommand=vbar.set)
        vbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        inner = tk.Frame(canvas, bg=C["bg"])
        canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>",
                   lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",
                    lambda e: canvas.itemconfig(canvas.find_all(), width=e.width-20))

        self._build_stats_card(inner)
        self._build_remind_cards(inner)

        # 底部操作栏
        bot = tk.Frame(inner, bg=C["bg"])
        bot.pack(fill=tk.X, pady=(18, 10))
        av = tk.BooleanVar(value=self.cfg.get("auto_start", False))
        tk.Checkbutton(bot, text="开机自启", variable=av,
                       font=("Microsoft YaHei UI", 13),
                       fg=C["dim"], bg=C["bg"], selectcolor=C["input"],
                       activebackground=C["bg"], activeforeground=C["text"],
                       command=lambda: self._toggle_autostart(av.get())
                       ).pack(side=tk.LEFT)
        tk.Button(bot, text="重置今日统计",
                  font=("Microsoft YaHei UI", 13, "bold"),
                  fg=C["red"], bg=C["card2"],
                  activebackground=C["border"], activeforeground=C["red"],
                  relief=tk.FLAT, padx=20, pady=8,
                  cursor="hand2",
                  command=self._reset_stats).pack(side=tk.RIGHT)

    def _build_stats_card(self, parent):
        card = tk.Frame(parent, bg=C["card"],
                        highlightbackground=C["border"], highlightthickness=1)
        card.pack(fill=tk.X, padx=10, pady=(0, 14))
        tk.Label(card, text="📊 今日统计",
                 font=("Microsoft YaHei UI", 14, "bold"),
                 fg=C["blue"], bg=C["card"]).pack(anchor=tk.W, padx=20, pady=(14, 10))
        row = tk.Frame(card, bg=C["card"])
        row.pack(fill=tk.X, padx=10, pady=(0, 14))
        for i in range(4): row.columnconfigure(i, weight=1)

        self.stat_labels = {}
        items = [
            ("💧 喝水", "water_today",   C["blue"]),
            ("🏃 运动", "exercise_today", C["grn"]),
            ("👁 护眼", "eye_today",     C["yel"]),
            ("🪑 站起", "sit_breaks_today", C["red"]),
        ]
        for i, (lbl, key, clr) in enumerate(items):
            f = tk.Frame(row, bg=C["card"])
            f.grid(row=0, column=i, padx=12)
            tk.Label(f, text=lbl, font=("Microsoft YaHei UI", 12),
                     fg=C["dim"], bg=C["card"]).pack()
            l = tk.Label(f, text="0",
                          font=("Microsoft YaHei UI", 30, "bold"),
                          fg=clr, bg=C["card"])
            l.pack()
            self.stat_labels[key] = l
            tk.Label(f, text="次", font=("Microsoft YaHei UI", 12),
                     fg=C["sub"], bg=C["card"]).pack()

    def _build_remind_cards(self, parent):
        color_map = dict(water=C["blue"], exercise=C["grn"],
                         eye=C["yel"], sit=C["red"])
        self.interval_vars    = {}
        self.progress_vars    = {}
        self.countdown_labels= {}

        tk.Label(parent, text="⏱ 提醒间隔设置",
                 font=("Microsoft YaHei UI", 16, "bold"),
                 fg=C["text"], bg=C["bg"]).pack(anchor=tk.W, padx=10, pady=(14, 10))

        for key, info in self.cfg["intervals"].items():
            self._remind_card(parent, key, info, color_map.get(key, C["blue"]))

    def _remind_card(self, parent, key, info, color):
        card = tk.Frame(parent, bg=C["card"],
                        highlightbackground=C["border"], highlightthickness=1)
        card.pack(fill=tk.X, padx=10, pady=4)

        # 第一行：标签 + 开关
        r1 = tk.Frame(card, bg=C["card"])
        r1.pack(fill=tk.X, padx=16, pady=(12, 0))
        tk.Label(r1, text=info["label"],
                 font=("Microsoft YaHei UI", 15, "bold"),
                 fg=color, bg=C["card"]).pack(side=tk.LEFT)

        sw = tk.Canvas(r1, width=56, height=30, highlightthickness=0,
                        cursor="hand2",
                        bg=color if info["enabled"] else C["card2"])
        sw.pack(side=tk.RIGHT, pady=(4,0))
        knob = sw.create_oval(4, 4, 24, 24, fill="white", outline="")

        st = {"on": info["enabled"]}
        def _toggle(ev=None, k=key, s=sw, n=knob, c=color):
            st["on"] = not st["on"]
            self.cfg["intervals"][k]["enabled"] = st["on"]
            if st["on"]:
                s.configure(bg=c)
                s.coords(n, 28, 4, 52, 24)
                self._start_timer(k)
            else:
                s.configure(bg=C["card2"])
                s.coords(n, 4, 4, 24, 24)
                self._stop_timer(k)
            self._save_cfg()
        sw.bind("<Button-1>", _toggle)
        if st["on"]:
            sw.coords(knob, 28, 4, 52, 24)

        # 第二行：间隔调节
        r2 = tk.Frame(card, bg=C["card"])
        r2.pack(fill=tk.X, padx=16, pady=(10, 0))
        tk.Label(r2, text="间隔 ", font=("Microsoft YaHei UI", 12),
                 fg=C["dim"], bg=C["card"]).pack(side=tk.LEFT)

        iv = tk.IntVar(value=info["minutes"])
        self.interval_vars[key] = iv

        def _mk_btn(k, v, d):
            def _cmd():
                nv = max(5, min(180, v.get() + d))
                v.set(nv)
                self.cfg["intervals"][k]["minutes"] = nv
                self._save_cfg()
                if self.cfg["intervals"][k]["enabled"]:
                    self._start_timer(k)
            return _cmd

        for txt, d in [("−", -5), ("+", +5)]:
            tk.Button(r2, text=txt, font=("Microsoft YaHei UI", 14, "bold"),
                      fg=C["text"], bg=C["card2"],
                      activebackground=C["border"],
                      activeforeground=C["text"],
                      relief=tk.FLAT, width=3, cursor="hand2",
                      command=_mk_btn(key, iv, d)
                      ).pack(side=tk.LEFT, padx=4)

        tk.Label(r2, textvariable=iv,
                 font=("Microsoft YaHei UI", 18, "bold"),
                 fg=C["text"], bg=C["card"], width=4
                 ).pack(side=tk.LEFT, padx=4)
        tk.Label(r2, text="分钟", font=("Microsoft YaHei UI", 12),
                 fg=C["dim"], bg=C["card"]).pack(side=tk.LEFT)

        # 进度条
        pstyle = f"{key}.Horizontal.TProgressbar"
        ttk.Style().configure(pstyle, troughcolor=C["input"],
                              background=color, thickness=10)
        pv = tk.DoubleVar(value=0)
        self.progress_vars[key] = pv
        ttk.Progressbar(card, variable=pv, maximum=100, style=pstyle
                        ).pack(fill=tk.X, padx=16, pady=(12, 0))
        cl = tk.Label(card, text="", font=("Consolas", 12),
                       fg=C["sub"], bg=C["card"])
        cl.pack(anchor=tk.E, padx=16, pady=(4, 10))
        self.countdown_labels[key] = cl

    # ── Tab2：每日活动 ───────────────────────
    def _build_activity_tab(self):
        tab = self.tab_activity
        top = tk.Frame(tab, bg=C["bg"])
        top.pack(fill=tk.X, padx=10, pady=12)
        tk.Label(top, text="📋 每日活动打卡",
                 font=("Microsoft YaHei UI", 16, "bold"),
                 fg=C["text"], bg=C["bg"]).pack(side=tk.LEFT)
        tk.Button(top, text="＋ 添加活动",
                  font=("Microsoft YaHei UI", 12, "bold"),
                  fg=C["bg"], bg=C["teal"],
                  activebackground="#b4ece6",
                  activeforeground=C["bg"], relief=tk.FLAT,
                  padx=16, pady=6, cursor="hand2",
                  command=self._add_activity_dialog
                  ).pack(side=tk.RIGHT)

        # 滚动区
        canvas = tk.Canvas(tab, bg=C["bg"], highlightthickness=0)
        vbar   = ttk.Scrollbar(tab, orient=tk.VERTICAL, command=canvas.yview)
        canvas.configure(yscrollcommand=vbar.set)
        vbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10)

        self.activity_inner = tk.Frame(canvas, bg=C["bg"])
        canvas.create_window((0, 0), window=self.activity_inner, anchor="nw")
        self.activity_inner.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind(
            "<Configure>",
            lambda e: canvas.itemconfig(canvas.find_all(), width=e.width-20))

        self._refresh_activity_list()

    def _refresh_activity_list(self):
        for w in self.activity_inner.winfo_children():
            w.destroy()
        today = datetime.now().strftime("%Y-%m-%d")
        log = self.cfg.get("activity_log", {}).get(today, {})

        if not self.cfg.get("activities"):
            tk.Label(self.activity_inner,
                     text="暂无活动，点击右上角「添加活动」",
                     font=("Microsoft YaHei UI", 14),
                     fg=C["sub"], bg=C["bg"]
                     ).pack(pady=50)
            return

        for i, act in enumerate(self.cfg["activities"]):
            self._activity_card(self.activity_inner, act, log, i)

    def _activity_card(self, parent, act, log, idx):
        color = [C["blue"], C["grn"], C["yel"], C["red"],
                 C["pink"], C["peach"], C["teal"]][idx % 7]
        card = tk.Frame(parent, bg=C["card"],
                        highlightbackground=C["border"], highlightthickness=1)
        card.pack(fill=tk.X, padx=10, pady=5)

        # 第一行
        r1 = tk.Frame(card, bg=C["card"])
        r1.pack(fill=tk.X, padx=16, pady=(12, 0))
        tk.Label(r1, text=f"{act['icon']} {act['name']}",
                 font=("Microsoft YaHei UI", 15, "bold"),
                 fg=color, bg=C["card"]).pack(side=tk.LEFT)
        tk.Button(r1, text="✕", font=("Microsoft YaHei UI", 12, "bold"),
                  fg=C["sub"], bg=C["card"], borderwidth=0,
                  activebackground=C["card"],
                  activeforeground=C["red"],
                  cursor="hand2",
                  command=lambda a=act: self._del_activity(a)
                  ).pack(side=tk.RIGHT, pady=(4,0))

        # 第二行：目标 + 进度条
        r2 = tk.Frame(card, bg=C["card"])
        r2.pack(fill=tk.X, padx=16, pady=(10, 0))
        tk.Label(r2, text=f"目标：{act['target']}{act['unit']}",
                 font=("Microsoft YaHei UI", 12),
                 fg=C["dim"], bg=C["card"]).pack(side=tk.LEFT)

        done = log.get(act["id"], 0)
        pct  = min(100, int(done / act["target"] * 100)) if act["target"] else 0

        pstyle = f"act.{act['id']}.Horizontal.TProgressbar"
        ttk.Style().configure(pstyle, troughcolor=C["input"],
                              background=color, thickness=12)
        pv = tk.DoubleVar(value=pct)
        ttk.Progressbar(r2, variable=pv, maximum=100, style=pstyle,
                         length=300).pack(side=tk.LEFT, padx=(14, 10))
        tk.Label(r2, text=f"{pct}%", font=("Consolas", 13, "bold"),
                 fg=color, bg=C["card"]).pack(side=tk.LEFT)

        # 第三行：完成次数 +/− 按钮
        r3 = tk.Frame(card, bg=C["card"])
        r3.pack(fill=tk.X, padx=16, pady=(10, 0))
        tk.Label(r3, text="已完成：", font=("Microsoft YaHei UI", 12),
                 fg=C["dim"], bg=C["card"]).pack(side=tk.LEFT)

        val_lbl = tk.Label(r3, text=str(done),
                           font=("Microsoft YaHei UI", 22, "bold"),
                           fg=color, bg=C["card"])
        val_lbl.pack(side=tk.LEFT, padx=10)

        tk.Label(r3, text=act["unit"], font=("Microsoft YaHei UI", 12),
                 fg=C["sub"], bg=C["card"]).pack(side=tk.LEFT)

        def _adj(a, d, vl, p, act_id=act["id"]):
            def _cmd():
                today2 = datetime.now().strftime("%Y-%m-%d")
                al = self.cfg.setdefault("activity_log", {})
                td = al.setdefault(today2, {})
                cur = td.get(act_id, 0)
                nv  = max(0, cur + d)
                td[act_id] = nv
                self._save_cfg()
                vl.config(text=str(nv))
                pct2 = min(100, int(nv / a["target"] * 100)) if a["target"] else 0
                p.set(pct2)
            return _cmd

        for txt, d in [("−", -1), ("+", +1)]:
            tk.Button(r3, text=txt, font=("Microsoft YaHei UI", 16, "bold"),
                      fg=C["text"], bg=C["card2"],
                      activebackground=C["border"],
                      activeforeground=C["text"],
                      relief=tk.FLAT, width=3, cursor="hand2",
                      command=_adj(act, d, val_lbl, pv)
                      ).pack(side=tk.LEFT, padx=3)

        tk.Button(r3, text="✓ 完成！",
                  font=("Microsoft YaHei UI", 12, "bold"),
                  fg=C["bg"], bg=color,
                  activebackground="#b4d0fb",
                  activeforeground=C["bg"], relief=tk.FLAT,
                  padx=14, pady=4, cursor="hand2",
                  command=_adj(act, act["target"] - done, val_lbl, pv)
                  ).pack(side=tk.RIGHT, padx=(10,0))

    # ── 添加活动对话框 ────────────────────────
    def _add_activity_dialog(self):
        dlg = tk.Toplevel(self.root)
        dlg.title("添加活动")
        dlg.geometry("460x380")
        dlg.resizable(False, False)
        dlg.configure(bg=C["card"])
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.attributes("-topmost", True)

        dlg.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width()  - 460) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - 380) // 2
        dlg.geometry(f"460x380+{x}+{y}")

        tk.Label(dlg, text="＋ 添加新活动",
                 font=("Microsoft YaHei UI", 18, "bold"),
                 fg=C["teal"], bg=C["card"]).pack(pady=(24, 18))

        frm = tk.Frame(dlg, bg=C["card"])
        frm.pack(padx=36, fill=tk.X)
        frm.columnconfigure(1, weight=1)

        icon_var  = tk.StringVar(value="💪")
        name_var  = tk.StringVar(value="")
        unit_var  = tk.StringVar(value="个")
        target_var= tk.IntVar(value=30)

        rows = [
            ("图标：", icon_var,  4,  "Segoe UI Emoji", 14),
            ("名称：", name_var, 16,  "Microsoft YaHei UI", 12),
            ("单位：", unit_var,  8,  "Microsoft YaHei UI", 12),
        ]
        for r, (lbl, var, w, font, fs) in enumerate(rows):
            tk.Label(frm, text=lbl, font=("Microsoft YaHei UI", 13),
                     fg=C["dim"], bg=C["card"]
                     ).grid(row=r, column=0, sticky="w", pady=8)
            tk.Entry(frm, textvariable=var,
                     font=(font, fs),
                     bg=C["input"], fg=C["text"],
                     relief=tk.FLAT,
                     insertbackground=C["text"],
                     width=w
                     ).grid(row=r, column=1, sticky="ew", pady=8, padx=(8,0))

        # 目标行（带＋／−按钮）
        tk.Label(frm, text="目标：", font=("Microsoft YaHei UI", 13),
                 fg=C["dim"], bg=C["card"]
                 ).grid(row=3, column=0, sticky="w", pady=8)
        t_frame = tk.Frame(frm, bg=C["card"])
        t_frame.grid(row=3, column=1, sticky="w", pady=8, padx=(8,0))
        for txt, d in [("−", -5), ("+", +5)]:
            tk.Button(t_frame, text=txt,
                      font=("Microsoft YaHei UI", 13, "bold"),
                      fg=C["text"], bg=C["card2"], relief=tk.FLAT, width=3,
                      command=lambda dv=d: target_var.set(
                          max(1, target_var.get() + dv))
                      ).pack(side=tk.LEFT, padx=2)
        tk.Label(t_frame, textvariable=target_var,
                 font=("Microsoft YaHei UI", 16, "bold"),
                 fg=C["text"], bg=C["card"], width=5
                 ).pack(side=tk.LEFT, padx=6)
        tk.Label(t_frame, textvariable=unit_var,
                 font=("Microsoft YaHei UI", 11),
                 fg=C["sub"], bg=C["card"]).pack(side=tk.LEFT)

        # 按钮
        bf = tk.Frame(dlg, bg=C["card"])
        bf.pack(pady=(28, 0))
        tk.Button(bf, text="取消",
                  font=("Microsoft YaHei UI", 13),
                  fg=C["dim"], bg=C["card2"],
                  activebackground=C["border"],
                  activeforeground=C["dim"], relief=tk.FLAT,
                  padx=24, pady=8, cursor="hand2",
                  command=dlg.destroy).pack(side=tk.LEFT, padx=10)
        def _do_add():
            nm = name_var.get().strip()
            if not nm:
                messagebox.showwarning("提示", "请输入活动名称", parent=dlg)
                return
            new = dict(id=nm, name=nm,
                       unit=unit_var.get().strip() or "个",
                       target=max(1, target_var.get()),
                       icon=icon_var.get() or "💪")
            self.cfg.setdefault("activities", []).append(new)
            self._save_cfg()
            self._refresh_activity_list()
            dlg.destroy()
        tk.Button(bf, text="确认添加",
                  font=("Microsoft YaHei UI", 13, "bold"),
                  fg=C["bg"], bg=C["teal"],
                  activebackground="#b4ece6",
                  activeforeground=C["bg"], relief=tk.FLAT,
                  padx=24, pady=8, cursor="hand2",
                  command=_do_add).pack(side=tk.LEFT, padx=10)

    def _del_activity(self, act):
        if messagebox.askyesno("确认删除",
                                f"确定删除活动「{act['name']}」？",
                                parent=self.root):
            self.cfg["activities"] = [a for a in self.cfg["activities"]
                                      if a["id"] != act["id"]]
            self._save_cfg()
            self._refresh_activity_list()

    # ── 计时器 ───────────────────────────────
    def _start_all_timers(self):
        for k, info in self.cfg["intervals"].items():
            if info["enabled"]:
                self._start_timer(k)

    def _start_timer(self, key):
        self._stop_timer(key)
        mins = self.cfg["intervals"][key]["minutes"]
        self.timers[key] = dict(start=time.time(), dur=mins*60, stop=False)

        def _loop():
            while self.running and not self.timers.get(key, {}).get("stop", True):
                if not self.cfg["intervals"][key]["enabled"]: break
                el  = time.time() - self.timers[key]["start"]
                rem = max(0, self.timers[key]["dur"] - el)
                pct = min((el / self.timers[key]["dur"]) * 100, 100)
                try:
                    self.root.after(0, self._upd_ui, key, pct, rem)
                except Exception:
                    break
                if rem <= 0:
                    self.root.after(0, self._trigger, key)
                    break
                time.sleep(0.5)
        t = threading.Thread(target=_loop, daemon=True); t.start()

    def _stop_timer(self, key):
        if key in self.timers:
            self.timers[key]["stop"] = True

    def _upd_ui(self, key, pct, rem):
        try:
            self.progress_vars[key].set(pct)
            m, s = divmod(int(rem), 60)
            self.countdown_labels[key].config(text=f"{m:02d}:{s:02d}")
        except tk.TclError:
            pass

    def _trigger(self, key):
        msgs = dict(
            water    = "💧 该喝水啦！\n建议喝200-300ml温水。",
            exercise = "🏃 该运动啦！\n站起来活动一下，做几个拉伸动作。",
            eye      = "👁 20-20-20护眼时间！\n看6米外的物体20秒，让眼睛休息。",
            sit      = "🪑 该站起来啦！\n久坐伤身，走动几分钟放松一下。",
        )
        sk = key + "_today"
        self.cfg["stats"][sk] = self.cfg["stats"].get(sk, 0) + 1
        self._save_cfg()
        self._refresh_stats()
        self._popup(self.cfg["intervals"][key]["label"],
                    msgs.get(key, "该休息了！"))
        if self.cfg["intervals"][key]["enabled"]:
            self._start_timer(key)

    def _popup(self, title, msg):
        p = tk.Toplevel(self.root)
        p.title("提醒")
        p.geometry("440x240")
        p.resizable(False, False)
        p.configure(bg=C["card"])
        p.attributes("-topmost", True)
        p.transient(self.root)
        p.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width()  - 440) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - 240) // 2
        p.geometry(f"440x240+{x}+{y}")

        tk.Label(p, text=title,
                 font=("Microsoft YaHei UI", 18, "bold"),
                 fg=C["blue"], bg=C["card"]).pack(pady=(28, 12))
        tk.Label(p, text=msg, font=("Microsoft YaHei UI", 13),
                 fg=C["text"], bg=C["card"], wraplength=360,
                 justify=tk.CENTER).pack(pady=10)
        tk.Button(p, text="好的 ✓",
                  font=("Microsoft YaHei UI", 13, "bold"),
                  fg=C["bg"], bg=C["blue"],
                  activebackground="#b4d0fb",
                  activeforeground=C["bg"], relief=tk.FLAT,
                  padx=32, pady=8, cursor="hand2",
                  command=p.destroy).pack(pady=16)
        p.after(30000, lambda: p.destroy() if p.winfo_exists() else None)
        p.grab_set()

    def _refresh_stats(self):
        for k, lbl in self.stat_labels.items():
            lbl.config(text=str(self.cfg["stats"].get(k, 0)))

    # ── 配置读写 ─────────────────────────────
    def _load_cfg(self):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            for k, v in DEF_CFG.items():
                if k not in cfg:
                    cfg[k] = v if not isinstance(v, dict) else dict(v)
                elif isinstance(v, dict):
                    for kk, vv in v.items():
                        if kk not in cfg[k]: cfg[k][kk] = vv
            return cfg
        except (FileNotFoundError, json.JSONDecodeError):
            cfg = json.loads(json.dumps(DEF_CFG))
            self._save_cfg(cfg)
            return cfg

    def _save_cfg(self, cfg=None):
        c = cfg or self.cfg
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(c, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _toggle_autostart(self, on):
        self.cfg["auto_start"] = on
        self._save_cfg()
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                 r"Software\Microsoft\Windows\CurrentVersion\Run",
                                 0, winreg.KEY_SET_VALUE)
            if on:
                cmd = f'"{sys.executable}" "{os.path.abspath(__file__)}"'
                winreg.SetValueEx(key, "HealthReminder", 0,
                                  winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, "HealthReminder")
                except FileNotFoundError:
                    pass
            winreg.CloseKey(key)
        except Exception:
            pass

    def _reset_daily(self):
        today = datetime.now().strftime("%Y-%m-%d")
        if self.cfg["stats"].get("last_reset_date") != today:
            for k in ["water_today","exercise_today","eye_today","sit_breaks_today"]:
                self.cfg["stats"][k] = 0
            self.cfg["stats"]["last_reset_date"] = today
            self._save_cfg()

    def _reset_stats(self):
        for k in ["water_today","exercise_today","eye_today","sit_breaks_today"]:
            self.cfg["stats"][k] = 0
        self._save_cfg()
        self._refresh_stats()

    def on_close(self):
        self.running = False
        self.root.quit()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = HealthReminderApp()
    app.run()
