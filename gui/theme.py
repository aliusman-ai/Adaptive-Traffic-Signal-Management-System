"""Shared colors, typography and native Tk controls."""
import tkinter as tk
from tkinter import ttk

BG = "#0a111d"
PANEL = "#111c2c"
FIELD = "#1c2b40"
EDGE = "#2b3d53"
INK = "#eff5ff"
MUTED = "#a4b6cc"
MINT = "#50ebbd"
RED = "#ff7888"
DARK = "#092820"


def font(size=14, bold=False):
    return ("Segoe UI", -size, "bold" if bold else "normal")


def label(parent, text, size=14, color=INK, bold=False, **options):
    return tk.Label(parent, text=text, font=font(size, bold), fg=color,
                    bg=parent["bg"], bd=0, padx=0, pady=0, **options)


def button(parent, text, command, primary=False, quiet=False):
    normal = MINT if primary else parent["bg"] if quiet else FIELD
    hover = "#7af5ce" if primary else EDGE
    fg = DARK if primary else INK
    b = tk.Button(parent, text=text, command=command, relief="flat", overrelief="flat",
                  bg=normal, activebackground=hover, fg=fg, activeforeground=fg,
                  disabledforeground="#61768e", font=font(14, True), cursor="hand2",
                  padx=13, pady=7, highlightthickness=0, bd=0)
    b.bind("<Enter>", lambda _: b.configure(bg=hover) if b["state"] != "disabled" else None)
    b.bind("<Leave>", lambda _: b.configure(bg=normal))
    b.bind("<Return>", lambda _: b.invoke())
    return b


def logo(parent):
    canvas = tk.Canvas(parent, width=38, height=38, highlightthickness=0, bg=parent["bg"])
    canvas.create_rectangle(0, 0, 38, 38, fill=MINT, outline="")
    canvas.create_rectangle(11, 4, 27, 34, fill=DARK, outline="")
    for y, color in [(10, "#ff7180"), (19, "#ffd36b"), (28, MINT)]:
        canvas.create_oval(16, y-3, 22, y+3, fill=color, outline="")
    return canvas


def configure(root):
    root.configure(bg=BG)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("TCombobox", foreground=INK, arrowcolor=MINT, fieldbackground=FIELD,
                    background=FIELD, bordercolor=EDGE, lightcolor=FIELD, darkcolor=FIELD, padding=5)
    style.map("TCombobox", fieldbackground=[("readonly", FIELD)],
              foreground=[("readonly", INK)], selectbackground=[("readonly", FIELD)],
              selectforeground=[("readonly", INK)], background=[("active", EDGE)])
    root.option_add("*TCombobox*Listbox.background", FIELD)
    root.option_add("*TCombobox*Listbox.foreground", INK)
    root.option_add("*TCombobox*Listbox.font", font())


def center(window, width, height):
    x = (window.winfo_screenwidth() - width) // 2
    y = max(28, (window.winfo_screenheight() - height) // 2 - 16)
    window.geometry(f"{width}x{height}+{x}+{y}")
