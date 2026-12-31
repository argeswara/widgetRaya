"""Entry point aplikasi desktop Widget Raya (Tahap 5: Lengkap 5 Widget Utama)."""

from __future__ import annotations

import sys
from typing import Any
import uuid

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QAction, QColor, QGuiApplication, QIcon, QPainter, QPen, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QApplication,
    QGridLayout,
    QHBoxLayout,
    QMenu,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

import config
import data_manager
import startup_manager
from widgets.app_group_widget import AppGroupsColumn
from widgets.calendar_widget import CalendarWidget
from widgets.clock_widget import ClockWidget
from widgets.photo_widget import PhotoWidget
from widgets.todo_widget import TodoWidget


def create_tray_icon() -> QIcon:
    """Membuat ikon System Tray sederhana secara programatis tanpa file gambar eksternal."""
    size = 64
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    # Kartu persegi membulat bergaya Widget Raya
    painter.setBrush(QColor(config.COLOR_CARD_BG))
    painter.setPen(QPen(QColor(config.COLOR_CARD_BORDER), 3))
    painter.drawRoundedRect(QRectF(4, 4, size - 8, size - 8), 14, 14)

    # Lingkaran & jarum jam minimalis berwarna aksen biru
    accent_pen = QPen(QColor(config.COLOR_ACCENT), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(accent_pen)
    painter.drawEllipse(QRectF(15, 15, size - 30, size - 30))
    painter.drawLine(32, 32, 32, 22)  # Jarum menit
    painter.drawLine(32, 32, 40, 36)  # Jarum jam

    painter.end()
    return QIcon(pixmap)


class WidgetRayaWindow(QWidget):
    """Kanvas utama transparan tanpa bingkai yang menampung seluruh zona widget."""

    def __init__(self) -> None:
        super().__init__()
        self._layout_data: dict[str, Any] = {}
        self._photo_widgets: list[PhotoWidget] = []
        self._configure_window()
        self._setup_layout()
        self._load_photo_layout()
        self._bind_screen_geometry()

    def _configure_window(self) -> None:
        """Mengatur bendera jendela agar transparan, tanpa bingkai, dan menempel di desktop."""
        self.setWindowTitle(config.APP_NAME)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnBottomHint
            | Qt.WindowType.Tool
        )
        # Membuat area kosong kanvas transparan (alpha = 0) dan dapat diklik tembus di Windows
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def _bind_screen_geometry(self) -> None:
        """Menyesuaikan ukuran kanvas dengan area kerja layar (tidak tertutup taskbar)."""
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            self._apply_geometry(screen.availableGeometry())
            screen.availableGeometryChanged.connect(self._apply_geometry)

    def _apply_geometry(self, geometry: QRect) -> None:
        """Menerapkan posisi dan ukuran kanvas mengikuti availableGeometry()."""
        self.setGeometry(geometry)

    def _setup_layout(self) -> None:
        """Menyiapkan 3 zona layout global: Kolom Kiri, Area Tengah Kosong, dan Blok Kanan."""
        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(
            config.OUTER_MARGIN,
            config.OUTER_MARGIN,
            config.OUTER_MARGIN,
            config.OUTER_MARGIN,
        )
        root_layout.setSpacing(0)

        # --- ZONA 1: Kolom Kiri (lebar mengikuti config.LEFT_COLUMN_WIDTH, menempel kiri atas) ---
        self.app_groups_column = AppGroupsColumn(self)
        root_layout.addWidget(self.app_groups_column)

        # --- ZONA 2: Area Tengah Kosong (fleksibel & transparan) ---
        # Stretch murni tanpa widget agar wallpaper terlihat penuh dan bisa diklik tembus.
        root_layout.addStretch(1)

        # --- ZONA 3: Blok Kanan (menempel kanan atas) ---
        right_block_layout = QHBoxLayout()
        right_block_layout.setContentsMargins(0, 0, 0, 0)
        right_block_layout.setSpacing(config.WIDGET_GUTTER)

        # 3a. Sub-kolom Tengah-Kanan (lebar 332 px): To-Do di atas, Foto + Jam di bawah
        self.right_center_column = QWidget(self)
        self.right_center_column.setFixedWidth(config.RIGHT_CENTER_COLUMN_WIDTH)
        right_center_layout = QVBoxLayout(self.right_center_column)
        right_center_layout.setContentsMargins(0, 0, 0, 0)
        right_center_layout.setSpacing(config.WIDGET_GUTTER)

        # Slot atas: Widget To-Do List (332 x 180 px, tepat 12 px di atas baris Foto & Jam)
        self.todo_widget = TodoWidget(self.right_center_column)
        right_center_layout.addWidget(self.todo_widget)

        # Baris bawah: Foto utama (kiri, 160 px) + gutter 12 px + Jam (kanan, 160 px)
        self._bottom_row_layout = QHBoxLayout()
        self._bottom_row_layout.setContentsMargins(0, 0, 0, 0)
        self._bottom_row_layout.setSpacing(config.WIDGET_GUTTER)

        # Wadah slot foto utama (160 x 160 px) di sebelah kiri Widget Jam
        self._primary_photo_slot = QWidget(self.right_center_column)
        self._primary_photo_slot.setFixedSize(config.PHOTO_WIDGET_SIZE, config.PHOTO_WIDGET_SIZE)
        self._primary_photo_layout = QVBoxLayout(self._primary_photo_slot)
        self._primary_photo_layout.setContentsMargins(0, 0, 0, 0)
        self._primary_photo_layout.setSpacing(0)
        self._bottom_row_layout.addWidget(self._primary_photo_slot)

        # Slot kanan-bawah: Widget Jam (berjarak 12 px dari sisi kiri Kalender)
        self.clock_widget = ClockWidget(self.right_center_column)
        self._bottom_row_layout.addWidget(self.clock_widget)

        right_center_layout.addLayout(self._bottom_row_layout)

        # Grid 2 kolom untuk Widget Foto tambahan tepat di bawah baris Foto & Jam (lebar 332 px)
        self._extra_photos_container = QWidget(self.right_center_column)
        self._extra_photos_container.setFixedWidth(config.RIGHT_CENTER_COLUMN_WIDTH)
        self._extra_photos_grid = QGridLayout(self._extra_photos_container)
        self._extra_photos_grid.setContentsMargins(0, 0, 0, 0)
        self._extra_photos_grid.setHorizontalSpacing(config.WIDGET_GUTTER)
        self._extra_photos_grid.setVerticalSpacing(config.WIDGET_GUTTER)
        self._extra_photos_container.hide()
        right_center_layout.addWidget(self._extra_photos_container)

        right_center_layout.addStretch(1)  # Menjaga blok tetap menempel di atas
        right_block_layout.addWidget(self.right_center_column)

        # 3b. Kolom Paling Kanan (lebar 246 px): Widget Kalender Bulanan (246 x 352 px)
        self.right_far_column = QWidget(self)
        self.right_far_column.setFixedWidth(config.RIGHT_FAR_COLUMN_WIDTH)
        self.right_far_column_layout = QVBoxLayout(self.right_far_column)
        self.right_far_column_layout.setContentsMargins(0, 0, 0, 0)
        self.right_far_column_layout.setSpacing(config.WIDGET_GUTTER)

        self.calendar_widget = CalendarWidget(self.right_far_column)
        self.right_far_column_layout.addWidget(self.calendar_widget)
        self.right_far_column_layout.addStretch(1)
        right_block_layout.addWidget(self.right_far_column)

        # Sinkronisasi dua arah To-Do List <-> Kalender melalui Qt Signal
        self.todo_widget.data_changed.connect(self.calendar_widget.reload_from_disk)
        self.calendar_widget.data_changed.connect(self.todo_widget.reload_from_disk)

        root_layout.addLayout(right_block_layout)

    # --- Pengelolaan Multi-Widget Foto & data/layout.json ---

    def _load_photo_layout(self) -> None:
        """Membaca daftar widget foto dari data/layout.json lalu menampilkannya."""
        raw = data_manager.load_json(config.LAYOUT_FILE, default={})
        self._layout_data = raw if isinstance(raw, dict) else {}

        entries = self._layout_data.get("photo_widgets")
        if not isinstance(entries, list) or len(entries) == 0:
            entries = [{"id": "photo-main", "folder": "", "slideshow": False}]
            self._layout_data["photo_widgets"] = entries
            self._save_layout_data()

        self._rebuild_photo_widgets()

    def _save_layout_data(self) -> None:
        """Menyimpan metadata layout (hanya ID & path folder, bukan file gambar) ke data/layout.json."""
        data_manager.save_json(config.LAYOUT_FILE, self._layout_data)

    def _create_photo_widget(self, entry: dict[str, Any], is_primary: bool) -> PhotoWidget:
        """Membuat satu instance PhotoWidget dan menghubungkan semua sinyalnya."""
        widget = PhotoWidget(
            widget_id=str(entry.get("id", uuid.uuid4().hex[:8])),
            folder_path=str(entry.get("folder", "")),
            is_primary=is_primary,
            slideshow_enabled=bool(entry.get("slideshow", False)),
            parent=self._primary_photo_slot if is_primary else self._extra_photos_container,
        )
        widget.folder_changed.connect(self._on_photo_folder_changed)
        widget.slideshow_changed.connect(self._on_photo_slideshow_changed)
        widget.add_photo_requested.connect(self.add_photo_widget)
        widget.remove_requested.connect(self.remove_photo_widget)
        return widget

    def _rebuild_photo_widgets(self) -> None:
        """Menyusun ulang foto utama (kiri Jam) dan grid 2 kolom foto tambahan di bawahnya."""
        for old_widget in self._photo_widgets:
            old_widget.hide()
            old_widget.setParent(None)
            old_widget.deleteLater()
        self._photo_widgets.clear()

        while self._primary_photo_layout.count() > 0:
            self._primary_photo_layout.takeAt(0)
        while self._extra_photos_grid.count() > 0:
            self._extra_photos_grid.takeAt(0)

        entries: list[dict[str, Any]] = self._layout_data.get("photo_widgets", [])
        if not entries:
            entries = [{"id": "photo-main", "folder": "", "slideshow": False}]
            self._layout_data["photo_widgets"] = entries

        # 1. Foto utama di sebelah kiri Widget Jam
        primary_widget = self._create_photo_widget(entries[0], is_primary=True)
        self._primary_photo_layout.addWidget(primary_widget)
        self.primary_photo_widget = primary_widget
        self._photo_widgets.append(primary_widget)

        # 2. Foto tambahan di grid 2 kolom tepat di bawah baris Foto & Jam
        extra_entries = entries[1:]
        for idx, entry in enumerate(extra_entries):
            extra_widget = self._create_photo_widget(entry, is_primary=False)
            row = idx // 2
            col = idx % 2
            self._extra_photos_grid.addWidget(
                extra_widget,
                row,
                col,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
            )
            self._photo_widgets.append(extra_widget)

        # Jika hanya 1 kolom terisi pada baris terakhir, beri spacer kolom kanan agar tetap rata kiri
        if len(extra_entries) % 2 == 1:
            self._extra_photos_grid.setColumnMinimumWidth(1, config.PHOTO_WIDGET_SIZE)
        else:
            self._extra_photos_grid.setColumnMinimumWidth(1, 0)

        self._extra_photos_container.setVisible(len(extra_entries) > 0)

    def add_photo_widget(self) -> None:
        """Menambah bingkai Widget Foto baru ke grid 2 kolom dan menyimpannya ke layout.json."""
        entries: list[dict[str, Any]] = self._layout_data.setdefault("photo_widgets", [])
        new_entry = {
            "id": f"photo-{uuid.uuid4().hex[:8]}",
            "folder": "",
            "slideshow": False,
        }
        entries.append(new_entry)
        self._save_layout_data()
        self._rebuild_photo_widgets()

    def remove_photo_widget(self, widget_id: str) -> None:
        """Menghapus bingkai foto tambahan dari layout (TIDAK menyentuh file gambar asli)."""
        entries: list[dict[str, Any]] = self._layout_data.get("photo_widgets", [])
        if len(entries) <= 1:
            return
        # Pertahankan selalu slot utama (indeks 0); hanya hapus bingkai tambahan
        primary_entry = entries[0]
        remaining_extras = [e for e in entries[1:] if str(e.get("id")) != widget_id]
        self._layout_data["photo_widgets"] = [primary_entry, *remaining_extras]
        self._save_layout_data()
        self._rebuild_photo_widgets()

    def _on_photo_folder_changed(self, widget_id: str, folder_path: str) -> None:
        for entry in self._layout_data.get("photo_widgets", []):
            if str(entry.get("id")) == widget_id:
                entry["folder"] = folder_path
                break
        self._save_layout_data()

    def _on_photo_slideshow_changed(self, widget_id: str, enabled: bool) -> None:
        for entry in self._layout_data.get("photo_widgets", []):
            if str(entry.get("id")) == widget_id:
                entry["slideshow"] = enabled
                break
        self._save_layout_data()

    def toggle_visibility(self) -> None:
        """Menampilkan atau menyembunyikan seluruh kanvas widget."""
        if self.isVisible():
            self.hide()
        else:
            self.show()


def setup_system_tray(app: QApplication, window: WidgetRayaWindow) -> QSystemTrayIcon:
    """Membuat ikon System Tray di taskbar Windows beserta menu klik kanannya."""
    tray_icon = QSystemTrayIcon(create_tray_icon(), parent=app)
    tray_icon.setToolTip(config.APP_NAME)

    tray_menu = QMenu()

    toggle_action = QAction("Tampilkan/Sembunyikan Widget", tray_menu)
    toggle_action.triggered.connect(window.toggle_visibility)
    tray_menu.addAction(toggle_action)

    add_photo_action = QAction("Tambah Widget Foto", tray_menu)
    add_photo_action.triggered.connect(window.add_photo_widget)
    tray_menu.addAction(add_photo_action)

    add_group_action = QAction("Tambah Kelompok Aplikasi", tray_menu)
    add_group_action.triggered.connect(window.app_groups_column.prompt_add_group)
    tray_menu.addAction(add_group_action)

    tray_menu.addSeparator()

    startup_action = QAction("Jalankan saat Windows Menyala", tray_menu)
    startup_action.setCheckable(True)
    startup_action.setChecked(startup_manager.is_startup_enabled())

    def _on_startup_toggled(checked: bool) -> None:
        ok = startup_manager.set_startup_enabled(checked)
        if not ok:
            startup_action.blockSignals(True)
            startup_action.setChecked(startup_manager.is_startup_enabled())
            startup_action.blockSignals(False)
            tray_icon.showMessage(
                config.APP_NAME,
                "Gagal mengubah pengaturan Startup Windows.",
                QSystemTrayIcon.MessageIcon.Warning,
                3000,
            )
            return

        pesan = (
            "Widget Raya akan otomatis menyala saat Windows dimulai."
            if checked
            else "Auto-start saat Windows menyala telah dinonaktifkan."
        )
        tray_icon.showMessage(
            config.APP_NAME,
            pesan,
            QSystemTrayIcon.MessageIcon.Information,
            2500,
        )

    startup_action.toggled.connect(_on_startup_toggled)
    tray_menu.addAction(startup_action)

    tray_menu.addSeparator()

    quit_action = QAction("Keluar", tray_menu)

    def _quit_app() -> None:
        tray_icon.hide()
        app.quit()

    quit_action.triggered.connect(_quit_app)
    tray_menu.addAction(quit_action)

    tray_icon.setContextMenu(tray_menu)

    # Klik ganda pada ikon tray juga bisa menampilkan/menyembunyikan widget
    def _on_tray_activated(reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            window.toggle_visibility()

    tray_icon.activated.connect(_on_tray_activated)
    tray_icon.show()
    return tray_icon


SINGLE_INSTANCE_KEY = "WidgetRayaSingleInstanceV1"


def _notify_existing_instance() -> bool:
    """Jika Widget Raya sudah berjalan, minta instance lama tampilkan jendela lalu keluar."""
    socket = QLocalSocket()
    socket.connectToServer(SINGLE_INSTANCE_KEY)
    if socket.waitForConnected(200):
        socket.write(b"SHOW")
        socket.flush()
        socket.waitForBytesWritten(200)
        socket.disconnectFromServer()
        return True
    return False


def _start_instance_server(app: QApplication, window: WidgetRayaWindow) -> QLocalServer:
    """Menjalankan server lokal ringan untuk mencegah 2 jendela Widget Raya berjalan bersamaan."""
    QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
    server = QLocalServer(app)

    def _on_new_connection() -> None:
        while server.hasPendingConnections():
            conn = server.nextPendingConnection()
            if conn is not None:
                conn.waitForReadyRead(100)
                conn.readAll()
                conn.close()
                conn.deleteLater()
        window.show()

    server.newConnection.connect(_on_new_connection)
    server.listen(SINGLE_INSTANCE_KEY)
    return server


def main() -> int:
    """Titik masuk utama aplikasi Widget Raya."""
    app = QApplication(sys.argv)
    app.setApplicationName(config.APP_NAME)

    # Cegah duplikasi jika pengguna klik ganda peluncur saat Widget Raya sudah aktif
    if _notify_existing_instance():
        return 0

    # Jangan keluar otomatis saat jendela utama disembunyikan lewat System Tray
    app.setQuitOnLastWindowClosed(False)

    window = WidgetRayaWindow()
    _instance_server = _start_instance_server(app, window)
    # Simpan referensi tray_icon di variabel agar tidak dihapus garbage collector Python
    _tray_icon = setup_system_tray(app, window)

    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
