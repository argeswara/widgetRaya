"""Konfigurasi global untuk aplikasi Widget Raya.

Semua konstanta ukuran, margin, padding, radius, font, warna, dan path
dipusatkan di sini agar mudah diubah dari satu tempat tanpa merusak alignment.
"""

from pathlib import Path

# --- Informasi Aplikasi ---
APP_NAME = "Widget Raya"

# --- Lokasi Folder & File ---
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
TASKS_EVENTS_FILE = "tasks_events.json"
LAYOUT_FILE = "layout.json"
APPS_FILE = "apps.json"

# =====================================================================
# 1. ATURAN GLOBAL (satuan piksel / px)
# =====================================================================
OUTER_MARGIN = 16       # Margin luar dari tepi layar & taskbar
WIDGET_GUTTER = 12      # Jarak antar widget (horizontal & vertikal)
CARD_RADIUS = 12        # Border radius semua kartu widget
CARD_BORDER_WIDTH = 1   # Ketebalan garis tepi tipis kartu

# =====================================================================
# 2. WIDGET JAM (widgets/clock_widget.py)
# =====================================================================
CLOCK_WIDGET_SIZE = 160         # Ukuran kartu Jam (160 x 160 px)
CLOCK_PADDING = 12              # Padding dalam kartu Jam (10-12 px)
FONT_CLOCK_FAMILY = "Consolas"
FONT_CLOCK_SIZE_PT = 50         # Ukuran font Consolas semi-bold (48-52 pt)
CLOCK_LINE_GAP = 10             # Jarak vertikal antara baris jam dan menit (px)

# =====================================================================
# 3. WIDGET FOTO (widgets/photo_widget.py)
# =====================================================================
PHOTO_WIDGET_SIZE = 160                 # Ukuran tiap bingkai foto (160 x 160 px)
PHOTO_OVERLAY_MARGIN = 6                # Margin tombol aksi hover di tepi kartu foto
PHOTO_BTN_HEIGHT = 20                   # Tinggi tombol pill hover ("Ganti Folder", "+ Foto", "Hapus")
PHOTO_BTN_RADIUS = 10                   # Radius tombol pill hover
PHOTO_BTN_FONT_PX = 9                   # Ukuran font tombol hover
PHOTO_ARROW_SIZE = 20                   # Ukuran tombol panah kiri/kanan saat hover
PHOTO_PLACEHOLDER_FONT_PX = 10          # Ukuran font teks placeholder foto
PHOTO_SUPPORTED_EXTS = (".jpg", ".jpeg", ".png", ".webp")
PHOTO_SLIDESHOW_INTERVAL_MS = 8000      # Interval slideshow ringan (8 detik)

# =====================================================================
# 4. WIDGET TO-DO LIST (widgets/todo_widget.py)
# =====================================================================
# Lebar sub-kolom Tengah-Kanan otomatis sejajar: Foto (160) + gutter (12) + Jam (160) = 332 px
RIGHT_CENTER_COLUMN_WIDTH = PHOTO_WIDGET_SIZE + WIDGET_GUTTER + CLOCK_WIDGET_SIZE
TODO_WIDGET_WIDTH = RIGHT_CENTER_COLUMN_WIDTH   # 332 px
TODO_WIDGET_HEIGHT = 180                        # 180 px
TODO_SLOT_HEIGHT = TODO_WIDGET_HEIGHT           # Alias kompatibilitas
TODO_CARD_PADDING = 14                          # Padding dalam kartu To-Do (14 px)
TODO_ROW_HEIGHT = 30                            # Tinggi tiap baris (~30 px, muat 5 baris nyaman)
TODO_CHECK_SIZE = 16                            # Ukuran lingkaran centang (16 x 16 px)
TODO_ROW_SPACING = 9                            # Jarak antar elemen dalam satu baris
TODO_TITLE_FONT_PX = 12                         # Font judul tugas (12-13 px)
TODO_TIME_FONT_PX = 10                          # Font keterangan waktu/deadline (10 px)
TODO_FAB_SIZE = 22                              # Diameter tombol '+' saat hover kartu
TODO_FAB_MARGIN = 10                            # Jarak tombol '+' dari pojok kartu
TODO_FAB_FONT_PX = 14                           # Ukuran simbol '+' pada tombol hover

# =====================================================================
# 5. WIDGET KALENDER BULANAN (widgets/calendar_widget.py)
# =====================================================================
# Tinggi otomatis sejajar dengan To-Do (180) + gutter (12) + Jam (160) = 352 px
RIGHT_FAR_COLUMN_WIDTH = 246
CALENDAR_WIDGET_WIDTH = RIGHT_FAR_COLUMN_WIDTH                              # 246 px
CALENDAR_WIDGET_HEIGHT = TODO_WIDGET_HEIGHT + WIDGET_GUTTER + CLOCK_WIDGET_SIZE  # 352 px
CALENDAR_HEADER_HEIGHT = 68             # Tinggi header #17365C
CALENDAR_HEADER_PAD_X = 14              # Padding horizontal header
CALENDAR_HEADER_PAD_Y = 10              # Padding vertikal header (10-12 px)
CALENDAR_TAG_FONT_PX = 9                # Font label kecil "KALENDER BULANAN" (9 px)
CALENDAR_YEAR_FONT_PX = 10              # Font tahun & panah < > di kanan atas
CALENDAR_MONTH_FONT_PX = 19             # Font nama bulan (18-20 px)
CALENDAR_SUBTITLE_FONT_PX = 10          # Font subjudul hari/tanggal (10-11 px)
CALENDAR_NAV_BTN_W = 16                 # Lebar tombol panah < dan >
CALENDAR_NAV_BTN_H = 16                 # Tinggi tombol panah < dan >
CALENDAR_GRID_PAD_X = 14                # Padding kiri-kanan grid tanggal
CALENDAR_GRID_PAD_Y = 8                 # Padding atas-bawah grid tanggal
CALENDAR_WEEKDAY_HEIGHT = 16            # Tinggi baris header Sen..Min
CALENDAR_WEEKDAY_FONT_PX = 9            # Font header Sen..Min
CALENDAR_DAY_SIZE = 26                  # Diameter lingkaran tanggal (26 x 26 px)
CALENDAR_DAY_FONT_PX = 10               # Font angka tanggal (10-11 px)
CALENDAR_GRID_HGAP = 6                  # Jarak horizontal antar lingkaran tanggal
CALENDAR_GRID_VGAP = 4                  # Jarak vertikal antar lingkaran tanggal
CALENDAR_DOT_RADIUS = 2.4               # Radius titik penanda kedua di tepi bawah tanggal
CALENDAR_INFO_HEIGHT = 71               # Tinggi panel info bawah (di bawah divider 1 px)
CALENDAR_INFO_PAD_X = 14                # Padding kiri-kanan panel info bawah
CALENDAR_INFO_PAD_Y = 3                 # Padding atas-bawah panel info bawah
CALENDAR_INFO_ROW_HEIGHT = 21           # Tinggi tiap baris info (muat 3 baris nyaman = 63 px)
CALENDAR_INFO_FONT_PX = 9               # Font panel info bawah (9-10 px)
CALENDAR_INFO_DOT_SIZE = 6              # Diameter titik warna di panel info bawah

# =====================================================================
# 6. WIDGET KELOMPOK APLIKASI (widgets/app_group_widget.py)
# =====================================================================
LEFT_COLUMN_WIDTH = 192                 # Lebar kartu Kolom Kiri (192 px)
LEFT_COLUMN_SCROLL_PAD = 8              # Ruang ekstra scrollbar tipis di sisi kanan kolom kiri
APP_GROUP_WIDTH = LEFT_COLUMN_WIDTH     # 192 px
APP_GROUP_HEIGHT = 138                  # 138 px
APP_GROUP_PAD_X = 12                    # Padding kiri-kanan kartu kelompok
APP_GROUP_PAD_TOP = 10                  # Padding atas kartu kelompok
APP_GROUP_PAD_BOTTOM = 12               # Padding bawah kartu kelompok
APP_GROUP_TITLE_HEIGHT = 18             # Tinggi area judul kelompok
APP_GROUP_TITLE_GAP = 8                 # Jarak judul ke grid ikon
APP_GROUP_TITLE_FONT_PX = 12            # Ukuran font judul kelompok (12 px)
APP_SLOT_SIZE = 40                      # Ukuran kotak slot ikon (40 x 40 px)
APP_ICON_SIZE = 34                      # Ukuran ikon di dalam slot 40 x 40 px
APP_SLOT_RADIUS = 8                     # Radius sudut slot ke-6 & hover ikon
APP_GRID_HGAP = 24                      # Jarak horizontal antar ikon (3*40 + 2*24 + 2*12 = 192 px)
APP_GRID_VGAP = 10                      # Jarak vertikal antar baris ikon
APP_MINI_ICON_SIZE = 13                 # Ukuran ikon mini 2x2 di dalam slot ke-6
APP_MINI_ICON_GAP = 3                   # Jarak antar ikon mini 2x2
APP_ADD_GROUP_BTN_HEIGHT = 28           # Tinggi tombol "+ Tambah Kelompok"
APP_ADD_GROUP_BTN_FONT_PX = 10          # Font tombol "+ Tambah Kelompok"
APP_POPUP_WIDTH = 220                   # Lebar pop-up daftar lengkap aplikasi
APP_POPUP_MAX_HEIGHT = 280              # Tinggi maksimal pop-up (scrollable)
APP_POPUP_GAP = 10                      # Jarak pop-up dari sisi kanan kartu
APP_POPUP_PAD = 12                      # Padding dalam pop-up
APP_POPUP_TILE_W = 60                   # Lebar ubin aplikasi dalam pop-up (3 kolom)
APP_POPUP_TILE_H = 58                   # Tinggi ubin aplikasi dalam pop-up
APP_POPUP_TILE_ICON = 32                # Ukuran ikon aplikasi dalam pop-up
APP_POPUP_TILE_FONT_PX = 9              # Font nama aplikasi dalam pop-up
APP_POPUP_ADD_BTN_HEIGHT = 26           # Tinggi tombol "+ Tambah Aplikasi"
DEFAULT_APP_GROUPS = ("Creativity", "Game", "Productivity")

# =====================================================================
# 7. PALET WARNA & FONT UMUM
# =====================================================================
FONT_UI_FAMILY = "Segoe UI"

# Kartu Terang (Jam, Foto placeholder, Kelompok Aplikasi)
COLOR_CARD_BG = "#FBFBFB"               # Latar belakang kartu terang
COLOR_CARD_BORDER = "#E6E6E6"           # Garis tepi tipis kartu terang
COLOR_CLOCK_TEXT = "#2072FF"            # Warna angka pada Widget Jam
COLOR_ACCENT = "#2072FF"                # Warna aksen utama (dipakai juga di ikon tray)
COLOR_PHOTO_PLACEHOLDER_TEXT = "#7A818A"
COLOR_APP_TITLE = "#1D2531"             # Warna judul kelompok aplikasi
COLOR_APP_MORE_BG = "#E8E8E8"           # Latar abu-abu lembut slot ke-6
COLOR_APP_MORE_HOVER = "#DCDCDC"        # Latar slot ke-6 saat di-hover

# Widget To-Do List
COLOR_TODO_BG = "#383735"               # Latar belakang kartu To-Do List
COLOR_TODO_DIVIDER = "#3C3C3C"          # Garis pemisah tipis bawah tiap baris
COLOR_TODO_TEXT_ACTIVE = "#FFFFFF"      # Warna teks & lingkaran saat belum selesai
COLOR_TODO_TEXT_DONE = "#606060"        # Warna teks, waktu, & lingkaran saat selesai
COLOR_TODO_SCROLL_HANDLE = "#575653"    # Pegangan scrollbar minimalis
COLOR_TODO_SCROLL_HOVER = "#757470"     # Pegangan scrollbar saat di-hover
COLOR_TODO_FAB_BG = "#4B4A47"           # Latar tombol '+' saat hover kartu

# Widget Kalender Bulanan
COLOR_CAL_HEADER_BG = "#17365C"         # Latar header biru tua
COLOR_CAL_HEADER_TAG = "#A9D5FF"        # Teks kecil "KALENDER BULANAN"
COLOR_CAL_HEADER_SUB = "#CCDEF1"        # Tahun, tombol panah, dan subjudul tanggal
COLOR_CAL_HEADER_TITLE = "#FFFFFF"      # Judul nama bulan
COLOR_CAL_BODY_BG = "#FAF9F6"           # Latar badan kalender
COLOR_CAL_BORDER = "#D7DFEA"            # Garis pemisah & border lingkaran tanggal
COLOR_CAL_WEEKDAY_HDR = "#505B6B"       # Header Sen-Jum & teks panel info bawah
COLOR_CAL_WEEKEND_TEXT = "#405D80"      # Header Sab-Min & angka akhir pekan
COLOR_CAL_WEEKEND_BG = "#EBF1F8"        # Latar lingkaran Sabtu & Minggu
COLOR_CAL_DAY_TEXT = "#1D2531"          # Angka hari kerja biasa
COLOR_CAL_DAY_MUTED = "#C2CBD6"         # Angka tanggal luar bulan aktif
COLOR_CAL_TODAY = "#275A9B"             # Penanda Hari Ini (prioritas 1)
COLOR_CAL_TASK = "#FF4444"              # Penanda Tugas belum selesai (prioritas 2)
COLOR_CAL_EVENT = "#34D92F"             # Penanda Acara (prioritas 3)

# =====================================================================
# 8. PENGATURAN TIMER
# =====================================================================
CLOCK_UPDATE_INTERVAL_MS = 1000         # Pembaruan jam setiap 1 detik (1000 ms)
TODO_REFRESH_INTERVAL_MS = 60_000       # Refresh sisa waktu & reset harian tiap 1 menit
