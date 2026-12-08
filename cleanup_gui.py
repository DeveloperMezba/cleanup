#!/usr/bin/env python3
"""
Cleanup App GUI - Task Manager style
A cleanup tool for RAM and Disk (Linux).
"""

import os
import pwd
import re
import sys
import shutil
import subprocess
import threading
from pathlib import Path
from string import Template

import psutil
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFrame, QProgressBar, QScrollArea,
    QGroupBox, QMessageBox, QDialog, QButtonGroup, QStackedWidget,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject, QSettings, QPointF
from PyQt6.QtGui import QIcon, QColor, QBrush, QPainter, QLinearGradient, QRadialGradient


# ==================== THEME ====================

# base / end = gradient colours, on = text on gradient, text_* = accent text colour
ACCENTS = {
    "blue":   {"name": "Blue",   "base": "#4f6bff", "end": "#9b5cff", "on": "#ffffff", "text_light": "#4558e8", "text_dark": "#9db0ff"},
    "purple": {"name": "Purple", "base": "#8b5cf6", "end": "#e056d8", "on": "#ffffff", "text_light": "#7c4be6", "text_dark": "#c4a8ff"},
    "teal":   {"name": "Teal",   "base": "#0ea5a4", "end": "#3b82f6", "on": "#ffffff", "text_light": "#0b8584", "text_dark": "#5eead4"},
    "pink":   {"name": "Pink",   "base": "#ec4899", "end": "#f97316", "on": "#ffffff", "text_light": "#d62f84", "text_dark": "#f9a8d4"},
    "orange": {"name": "Orange", "base": "#f97316", "end": "#f43f5e", "on": "#ffffff", "text_light": "#d9600a", "text_dark": "#fdba74"},
    "yellow": {"name": "Yellow", "base": "#fbbf24", "end": "#f97316", "on": "#1b1e3a", "text_light": "#b45309", "text_dark": "#fde047"},
}

PALETTES = {
    "light": {
        "bg": "#e6ebff", "bg2": "#f6e8ff", "panel": "rgba(255, 255, 255, 95)", "card": "#ffffff",
        "glass": "rgba(255, 255, 255, 135)", "glass_top": "rgba(255, 255, 255, 255)",
        "border": "rgba(255, 255, 255, 215)", "row_border": "rgba(110, 120, 190, 45)",
        "text": "#1b1e3a", "muted": "#5d6390",
        "track": "rgba(110, 120, 190, 50)", "handle": "rgba(110, 120, 190, 110)", "handle_hover": "rgba(110, 120, 190, 170)",
        "disabled_bg": "rgba(255, 255, 255, 90)", "disabled_text": "#9da3c6",
        "btn_bg": "rgba(255, 255, 255, 170)", "btn_border": "rgba(255, 255, 255, 235)",
        "btn_hover": "rgba(255, 255, 255, 240)",
        "danger_bg": "rgba(244, 63, 94, 38)", "danger_text": "#e11d48",
        "stat_disk": "#8b5cf6", "stat_cache": "#0891b2",
    },
    "dark": {
        "bg": "#0d0f24", "bg2": "#1a1040", "panel": "rgba(255, 255, 255, 16)", "card": "#1b1f4a",
        "glass": "rgba(255, 255, 255, 20)", "glass_top": "rgba(255, 255, 255, 85)",
        "border": "rgba(255, 255, 255, 45)", "row_border": "rgba(255, 255, 255, 28)",
        "text": "#eef0ff", "muted": "#a3a9dc",
        "track": "rgba(255, 255, 255, 30)", "handle": "rgba(255, 255, 255, 60)", "handle_hover": "rgba(255, 255, 255, 100)",
        "disabled_bg": "rgba(255, 255, 255, 14)", "disabled_text": "#6a71a8",
        "btn_bg": "rgba(255, 255, 255, 26)", "btn_border": "rgba(255, 255, 255, 60)",
        "btn_hover": "rgba(255, 255, 255, 50)",
        "danger_bg": "rgba(244, 63, 94, 55)", "danger_text": "#ff8aa0",
        "stat_disk": "#b79bff", "stat_cache": "#4be0f5",
    },
}

# RAM "heat map": the more RAM a process uses, the stronger the accent tint.
# (minimum % of RAM, blend amount towards the accent colour)
HEAT = {
    "light": [(15, 0.45), (8, 0.33), (3, 0.23), (1, 0.15), (0.05, 0.08)],
    "dark":  [(15, 0.60), (8, 0.48), (3, 0.36), (1, 0.26), (0.05, 0.16)],
}

STYLE_TEMPLATE = """
QWidget {
    color: $text;
    font-family: 'Segoe UI', 'Inter', 'Roboto', 'Ubuntu', 'Noto Sans', 'DejaVu Sans', sans-serif;
    font-size: 13px;
}

QMessageBox, QInputDialog {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 $bg, stop:1 $bg2);
}

QToolTip {
    background-color: $card;
    color: $text;
    border: 1px solid $border;
    border-radius: 6px;
    padding: 5px 8px;
}

QLabel {
    background: transparent;
    border: none;
}

/* ---------- Bars, cards and rows ---------- */
QFrame#topbar, QFrame#statsbar {
    background: transparent;
    border: none;
}

QFrame#tile, QFrame#card {
    background-color: $glass;
    border: 1px solid $border;
    border-top: 1px solid $glass_top;
    border-radius: 16px;
}

QFrame#row {
    background-color: $glass;
    border: 1px solid $border;
    border-top: 1px solid $glass_top;
    border-radius: 14px;
}

QFrame#listrow {
    background-color: transparent;
    border: none;
    border-bottom: 1px solid $row_border;
}

QFrame#headrow {
    background-color: $panel;
    border: none;
    border-radius: 10px;
}

/* ---------- Tabs (pills) ---------- */
QPushButton#tab {
    background-color: transparent;
    color: $muted;
    border: none;
    border-radius: 16px;
    padding: 7px 20px;
    min-height: 20px;
    font-weight: 600;
}
QPushButton#tab:hover { background-color: $btn_hover; color: $text; }
QPushButton#tab:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 $accent, stop:1 $accent2);
    color: $on_accent;
}

/* ---------- Buttons ---------- */
QPushButton {
    background-color: $btn_bg;
    color: $text;
    border: 1px solid $btn_border;
    border-radius: 10px;
    padding: 7px 18px;
    font-size: 13px;
    font-weight: 600;
    min-height: 22px;
}
QPushButton:hover { background-color: $btn_hover; border: 1px solid $accent; }
QPushButton:pressed { background-color: $btn_pressed; border: 1px solid $accent_p; }

QPushButton#primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 $accent, stop:1 $accent2);
    color: $on_accent;
    border: none;
}
QPushButton#primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 $accent_h, stop:1 $accent2_h);
}
QPushButton#primary:pressed {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 $accent_p, stop:1 $accent2_p);
}

QPushButton#danger {
    background-color: $danger_bg;
    color: $danger_text;
    border: 1px solid transparent;
}
QPushButton#danger:hover { background-color: #e11d48; color: #ffffff; border: 1px solid #e11d48; }
QPushButton#danger:pressed { background-color: #be123c; color: #ffffff; border: 1px solid #be123c; }

QPushButton#toggle {
    border-radius: 12px;
    padding: 4px 14px;
}
QPushButton#toggle:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 $accent, stop:1 $accent2);
    color: $on_accent;
    border: none;
}

QPushButton:disabled,
QPushButton#primary:disabled,
QPushButton#danger:disabled {
    background: $disabled_bg;
    color: $disabled_text;
    border: 1px solid $row_border;
}

QPushButton[small="true"] {
    min-height: 18px;
    padding: 4px 14px;
    border-radius: 9px;
}

QMessageBox QPushButton,
QInputDialog QPushButton {
    min-width: 80px;
}

/* ---------- Labels ---------- */
QLabel#title { font-size: 21px; font-weight: 600; color: $text; }
QLabel#subtitle { font-size: 13px; color: $muted; }
QLabel#statCaption { font-size: 12px; font-weight: 600; color: $muted; }
QLabel#statRam { font-size: 28px; font-weight: 700; color: $accent_text; }
QLabel#statDisk { font-size: 28px; font-weight: 700; color: $stat_disk; }
QLabel#statCache { font-size: 28px; font-weight: 700; color: $stat_cache; }
QLabel#colHead { font-size: 12px; font-weight: 600; color: $muted; }
QLabel#rowName { font-size: 13px; font-weight: 700; color: $text; }
QLabel#rowValue { font-size: 13px; color: $text; }
QLabel#rowMuted { font-size: 12px; color: $muted; }
QLabel#status { font-size: 13px; color: $muted; }

/* ---------- Group box (Settings) ---------- */
QGroupBox {
    background-color: $glass;
    border: 1px solid $border;
    border-top: 1px solid $glass_top;
    border-radius: 14px;
    margin-top: 4px;
    padding: 34px 14px 14px 14px;
}

QGroupBox::title {
    subcontrol-origin: padding;
    subcontrol-position: top left;
    left: 14px;
    top: 10px;
    padding: 0;
    color: $text;
    background-color: transparent;
    font-size: 14px;
    font-weight: 700;
}

/* ---------- Process table ---------- */
QTableWidget {
    background-color: transparent;
    border: none;
    gridline-color: $row_border;
    outline: 0;
}
QHeaderView { background-color: transparent; }
QHeaderView::section {
    background-color: transparent;
    color: $muted;
    border: none;
    border-bottom: 1px solid $row_border;
    padding: 4px 10px;
    font-weight: 600;
}

/* ---------- Progress bars ---------- */
QProgressBar {
    background-color: $track;
    border: none;
    border-radius: 4px;
    min-height: 8px;
    max-height: 8px;
    text-align: center;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 $accent, stop:1 $accent2);
    border-radius: 4px;
}

/* ---------- Scroll areas ---------- */
QScrollArea {
    background: transparent;
    border: none;
}

QScrollArea#list {
    background-color: $glass;
    border: 1px solid $border;
    border-top: 1px solid $glass_top;
    border-radius: 14px;
}

QScrollArea > QWidget > QWidget {
    background: transparent;
}

QScrollBar:vertical {
    background: transparent;
    width: 12px;
    margin: 4px 2px;
}
QScrollBar::handle:vertical {
    background: $handle;
    min-height: 30px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover { background: $handle_hover; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


def mix(c1, c2, t):
    """Blend hex colour c1 towards c2 by t (0..1)."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def rgba(hex_color, alpha):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r}, {g}, {b}, {alpha})"


def build_style(dark, accent_key):
    accent = ACCENTS.get(accent_key, ACCENTS["blue"])
    colors = dict(PALETTES["dark" if dark else "light"])
    base, end = accent["base"], accent["end"]
    colors.update({
        "accent": base,
        "accent2": end,
        "accent_h": mix(base, "#ffffff", 0.14),
        "accent2_h": mix(end, "#ffffff", 0.14),
        "accent_p": mix(base, "#000000", 0.18),
        "accent2_p": mix(end, "#000000", 0.18),
        "on_accent": accent["on"],
        "accent_text": accent["text_dark"] if dark else accent["text_light"],
        "btn_pressed": rgba(base, 110 if dark else 70),
    })
    return Template(STYLE_TEMPLATE).substitute(colors)


def heat_color(percent, dark, accent_base):
    for limit, amount in HEAT["dark" if dark else "light"]:
        if percent >= limit:
            color = QColor(accent_base)
            color.setAlpha(int(255 * amount * 0.85))
            return color
    return None


def paint_glass(widget, dark, accent_key):
    """Vivid gradient + soft colour glows. The translucent cards on top of it
    look like frosted glass."""
    acc = ACCENTS.get(accent_key, ACCENTS["blue"])
    p = QPainter(widget)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    w, h = widget.width(), widget.height()
    rect = widget.rect()

    base = QLinearGradient(0, 0, w, h)
    stops = ((0, "#0a0b1f"), (0.5, "#150f3a"), (1, "#0b1431")) if dark else \
            ((0, "#dbe5ff"), (0.5, "#eee0ff"), (1, "#ffe3f0"))
    for pos, col in stops:
        base.setColorAt(pos, QColor(col))
    p.fillRect(rect, base)

    glows = [
        (0.10, 0.05, 0.60, acc["base"], 150 if dark else 190),
        (0.95, 0.30, 0.55, acc["end"], 140 if dark else 170),
        (0.30, 1.00, 0.60, "#22d3ee", 105 if dark else 130),
        (0.88, 0.98, 0.45, "#f472b6", 100 if dark else 120),
    ]
    for fx, fy, fr, color, alpha in glows:
        c0 = QColor(color)
        c0.setAlpha(alpha)
        c1 = QColor(color)
        c1.setAlpha(0)
        g = QRadialGradient(QPointF(fx * w, fy * h), fr * max(w, h))
        g.setColorAt(0, c0)
        g.setColorAt(1, c1)
        p.fillRect(rect, g)
    p.end()


class GlassCentral(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def paintEvent(self, event):
        paint_glass(self, self.owner.dark, self.owner.accent_key)


class GlassDialog(QDialog):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner

    def paintEvent(self, event):
        paint_glass(self, self.owner.dark, self.owner.accent_key)


# ==================== HELPERS ====================

def make_button(text, kind="secondary", slot=None, small=False):
    btn = QPushButton(text)
    btn.setObjectName(kind)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setMinimumWidth(84)
    if small:
        btn.setProperty("small", True)
        btn.setMinimumWidth(56)
    if slot is not None:
        btn.clicked.connect(lambda _checked=False: slot())
    return btn


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.deleteLater()


def shorten_path(path, limit=70):
    if len(path) <= limit:
        return path
    keep = (limit - 1) // 2
    return path[:keep] + "…" + path[-keep:]


# ==================== ROOT HELPER (one-time setup) ====================

DROP_HELPER = "/usr/local/bin/cleanup-app-dropcache"
SUDOERS_FILE = "/etc/sudoers.d/cleanup-app"

# Runs ONCE as root (through a single pkexec password prompt). It installs a tiny
# root-owned helper that only drops the page cache, and lets this user run
# exactly that one helper through sudo without a password.
SETUP_SCRIPT = r'''
set -e
USER_NAME="$1"
HELPER="$2"
SUDOERS="$3"
cat > "$HELPER" <<'EOF'
#!/bin/sh
sync
echo 3 > /proc/sys/vm/drop_caches
EOF
chown root:root "$HELPER"
chmod 755 "$HELPER"
TMP="$SUDOERS.tmp"
echo "$USER_NAME ALL=(root) NOPASSWD: $HELPER" > "$TMP"
chmod 440 "$TMP"
if ! visudo -cf "$TMP" >/dev/null 2>&1; then
    rm -f "$TMP"
    exit 1
fi
mv "$TMP" "$SUDOERS"
'''


# ==================== UTILITY FUNCTIONS ====================

class CleanupUtils:
    @staticmethod
    def get_ram_usage():
        ram = psutil.virtual_memory()
        return {
            'total': ram.total,
            'used': ram.used,
            'free': ram.free,
            'percent': ram.percent
        }

    @staticmethod
    def get_disk_usage(path=None):
        try:
            usage = psutil.disk_usage(path or str(Path.home()))
            return {
                'total': usage.total,
                'used': usage.used,
                'free': usage.free,
                'percent': usage.percent
            }
        except Exception:
            return None

    @staticmethod
    def get_cache_size():
        cache_dir = Path.home() / '.cache'
        total = 0
        if not cache_dir.exists():
            return 0
        for root, _, files in os.walk(cache_dir, onerror=lambda e: None):
            for name in files:
                try:
                    fp = os.path.join(root, name)
                    if not os.path.islink(fp):
                        total += os.path.getsize(fp)
                except OSError:
                    continue
        return total

    @staticmethod
    def get_large_files(min_size_mb=100):
        large_files = []
        for root, _, files in os.walk(str(Path.home()), onerror=lambda e: None):
            for name in files:
                try:
                    fp = os.path.join(root, name)
                    if os.path.islink(fp):
                        continue
                    size_mb = os.path.getsize(fp) / (1024 ** 2)
                    if size_mb >= min_size_mb:
                        large_files.append({'path': fp, 'size': size_mb, 'name': name})
                except OSError:
                    continue
        return sorted(large_files, key=lambda x: x['size'], reverse=True)

    # ---------- cleaning ----------

    @staticmethod
    def _empty_dir(path, only_own=False, skip_hidden=False):
        """Delete everything inside `path` but keep the directory itself."""
        path = Path(path)
        if not path.is_dir():
            return
        uid = os.getuid()
        for entry in path.iterdir():
            try:
                if skip_hidden and entry.name.startswith('.'):
                    continue
                if only_own and entry.lstat().st_uid != uid:
                    continue
                if entry.is_symlink() or entry.is_file():
                    entry.unlink()
                else:
                    shutil.rmtree(entry, ignore_errors=True)
            except OSError:
                continue

    @staticmethod
    def clean_cache():
        CleanupUtils._empty_dir(Path.home() / '.cache')
        return True, "Cache cleaned."

    @staticmethod
    def clean_browser_cache():
        browser_caches = [
            Path.home() / '.cache/mozilla',
            Path.home() / '.cache/BraveSoftware',
            Path.home() / '.cache/google-chrome',
            Path.home() / '.cache/chromium',
        ]
        for cache_dir in browser_caches:
            if cache_dir.exists():
                shutil.rmtree(cache_dir, ignore_errors=True)
        return True, "Browser cache cleaned."

    @staticmethod
    def clean_temp_files():
        # Only the current user's files in /tmp (never the folder itself,
        # never root-owned sockets or hidden runtime files).
        CleanupUtils._empty_dir('/tmp', only_own=True, skip_hidden=True)
        CleanupUtils._empty_dir(Path.home() / '.local/share/Trash')
        return True, "Temp files and Trash cleaned."

    @staticmethod
    def clean_old_logs():
        suffixes = ('.log', '.old', '.tmp')
        roots = [Path.home() / '.local/share', Path.home() / '.local/state']
        for base in roots:
            if not base.exists():
                continue
            for root, _, files in os.walk(base, onerror=lambda e: None):
                for name in files:
                    if name.endswith(suffixes):
                        try:
                            os.unlink(os.path.join(root, name))
                        except OSError:
                            continue
        return True, "Old logs cleaned."

    @staticmethod
    def clean_all():
        CleanupUtils.clean_cache()
        CleanupUtils.clean_browser_cache()
        CleanupUtils.clean_temp_files()
        CleanupUtils.clean_old_logs()
        return True, "Cache, browser cache, temp files and old logs cleaned."

    @staticmethod
    def _run_helper():
        return subprocess.run(['sudo', '-n', DROP_HELPER],
                              capture_output=True, text=True, timeout=120)

    @staticmethod
    def _install_helper():
        """One-time setup: needs the password once (pkexec), never again after."""
        if not shutil.which('pkexec'):
            return False, ("One-time setup needs 'pkexec' (polkit), but it was not found. "
                           "Install polkit, or run the app as root once.")
        try:
            user = pwd.getpwuid(os.getuid()).pw_name
        except KeyError:
            return False, "Could not find your username."
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.-]*', user):
            return False, f"Unsupported username: {user}"
        result = subprocess.run(
            ['pkexec', 'sh', '-c', SETUP_SCRIPT, 'sh', user, DROP_HELPER, SUDOERS_FILE],
            capture_output=True, text=True, timeout=180
        )
        if result.returncode == 0:
            return True, ""
        return False, "One-time setup was cancelled or failed. Try again and enter your password once."

    @staticmethod
    def free_ram():
        """Drop kernel page cache. The first run does a one-time setup (one
        password prompt). After that it runs silently, with no password."""
        try:
            if os.geteuid() == 0:
                result = subprocess.run(
                    ['sh', '-c', 'sync; echo 3 > /proc/sys/vm/drop_caches'],
                    capture_output=True, text=True, timeout=120
                )
            else:
                if not shutil.which('sudo'):
                    return False, "sudo was not found on this system."
                result = CleanupUtils._run_helper()
                if result.returncode != 0:  # not set up yet (or rule removed)
                    ok, msg = CleanupUtils._install_helper()
                    if not ok:
                        return False, msg
                    result = CleanupUtils._run_helper()
        except Exception as e:
            return False, f"Could not free RAM cache: {e}"
        if result.returncode == 0:
            return True, "RAM cache freed."
        return False, "Could not free RAM cache (permission denied)."

    @staticmethod
    def format_bytes(size):
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} PB"


# ==================== SIGNALS ====================

class WorkerSignals(QObject):
    cleanup_done = pyqtSignal(bool, str)
    scan_done = pyqtSignal(list)
    scan_failed = pyqtSignal(str)
    cache_size = pyqtSignal(int)


# ==================== MAIN WINDOW ====================

class CleanupApp(QMainWindow):
    PROC_ROWS = 10

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Cleanup App")
        self.setMinimumSize(780, 600)
        self.resize(900, 720)
        self.setWindowIcon(QIcon.fromTheme("system-cleanup"))

        # Saved appearance
        self.settings = QSettings("CleanupApp", "CleanupApp")
        self.dark = self.settings.value("dark", False, type=bool)
        self.accent_key = self.settings.value("accent", "blue", type=str)
        if self.accent_key not in ACCENTS:
            self.accent_key = "blue"
        self.apply_theme()

        self._busy = False
        self._scanning = False
        self._cache_refreshing = False
        self._active_bar = None
        self._active_kind = None
        self.action_buttons = []

        # Worker signals (emitted from threads, handled on the GUI thread)
        self.signals = WorkerSignals()
        self.signals.cleanup_done.connect(self.on_cleanup_done)
        self.signals.scan_done.connect(self.on_scan_done)
        self.signals.scan_failed.connect(self.on_scan_failed)
        self.signals.cache_size.connect(self.on_cache_size)

        central_widget = GlassCentral(self)
        self.setCentralWidget(central_widget)
        root = QVBoxLayout(central_widget)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.pages = QStackedWidget()
        self.create_topbar(root)
        self.create_stats(root)
        self.create_processes_page()
        self.create_disk_page()
        self.create_scan_page()
        root.addWidget(self.pages, 1)

        # Initial data + timers
        self.update_stats()
        self.refresh_cache_size()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_stats)
        self.timer.start(2000)

        self.cache_timer = QTimer(self)
        self.cache_timer.timeout.connect(self.refresh_cache_size)
        self.cache_timer.start(30000)

    # ---------- UI building ----------

    def create_topbar(self, layout):
        bar = QFrame()
        bar.setObjectName("topbar")
        h = QHBoxLayout(bar)
        h.setContentsMargins(16, 12, 16, 4)
        h.setSpacing(6)

        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        for index, label in enumerate(["Processes", "Disk Cleanup", "Large Files"]):
            tab = QPushButton(label)
            tab.setObjectName("tab")
            tab.setCheckable(True)
            tab.setCursor(Qt.CursorShape.PointingHandCursor)
            self.tab_group.addButton(tab, index)
            h.addWidget(tab)
        self.tab_group.button(0).setChecked(True)
        self.tab_group.idClicked.connect(lambda i: self.pages.setCurrentIndex(i))

        h.addStretch()
        h.addWidget(make_button("Settings", "secondary", self.show_settings_dialog, small=True))
        layout.addWidget(bar)

    def _stat_card(self, caption, value_id, with_bar=True):
        card = QFrame()
        card.setObjectName("tile")
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 12, 16, 14)
        v.setSpacing(2)

        cap = QLabel(caption)
        cap.setObjectName("statCaption")
        value = QLabel("…")
        value.setObjectName(value_id)
        detail = QLabel(" ")
        detail.setObjectName("rowMuted")

        v.addWidget(cap)
        v.addWidget(value)
        v.addWidget(detail)
        if with_bar:
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setTextVisible(False)
            v.addSpacing(4)
            v.addWidget(bar)
        else:
            bar = None
            spacer = QWidget()
            spacer.setFixedHeight(8)
            v.addWidget(spacer)
        return card, value, detail, bar

    def create_stats(self, layout):
        strip = QFrame()
        strip.setObjectName("statsbar")
        row = QHBoxLayout(strip)
        row.setContentsMargins(16, 8, 16, 6)
        row.setSpacing(14)

        ram_card, self.ram_used_label, self.ram_detail, self.ram_bar = self._stat_card("RAM Used", "statRam")
        disk_card, self.disk_used_label, self.disk_detail, self.disk_bar = self._stat_card("Disk Used (Home)", "statDisk")
        cache_card, self.cache_size_label, self.cache_detail, _ = self._stat_card("Cache Size", "statCache", with_bar=False)
        self.cache_detail.setText("~/.cache")

        row.addWidget(ram_card, 1)
        row.addWidget(disk_card, 1)
        row.addWidget(cache_card, 1)
        layout.addWidget(strip)

    def _add_action(self, btn):
        self.action_buttons.append(btn)
        return btn

    def _page(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(10)
        self.pages.addWidget(page)
        return v

    # ----- Processes tab -----

    def create_processes_page(self):
        v = self._page()

        self.proc_table = QTableWidget(self.PROC_ROWS, 4)
        t = self.proc_table
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        t.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        t.setShowGrid(True)
        t.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        t.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(30)

        head = t.horizontalHeader()
        head.setHighlightSections(False)
        head.setSectionsClickable(False)
        head.setFixedHeight(50)
        head.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col, width in ((1, 90), (2, 130), (3, 100)):
            head.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            t.setColumnWidth(col, width)

        left = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom
        right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom
        for col, (text, align) in enumerate([("Name", left), ("PID", right),
                                             ("Memory", right), ("RAM", right)]):
            item = QTableWidgetItem(text)
            item.setTextAlignment(align)
            t.setHorizontalHeaderItem(col, item)

        for r in range(self.PROC_ROWS):
            for c in range(4):
                item = QTableWidgetItem("")
                item.setFlags(Qt.ItemFlag.ItemIsEnabled)
                h_align = Qt.AlignmentFlag.AlignLeft if c == 0 else Qt.AlignmentFlag.AlignRight
                item.setTextAlignment(h_align | Qt.AlignmentFlag.AlignVCenter)
                t.setItem(r, c, item)
        t.setFrameShape(QFrame.Shape.NoFrame)
        wrap = QFrame()
        wrap.setObjectName("card")
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(10, 8, 10, 10)
        wl.addWidget(t)
        v.addWidget(wrap, 1)

        self.ram_progress = QProgressBar()
        self.ram_progress.setTextVisible(False)
        self.ram_progress.setVisible(False)
        v.addWidget(self.ram_progress)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        btns.addStretch()
        btns.addWidget(self._add_action(make_button("Free RAM Cache", "secondary", lambda: self.start_cleanup('ram'))))
        btns.addWidget(make_button("Kill Processes", "danger", self.show_kill_app_dialog))
        v.addLayout(btns)

    # ----- Disk Cleanup tab -----

    def _action_row(self, title, desc, button):
        row = QFrame()
        row.setObjectName("row")
        row.setMinimumHeight(70)
        h = QHBoxLayout(row)
        h.setContentsMargins(18, 12, 16, 12)
        h.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(2)
        name = QLabel(title)
        name.setObjectName("rowName")
        text = QLabel(desc)
        text.setObjectName("rowMuted")
        col.addWidget(name)
        col.addWidget(text)
        button.setFixedWidth(132)
        h.addLayout(col, 1)
        h.addWidget(button)
        return row

    def create_disk_page(self):
        v = self._page()

        title = QLabel("Disk Cleanup")
        title.setObjectName("title")
        v.addWidget(title)

        rows = [
            ("Cache", "Everything inside ~/.cache", "Clean Cache", "secondary", 'cache'),
            ("Browser Cache", "Firefox, Brave, Chrome and Chromium caches", "Browser Cache", "secondary", 'browser'),
            ("Temp Files", "Your files in /tmp and the Trash", "Temp Files", "secondary", 'temp'),
            ("Clean All", "Cache, browser cache, temp files, Trash and old logs", "Clean All", "danger", 'all'),
        ]
        for name, desc, label, kind, key in rows:
            btn = self._add_action(make_button(label, kind, lambda k=key: self.start_cleanup(k)))
            v.addWidget(self._action_row(name, desc, btn))

        self.disk_progress = QProgressBar()
        self.disk_progress.setTextVisible(False)
        self.disk_progress.setVisible(False)
        v.addWidget(self.disk_progress)
        v.addStretch()

    # ----- Large Files tab -----

    def create_scan_page(self):
        v = self._page()

        top = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(2)
        title = QLabel("Large Files")
        title.setObjectName("title")
        sub = QLabel("Find files over 100 MB in your home folder")
        sub.setObjectName("subtitle")
        col.addWidget(title)
        col.addWidget(sub)
        top.addLayout(col, 1)
        self.scan_btn = make_button("Scan for Large Files (>100MB)", "primary", self.scan_large_files)
        top.addWidget(self.scan_btn)
        v.addLayout(top)

        self.file_scroll = QScrollArea()
        self.file_scroll.setObjectName("list")
        self.file_scroll.setWidgetResizable(True)
        self.file_scroll.setMinimumHeight(220)
        container = QWidget()
        self.file_vlayout = QVBoxLayout(container)
        self.file_vlayout.setContentsMargins(6, 6, 6, 6)
        self.file_vlayout.setSpacing(0)
        self.file_vlayout.addStretch()
        self.file_scroll.setWidget(container)
        v.addWidget(self.file_scroll, 1)

        self.scan_progress = QProgressBar()
        self.scan_progress.setTextVisible(False)
        self.scan_progress.setVisible(False)
        v.addWidget(self.scan_progress)

    # ---------- stats ----------

    def update_stats(self):
        ram = CleanupUtils.get_ram_usage()
        self.ram_used_label.setText(CleanupUtils.format_bytes(ram['used']))
        self.ram_detail.setText(f"{ram['percent']:.0f}% of {CleanupUtils.format_bytes(ram['total'])}")
        self.ram_bar.setValue(int(round(ram['percent'])))

        disk = CleanupUtils.get_disk_usage()
        if disk:
            self.disk_used_label.setText(CleanupUtils.format_bytes(disk['used']))
            self.disk_detail.setText(f"{disk['percent']:.0f}% of {CleanupUtils.format_bytes(disk['total'])}")
            self.disk_bar.setValue(int(round(disk['percent'])))

        self.update_process_list()

    def refresh_cache_size(self):
        """Cache size can be slow to compute, so do it in a thread."""
        if self._cache_refreshing:
            return
        self._cache_refreshing = True

        def work():
            try:
                size = CleanupUtils.get_cache_size()
            except Exception:
                size = 0
            self.signals.cache_size.emit(size)

        threading.Thread(target=work, daemon=True).start()

    def on_cache_size(self, size):
        self._cache_refreshing = False
        self.cache_size_label.setText(CleanupUtils.format_bytes(size))

    def update_process_list(self):
        procs = []
        try:
            for p in psutil.process_iter(['pid', 'name', 'memory_percent', 'memory_info']):
                info = p.info
                mem_info = info.get('memory_info')
                procs.append((info.get('memory_percent') or 0.0,
                              info.get('name') or '?',
                              info['pid'],
                              mem_info.rss if mem_info else 0))
        except Exception:
            pass
        procs.sort(key=lambda x: x[0], reverse=True)

        # Column header shows the total RAM usage, like Task Manager
        total_pct = CleanupUtils.get_ram_usage()['percent']
        self.proc_table.horizontalHeaderItem(3).setText(f"{total_pct:.0f}%\nRAM")

        for r in range(self.PROC_ROWS):
            if r < len(procs):
                mem_pct, pname, ppid, rss = procs[r]
                texts = [pname, str(ppid), f"{rss / (1024 * 1024):,.1f} MB", f"{mem_pct:.1f}%"]
                shade = heat_color(mem_pct, self.dark, ACCENTS[self.accent_key]['base'])
            else:
                texts = ["", "", "", ""]
                shade = None
            for c, text in enumerate(texts):
                item = self.proc_table.item(r, c)
                item.setText(text)
                item.setBackground(QBrush(shade) if (shade and c >= 2) else QBrush())

    # ---------- cleanup tasks ----------

    def set_actions_enabled(self, enabled):
        for btn in self.action_buttons:
            btn.setEnabled(enabled)

    def start_cleanup(self, kind):
        if self._busy:
            return

        tasks = {
            'cache': (CleanupUtils.clean_cache, self.disk_progress, None),
            'browser': (CleanupUtils.clean_browser_cache, self.disk_progress, None),
            'temp': (CleanupUtils.clean_temp_files, self.disk_progress,
                     "Delete your temp files and empty the Trash?"),
            'all': (CleanupUtils.clean_all, self.disk_progress,
                    "This will delete cache, browser cache, temp files, Trash and old logs.\n\nContinue?"),
            'ram': (CleanupUtils.free_ram, self.ram_progress, None),
        }
        func, bar, confirm = tasks[kind]

        if confirm:
            reply = QMessageBox.question(
                self, "Confirm", confirm,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        self._busy = True
        self._active_kind = kind
        self._active_bar = bar
        bar.setRange(0, 0)  # busy indicator
        bar.setVisible(True)
        self.set_actions_enabled(False)

        def work():
            try:
                ok, msg = func()
            except Exception as e:
                ok, msg = False, f"Error: {e}"
            self.signals.cleanup_done.emit(ok, msg)

        threading.Thread(target=work, daemon=True).start()

    def on_cleanup_done(self, ok, msg):
        self._busy = False
        if self._active_bar is not None:
            self._active_bar.setVisible(False)
            self._active_bar = None
        self.set_actions_enabled(True)
        self.update_stats()
        self.refresh_cache_size()
        if ok:
            # Free RAM Cache finishes silently (the RAM stat refreshes above)
            if self._active_kind != 'ram':
                QMessageBox.information(self, "Done", msg)
        else:
            QMessageBox.warning(self, "Problem", msg)

    # ---------- large file scan ----------

    def scan_large_files(self):
        if self._scanning:
            return
        self._scanning = True
        self.scan_btn.setEnabled(False)
        self.scan_progress.setRange(0, 0)
        self.scan_progress.setVisible(True)

        clear_layout(self.file_vlayout)
        self._add_file_status("Scanning for large files (>100MB)...")

        def work():
            try:
                files = CleanupUtils.get_large_files(100)
            except Exception as e:
                self.signals.scan_failed.emit(str(e))
                return
            self.signals.scan_done.emit(files)

        threading.Thread(target=work, daemon=True).start()

    def _add_file_status(self, text):
        self.file_vlayout.addSpacing(24)
        label = QLabel(text)
        label.setObjectName("status")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.file_vlayout.addWidget(label)
        self.file_vlayout.addStretch()

    def _finish_scan(self):
        self._scanning = False
        self.scan_btn.setEnabled(True)
        self.scan_progress.setVisible(False)
        clear_layout(self.file_vlayout)

    def on_scan_done(self, files):
        self._finish_scan()
        if not files:
            self._add_file_status("No large files found (>100MB)")
            return
        for file in files[:20]:
            self.file_vlayout.addWidget(self._file_row(file))
        self.file_vlayout.addStretch()

    def on_scan_failed(self, error):
        self._finish_scan()
        self._add_file_status(f"Scan failed: {error}")

    def _file_row(self, file):
        row = QFrame()
        row.setObjectName("listrow")
        row.setFixedHeight(56)
        h = QHBoxLayout(row)
        h.setContentsMargins(14, 0, 14, 0)
        h.setSpacing(12)

        info = QVBoxLayout()
        info.setSpacing(2)
        name_label = QLabel(shorten_path(file['name'], 50))
        name_label.setObjectName("rowName")
        name_label.setToolTip(file['name'])
        path_label = QLabel(shorten_path(file['path']))
        path_label.setObjectName("rowMuted")
        path_label.setToolTip(file['path'])
        info.addWidget(name_label)
        info.addWidget(path_label)

        size_label = QLabel(f"{file['size']:.1f} MB")
        size_label.setObjectName("rowValue")
        size_label.setMinimumWidth(80)
        size_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        delete_btn = make_button("Delete", "danger", small=True,
                                 slot=lambda p=file['path'], r=row: self.delete_file(p, r))

        h.addLayout(info, 1)
        h.addWidget(size_label)
        h.addWidget(delete_btn)
        return row

    def delete_file(self, filepath, row):
        reply = QMessageBox.question(
            self, 'Confirm Delete',
            f'Are you sure you want to delete:\n{filepath}?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            os.remove(filepath)
        except Exception as e:
            QMessageBox.warning(self, "Problem", f"Error deleting: {e}")
            return
        row.setParent(None)
        row.deleteLater()
        self.update_stats()
        self.refresh_cache_size()

    # ---------- kill heavy apps ----------

    def get_all_processes(self):
        procs = []
        my_pid = os.getpid()
        attrs = ['pid', 'ppid', 'name', 'username', 'memory_percent', 'memory_info']
        for proc in psutil.process_iter(attrs):
            try:
                info = proc.info
                pid = info['pid']
                # skip: init, kernel threads, and this app itself
                if pid in (1, 2, my_pid) or info.get('ppid') == 2:
                    continue
                mem_info = info.get('memory_info')
                procs.append({
                    'pid': pid,
                    'name': info.get('name') or '?',
                    'user': info.get('username') or '?',
                    'mem_mb': mem_info.rss / (1024 * 1024) if mem_info else 0.0,
                    'mem_percent': info.get('memory_percent') or 0.0,
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return sorted(procs, key=lambda x: x['mem_mb'], reverse=True)

    # column layout shared by the header and every row: (title, width, align right?)
    KILL_COLS = [("Memory", 90, True), ("% RAM", 60, True), ("PID", 70, True), ("User", 110, False)]
    KILL_BTN_WIDTH = 68

    def show_kill_app_dialog(self):
        dialog = GlassDialog(self)
        dialog.setWindowTitle("Kill Processes")
        dialog.setMinimumSize(760, 560)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        desc = QLabel("All Running Processes")
        desc.setObjectName("title")
        layout.addWidget(desc)

        # column header row
        head = QFrame()
        head.setObjectName("headrow")
        hh = QHBoxLayout(head)
        hh.setContentsMargins(21, 6, 21, 6)
        hh.setSpacing(12)
        name_head = QLabel("Name")
        name_head.setObjectName("colHead")
        hh.addWidget(name_head, 1)
        for title, width, right in self.KILL_COLS:
            lab = QLabel(title)
            lab.setObjectName("colHead")
            lab.setFixedWidth(width)
            lab.setAlignment((Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft)
                             | Qt.AlignmentFlag.AlignVCenter)
            hh.addWidget(lab)
        spacer = QWidget()
        spacer.setFixedWidth(self.KILL_BTN_WIDTH)
        hh.addWidget(spacer)
        layout.addWidget(head)

        scroll = QScrollArea()
        scroll.setObjectName("list")
        scroll.setWidgetResizable(True)
        container = QWidget()
        list_layout = QVBoxLayout(container)
        list_layout.setContentsMargins(6, 6, 6, 6)
        list_layout.setSpacing(0)
        scroll.setWidget(container)
        layout.addWidget(scroll, 1)

        def populate():
            clear_layout(list_layout)
            procs = self.get_all_processes()
            if not procs:
                list_layout.addSpacing(24)
                label = QLabel("No processes found")
                label.setObjectName("status")
                label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                list_layout.addWidget(label)
            else:
                for proc in procs:
                    list_layout.addWidget(self._process_row(proc, dialog))
            list_layout.addStretch()

        populate()

        close_row = QHBoxLayout()
        close_row.setSpacing(8)
        close_row.addStretch()
        close_row.addWidget(make_button("Refresh", "secondary", populate))
        close_row.addWidget(make_button("Close", "primary", dialog.accept))
        layout.addLayout(close_row)

        dialog.exec()
        self.update_stats()

    def _process_row(self, proc, parent):
        row = QFrame()
        row.setObjectName("listrow")
        row.setFixedHeight(38)
        h = QHBoxLayout(row)
        h.setContentsMargins(14, 0, 14, 0)
        h.setSpacing(12)

        name = QLabel(proc['name'])
        name.setObjectName("rowName")
        name.setToolTip(proc['name'])
        h.addWidget(name, 1)

        values = [f"{proc['mem_mb']:,.1f} MB", f"{proc['mem_percent']:.1f}%",
                  str(proc['pid']), proc['user']]
        for text, (_title, width, right) in zip(values, self.KILL_COLS):
            lab = QLabel(text)
            lab.setObjectName("rowValue")
            lab.setFixedWidth(width)
            lab.setAlignment((Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft)
                             | Qt.AlignmentFlag.AlignVCenter)
            h.addWidget(lab)

        kill_btn = make_button("Kill", "danger", small=True,
                               slot=lambda p=proc, r=row: self.kill_process(p, r, parent))
        kill_btn.setFixedWidth(self.KILL_BTN_WIDTH)
        h.addWidget(kill_btn)
        return row

    def kill_process(self, proc, row, parent):
        """One click, no confirmation: ask nicely first, force-kill if it won't exit."""
        try:
            p = psutil.Process(proc['pid'])
            p.terminate()
            try:
                p.wait(timeout=1.5)
            except psutil.TimeoutExpired:
                p.kill()
                p.wait(timeout=1.5)
        except psutil.NoSuchProcess:
            pass  # already closed
        except psutil.AccessDenied:
            QMessageBox.warning(parent, "Problem",
                                f"Permission denied: {proc['name']} (owned by {proc['user']})")
            return
        except psutil.TimeoutExpired:
            QMessageBox.warning(parent, "Problem", f"{proc['name']} did not exit.")
            return
        except Exception as e:
            QMessageBox.warning(parent, "Problem", f"Error killing {proc['name']}: {e}")
            return
        # Remove just this row (the list keeps its scroll position)
        row.setParent(None)
        row.deleteLater()

    # ---------- theme & settings ----------

    def apply_theme(self):
        self.setStyleSheet(build_style(self.dark, self.accent_key))
        self.update_backdrops()

    def update_backdrops(self):
        central = self.centralWidget()
        if central is not None:
            central.update()
        for dlg in self.findChildren(QDialog):
            dlg.update()

    def set_dark(self, on):
        self.dark = bool(on)
        self.settings.setValue("dark", self.dark)
        self.apply_theme()
        self.update_process_list()

    def set_accent(self, key):
        self.accent_key = key
        self.settings.setValue("accent", key)
        self.apply_theme()
        self.update_process_list()

    def _toggle_button(self, state):
        btn = make_button("ON" if state else "OFF", "toggle")
        btn.setMinimumWidth(48)
        btn.setCheckable(True)
        btn.setChecked(state)
        btn.toggled.connect(lambda on, b=btn: b.setText("ON" if on else "OFF"))
        return btn

    def show_settings_dialog(self):
        dialog = GlassDialog(self)
        dialog.setWindowTitle("Settings")
        dialog.setMinimumWidth(580)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # ----- Appearance -----
        look = QGroupBox("Appearance")
        lv = QVBoxLayout(look)
        lv.setSpacing(14)

        mode_row = QHBoxLayout()
        mode_label = QLabel("Dark Mode")
        mode_label.setObjectName("rowName")
        dark_btn = self._toggle_button(self.dark)
        mode_row.addWidget(mode_label)
        mode_row.addStretch()
        mode_row.addWidget(dark_btn)
        lv.addLayout(mode_row)

        scheme_label = QLabel("Color Scheme")
        scheme_label.setObjectName("rowName")
        lv.addWidget(scheme_label)

        swatch_row = QHBoxLayout()
        swatch_row.setSpacing(14)
        group = QButtonGroup(dialog)
        group.setExclusive(True)
        swatches = {}
        for key, acc in ACCENTS.items():
            col = QVBoxLayout()
            col.setSpacing(4)
            btn = QPushButton()
            btn.setCheckable(True)
            btn.setChecked(key == self.accent_key)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(acc["name"])
            btn.setFixedSize(46, 46)
            btn.clicked.connect(lambda _checked=False, k=key: self.set_accent(k))
            group.addButton(btn)
            name = QLabel(acc["name"])
            name.setObjectName("rowMuted")
            name.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addWidget(btn, alignment=Qt.AlignmentFlag.AlignCenter)
            col.addWidget(name)
            swatch_row.addLayout(col)
            swatches[key] = btn
        swatch_row.addStretch()
        lv.addLayout(swatch_row)

        def style_swatches():
            ring = "#eef0ff" if self.dark else "#1b1e3a"
            for key, btn in swatches.items():
                acc = ACCENTS[key]
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: {acc['base']}; border: 3px solid transparent;"
                    f" border-radius: 12px; min-width: 40px; max-width: 40px; min-height: 40px; max-height: 40px; padding: 0; }}"
                    f"QPushButton:hover {{ border: 3px solid {acc['end']}; }}"
                    f"QPushButton:checked {{ border: 3px solid {ring}; }}"
                )

        style_swatches()
        dark_btn.toggled.connect(lambda on: (self.set_dark(on), style_swatches()))
        layout.addWidget(look)

        close_row = QHBoxLayout()
        close_row.addStretch()
        close_row.addWidget(make_button("Close", "primary", dialog.accept))
        layout.addLayout(close_row)

        dialog.exec()

    # ---------- window ----------

    def closeEvent(self, event):
        self.timer.stop()
        self.cache_timer.stop()
        event.accept()


# ==================== MAIN ====================

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = CleanupApp()
    window.show()
    sys.exit(app.exec())