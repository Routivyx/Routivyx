#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""رنگ‌های تم (تاریک/روشن)، پالت‌های رابط کاربری."""

import dns_backend as backend



DARK_COLORS = {
    "background": "#070B14",
    "main_background": "#080D17",
    "card_background": "#0F1726",
    "card_background_elevated": "#151F33",
    "inner_card_background": "#0B1220",
    "input_background": "#0B1220",
    "sidebar_background": "#0A101C",
    "primary_text": "#F1F5F9",
    "secondary_text": "#94A3B8",
    "muted_text": "#64748B",
    "border": "rgba(148,163,184,0.13)",
    "border_hover": "rgba(148,163,184,0.28)",
    "primary_lime": "#B8F236",
    "lime_dark": "#8CC419",
    "accent_soft": "rgba(184,242,54,0.12)",
    "accent_border": "rgba(184,242,54,0.34)",
    "accent_text_on": "#0A1204",
    "hover_subtle": "rgba(255,255,255,0.055)",
    "track_bg": "rgba(255,255,255,0.09)",
    "cyan": "#38BDF8",
    "magenta": "#F472B6",
    "purple": "#A78BFA",
    "blue": "#60A5FA",
    "warning": "#FBBF24",
    "danger": "#FB7185",
    "success": "#4ADE80",
    "white": "#FFFFFF",
    "off": "#253046",
    "thumb": "#F8FAFC",
}

LIGHT_COLORS = {
    # پالت روشنِ لایه‌بندی‌شده و چشم‌نواز: پس‌زمینه‌ی Slate نرم، کارت‌های
    # سفیدِ متمایز با کنتراست تمیز، و رنگ‌های تاکید عمیق و خوانا.
    "background": "#EFF3F8",
    "main_background": "#F4F7FB",
    "card_background": "#FFFFFF",
    "card_background_elevated": "#F8FAFC",
    "inner_card_background": "#F1F5F9",
    "input_background": "#F8FAFC",
    "sidebar_background": "#FFFFFF",
    "primary_text": "#0F172A",
    "secondary_text": "#475569",
    "muted_text": "#64748B",
    "border": "rgba(15,23,42,0.09)",
    "border_hover": "rgba(15,23,42,0.22)",
    "primary_lime": "#16A34A",
    "lime_dark": "#15803D",
    "accent_soft": "rgba(22,163,74,0.10)",
    "accent_border": "rgba(22,163,74,0.32)",
    "accent_text_on": "#FFFFFF",
    "hover_subtle": "rgba(15,23,42,0.045)",
    "track_bg": "rgba(15,23,42,0.10)",
    "cyan": "#0284C7",
    "magenta": "#DB2777",
    "purple": "#7C3AED",
    "blue": "#2563EB",
    "warning": "#D97706",
    "danger": "#E11D48",
    "success": "#16A34A",
    "white": "#FFFFFF",
    "off": "#CBD5E1",
    "thumb": "#FFFFFF",
}


def palette(base, accent, hover, canvas, sidebar, panel, raised, inset, **details):
    rgb = ",".join(str(int(accent[i:i+2], 16)) for i in (1,3,5))
    return dict(base, primary_lime=accent, lime_dark=hover, background=canvas,
                main_background=canvas, sidebar_background=sidebar,
                card_background=panel, card_background_elevated=raised,
                input_background=inset, inner_card_background=inset,
                accent_soft=f"rgba({rgb},0.11)", accent_border=f"rgba({rgb},0.34)",
                **details)


THEMES = {
    "dark": palette(DARK_COLORS, "#41E4D2", "#29C6C0", "#090F1B", "#0C1423",
                    "#111D2E", "#1B2C42", "#0C1726", muted_text="#889EB8",
                    secondary_text="#A9BBD1", accent_text_on="#051B22"),
    "iris": palette(DARK_COLORS, "#C3ACFF", "#AB92FB", "#110E20", "#17132A",
                    "#201B36", "#31294D", "#19142B", muted_text="#A29BBF",
                    secondary_text="#C7C0DB", accent_text_on="#1E113D"),
    "ember": palette(DARK_COLORS, "#FFB57F", "#F69B60", "#161315", "#1D191B",
                     "#272123", "#392E2C", "#1E191A", muted_text="#B29E96",
                     secondary_text="#D3BFBA", accent_text_on="#281406"),
    "light": palette(LIGHT_COLORS, "#006AA4", "#005084", "#EBF1F8", "#F7FAFF",
                     "#FFFFFF", "#EFF6FF", "#F3F7FD", muted_text="#52667C"),
    "jade": palette(LIGHT_COLORS, "#02715F", "#075949", "#E6F2EE", "#F4FCF9",
                    "#FFFFFF", "#ECF9F5", "#F0F7F4", muted_text="#536B66"),
    "lime": DARK_COLORS,
}

def _resolve_active_theme_name():
    try:
        theme = backend.load_settings().get("theme", "dark")
    except Exception:
        theme = "dark"
    return theme if theme in THEMES else "dark"

ACTIVE_THEME_NAME = _resolve_active_theme_name()

COLORS = dict(THEMES[ACTIVE_THEME_NAME])
