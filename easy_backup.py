#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""easy_backup.py - Γραφικό περιβάλλον του Easy Backup για ηλικιωμένους."""

import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import backup_core as core

BG = "#eef1f4"
CARD = "#ffffff"
TEXT_DARK = "#1f2d3d"
TEXT_MUTED = "#546e7a"
GREEN = "#2e7d32"
GREEN_ACTIVE = "#1b5e20"
BLUE = "#1565c0"
BLUE_ACTIVE = "#0d47a1"
RED = "#c62828"
RED_ACTIVE = "#8e1c1c"
ORANGE = "#ef6c00"
GREY = "#cfd8dc"

FONT = "Segoe UI"


def center_on(win, parent):
    win.update_idletasks()
    try:
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        pw, ph = parent.winfo_width(), parent.winfo_height()
    except tk.TclError:
        return
    width, height = win.winfo_width(), win.winfo_height()
    screen_w = win.winfo_screenwidth()
    screen_h = win.winfo_screenheight()
    x = max(0, min(px + (pw - width) // 2, screen_w - width))
    y = max(0, min(py + (ph - height) // 2, screen_h - height))
    win.geometry(f"+{x}+{y}")


def show_big_message(parent, title, heading, body="", kind="info"):
    colors = {"info": BLUE, "success": GREEN, "warning": ORANGE, "error": RED}
    accent = colors.get(kind, BLUE)
    win = tk.Toplevel(parent)
    win.title(title)
    win.configure(bg=BG)
    win.transient(parent)
    win.resizable(False, False)
    win.grab_set()

    frame = tk.Frame(win, bg=BG, padx=30, pady=26)
    frame.pack(fill=tk.BOTH, expand=True)
    tk.Label(frame, text=heading, font=(FONT, 21, "bold"), bg=BG, fg=accent,
             wraplength=560, justify=tk.CENTER).pack(pady=(0, 16))
    if body:
        tk.Label(frame, text=body, font=(FONT, 14), bg=BG, fg=TEXT_DARK,
                 wraplength=560, justify=tk.LEFT).pack(pady=(0, 22))
    btn = tk.Button(frame, text="ΕΝΤΑΞΕΙ", font=(FONT, 16, "bold"),
                    bg=accent, fg="white", activebackground=accent,
                    activeforeground="white", relief=tk.RAISED, bd=3,
                    padx=40, pady=10, cursor="hand2", command=win.destroy)
    btn.pack()
    win.bind("<Return>", lambda e: win.destroy())
    win.bind("<Escape>", lambda e: win.destroy())
    center_on(win, parent)
    btn.focus_set()
    win.wait_window()


def attach_tooltip(widget, text):
    tip = {"window": None}

    def show(event):
        if tip["window"] is not None:
            return
        win = tk.Toplevel(widget)
        win.wm_overrideredirect(True)
        win.attributes("-topmost", True)
        x = widget.winfo_rootx()
        y = widget.winfo_rooty() + widget.winfo_height() + 4
        win.geometry(f"+{x}+{y}")
        tk.Label(win, text=text, font=(FONT, 9), bg="#37474f", fg="white",
                 padx=8, pady=3).pack()
        tip["window"] = win

    def hide(event):
        if tip["window"] is not None:
            tip["window"].destroy()
            tip["window"] = None

    widget.bind("<Enter>", show)
    widget.bind("<Leave>", hide)
    widget.bind("<ButtonPress>", hide)


class ScrollableFrame(tk.Frame):
    def __init__(self, parent, bg=BG):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._on_inner_config)
        self.canvas.bind("<Configure>", self._on_canvas_config)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
        self.bind("<Destroy>", self._on_destroy)

    def _on_inner_config(self, event):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_config(self, event):
        self.canvas.itemconfigure(self._window, width=event.width)

    def _on_mousewheel(self, event):
        if self.winfo_ismapped():
            self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def _on_destroy(self, event):
        if event.widget is self:
            try:
                self.canvas.unbind_all("<MouseWheel>")
            except tk.TclError:
                pass


class BackupApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Easy Backup")
        self.root.geometry("860x740")
        self.root.minsize(720, 640)
        self.root.configure(bg=BG)

        self.settings = core.load_settings()
        self.is_running = False
        self.task = None
        self.worker = None
        self.action_buttons = []

        self.create_widgets()
        self.refresh_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def create_widgets(self):
        top = tk.Frame(self.root, bg=BG)
        top.pack(fill=tk.X, padx=26, pady=(16, 4))
        tk.Label(top, text="Easy Backup", font=(FONT, 24, "bold"),
                 bg=BG, fg=TEXT_DARK).pack(side=tk.LEFT)
        self.settings_btn = tk.Button(
            top, text="⚙", font=("Segoe UI Symbol", 17),
            bg=BG, fg="#90a4ae", activebackground="#dfe5e8",
            activeforeground=TEXT_DARK, relief=tk.FLAT, bd=0,
            padx=8, pady=0, cursor="hand2", command=self.open_settings)
        self.settings_btn.pack(side=tk.RIGHT)
        attach_tooltip(self.settings_btn, "Ρυθμίσεις")

        self.folders_label = tk.Label(
            self.root, text="", font=(FONT, 11), bg=BG, fg=TEXT_MUTED,
            wraplength=800, justify=tk.LEFT)
        self.folders_label.pack(fill=tk.X, padx=28)

        self.status_label = tk.Label(
            self.root, text="", font=(FONT, 17, "bold"), bg=BG, fg=TEXT_DARK,
            wraplength=800, justify=tk.CENTER)
        self.status_label.pack(fill=tk.X, padx=20, pady=(10, 12))

        self.actions_frame = tk.Frame(self.root, bg=BG)
        self.actions_frame.pack(fill=tk.X, padx=28, pady=(0, 12))

        progress_frame = tk.Frame(self.root, bg=BG)
        progress_frame.pack(fill=tk.X, padx=28)
        self.progress_label = tk.Label(progress_frame, text="", font=(FONT, 13),
                                       bg=BG, fg=TEXT_DARK)
        self.progress_label.pack(anchor=tk.W)
        self.progress = ttk.Progressbar(progress_frame, orient=tk.HORIZONTAL,
                                        mode="determinate")
        self.progress.pack(fill=tk.X, pady=(5, 4))
        self.time_label = tk.Label(progress_frame, text="", font=(FONT, 12),
                                   bg=BG, fg=TEXT_MUTED)
        self.time_label.pack(anchor=tk.W)

        self.cancel_btn = tk.Button(
            self.root, text="✖ ΑΚΥΡΩΣΗ", font=(FONT, 18, "bold"),
            bg=RED, fg="white", activebackground=RED_ACTIVE, activeforeground="white",
            disabledforeground="#e0e0e0", relief=tk.RAISED, bd=4,
            pady=10, cursor="hand2", state=tk.DISABLED, command=self.cancel_backup)
        self.cancel_btn.pack(fill=tk.X, padx=28, pady=(4, 12))

        log_frame = tk.Frame(self.root, bg=BG)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=28, pady=(0, 16))
        tk.Label(log_frame, text="Λεπτομέρειες:", font=(FONT, 11),
                 bg=BG, fg=TEXT_MUTED).pack(anchor=tk.W)
        text_frame = tk.Frame(log_frame, bg=CARD, relief=tk.SUNKEN, bd=1)
        text_frame.pack(fill=tk.BOTH, expand=True, pady=(3, 0))
        scrollbar = tk.Scrollbar(text_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.result_text = tk.Text(text_frame, font=(FONT, 11), bg=CARD,
                                   fg=TEXT_DARK, wrap=tk.WORD, height=5,
                                   relief=tk.FLAT, padx=8, pady=6,
                                   state=tk.DISABLED, yscrollcommand=scrollbar.set)
        self.result_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.result_text.yview)

    def _make_action_button(self, text, bg, active, command):
        return tk.Button(
            self.actions_frame, text=text, font=(FONT, 20, "bold"),
            bg=bg, fg="white", activebackground=active, activeforeground="white",
            relief=tk.RAISED, bd=4, pady=14, cursor="hand2",
            justify=tk.CENTER, command=command)

    def rebuild_action_buttons(self):
        for widget in self.actions_frame.winfo_children():
            widget.destroy()
        self.action_buttons = []
        if self.settings.get("show_two_buttons", True):
            b1 = self._make_action_button(
                "ΑΠΟ ΥΠΟΛΟΓΙΣΤΗ\nΠΡΟΣ USB", GREEN, GREEN_ACTIVE,
                lambda: self.confirm_and_start("to_usb"))
            b2 = self._make_action_button(
                "ΑΠΟ USB\nΠΡΟΣ ΥΠΟΛΟΓΙΣΤΗ", BLUE, BLUE_ACTIVE,
                lambda: self.confirm_and_start("to_pc"))
            b1.pack(fill=tk.X, pady=(0, 10))
            b2.pack(fill=tk.X)
            self.action_buttons = [b1, b2]
        else:
            if self.settings.get("direction", "to_usb") == "to_usb":
                text, bg, active = "ΑΝΤΙΓΡΑΦΗ\nΠΡΟΣ USB", GREEN, GREEN_ACTIVE
                command = lambda: self.confirm_and_start("to_usb")
            else:
                text, bg, active = "ΑΝΤΙΓΡΑΦΗ\nΠΡΟΣ ΥΠΟΛΟΓΙΣΤΗ", BLUE, BLUE_ACTIVE
                command = lambda: self.confirm_and_start("to_pc")
            btn = self._make_action_button(text, bg, active, command)
            btn.pack(fill=tk.X)
            self.action_buttons = [btn]
        if self.is_running:
            for btn in self.action_buttons:
                btn.config(state=tk.DISABLED)

    def refresh_ui(self):
        self.folders_label.config(text=self.get_folders_text())
        self.status_label.config(text=self.get_status_text())
        self.rebuild_action_buttons()

    def get_folders_text(self):
        folders = self.settings.get("source_folders", [])
        if not folders:
            return "Δεν έχουν επιλεγεί φάκελοι. Ανοίξτε τις ΡΥΘΜΙΣΕΙΣ."
        if len(folders) == 1:
            return f"Φάκελος: {folders[0]}"
        return "Φάκελοι:\n" + "\n".join(f"  • {f}" for f in folders)

    def get_status_text(self):
        if not self.settings.get("source_folders"):
            return "Παρακαλώ ορίστε πρώτα τις ρυθμίσεις σας."
        if self.settings.get("show_two_buttons", True):
            return "Διαλέξτε τι θέλετε να κάνετε:"
        if self.settings.get("direction", "to_usb") == "to_usb":
            return "Αντιγραφή από τον Υπολογιστή στο USB"
        return "Αντιγραφή από το USB στον Υπολογιστή"

    def log_result(self, message):
        self.result_text.config(state=tk.NORMAL)
        self.result_text.insert(tk.END, message + "\n")
        self.result_text.see(tk.END)
        self.result_text.config(state=tk.DISABLED)

    def clear_log(self):
        self.result_text.config(state=tk.NORMAL)
        self.result_text.delete("1.0", tk.END)
        self.result_text.config(state=tk.DISABLED)

    def open_settings(self):
        if self.is_running:
            show_big_message(self.root, "Ρυθμίσεις", "ΓΙΝΕΤΑΙ ΑΝΤΙΓΡΑΦΗ",
                             "Δεν μπορείτε να αλλάξετε ρυθμίσεις όσο αντιγράφονται αρχεία.",
                             "warning")
            return
        SettingsWindow(self.root, self.settings, self.on_settings_saved)

    def on_settings_saved(self, new_settings):
        self.settings = new_settings
        try:
            core.save_settings(self.settings)
        except OSError as exc:
            show_big_message(self.root, "Ρυθμίσεις", "ΔΕΝ ΑΠΟΘΗΚΕΥΤΗΚΑΝ",
                             f"Οι ρυθμίσεις δεν αποθηκεύτηκαν.\n\n{exc}", "error")
            return
        self.refresh_ui()
        self.log_result("✓ Οι ρυθμίσεις αποθηκεύτηκαν.")

    def _pick_target_drive(self):
        drives = core.find_usb_drives()
        if not drives:
            show_big_message(
                self.root, "USB", "ΔΕΝ ΒΡΕΘΗΚΕ USB",
                "Συνδέστε το USB drive στον υπολογιστή και δοκιμάστε ξανά.",
                "warning")
            return None
        if len(drives) > 1:
            show_big_message(
                self.root, "USB", "ΒΡΕΘΗΚΑΝ ΠΟΛΛΑ USB",
                "Αφήστε συνδεδεμένο μόνο ένα USB drive.\n\n"
                "Βρέθηκαν: " + ", ".join(drives),
                "warning")
            return None
        return drives[0]

    def confirm_and_start(self, direction):
        if self.is_running:
            return
        folders = list(self.settings.get("source_folders", []))
        if not folders:
            show_big_message(
                self.root, "Ρυθμίσεις", "ΔΕΝ ΕΧΟΥΝ ΟΡΙΣΤΕΙ ΦΑΚΕΛΟΙ",
                "Πατήστε ΡΥΘΜΙΣΕΙΣ και επιλέξτε ποιοι φάκελοι θα αντιγράφονται.",
                "warning")
            return
        copy_mode = self.settings.get("copy_mode", "with_folder")
        if copy_mode == "without_folder" and len(folders) > 1:
            show_big_message(
                self.root, "Ρυθμίσεις", "ΛΑΘΟΣ ΡΥΘΜΙΣΗ",
                "Η επιλογή «Χωρίς φάκελο» λειτουργεί μόνο με έναν φάκελο.\n\n"
                "Ανοίξτε τις ΡΥΘΜΙΣΕΙΣ και αλλάξτε το.",
                "warning")
            return
        target = self._pick_target_drive()
        if not target:
            return
        if self.ask_confirmation(direction, target):
            self.start_backup(direction, target)

    def ask_confirmation(self, direction, target):
        copy_mode = self.settings.get("copy_mode", "with_folder")
        folders = self.settings.get("source_folders", [])
        mode_text = ("με τον φάκελο" if copy_mode == "with_folder"
                     else "χωρίς τον φάκελο (μόνο τα περιεχόμενα)")
        if direction == "to_usb":
            heading = "ΘΑ ΑΝΤΙΓΡΑΦΟΥΝ ΤΑ ΑΡΧΕΙΑ\nΑΠΟ ΤΟΝ ΥΠΟΛΟΓΙΣΤΗ ΣΤΟ USB"
            source_line = "Από:  ο Υπολογιστής"
            dest_line = f"Προς:  {target}"
        else:
            heading = "ΘΑ ΑΝΤΙΓΡΑΦΟΥΝ ΤΑ ΑΡΧΕΙΑ\nΑΠΟ ΤΟ USB ΣΤΟΝ ΥΠΟΛΟΓΙΣΤΗ"
            source_line = f"Από:  {target}"
            dest_line = "Προς:  ο Υπολογιστής"

        win = tk.Toplevel(self.root)
        win.title("Επιβεβαίωση")
        win.geometry("780x650")
        win.resizable(True, True)
        win.minsize(640, 560)
        win.configure(bg=BG)
        win.transient(self.root)
        win.grab_set()

        tk.Label(win, text=heading, font=(FONT, 22, "bold"), bg=BG, fg=TEXT_DARK,
                 justify=tk.CENTER).pack(pady=(24, 16), padx=20)

        btn_frame = tk.Frame(win, bg=BG)
        btn_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=28, pady=(0, 24))

        info_frame = tk.Frame(win, bg=CARD, relief=tk.SUNKEN, bd=2)
        info_frame.pack(fill=tk.BOTH, expand=True, padx=28, pady=(0, 18))
        detail_scroll = tk.Scrollbar(info_frame)
        detail_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        details = tk.Text(info_frame, font=(FONT, 15), bg=CARD, fg=TEXT_DARK,
                          wrap=tk.WORD, relief=tk.FLAT, padx=14, pady=12,
                          height=8, yscrollcommand=detail_scroll.set,
                          state=tk.NORMAL)
        details.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        detail_scroll.config(command=details.yview)
        details.insert(tk.END, "Θα αντιγραφούν οι φάκελοι:\n")
        for folder in folders:
            if direction == "to_pc":
                name = os.path.basename(os.path.normpath(folder))
                details.insert(tk.END, f"  • {name} → {folder}\n")
            else:
                details.insert(tk.END, f"  • {folder}\n")
        details.insert(tk.END, f"\n{source_line}\n{dest_line}\n")
        details.insert(tk.END, f"Τρόπος: {mode_text}\n\n")
        details.insert(tk.END, "Κανένα αρχείο δεν θα διαγραφεί.")
        details.config(state=tk.DISABLED)

        result = {"ok": False}

        def confirm():
            result["ok"] = True
            win.destroy()

        no_btn = tk.Button(btn_frame, text="✖ ΟΧΙ", font=(FONT, 17, "bold"),
                           bg=RED, fg="white", activebackground=RED_ACTIVE,
                           activeforeground="white", relief=tk.RAISED, bd=4,
                           padx=30, pady=12, cursor="hand2", command=win.destroy)
        no_btn.pack(side=tk.RIGHT, padx=(14, 0))
        tk.Button(btn_frame, text="✓ ΝΑΙ, ΞΕΚΙΝΑ", font=(FONT, 17, "bold"),
                  bg=GREEN, fg="white", activebackground=GREEN_ACTIVE,
                  activeforeground="white", relief=tk.RAISED, bd=4,
                  padx=30, pady=12, cursor="hand2",
                  command=confirm).pack(side=tk.RIGHT)

        win.bind("<Escape>", lambda e: win.destroy())
        center_on(win, self.root)
        no_btn.focus_set()
        win.wait_window()
        return result["ok"]

    def start_backup(self, direction, target):
        folders = list(self.settings.get("source_folders", []))
        copy_mode = self.settings.get("copy_mode", "with_folder")

        self.clear_log()
        self.progress["value"] = 0
        self.progress_label.config(text="Προετοιμασία...")
        self.time_label.config(text="")
        self.set_running_ui(True)

        self.task = core.BackupTask(
            folders, direction, target, copy_mode,
            log=lambda message: self._threadsafe(self.log_result, message),
            progress=lambda *args: self._threadsafe(self.update_progress, *args))
        self.worker = threading.Thread(target=self._run_task, args=(self.task,),
                                       daemon=True)
        self.worker.start()

    def _threadsafe(self, func, *args):
        try:
            self.root.after(0, func, *args)
        except tk.TclError:
            pass

    def _run_task(self, task):
        try:
            result = task.run()
        except Exception as exc:
            result = {
                "status": core.STATUS_ERROR, "copied": 0, "skipped": 0,
                "failed": 0, "junk": 0, "bytes_copied": 0, "duration": 0.0,
                "target_drive": task.target_drive, "direction": task.direction,
                "message": str(exc),
            }
        self._threadsafe(self.backup_finished, result)

    def set_running_ui(self, running):
        self.is_running = running
        state = tk.DISABLED if running else tk.NORMAL
        for btn in self.action_buttons:
            btn.config(state=state)
        self.settings_btn.config(state=state)
        if running:
            self.cancel_btn.config(state=tk.NORMAL, text="✖ ΑΚΥΡΩΣΗ")
        else:
            self.cancel_btn.config(state=tk.DISABLED, text="✖ ΑΚΥΡΩΣΗ")

    def update_progress(self, pct, current, total, remaining):
        self.progress["value"] = pct
        self.progress_label.config(
            text=f"Αντιγραφή: {current} από {total} αρχεία ({pct}%)")
        if remaining > 0:
            self.time_label.config(
                text=f"Απομένει περίπου: {core.format_time(remaining)}")
        else:
            self.time_label.config(text="")

    def backup_finished(self, result):
        self.set_running_ui(False)
        self.task = None
        self.progress_label.config(text="")
        self.time_label.config(text="")

        status = result.get("status")
        if status in (core.STATUS_DONE, core.STATUS_DONE_WITH_ERRORS):
            self.progress["value"] = 100
        copied = result.get("copied", 0)
        skipped = result.get("skipped", 0)
        failed = result.get("failed", 0)
        junk = result.get("junk", 0)
        size_text = core.get_file_size(result.get("bytes_copied", 0))
        duration_text = core.format_time(result.get("duration", 0))
        target = result.get("target_drive", "")

        self.log_result("=" * 46)
        self.log_result(f"Αντιγράφηκαν: {copied} αρχεία ({size_text})")
        if skipped:
            self.log_result(f"Παραλείφθηκαν (υπάρχουν ήδη): {skipped} αρχεία")
        if failed:
            self.log_result(f"Δεν αντιγράφηκαν: {failed} αρχεία")
        if junk:
            self.log_result(f"Αγνοήθηκαν προσωρινά/συστημικά αρχεία: {junk}")
        self.log_result(f"Χρόνος: {duration_text}")
        self.log_result(f"USB: {target}")
        self.log_result("=" * 46)

        self.root.after(2500, lambda: self.progress.config(value=0))

        if status == core.STATUS_DONE:
            body = f"Αντιγράφηκαν {copied} αρχεία ({size_text}) σε {duration_text}."
            if skipped:
                body += f"\n\n{skipped} αρχεία υπήρχαν ήδη και δεν ξαναντιγράφηκαν."
            show_big_message(self.root, "Ολοκληρώθηκε",
                             "Η ΑΝΤΙΓΡΑΦΗ ΟΛΟΚΛΗΡΩΘΗΚΕ", body, "success")
        elif status == core.STATUS_DONE_WITH_ERRORS:
            body = (f"Τα περισσότερα αρχεία αντιγράφηκαν.\n\n"
                    f"✓ Αντιγράφηκαν: {copied}\n"
                    f"⚠ Δεν αντιγράφηκαν: {failed}\n\n"
                    "Συνήθως φταίει κάποιο αρχείο που ήταν ανοιχτό. "
                    "Τα υπόλοιπα αρχεία είναι ασφαλή.")
            show_big_message(self.root, "Ολοκληρώθηκε",
                             "ΟΛΟΚΛΗΡΩΘΗΚΕ ΜΕ ΜΙΚΡΑ ΠΡΟΒΛΗΜΑΤΑ", body, "warning")
        elif status == core.STATUS_CANCELLED:
            body = (f"Σταματήσατε την αντιγραφή.\n\n"
                    f"Αντιγράφηκαν {copied} αρχεία πριν τη διακοπή.\n"
                    "Δεν χάθηκε κανένα αρχείο.")
            show_big_message(self.root, "Ακυρώθηκε",
                             "Η ΑΝΤΙΓΡΑΦΗ ΣΤΑΜΑΤΗΣΕ", body, "warning")
        elif status == core.STATUS_USB_ERROR:
            body = ("Το USB drive αποσυνδέθηκε ή δεν ήταν έτοιμο.\n\n"
                    f"Αντιγράφηκαν {copied} αρχεία πριν τη διακοπή.\n\n"
                    "Ελέγξτε το καλώδιο και δοκιμάστε ξανά. "
                    "Όταν ξαναρχίσετε, θα συνεχίσει από εκεί που έμεινε.")
            show_big_message(self.root, "USB", "ΤΟ USB ΑΠΟΣΥΝΔΕΘΗΚΕ", body, "error")
        elif status == core.STATUS_DISK_FULL:
            body = ("Ο χώρος στον προορισμό τελείωσε.\n\n"
                    f"Αντιγράφηκαν {copied} αρχεία.\n\n"
                    "Ελευθερώστε λίγο χώρο και δοκιμάστε ξανά.")
            show_big_message(self.root, "Χώρος", "Ο ΧΩΡΟΣ ΤΕΛΕΙΩΣΕ", body, "error")
        elif status == core.STATUS_EMPTY:
            show_big_message(
                self.root, "Κενό", "ΔΕΝ ΒΡΕΘΗΚΑΝ ΑΡΧΕΙΑ",
                "Δεν υπάρχουν αρχεία για αντιγραφή στους επιλεγμένους φακέλους.\n\n"
                "Ελέγξτε τις ΡΥΘΜΙΣΕΙΣ ή αν το USB είναι σωστά συνδεδεμένο.",
                "warning")
        else:
            message = result.get("message", "")
            body = "Η αντιγραφή δεν ολοκληρώθηκε.\n\nΔοκιμάστε ξανά."
            if message:
                body += f"\n\nΛεπτομέρεια: {message}"
            show_big_message(self.root, "Σφάλμα", "ΚΑΤΙ ΠΗΓΕ ΣΤΡΑΦΑ", body, "error")

    def cancel_backup(self):
        if not self.is_running or self.task is None:
            return
        self.task.cancel()
        self.cancel_btn.config(state=tk.DISABLED, text="Ακύρωση...")
        self.log_result("Γίνεται ακύρωση, παρακαλώ περιμένετε...")

    def on_close(self):
        if self.is_running:
            if messagebox.askyesno("Επιβεβαίωση",
                                   "Γίνεται αντιγραφή αρχείων.\nΘέλετε σίγουρα να κλείσετε;"):
                if self.task:
                    self.task.cancel()
                self.root.destroy()
        else:
            self.root.destroy()


class SettingsWindow:
    def __init__(self, parent, settings, callback):
        self.settings = settings.copy()
        self.callback = callback
        self.window = tk.Toplevel(parent)
        self.window.title("Ρυθμίσεις")
        self.window.geometry("720x700")
        self.window.resizable(True, True)
        self.window.minsize(640, 560)
        self.window.configure(bg=BG)
        self.window.transient(parent)
        self.window.grab_set()
        self.create_widgets()
        center_on(self.window, parent)

    def create_widgets(self):
        bottom = tk.Frame(self.window, bg=BG)
        bottom.pack(side=tk.BOTTOM, fill=tk.X, padx=20, pady=(8, 16))
        tk.Button(bottom, text="✓ ΑΠΟΘΗΚΕΥΣΗ", font=(FONT, 12, "bold"),
                  bg=GREEN, fg="white", activebackground=GREEN_ACTIVE,
                  activeforeground="white", relief=tk.RAISED, bd=2,
                  padx=20, pady=8, cursor="hand2",
                  command=self.save).pack(side=tk.RIGHT, padx=(10, 0))
        tk.Button(bottom, text="✖ ΑΚΥΡΩΣΗ", font=(FONT, 12),
                  bg=RED, fg="white", activebackground=RED_ACTIVE,
                  activeforeground="white", relief=tk.RAISED, bd=2,
                  padx=20, pady=8, cursor="hand2",
                  command=self.window.destroy).pack(side=tk.RIGHT)

        scroll = ScrollableFrame(self.window, bg=BG)
        scroll.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        content = scroll.inner

        tk.Label(content, text="Φάκελοι προς αντιγραφή", font=(FONT, 13, "bold"),
                 bg=BG, fg=TEXT_DARK).pack(anchor=tk.W, padx=20, pady=(16, 2))
        tk.Label(content, text="Επιλέξτε τους φακέλους που θέλετε να αντιγράφονται.",
                 font=(FONT, 10), bg=BG, fg=TEXT_MUTED).pack(anchor=tk.W, padx=20,
                                                            pady=(0, 6))

        list_frame = tk.Frame(content, bg=BG)
        list_frame.pack(fill=tk.X, padx=20)
        list_scroll = tk.Scrollbar(list_frame)
        list_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.folders_listbox = tk.Listbox(
            list_frame, font=(FONT, 10), selectmode=tk.SINGLE, height=6,
            yscrollcommand=list_scroll.set, relief=tk.SUNKEN, bd=2, bg=CARD)
        self.folders_listbox.pack(side=tk.LEFT, fill=tk.X, expand=True)
        list_scroll.config(command=self.folders_listbox.yview)
        for folder in self.settings.get("source_folders", []):
            self.folders_listbox.insert(tk.END, folder)

        folder_btns = tk.Frame(content, bg=BG)
        folder_btns.pack(fill=tk.X, padx=20, pady=(6, 12))
        tk.Button(folder_btns, text="+ Προσθήκη φακέλου", font=(FONT, 10),
                  bg=BLUE, fg="white", activebackground=BLUE_ACTIVE,
                  activeforeground="white", relief=tk.RAISED, bd=2,
                  padx=12, pady=4, cursor="hand2",
                  command=self.add_folder).pack(side=tk.LEFT, padx=(0, 10))
        tk.Button(folder_btns, text="✖ Αφαίρεση επιλεγμένου", font=(FONT, 10),
                  bg=ORANGE, fg="white", activebackground="#bf5f00",
                  activeforeground="white", relief=tk.RAISED, bd=2,
                  padx=12, pady=4, cursor="hand2",
                  command=self.remove_folder).pack(side=tk.LEFT)

        ttk.Separator(content, orient="horizontal").pack(fill=tk.X, padx=20, pady=8)

        tk.Label(content, text="Τρόπος αντιγραφής", font=(FONT, 13, "bold"),
                 bg=BG, fg=TEXT_DARK).pack(anchor=tk.W, padx=20, pady=(4, 2))
        self.copy_mode_var = tk.StringVar(
            value=self.settings.get("copy_mode", "with_folder"))
        tk.Radiobutton(content, text="Μαζί με τον φάκελο (π.χ. USB\\Pictures\\...)",
                       font=(FONT, 10), variable=self.copy_mode_var,
                       value="with_folder", bg=BG, activebackground=BG,
                       anchor=tk.W, justify=tk.LEFT).pack(fill=tk.X, padx=24)
        tk.Radiobutton(content, text="Χωρίς τον φάκελο (μόνο τα περιεχόμενά του)",
                       font=(FONT, 10), variable=self.copy_mode_var,
                       value="without_folder", bg=BG, activebackground=BG,
                       anchor=tk.W, justify=tk.LEFT).pack(fill=tk.X, padx=24)

        ttk.Separator(content, orient="horizontal").pack(fill=tk.X, padx=20, pady=8)

        tk.Label(content, text="Κουμπιά στην αρχική οθόνη", font=(FONT, 13, "bold"),
                 bg=BG, fg=TEXT_DARK).pack(anchor=tk.W, padx=20, pady=(4, 2))
        self.two_buttons_var = tk.BooleanVar(
            value=self.settings.get("show_two_buttons", True))
        tk.Checkbutton(
            content,
            text="Εμφάνιση δύο μεγάλων κουμπιών (και για τις δύο κατευθύνσεις)",
            font=(FONT, 10), variable=self.two_buttons_var, bg=BG,
            activebackground=BG, anchor=tk.W, justify=tk.LEFT,
            wraplength=620).pack(fill=tk.X, padx=24)

        self.direction_var = tk.StringVar(
            value=self.settings.get("direction", "to_usb"))
        tk.Label(content, text="Κατεύθυνση όταν εμφανίζεται ένα κουμπί:",
                 font=(FONT, 10), bg=BG, fg=TEXT_MUTED).pack(anchor=tk.W, padx=24,
                                                            pady=(8, 0))
        tk.Radiobutton(content, text="Αντιγραφή σε USB", font=(FONT, 10),
                       variable=self.direction_var, value="to_usb",
                       bg=BG, activebackground=BG, anchor=tk.W).pack(fill=tk.X, padx=32)
        tk.Radiobutton(content, text="Αντιγραφή σε Υπολογιστή", font=(FONT, 10),
                       variable=self.direction_var, value="to_pc",
                       bg=BG, activebackground=BG, anchor=tk.W).pack(fill=tk.X, padx=32)

        ttk.Separator(content, orient="horizontal").pack(fill=tk.X, padx=20, pady=8)

        usb_frame = tk.Frame(content, bg=BG)
        usb_frame.pack(fill=tk.X, padx=20, pady=(4, 18))
        tk.Label(usb_frame, text="USB που έχουν συνδεθεί:", font=(FONT, 12, "bold"),
                 bg=BG, fg=TEXT_DARK).pack(anchor=tk.W)
        self.usb_label = tk.Label(usb_frame, text="", font=(FONT, 10),
                                  bg=BG, justify=tk.LEFT, wraplength=600)
        self.usb_label.pack(anchor=tk.W, pady=(2, 6))
        tk.Button(usb_frame, text="Έλεγχος ξανά", font=(FONT, 10),
                  bg=GREY, fg=TEXT_DARK, activebackground="#b0bec5",
                  relief=tk.RAISED, bd=1, padx=12, pady=3, cursor="hand2",
                  command=self.refresh_usb).pack(anchor=tk.W)
        self.refresh_usb()

    def refresh_usb(self):
        drives = core.find_usb_drives()
        if drives:
            self.usb_label.config(text="✓  " + "   ".join(drives), fg=GREEN)
        else:
            self.usb_label.config(
                text="⚠ Δεν βρέθηκε USB. Συνδέστε ένα USB drive.",
                fg=RED)

    def add_folder(self):
        folder = filedialog.askdirectory(title="Επιλέξτε φάκελο για backup",
                                          mustexist=True)
        if not folder:
            return
        folder = os.path.normpath(folder)
        existing = list(self.folders_listbox.get(0, tk.END))
        if folder in existing:
            messagebox.showinfo("Πληροφορία", "Ο φάκελος υπάρχει ήδη στη λίστα.")
            return
        self.folders_listbox.insert(tk.END, folder)

    def remove_folder(self):
        selection = self.folders_listbox.curselection()
        if not selection:
            messagebox.showwarning("Προσοχή", "Επιλέξτε πρώτα έναν φάκελο από τη λίστα.")
            return
        self.folders_listbox.delete(selection[0])

    def save(self):
        folders = list(self.folders_listbox.get(0, tk.END))
        if not folders and not messagebox.askyesno(
                "Επιβεβαίωση",
                "Δεν έχετε επιλέξει κανέναν φάκελο.\nΘέλετε να συνεχίσετε;"):
            return
        copy_mode = self.copy_mode_var.get()
        if copy_mode == "without_folder" and len(folders) > 1:
            messagebox.showwarning(
                "Λάθος ρύθμιση",
                "Η επιλογή «Χωρίς τον φάκελο» λειτουργεί μόνο με έναν φάκελο.\n\n"
                "Επιλέξτε «Μαζί με τον φάκελο» ή κρατήστε μόνο έναν φάκελο.")
            return
        self.settings["source_folders"] = folders
        self.settings["copy_mode"] = copy_mode
        self.settings["direction"] = self.direction_var.get()
        self.settings["show_two_buttons"] = bool(self.two_buttons_var.get())
        self.callback(self.settings)
        self.window.destroy()


def main():
    root = tk.Tk()
    BackupApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
