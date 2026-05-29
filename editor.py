"""
Pure Badminton Career Editor v1.0
A save game editor for the offline career mode of Pure Badminton.
For personal/offline use only.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, colorchooser
import json
import gzip
import io
import os
import shutil
import struct
from datetime import datetime
import ctypes
from ctypes import wintypes

# ============================================================
# WINDOWS MEMORY MANAGEMENT (Trainer Core)
# ============================================================
class MEMORY_BASIC_INFORMATION64(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_uint64),
        ("AllocationBase", ctypes.c_uint64),
        ("AllocationProtect", ctypes.c_uint32),
        ("alignment1", ctypes.c_uint32),
        ("RegionSize", ctypes.c_uint64),
        ("State", ctypes.c_uint32),
        ("Protect", ctypes.c_uint32),
        ("Type", ctypes.c_uint32),
        ("alignment2", ctypes.c_uint32),
    ]

class PROCESSENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", ctypes.c_uint32),
        ("cntUsage", ctypes.c_uint32),
        ("th32ProcessID", ctypes.c_uint32),
        ("th32DefaultHeapID", ctypes.c_void_p),
        ("th32ModuleID", ctypes.c_uint32),
        ("cntThreads", ctypes.c_uint32),
        ("th32ParentProcessID", ctypes.c_uint32),
        ("pcPriClassBase", ctypes.c_int32),
        ("dwFlags", ctypes.c_uint32),
        ("szExeFile", ctypes.c_char * 260)
    ]

class WinMemoryManager:
    def __init__(self, pid):
        self.pid = pid
        self.kernel32 = ctypes.windll.kernel32
        
        # Setup signatures
        self.kernel32.VirtualQueryEx.argtypes = [
            ctypes.c_void_p, 
            ctypes.c_void_p, 
            ctypes.POINTER(MEMORY_BASIC_INFORMATION64), 
            ctypes.c_size_t
        ]
        self.kernel32.VirtualQueryEx.restype = ctypes.c_size_t

        self.kernel32.ReadProcessMemory.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_size_t,
            ctypes.POINTER(ctypes.c_size_t)
        ]
        self.kernel32.ReadProcessMemory.restype = ctypes.c_int

        self.kernel32.WriteProcessMemory.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_size_t,
            ctypes.POINTER(ctypes.c_size_t)
        ]
        self.kernel32.WriteProcessMemory.restype = ctypes.c_int
        
        # Open process: VM_READ (0x10) | VM_WRITE (0x20) | VM_OPERATION (0x08) | QUERY_INFORMATION (0x0400)
        self.process_handle = self.kernel32.OpenProcess(0x0010 | 0x0020 | 0x0008 | 0x0400, False, pid)
        if not self.process_handle:
            raise Exception(f"OpenProcess failed with error: {self.kernel32.GetLastError()}")

    def __del__(self):
        if hasattr(self, "process_handle") and self.process_handle:
            self.kernel32.CloseHandle(self.process_handle)

    def aob_scan(self, pattern):
        mbi = MEMORY_BASIC_INFORMATION64()
        addr = 0x10000
        max_addr = 0x7FFFFFFFFFFF
        matches = []
        
        while addr < max_addr:
            result = self.kernel32.VirtualQueryEx(
                self.process_handle, 
                ctypes.c_void_p(addr), 
                ctypes.byref(mbi), 
                ctypes.sizeof(mbi)
            )
            if result == 0:
                break
                
            # MEM_COMMIT = 0x1000, PAGE_READWRITE = 0x04, PAGE_EXECUTE_READWRITE = 0x40
            if mbi.State == 0x1000 and (mbi.Protect & (0x04 | 0x40)) and not (mbi.Protect & 0x100):
                buffer = ctypes.create_string_buffer(mbi.RegionSize)
                bytes_read = ctypes.c_size_t()
                success = self.kernel32.ReadProcessMemory(
                    self.process_handle,
                    ctypes.c_void_p(mbi.BaseAddress),
                    buffer,
                    mbi.RegionSize,
                    ctypes.byref(bytes_read)
                )
                if success:
                    raw_data = buffer.raw[:bytes_read.value]
                    offset = raw_data.find(pattern)
                    while offset != -1:
                        matches.append(mbi.BaseAddress + offset)
                        offset = raw_data.find(pattern, offset + 1)
                        if len(matches) >= 10:  # limit scan results to save memory
                            return matches
                            
            addr = mbi.BaseAddress + mbi.RegionSize
            
        return matches

    def write_bytes(self, address, byte_data):
        bytes_written = ctypes.c_size_t()
        buf = ctypes.create_string_buffer(byte_data)
        success = self.kernel32.WriteProcessMemory(
            self.process_handle,
            ctypes.c_void_p(address),
            buf,
            len(byte_data),
            ctypes.byref(bytes_written)
        )
        return success == 1


# ============================================================
# CONSTANTS
# ============================================================
APP_TITLE = "Pure Badminton Career Editor v1.0"
SAVE_DIR = os.path.join(
    os.environ.get("USERPROFILE", ""),
    "AppData", "LocalLow", "DS SOFT", "Pure Badminton", "Save", "Careers"
)
HEADER_SIZE = 256

COUNTRIES = [
    "AFG", "ARE", "ARG", "AUS", "AUT", "AZE", "BEL", "BGD", "BGR", "BHR",
    "BOL", "BRA", "BRB", "BRN", "BWA", "CAN", "CHE", "CHL", "CHN", "CMR",
    "COK", "COL", "CRI", "CUB", "CYP", "CZE", "DEU", "DNK", "DOM", "DZA",
    "ECU", "EGY", "ERI", "ESP", "EST", "FIN", "FJI", "FRA", "FRO", "GBR",
    "GHA", "GNQ", "GRC", "GRL", "GTM", "GUM", "GUY", "HKG", "HRV", "HUN",
    "IDN", "IND", "IRL", "IRN", "ISL", "ISR", "ITA", "JAM", "JPN", "KAZ",
    "KOR", "LAO", "LKA", "LSO", "LTU", "LUX", "LVA", "MAC", "MAR", "MDA",
    "MDG", "MDV", "MEX", "MLT", "MMR", "MNP", "MUS", "MYS", "NAM", "NCL",
    "NGA", "NLD", "NOR", "NPL", "NZL", "PAN", "PER", "PHL", "POL", "PRI",
    "PRT", "PRY", "PYF", "REU", "ROU", "RWA", "SAU", "SGP", "SLV", "SRB",
    "SUR", "SVK", "SVN", "SWE", "SYR", "THA", "TTO", "TUR", "TWN", "UGA",
    "UKR", "USA", "VEN", "VNM", "ZAF", "ZMB", "ZWE"
]

COUNTRY_NAMES = {
    "VNM": "Vietnam", "USA": "United States", "GBR": "United Kingdom",
    "JPN": "Japan", "KOR": "South Korea", "CHN": "China", "IND": "India",
    "IDN": "Indonesia", "MYS": "Malaysia", "THA": "Thailand", "SGP": "Singapore",
    "FRA": "France", "DEU": "Germany", "ESP": "Spain", "ITA": "Italy",
    "BRA": "Brazil", "AUS": "Australia", "CAN": "Canada", "DNK": "Denmark",
    "SWE": "Sweden", "NOR": "Norway", "FIN": "Finland", "NLD": "Netherlands",
    "BEL": "Belgium", "CHE": "Switzerland", "AUT": "Austria", "POL": "Poland",
    "PRT": "Portugal", "GRC": "Greece", "TUR": "Turkey", "EGY": "Egypt",
    "ARG": "Argentina", "MEX": "Mexico", "COL": "Colombia", "PER": "Peru",
    "CHL": "Chile", "PHL": "Philippines", "TWN": "Taiwan", "HKG": "Hong Kong",
    "NZL": "New Zealand", "IRL": "Ireland", "ISR": "Israel", "SAU": "Saudi Arabia",
    "ARE": "UAE", "ROU": "Romania", "HUN": "Hungary", "CZE": "Czech Republic",
    "SVK": "Slovakia", "SRB": "Serbia", "HRV": "Croatia", "BGR": "Bulgaria",
    "UKR": "Ukraine", "RWA": "Rwanda", "ZAF": "South Africa", "NGA": "Nigeria",
}

MALE_HAIRCUTS = [
    "M_1", "M_2", "M_3", "M_4", "M_6", "M_7", "M_8", "M_9",
    "M_10", "M_11", "M_21", "M_22", "M_23", "M_24", "M_25", "M_Haircap"
]
FEMALE_HAIRCUTS = [
    "F_1", "F_2", "F_3", "F_4", "F_5", "F_6", "F_7", "F_8", "F_9", "F_10"
]

BEARD_TYPES = [
    "None", "FullLight", "ChinStrap", "Mustache", "Imperial",
    "Anchor", "VanDyke", "Circle", "FullLong", "FullVeryLong"
]

HAIR_COLORS = ["Black", "Auburn", "Red", "Brown", "DarkBlond", "DarkBrown", "Blond", "Grey"]
BEARD_COLORS = ["Black", "Auburn", "Red", "Brown", "DarkBlond", "DarkBrown", "Blond", "Grey"]
EYE_COLORS = ["Black", "Brown", "Hazel", "Green", "Blue", "Lightblue", "Grey"]

# ============================================================
# THEME COLORS
# ============================================================
BG_DARK = "#0f0f1a"
BG_CARD = "#1a1a2e"
BG_INPUT = "#16213e"
BG_HEADER = "#0a0a15"
FG_PRIMARY = "#e0e0ff"
FG_SECONDARY = "#8888bb"
FG_ACCENT = "#00d4ff"
FG_ACCENT2 = "#ff6b9d"
FG_ACCENT3 = "#ffd93d"
FG_SUCCESS = "#00e676"
FG_WARNING = "#ff9800"
BORDER_COLOR = "#2a2a4a"
SLIDER_TROUGH = "#1a1a3e"
BTN_PRIMARY = "#0066cc"
BTN_HOVER = "#0088ff"
BTN_DANGER = "#cc3333"
BTN_SUCCESS = "#00994d"


# ============================================================
# SAVE FILE I/O
# ============================================================
def read_save_file(path):
    """Read a .save file: 256-byte header + gzip-compressed JSON."""
    with open(path, "rb") as f:
        data = f.read()
    header = data[:HEADER_SIZE]
    compressed = data[HEADER_SIZE:]
    buf = io.BytesIO(compressed)
    with gzip.GzipFile(fileobj=buf, mode="rb") as gz:
        json_bytes = gz.read()
    json_str = json_bytes.decode("utf-8")
    return header, json.loads(json_str)


def write_save_file(path, header, career_data):
    """Write a .save file: 256-byte header + gzip-compressed JSON."""
    json_str = json.dumps(career_data, separators=(",", ":"), ensure_ascii=False)
    json_bytes = json_str.encode("utf-8")
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(json_bytes)
    compressed = buf.getvalue()
    with open(path, "wb") as f:
        f.write(header)
        f.write(compressed)


# ============================================================
# CUSTOM WIDGETS
# ============================================================
class StyledScale(tk.Canvas):
    """A custom-drawn slider with a modern look."""

    def __init__(self, parent, from_=0, to=100, value=50, variable=None,
                 length=300, height=36, command=None, **kwargs):
        super().__init__(parent, width=length, height=height,
                         bg=BG_CARD, highlightthickness=0, **kwargs)
        self.from_ = from_
        self.to = to
        self.length = length
        self.h = height
        self.command = command
        self.variable = variable

        self._dragging = False
        self.track_y = height // 2
        self.track_pad = 18
        self.knob_r = 9

        if variable is not None:
            self._value = variable.get()
        else:
            self._value = value

        self.bind("<Button-1>", self._on_click)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)
        self._draw()

    @property
    def val(self):
        return self._value

    @val.setter
    def val(self, v):
        self._value = max(self.from_, min(self.to, v))
        if self.variable is not None:
            self.variable.set(self._value)
        self._draw()

    def _val_to_x(self, v):
        ratio = (v - self.from_) / max(1, self.to - self.from_)
        return self.track_pad + ratio * (self.length - 2 * self.track_pad)

    def _x_to_val(self, x):
        ratio = (x - self.track_pad) / max(1, self.length - 2 * self.track_pad)
        ratio = max(0.0, min(1.0, ratio))
        return self.from_ + ratio * (self.to - self.from_)

    def _draw(self):
        self.delete("all")
        y = self.track_y
        x_start = self.track_pad
        x_end = self.length - self.track_pad
        x_val = self._val_to_x(self._value)

        # Track background
        self.create_line(x_start, y, x_end, y, fill=SLIDER_TROUGH, width=6,
                         capstyle="round")
        # Track filled portion
        color = self._get_gradient_color()
        self.create_line(x_start, y, x_val, y, fill=color, width=6,
                         capstyle="round")

        # Knob outer glow
        self.create_oval(x_val - self.knob_r - 3, y - self.knob_r - 3,
                         x_val + self.knob_r + 3, y + self.knob_r + 3,
                         fill="", outline=color, width=2)
        # Knob
        self.create_oval(x_val - self.knob_r, y - self.knob_r,
                         x_val + self.knob_r, y + self.knob_r,
                         fill=color, outline="white", width=1)

        # Value label
        self.create_text(x_val, y - 16, text=f"{self._value:.1f}",
                         fill=FG_PRIMARY, font=("Segoe UI", 8, "bold"))

    def _get_gradient_color(self):
        ratio = (self._value - self.from_) / max(1, self.to - self.from_)
        if ratio < 0.5:
            r = int(255 * (ratio * 2))
            g = int(200 + 55 * (ratio * 2))
            b = 50
        else:
            r = int(255 - 200 * ((ratio - 0.5) * 2))
            g = int(255 - 55 * ((ratio - 0.5) * 2))
            b = int(50 + 200 * ((ratio - 0.5) * 2))
        return f"#{r:02x}{g:02x}{b:02x}"

    def _on_click(self, event):
        self._dragging = True
        self.val = round(self._x_to_val(event.x), 1)
        if self.command:
            self.command(self._value)

    def _on_drag(self, event):
        if self._dragging:
            self.val = round(self._x_to_val(event.x), 1)
            if self.command:
                self.command(self._value)

    def _on_release(self, event):
        self._dragging = False


class GlowButton(tk.Canvas):
    """A modern button with glow effect."""

    def __init__(self, parent, text="Button", command=None, width=160, height=40,
                 color=BTN_PRIMARY, hover_color=BTN_HOVER, **kwargs):
        super().__init__(parent, width=width, height=height,
                         bg=BG_CARD, highlightthickness=0, **kwargs)
        self.text = text
        self.command = command
        self.w = width
        self.h = height
        self.color = color
        self.hover_color = hover_color
        self._hovering = False

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)
        self._draw()

    def _draw(self):
        self.delete("all")
        c = self.hover_color if self._hovering else self.color
        r = 8
        # Rounded rectangle
        self.create_arc(2, 2, 2 + 2 * r, 2 + 2 * r, start=90, extent=90,
                        fill=c, outline=c)
        self.create_arc(self.w - 2 - 2 * r, 2, self.w - 2, 2 + 2 * r,
                        start=0, extent=90, fill=c, outline=c)
        self.create_arc(2, self.h - 2 - 2 * r, 2 + 2 * r, self.h - 2,
                        start=180, extent=90, fill=c, outline=c)
        self.create_arc(self.w - 2 - 2 * r, self.h - 2 - 2 * r,
                        self.w - 2, self.h - 2, start=270, extent=90,
                        fill=c, outline=c)
        self.create_rectangle(2 + r, 2, self.w - 2 - r, self.h - 2,
                              fill=c, outline=c)
        self.create_rectangle(2, 2 + r, self.w - 2, self.h - 2 - r,
                              fill=c, outline=c)
        # Text
        self.create_text(self.w // 2, self.h // 2, text=self.text,
                         fill="white", font=("Segoe UI", 10, "bold"))

    def _on_enter(self, event):
        self._hovering = True
        self._draw()

    def _on_leave(self, event):
        self._hovering = False
        self._draw()

    def _on_click(self, event):
        if self.command:
            self.command()


# ============================================================
# MAIN APPLICATION
# ============================================================
class PureBadmintonEditor:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.configure(bg=BG_DARK)
        self.root.geometry("980x780")
        self.root.minsize(900, 700)

        self.save_path = None
        self.header = None
        self.career_data = None
        self.stat_vars = {}
        self.stat_sliders = {}

        # Memory / Trainer Variables
        self.mem_manager = None
        self.stats_addr = None
        self.game_running = False
        self.original_stats = {}

        self._setup_styles()
        self._build_ui()

        # Try auto-detect save files
        self._auto_detect_saves()

        # Start game process polling loop
        self._poll_game_status()

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure("Dark.TFrame", background=BG_DARK)
        style.configure("Card.TFrame", background=BG_CARD, relief="flat")
        style.configure("Header.TLabel", background=BG_DARK, foreground=FG_ACCENT,
                         font=("Segoe UI", 18, "bold"))
        style.configure("SubHeader.TLabel", background=BG_CARD, foreground=FG_ACCENT,
                         font=("Segoe UI", 12, "bold"))
        style.configure("Dark.TLabel", background=BG_CARD, foreground=FG_PRIMARY,
                         font=("Segoe UI", 10))
        style.configure("Dim.TLabel", background=BG_CARD, foreground=FG_SECONDARY,
                         font=("Segoe UI", 9))
        style.configure("Accent.TLabel", background=BG_CARD, foreground=FG_ACCENT,
                         font=("Segoe UI", 10, "bold"))
        style.configure("Status.TLabel", background=BG_DARK, foreground=FG_SUCCESS,
                         font=("Segoe UI", 9))

        style.configure("Dark.TEntry", fieldbackground=BG_INPUT, foreground=FG_PRIMARY,
                         insertcolor=FG_PRIMARY, borderwidth=1,
                         font=("Segoe UI", 10))
        style.map("Dark.TEntry", fieldbackground=[("focus", "#1e2d50")])

        style.configure("Dark.TCombobox", fieldbackground=BG_INPUT,
                         foreground=FG_PRIMARY, background=BG_INPUT,
                         arrowcolor=FG_ACCENT, borderwidth=1,
                         font=("Segoe UI", 10))
        style.map("Dark.TCombobox",
                   fieldbackground=[("readonly", BG_INPUT)],
                   foreground=[("readonly", FG_PRIMARY)])

        style.configure("Dark.TSpinbox", fieldbackground=BG_INPUT,
                         foreground=FG_PRIMARY, background=BG_INPUT,
                         arrowcolor=FG_ACCENT, borderwidth=1,
                         font=("Segoe UI", 10))

        style.configure("Dark.TNotebook", background=BG_DARK, borderwidth=0)
        style.configure("Dark.TNotebook.Tab", background=BG_CARD,
                         foreground=FG_SECONDARY, padding=[16, 8],
                         font=("Segoe UI", 10))
        style.map("Dark.TNotebook.Tab",
                   background=[("selected", BG_INPUT)],
                   foreground=[("selected", FG_ACCENT)])

        style.configure("Dark.TCheckbutton", background=BG_CARD,
                         foreground=FG_PRIMARY, font=("Segoe UI", 10))

        style.configure("Dark.TLabelframe", background=BG_CARD,
                         foreground=FG_ACCENT, borderwidth=1,
                         font=("Segoe UI", 10, "bold"))
        style.configure("Dark.TLabelframe.Label", background=BG_CARD,
                         foreground=FG_ACCENT, font=("Segoe UI", 10, "bold"))

    def _build_ui(self):
        # Header bar
        header_frame = tk.Frame(self.root, bg=BG_HEADER, height=64)
        header_frame.pack(fill="x")
        header_frame.pack_propagate(False)

        tk.Label(header_frame, text="🏸", font=("Segoe UI", 24),
                 bg=BG_HEADER, fg=FG_ACCENT).pack(side="left", padx=(20, 8))
        tk.Label(header_frame, text="Pure Badminton Career Editor",
                 font=("Segoe UI", 16, "bold"), bg=BG_HEADER,
                 fg=FG_PRIMARY).pack(side="left")
        tk.Label(header_frame, text="v1.1 — Trainer & Save Editor",
                 font=("Segoe UI", 9), bg=BG_HEADER,
                 fg=FG_SECONDARY).pack(side="left", padx=(10, 0), pady=(4, 0))

        # Đèn báo trạng thái game bên phải Header
        self.status_frame = tk.Frame(header_frame, bg=BG_HEADER)
        self.status_frame.pack(side="right", padx=20, pady=18)
        
        self.status_lamp = tk.Canvas(self.status_frame, width=12, height=12, bg=BG_HEADER, highlightthickness=0)
        self.status_lamp.pack(side="left", padx=(0, 6), pady=3)
        self.lamp_circle = self.status_lamp.create_oval(1, 1, 11, 11, fill="#cc3333", outline="")
        
        self.status_label = tk.Label(self.status_frame, text="Game Đang Tắt (Chế độ Save)",
                                     font=("Segoe UI", 10, "bold"), bg=BG_HEADER,
                                     fg=FG_SECONDARY)
        self.status_label.pack(side="left")

        # Toolbar
        toolbar = tk.Frame(self.root, bg=BG_DARK, height=56)
        toolbar.pack(fill="x", padx=16, pady=(10, 0))
        toolbar.pack_propagate(False)

        self.save_combo_var = tk.StringVar()
        self.save_combo = ttk.Combobox(toolbar, textvariable=self.save_combo_var,
                                        state="readonly", width=50,
                                        style="Dark.TCombobox")
        self.save_combo.pack(side="left", padx=(0, 8), pady=10)
        self.save_combo.bind("<<ComboboxSelected>>", self._on_save_selected)

        GlowButton(toolbar, text="📂 Tải File Save", command=self._load_file,
                   width=120, height=36, color="#335588").pack(side="left", padx=4, pady=10)
        GlowButton(toolbar, text="🔄 Tải lại", command=self._reload,
                   width=100, height=36, color="#555533").pack(side="left", padx=4, pady=10)

        self.save_btn = GlowButton(toolbar, text="💾 Lưu Savefile", command=self._save,
                                    width=130, height=36, color=BTN_SUCCESS)
        self.save_btn.pack(side="right", padx=4, pady=10)

        self.apply_btn = GlowButton(toolbar, text="⚡ Hack Trực Tiếp vào RAM", command=self._apply_to_game,
                                     width=220, height=36, color="#ff9900")
        self.apply_btn.pack(side="right", padx=4, pady=10)

        GlowButton(toolbar, text="⚡ MAX CHỈ SỐ", command=self._max_all_stats,
                   width=120, height=36, color="#993399").pack(side="right", padx=4, pady=10)

        GlowButton(toolbar, text="🔙 Khôi phục gốc", command=self._restore_backup,
                   width=140, height=36, color=BTN_DANGER).pack(side="right", padx=4, pady=10)

        # Status bar
        self.status_var = tk.StringVar(value="Ready — Select a save file to begin editing")
        status_bar = tk.Frame(self.root, bg=BG_DARK)
        status_bar.pack(fill="x", side="bottom", padx=16, pady=(0, 8))
        tk.Label(status_bar, textvariable=self.status_var,
                 font=("Segoe UI", 9), bg=BG_DARK,
                 fg=FG_SECONDARY, anchor="w").pack(fill="x")

        # Main content with notebook
        self.notebook = ttk.Notebook(self.root, style="Dark.TNotebook")
        self.notebook.pack(fill="both", expand=True, padx=16, pady=(10, 4))

        # --- Tab 1: Player Info & Stats ---
        self.tab_main = tk.Frame(self.notebook, bg=BG_DARK)
        self.notebook.add(self.tab_main, text="  ⚡ Player & Stats  ")

        # --- Tab 2: Appearance ---
        self.tab_appearance = tk.Frame(self.notebook, bg=BG_DARK)
        self.notebook.add(self.tab_appearance, text="  🎨 Appearance  ")

        # --- Tab 3: Career ---
        self.tab_career = tk.Frame(self.notebook, bg=BG_DARK)
        self.notebook.add(self.tab_career, text="  🏆 Career  ")

        self._build_tab_main()
        self._build_tab_appearance()
        self._build_tab_career()

    def _build_tab_main(self):
        """Build the Player Info & Stats tab."""
        container = tk.Frame(self.tab_main, bg=BG_DARK)
        container.pack(fill="both", expand=True, padx=4, pady=4)

        # Left column: Player Info
        left = tk.Frame(container, bg=BG_CARD, width=340)
        left.pack(side="left", fill="both", padx=(0, 6), pady=0)

        tk.Label(left, text="👤 Player Info", font=("Segoe UI", 13, "bold"),
                 bg=BG_CARD, fg=FG_ACCENT).pack(anchor="w", padx=16, pady=(16, 10))

        info_frame = tk.Frame(left, bg=BG_CARD)
        info_frame.pack(fill="x", padx=16, pady=0)

        fields = [
            ("First Name", "firstName"),
            ("Last Name", "lastName"),
            ("Height (cm)", "height"),
            ("Gender (m/f)", "gender"),
        ]

        self.info_vars = {}
        for i, (label, key) in enumerate(fields):
            tk.Label(info_frame, text=label, font=("Segoe UI", 9),
                     bg=BG_CARD, fg=FG_SECONDARY).grid(
                row=i, column=0, sticky="w", pady=(8, 0))
            var = tk.StringVar()
            self.info_vars[key] = var
            entry = ttk.Entry(info_frame, textvariable=var, style="Dark.TEntry",
                              width=22)
            entry.grid(row=i, column=1, sticky="ew", padx=(10, 0), pady=(8, 0))

        info_frame.columnconfigure(1, weight=1)

        # Country dropdown
        tk.Label(info_frame, text="Country", font=("Segoe UI", 9),
                 bg=BG_CARD, fg=FG_SECONDARY).grid(
            row=len(fields), column=0, sticky="w", pady=(8, 0))
        self.info_vars["country"] = tk.StringVar()
        country_display = [f"{c} — {COUNTRY_NAMES.get(c, c)}" for c in COUNTRIES]
        self.country_combo = ttk.Combobox(info_frame,
                                           textvariable=self.info_vars["country"],
                                           values=country_display,
                                           state="readonly", width=20,
                                           style="Dark.TCombobox")
        self.country_combo.grid(row=len(fields), column=1, sticky="ew",
                                padx=(10, 0), pady=(8, 0))

        # Left-handed checkbox
        self.left_handed_var = tk.BooleanVar()
        lh_check = tk.Checkbutton(info_frame, text="Left-handed",
                                   variable=self.left_handed_var,
                                   bg=BG_CARD, fg=FG_PRIMARY,
                                   selectcolor=BG_INPUT, activebackground=BG_CARD,
                                   activeforeground=FG_PRIMARY,
                                   font=("Segoe UI", 10))
        lh_check.grid(row=len(fields) + 1, column=0, columnspan=2,
                       sticky="w", pady=(12, 0))

        # Separator
        tk.Frame(left, bg=BORDER_COLOR, height=1).pack(fill="x", padx=16, pady=16)

        # Points & Rank
        tk.Label(left, text="📊 Points & Ranking", font=("Segoe UI", 13, "bold"),
                 bg=BG_CARD, fg=FG_ACCENT3).pack(anchor="w", padx=16, pady=(0, 10))

        pts_frame = tk.Frame(left, bg=BG_CARD)
        pts_frame.pack(fill="x", padx=16)

        for i, (label, key) in enumerate([("Points", "points"), ("Rank", "rank")]):
            tk.Label(pts_frame, text=label, font=("Segoe UI", 9),
                     bg=BG_CARD, fg=FG_SECONDARY).grid(
                row=i, column=0, sticky="w", pady=(6, 0))
            var = tk.StringVar()
            self.info_vars[key] = var
            entry = ttk.Entry(pts_frame, textvariable=var, style="Dark.TEntry",
                              width=15)
            entry.grid(row=i, column=1, sticky="ew", padx=(10, 0), pady=(6, 0))
        pts_frame.columnconfigure(1, weight=1)

        # Energy
        tk.Label(pts_frame, text="Energy", font=("Segoe UI", 9),
                 bg=BG_CARD, fg=FG_SECONDARY).grid(
            row=2, column=0, sticky="w", pady=(6, 0))
        self.info_vars["energy"] = tk.StringVar()
        entry = ttk.Entry(pts_frame, textvariable=self.info_vars["energy"],
                          style="Dark.TEntry", width=15)
        entry.grid(row=2, column=1, sticky="ew", padx=(10, 0), pady=(6, 0))

        # Progression Potential
        tk.Label(pts_frame, text="Growth Rate", font=("Segoe UI", 9),
                 bg=BG_CARD, fg=FG_SECONDARY).grid(
            row=3, column=0, sticky="w", pady=(6, 0))
        self.info_vars["progressionPotential"] = tk.StringVar()
        entry = ttk.Entry(pts_frame, textvariable=self.info_vars["progressionPotential"],
                          style="Dark.TEntry", width=15)
        entry.grid(row=3, column=1, sticky="ew", padx=(10, 0), pady=(6, 0))

        # Right column: Stats
        right = tk.Frame(container, bg=BG_CARD)
        right.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=0)

        tk.Label(right, text="💪 Player Stats", font=("Segoe UI", 13, "bold"),
                 bg=BG_CARD, fg=FG_ACCENT2).pack(anchor="w", padx=20, pady=(16, 6))

        tk.Label(right, text="Drag sliders to adjust stats (0 – 100)",
                 font=("Segoe UI", 9), bg=BG_CARD,
                 fg=FG_SECONDARY).pack(anchor="w", padx=20, pady=(0, 10))

        stats = [
            ("🛡️  Defense", "defense"),
            ("💥  Power", "power"),
            ("🎯  Precision", "precision"),
            ("⚡  Speed", "speed"),
            ("❤️  Stamina", "stamina"),
        ]

        for emoji_label, key in stats:
            frame = tk.Frame(right, bg=BG_CARD)
            frame.pack(fill="x", padx=20, pady=4)

            tk.Label(frame, text=emoji_label, font=("Segoe UI", 11),
                     bg=BG_CARD, fg=FG_PRIMARY, width=14,
                     anchor="w").pack(side="left")

            var = tk.DoubleVar(value=50.0)
            self.stat_vars[key] = var

            slider = StyledScale(frame, from_=0, to=100, value=50.0,
                                  variable=var, length=380, height=36)
            slider.pack(side="left", padx=(8, 0))
            self.stat_sliders[key] = slider

        # Quick presets
        tk.Frame(right, bg=BORDER_COLOR, height=1).pack(fill="x", padx=20, pady=16)
        tk.Label(right, text="⚙️ Quick Presets", font=("Segoe UI", 11, "bold"),
                 bg=BG_CARD, fg=FG_ACCENT3).pack(anchor="w", padx=20, pady=(0, 8))

        presets_frame = tk.Frame(right, bg=BG_CARD)
        presets_frame.pack(fill="x", padx=20)

        presets = [
            ("🔥 All 99", lambda: self._set_all_stats(99.0), "#cc3366"),
            ("⚡ All 90", lambda: self._set_all_stats(90.0), "#336699"),
            ("🏅 All 80", lambda: self._set_all_stats(80.0), "#669933"),
            ("📊 Balanced 75", lambda: self._set_all_stats(75.0), "#996633"),
            ("🎮 Speed Build", self._preset_speed, "#3399cc"),
            ("💪 Power Build", self._preset_power, "#cc6633"),
        ]

        for i, (text, cmd, color) in enumerate(presets):
            GlowButton(presets_frame, text=text, command=cmd,
                       width=145, height=32, color=color).grid(
                row=i // 3, column=i % 3, padx=4, pady=4)

    def _build_tab_appearance(self):
        """Build the Appearance tab."""
        container = tk.Frame(self.tab_appearance, bg=BG_DARK)
        container.pack(fill="both", expand=True, padx=4, pady=4)

        # Left: Hair & Face
        left = tk.Frame(container, bg=BG_CARD, width=380)
        left.pack(side="left", fill="both", padx=(0, 6))

        tk.Label(left, text="💇 Hair & Face", font=("Segoe UI", 13, "bold"),
                 bg=BG_CARD, fg=FG_ACCENT).pack(anchor="w", padx=16, pady=(16, 10))

        form = tk.Frame(left, bg=BG_CARD)
        form.pack(fill="x", padx=16)

        self.appear_vars = {}

        # Haircut
        tk.Label(form, text="Haircut", font=("Segoe UI", 9),
                 bg=BG_CARD, fg=FG_SECONDARY).grid(row=0, column=0, sticky="w", pady=(6, 0))
        self.appear_vars["haircut"] = tk.StringVar()
        self.haircut_combo = ttk.Combobox(form, textvariable=self.appear_vars["haircut"],
                                           values=MALE_HAIRCUTS + FEMALE_HAIRCUTS,
                                           state="readonly", width=20,
                                           style="Dark.TCombobox")
        self.haircut_combo.grid(row=0, column=1, sticky="ew", padx=(10, 0), pady=(6, 0))

        # Hair Color
        tk.Label(form, text="Hair Color", font=("Segoe UI", 9),
                 bg=BG_CARD, fg=FG_SECONDARY).grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.appear_vars["hairColor"] = tk.StringVar()
        ttk.Combobox(form, textvariable=self.appear_vars["hairColor"],
                     values=HAIR_COLORS, state="readonly", width=20,
                     style="Dark.TCombobox").grid(
            row=1, column=1, sticky="ew", padx=(10, 0), pady=(6, 0))

        # Beard Type
        tk.Label(form, text="Beard Type", font=("Segoe UI", 9),
                 bg=BG_CARD, fg=FG_SECONDARY).grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.appear_vars["beardType"] = tk.StringVar()
        ttk.Combobox(form, textvariable=self.appear_vars["beardType"],
                     values=BEARD_TYPES, state="readonly", width=20,
                     style="Dark.TCombobox").grid(
            row=2, column=1, sticky="ew", padx=(10, 0), pady=(6, 0))

        # Beard Color
        tk.Label(form, text="Beard Color", font=("Segoe UI", 9),
                 bg=BG_CARD, fg=FG_SECONDARY).grid(row=3, column=0, sticky="w", pady=(6, 0))
        self.appear_vars["beardColor"] = tk.StringVar()
        ttk.Combobox(form, textvariable=self.appear_vars["beardColor"],
                     values=BEARD_COLORS, state="readonly", width=20,
                     style="Dark.TCombobox").grid(
            row=3, column=1, sticky="ew", padx=(10, 0), pady=(6, 0))

        # Eye Color
        tk.Label(form, text="Eye Color", font=("Segoe UI", 9),
                 bg=BG_CARD, fg=FG_SECONDARY).grid(row=4, column=0, sticky="w", pady=(6, 0))
        self.appear_vars["eyesColor"] = tk.StringVar()
        ttk.Combobox(form, textvariable=self.appear_vars["eyesColor"],
                     values=EYE_COLORS, state="readonly", width=20,
                     style="Dark.TCombobox").grid(
            row=4, column=1, sticky="ew", padx=(10, 0), pady=(6, 0))

        # Skin Tint
        tk.Label(form, text="Skin Tone (0-4)", font=("Segoe UI", 9),
                 bg=BG_CARD, fg=FG_SECONDARY).grid(row=5, column=0, sticky="w", pady=(6, 0))
        self.appear_vars["skinTintId"] = tk.StringVar()
        ttk.Combobox(form, textvariable=self.appear_vars["skinTintId"],
                     values=["0", "1", "2", "3", "4"], state="readonly", width=20,
                     style="Dark.TCombobox").grid(
            row=5, column=1, sticky="ew", padx=(10, 0), pady=(6, 0))

        # Eyebrows
        tk.Label(form, text="Eyebrows ID", font=("Segoe UI", 9),
                 bg=BG_CARD, fg=FG_SECONDARY).grid(row=6, column=0, sticky="w", pady=(6, 0))
        self.appear_vars["eyebrowsId"] = tk.StringVar()
        ttk.Entry(form, textvariable=self.appear_vars["eyebrowsId"],
                  style="Dark.TEntry", width=22).grid(
            row=6, column=1, sticky="ew", padx=(10, 0), pady=(6, 0))

        form.columnconfigure(1, weight=1)

        # Right: Outfit
        right = tk.Frame(container, bg=BG_CARD)
        right.pack(side="left", fill="both", expand=True, padx=(6, 0))

        tk.Label(right, text="👕 Outfit & Equipment", font=("Segoe UI", 13, "bold"),
                 bg=BG_CARD, fg=FG_ACCENT2).pack(anchor="w", padx=16, pady=(16, 10))

        outfit_form = tk.Frame(right, bg=BG_CARD)
        outfit_form.pack(fill="x", padx=16)

        self.outfit_vars = {}
        outfit_fields = [
            ("Top", "top"),
            ("Bottom", "bottom"),
            ("Shoes", "shoes"),
            ("Racket", "racket"),
            ("Socks Color", "socksColor"),
            ("Grip Color", "gripColor"),
            ("String Color", "stringColor"),
        ]

        for i, (label, key) in enumerate(outfit_fields):
            tk.Label(outfit_form, text=label, font=("Segoe UI", 9),
                     bg=BG_CARD, fg=FG_SECONDARY).grid(
                row=i, column=0, sticky="w", pady=(6, 0))
            var = tk.StringVar()
            self.outfit_vars[key] = var
            entry = ttk.Entry(outfit_form, textvariable=var, style="Dark.TEntry",
                              width=28)
            entry.grid(row=i, column=1, sticky="ew", padx=(10, 0), pady=(6, 0))

            # Add color picker buttons for color fields
            if "Color" in label:
                btn = tk.Button(outfit_form, text="🎨", font=("Segoe UI", 8),
                                bg=BG_INPUT, fg=FG_ACCENT, relief="flat",
                                command=lambda v=var: self._pick_color(v))
                btn.grid(row=i, column=2, padx=(4, 0), pady=(6, 0))

        outfit_form.columnconfigure(1, weight=1)

        # Serve/Receive ID
        tk.Frame(right, bg=BORDER_COLOR, height=1).pack(fill="x", padx=16, pady=16)
        misc_form = tk.Frame(right, bg=BG_CARD)
        misc_form.pack(fill="x", padx=16)

        tk.Label(misc_form, text="Serve/Receive Style", font=("Segoe UI", 9),
                 bg=BG_CARD, fg=FG_SECONDARY).grid(row=0, column=0, sticky="w", pady=(6, 0))
        self.appear_vars["serveReceiveId"] = tk.StringVar()
        ttk.Entry(misc_form, textvariable=self.appear_vars["serveReceiveId"],
                  style="Dark.TEntry", width=10).grid(
            row=0, column=1, sticky="w", padx=(10, 0), pady=(6, 0))

    def _build_tab_career(self):
        """Build the Career tab with read-only career summary info."""
        container = tk.Frame(self.tab_career, bg=BG_DARK)
        container.pack(fill="both", expand=True, padx=4, pady=4)

        card = tk.Frame(container, bg=BG_CARD)
        card.pack(fill="both", expand=True)

        tk.Label(card, text="📅 Career Summary", font=("Segoe UI", 13, "bold"),
                 bg=BG_CARD, fg=FG_ACCENT).pack(anchor="w", padx=16, pady=(16, 10))

        self.career_text = tk.Text(card, bg=BG_INPUT, fg=FG_PRIMARY,
                                    font=("Consolas", 10), relief="flat",
                                    insertbackground=FG_PRIMARY, wrap="word",
                                    padx=12, pady=12, state="disabled")
        self.career_text.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    # ========================================================
    # ACTIONS
    # ========================================================
    def _auto_detect_saves(self):
        """Scan save directory for .save files."""
        if not os.path.isdir(SAVE_DIR):
            return
        saves = [f for f in os.listdir(SAVE_DIR)
                 if f.endswith(".save") and not f.endswith(".orig")]
        if saves:
            self.save_combo["values"] = saves
            self.save_combo.current(0)
            self.status_var.set(f"Found {len(saves)} save file(s) in {SAVE_DIR}")

    def _on_save_selected(self, event=None):
        """Handle save file selection from combo."""
        filename = self.save_combo_var.get()
        if filename:
            path = os.path.join(SAVE_DIR, filename)
            self._load_save(path)

    def _load_file(self):
        """Open file dialog to pick a .save file."""
        path = filedialog.askopenfilename(
            title="Select Pure Badminton Save File",
            initialdir=SAVE_DIR if os.path.isdir(SAVE_DIR) else os.path.expanduser("~"),
            filetypes=[("Save files", "*.save"), ("All files", "*.*")]
        )
        if path:
            self._load_save(path)

    def _load_save(self, path):
        """Load and parse save file, populate UI."""
        try:
            self.header, self.career_data = read_save_file(path)
            self.save_path = path
            self._populate_ui()
            self.status_var.set(f"✅ Loaded: {os.path.basename(path)}")
        except Exception as e:
            messagebox.showerror("Load Error", f"Failed to load save file:\n{e}")
            self.status_var.set(f"❌ Error loading file")

    def _reload(self):
        """Reload current save file."""
        if self.save_path:
            self._load_save(self.save_path)
        else:
            self.status_var.set("No file loaded to reload")

    def _populate_ui(self):
        """Fill all UI fields from career_data."""
        mc = self.career_data.get("MainCharacter", {})
        ci = mc.get("CharacterInfo", {})
        stats = ci.get("stats", {})
        outfit = ci.get("outfit", {})

        # Player Info
        self.info_vars["firstName"].set(ci.get("firstName", ""))
        self.info_vars["lastName"].set(ci.get("lastName", ""))
        self.info_vars["height"].set(str(ci.get("height", 175)))
        self.info_vars["gender"].set(ci.get("gender", "m"))

        # Country
        country_code = ci.get("country", "VNM")
        display = f"{country_code} — {COUNTRY_NAMES.get(country_code, country_code)}"
        if display in self.country_combo["values"]:
            self.country_combo.set(display)
        else:
            # If country not in our list, try to set directly
            for v in self.country_combo["values"]:
                if v.startswith(country_code):
                    self.country_combo.set(v)
                    break

        self.left_handed_var.set(ci.get("leftHanded", False))

        # Points & Rank
        self.info_vars["points"].set(str(mc.get("Points", 0)))
        self.info_vars["rank"].set(str(mc.get("Rank", "")))
        self.info_vars["energy"].set(str(mc.get("Energy", 0.0)))
        self.info_vars["progressionPotential"].set(str(mc.get("ProgressionPotential", 1.0)))

        # Stats
        self.original_stats = {}
        for key in ["defense", "power", "precision", "speed", "stamina"]:
            val = float(stats.get(key, 50))
            self.stat_vars[key].set(val)
            self.stat_sliders[key].val = val
            self.original_stats[key] = val

        # Kích hoạt quét RAM nếu game đã mở sẵn
        if self.game_running and self.mem_manager:
            self._scan_for_stats()

        # Appearance
        for key in ["haircut", "hairColor", "beardType", "beardColor",
                     "eyesColor", "skinTintId", "eyebrowsId", "serveReceiveId"]:
            val = ci.get(key, "")
            if key == "skinTintId":
                val = str(val)
            elif key == "eyebrowsId":
                val = str(val)
            elif key == "serveReceiveId":
                val = str(val)
            if key in self.appear_vars:
                self.appear_vars[key].set(str(val) if val is not None else "")

        # Outfit
        for key in ["top", "bottom", "shoes", "racket",
                     "socksColor", "gripColor", "stringColor"]:
            self.outfit_vars[key].set(str(outfit.get(key, "")))

        # Career summary
        self._update_career_text()

    def _update_career_text(self):
        """Update the career summary text widget."""
        if not self.career_data:
            return
        mc = self.career_data.get("MainCharacter", {})
        ci = mc.get("CharacterInfo", {})

        lines = []
        lines.append(f"Player: {ci.get('firstName', '')} {ci.get('lastName', '')}")
        lines.append(f"Country: {ci.get('country', '')} ({COUNTRY_NAMES.get(ci.get('country', ''), '')})")
        lines.append(f"Current Date: {self.career_data.get('CurrentDate', 'N/A')}")
        lines.append(f"Career Started: {self.career_data.get('StartedDate', 'N/A')[:10]}")
        lines.append(f"Last Saved: {self.career_data.get('LastSavedDate', 'N/A')[:10]}")
        lines.append(f"Points: {mc.get('Points', 0):,}")
        lines.append(f"Rank: #{mc.get('Rank', 'N/A')}")
        lines.append("")

        # Characters count
        chars = self.career_data.get("Characters", [])
        lines.append(f"Total Characters in Career: {len(chars)}")

        # Tournaments
        tournaments = self.career_data.get("Tournaments", [])
        lines.append(f"Tournaments Played: {len(tournaments)}")

        # Trainings
        trainings = self.career_data.get("Trainings", [])
        lines.append(f"Trainings Completed: {len(trainings)}")

        # Achievements
        achievements = self.career_data.get("Achievements", [])
        unlocked = sum(1 for a in achievements if a.get("UnlockDate") is not None)
        lines.append(f"Achievements: {unlocked}/{len(achievements)}")

        # Stats evolution
        stats_evo = mc.get("StatsEvolution", {})
        lines.append(f"\nStats Evolution ({len(stats_evo)} entries):")
        lines.append(f"{'Week':<12} {'Def':>5} {'Pow':>5} {'Pre':>5} {'Spd':>5} {'Sta':>5}")
        lines.append("-" * 44)
        for date, vals in sorted(stats_evo.items()):
            parts = str(vals).split(",")
            if len(parts) >= 5:
                lines.append(f"{date:<12} {parts[0]:>5} {parts[1]:>5} {parts[2]:>5} {parts[3]:>5} {parts[4]:>5}")

        self.career_text.config(state="normal")
        self.career_text.delete("1.0", "end")
        self.career_text.insert("1.0", "\n".join(lines))
        self.career_text.config(state="disabled")

    def _collect_ui_data(self):
        """Gather all UI field values back into career_data."""
        mc = self.career_data["MainCharacter"]
        ci = mc["CharacterInfo"]

        # Player Info
        ci["firstName"] = self.info_vars["firstName"].get().strip()
        ci["lastName"] = self.info_vars["lastName"].get().strip()

        try:
            ci["height"] = int(self.info_vars["height"].get())
        except ValueError:
            pass

        gender_val = self.info_vars["gender"].get().strip().lower()
        if gender_val in ("m", "f"):
            ci["gender"] = gender_val

        # Country from combo
        country_str = self.info_vars["country"].get()
        if country_str:
            ci["country"] = country_str.split(" —")[0].strip()

        ci["leftHanded"] = self.left_handed_var.get()

        # Points & Rank
        try:
            mc["Points"] = int(self.info_vars["points"].get())
        except ValueError:
            pass
        try:
            mc["Rank"] = int(self.info_vars["rank"].get())
        except ValueError:
            pass
        try:
            mc["Energy"] = float(self.info_vars["energy"].get())
        except ValueError:
            pass
        try:
            mc["ProgressionPotential"] = float(self.info_vars["progressionPotential"].get())
        except ValueError:
            pass

        # Stats
        stats = ci.get("stats", {})
        for key in ["defense", "power", "precision", "speed", "stamina"]:
            stats[key] = round(self.stat_vars[key].get(), 6)
        ci["stats"] = stats

        # Appearance
        for key in ["haircut", "hairColor", "beardType", "beardColor", "eyesColor"]:
            val = self.appear_vars[key].get()
            if val and val != "None":
                ci[key] = val

        try:
            ci["skinTintId"] = int(self.appear_vars["skinTintId"].get())
        except (ValueError, KeyError):
            pass
        try:
            ci["eyebrowsId"] = int(self.appear_vars["eyebrowsId"].get())
        except (ValueError, KeyError):
            pass
        try:
            ci["serveReceiveId"] = int(self.appear_vars["serveReceiveId"].get())
        except (ValueError, KeyError):
            pass

        # Outfit
        outfit = ci.get("outfit", {})
        for key in ["top", "bottom", "shoes", "racket",
                     "socksColor", "gripColor", "stringColor"]:
            val = self.outfit_vars[key].get().strip()
            if val:
                outfit[key] = val
        ci["outfit"] = outfit

    def _save(self):
        """Save modified data back to save file."""
        if not self.save_path or not self.career_data:
            messagebox.showwarning("No Data", "No save file is loaded.")
            return

        try:
            self._collect_ui_data()

            # Create timestamped backup
            backup_dir = os.path.join(os.path.dirname(self.save_path), ".editor_backups")
            os.makedirs(backup_dir, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_name = f"{os.path.basename(self.save_path)}.{timestamp}.bak"
            shutil.copy2(self.save_path, os.path.join(backup_dir, backup_name))

            # Write save file
            write_save_file(self.save_path, self.header, self.career_data)

            self.status_var.set(f"✅ Saved successfully! Backup: {backup_name}")
            messagebox.showinfo("Success",
                                f"Save file updated successfully!\n\n"
                                f"Backup saved to:\n{os.path.join(backup_dir, backup_name)}")
        except Exception as e:
            messagebox.showerror("Save Error", f"Failed to save:\n{e}")
            self.status_var.set(f"❌ Error saving file")

    def _restore_backup(self):
        """Restore original save from .orig backup."""
        if not self.save_path:
            messagebox.showwarning("No Data", "No save file is loaded.")
            return

        orig = self.save_path + ".orig"
        if not os.path.exists(orig):
            messagebox.showwarning("No Backup",
                                    f"No .orig backup found at:\n{orig}")
            return

        if messagebox.askyesno("Restore Backup",
                                "Restore original save file? This will overwrite current save."):
            try:
                shutil.copy2(orig, self.save_path)
                self._load_save(self.save_path)
                self.status_var.set("✅ Original save restored!")
            except Exception as e:
                messagebox.showerror("Restore Error", f"Failed to restore:\n{e}")

    def _max_all_stats(self):
        """Set all stats to 99."""
        self._set_all_stats(99.0)
        self.status_var.set("⚡ All stats set to 99!")

    def _set_all_stats(self, value):
        """Set all stats to a given value."""
        for key in ["defense", "power", "precision", "speed", "stamina"]:
            self.stat_vars[key].set(value)
            self.stat_sliders[key].val = value

    def _preset_speed(self):
        """Speed build preset."""
        presets = {"defense": 65, "power": 70, "precision": 80, "speed": 99, "stamina": 90}
        for key, val in presets.items():
            self.stat_vars[key].set(val)
            self.stat_sliders[key].val = val
        self.status_var.set("⚡ Speed Build applied!")

    def _preset_power(self):
        """Power build preset."""
        presets = {"defense": 70, "power": 99, "precision": 85, "speed": 75, "stamina": 80}
        for key, val in presets.items():
            self.stat_vars[key].set(val)
            self.stat_sliders[key].val = val
        self.status_var.set("💪 Power Build applied!")

    def _pick_color(self, var):
        """Open color picker dialog."""
        current = var.get()
        color = colorchooser.askcolor(color=current if current.startswith("#") else None,
                                       title="Pick a color")
        if color[1]:
            var.set(color[1].upper())

    def _find_process_by_name(self, name):
        """Find process ID(s) by executable name using Toolhelp32 snapshot."""
        TH32CS_SNAPPROCESS = 0x00000002
        kernel32 = ctypes.windll.kernel32
        hSnapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if hSnapshot == -1 or hSnapshot == 0:
            return []
        
        pe = PROCESSENTRY32()
        pe.dwSize = ctypes.sizeof(PROCESSENTRY32)
        
        retval = kernel32.Process32First(hSnapshot, ctypes.byref(pe))
        pids = []
        while retval:
            exe_name = pe.szExeFile.decode("utf-8", errors="ignore").lower()
            if name.lower() in exe_name:
                pids.append(pe.th32ProcessID)
            retval = kernel32.Process32Next(hSnapshot, ctypes.byref(pe))
            
        kernel32.CloseHandle(hSnapshot)
        return pids

    def _poll_game_status(self):
        """Poll game running status and hook/unhook memory manager."""
        pids = self._find_process_by_name("Pure Badminton.exe")
        if pids:
            if not self.game_running:
                self.game_running = True
                self.status_lamp.itemconfig(self.lamp_circle, fill="#00e676") # Green
                self.status_label.config(text="Game Đang Chạy (Trainer Hoạt Động)", fg="#00e676")
                
                try:
                    self.mem_manager = WinMemoryManager(pids[0])
                    # Try scanning stats if we have loaded a save file
                    if self.original_stats:
                        self._scan_for_stats()
                except Exception as e:
                    self.status_label.config(text=f"Không thể kết nối game: {e}", fg="#ff9800")
        else:
            if self.game_running:
                self.game_running = False
                self.status_lamp.itemconfig(self.lamp_circle, fill="#cc3333") # Red
                self.status_label.config(text="Game Đang Tắt (Chế độ Save)", fg=FG_SECONDARY)
                self.mem_manager = None
                self.stats_addr = None
                self.status_var.set("Sẵn sàng — Chọn file save để bắt đầu chỉnh sửa")
                
        # Repeat every 2 seconds
        self.root.after(2000, self._poll_game_status)

    def _scan_for_stats(self):
        """Scan target process memory for the player stats array."""
        if not self.mem_manager or not self.original_stats:
            return
            
        self.status_label.config(text="Đang quét RAM tìm nhân vật...", fg="#ffd93d")
        self.root.update_idletasks()
        
        try:
            def_val = float(self.original_stats.get("defense", 50.0))
            pow_val = float(self.original_stats.get("power", 50.0))
            prec_val = float(self.original_stats.get("precision", 50.0))
            spd_val = float(self.original_stats.get("speed", 50.0))
            stam_val = float(self.original_stats.get("stamina", 50.0))
            
            pattern = struct.pack("<fffff", def_val, pow_val, prec_val, spd_val, stam_val)
            
            # Perform memory signature scan
            matches = self.mem_manager.aob_scan(pattern)
            if matches:
                self.stats_addr = matches[0]
                self.status_lamp.itemconfig(self.lamp_circle, fill="#00e676")
                self.status_label.config(text="Game Đang Chạy (Trainer Hoạt Động)", fg="#00e676")
                self.status_var.set(f"🟢 Nhận diện thành công nhân vật trong RAM tại địa chỉ: {hex(self.stats_addr)}")
            else:
                self.stats_addr = None
                self.status_label.config(text="Vào chế độ Career (Sự Nghiệp) để map chỉ số!", fg="#ff9800")
                self.status_var.set("⚠ Đã tìm thấy game nhưng chưa tìm thấy nhân vật. Hãy chắc chắn bạn đã VÀO CHẾ ĐỘ SỰ NGHIỆP (Career) trong game!")
        except Exception as e:
            self.stats_addr = None
            self.status_label.config(text=f"Quét RAM lỗi: {e}", fg="#cc3333")
            self.status_var.set(f"❌ Lỗi quét bộ nhớ: {e}")

    def _apply_to_game(self):
        """Write the current UI slider values directly to the hooked game memory."""
        if not self.game_running or not self.mem_manager:
            messagebox.showwarning("Game Offline", "Game chưa chạy! Hãy mở game lên trước.")
            return
            
        if not self.stats_addr:
            # Let's try rescanning in case they just loaded the career
            self._scan_for_stats()
            if not self.stats_addr:
                messagebox.showwarning("Không tìm thấy nhân vật", 
                                        "Chưa tìm thấy nhân vật trong RAM.\n\nHướng dẫn:\n1. Mở game và vào chế độ Sự Nghiệp (Career) trước.\n2. Chọn đúng file save trong Tool.\n3. Đợi vài giây rồi bấm Áp dụng lại.")
                return
                
        try:
            # Gather slider float values
            def_val = float(self.stat_vars["defense"].get())
            pow_val = float(self.stat_vars["power"].get())
            prec_val = float(self.stat_vars["precision"].get())
            spd_val = float(self.stat_vars["speed"].get())
            stam_val = float(self.stat_vars["stamina"].get())
            
            byte_data = struct.pack("<fffff", def_val, pow_val, prec_val, spd_val, stam_val)
            
            if self.mem_manager.write_bytes(self.stats_addr, byte_data):
                # Cập nhật baseline stats để quét RAM lần sau không bị mất dấu
                for key, val in [("defense", def_val), ("power", pow_val), ("precision", prec_val), ("speed", spd_val), ("stamina", stam_val)]:
                    self.original_stats[key] = val
                    
                self.status_var.set(f"⚡ Đã hack trực tiếp chỉ số mới vào RAM thành công! Địa chỉ: {hex(self.stats_addr)}")
                messagebox.showinfo("Thành công", "Đã cập nhật chỉ số mới trực tiếp vào game đang chạy!")
            else:
                raise Exception("WriteProcessMemory returned failure")
        except Exception as e:
            messagebox.showerror("Lỗi Trainer", f"Không thể ghi dữ liệu vào game:\n{e}")


# ============================================================
# ENTRY POINT
# ============================================================
def main():
    root = tk.Tk()
    root.iconname("PBEditor")

    # Set dark title bar on Windows 10/11
    try:
        import ctypes
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE,
            ctypes.byref(ctypes.c_int(1)), ctypes.sizeof(ctypes.c_int))
    except Exception:
        pass

    app = PureBadmintonEditor(root)
    root.mainloop()


if __name__ == "__main__":
    main()
