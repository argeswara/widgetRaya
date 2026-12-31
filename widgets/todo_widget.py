"""Widget To-Do List untuk Widget Raya.

Mendukung tugas ber-deadline, aktivitas harian (reset otomatis tiap hari),
tambah/edit/hapus lewat dialog dan menu klik kanan, serta penyimpanan bersama
di data/tasks_events.json (siap dipakai bersama Widget Kalender nanti).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
import uuid

from PySide6.QtCore import QDate, QEvent, QPointF, QRectF, Qt, QTime, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QContextMenuEvent,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QPainter,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QCheckBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

import config
import data_manager


def format_deadline_label(item: dict[str, Any], now: datetime | None = None) -> str:
    """Menghasilkan teks keterangan waktu di sisi kanan baris tugas."""
    if item.get("completed", False):
        return "Selesai"

    if item.get("type") == "daily":
        return ""

    deadline_date_str = item.get("deadline_date")
    if not deadline_date_str:
        return ""

    try:
        target_date = date.fromisoformat(deadline_date_str)
    except ValueError:
        return ""

    date_display = target_date.strftime("%d-%m-%Y")
    deadline_time_str = item.get("deadline_time")

    if deadline_time_str:
        try:
            hour_str, minute_str = deadline_time_str.split(":")
            target_dt = datetime(
                target_date.year,
                target_date.month,
                target_date.day,
                int(hour_str),
                int(minute_str),
            )
        except ValueError:
            target_dt = datetime(target_date.year, target_date.month, target_date.day, 23, 59)
    else:
        target_dt = datetime(target_date.year, target_date.month, target_date.day, 23, 59)

    current_dt = now if now is not None else datetime.now()
    remaining_seconds = (target_dt - current_dt).total_seconds()

    if remaining_seconds < 0:
        return f"Terlewat, {date_display}"
    if remaining_seconds >= 86400:
        days = int(remaining_seconds // 86400)
        return f"{days} hari lagi, {date_display}"
    if remaining_seconds >= 3600:
        hours = int(remaining_seconds // 3600)
        return f"{hours} jam lagi, {date_display}"
    if remaining_seconds >= 60:
        minutes = int(remaining_seconds // 60)
        return f"{minutes} menit lagi, {date_display}"
    return f"< 1 menit lagi, {date_display}"


class CircleCheckButton(QAbstractButton):
    """Tombol lingkaran centang (20 x 20 px): putih saat aktif, abu-abu saat selesai."""

    def __init__(self, completed: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._completed = completed
        self.setFixedSize(config.TODO_CHECK_SIZE, config.TODO_CHECK_SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_completed(self, completed: bool) -> None:
        """Memperbarui status tampilan selesai/belum selesai."""
        if self._completed != completed:
            self._completed = completed
            self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        fill_color = QColor(
            config.COLOR_TODO_TEXT_DONE if self._completed else config.COLOR_TODO_TEXT_ACTIVE
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(fill_color)
        painter.drawEllipse(QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0))

        # Beri tanda centang proporsional saat selesai agar status terlihat jelas di semua ukuran
        if self._completed:
            w = float(self.width())
            check_pen = QPen(
                QColor(config.COLOR_TODO_BG),
                max(1.5, w * 0.10),
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
            painter.setPen(check_pen)
            painter.drawLine(QPointF(w * 0.29, w * 0.51), QPointF(w * 0.44, w * 0.66))
            painter.drawLine(QPointF(w * 0.44, w * 0.66), QPointF(w * 0.72, w * 0.36))


class ElidedLabel(QLabel):
    """Label satu baris yang otomatis memotong teks panjang dengan '...'."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full_text = text
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)

    def set_full_text(self, text: str) -> None:
        self._full_text = text
        self.setToolTip(text)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setFont(self.font())
        painter.setPen(self.palette().color(self.foregroundRole()))
        metrics = QFontMetrics(self.font())
        elided = metrics.elidedText(self._full_text, Qt.TextElideMode.ElideRight, self.width())
        painter.drawText(
            self.rect(),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            elided,
        )


class TaskRowWidget(QWidget):
    """Satu baris tugas di dalam Widget To-Do List."""

    toggle_requested = Signal(str)
    edit_requested = Signal(str)
    delete_requested = Signal(str)

    def __init__(self, item: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._task_id: str = str(item["id"])
        self.setFixedHeight(config.TODO_ROW_HEIGHT)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 4, 1)  # Ruang 1 px di bawah untuk garis pemisah
        layout.setSpacing(config.TODO_ROW_SPACING)

        # Kiri: tombol lingkaran centang
        self._check_button = CircleCheckButton(completed=bool(item.get("completed")), parent=self)
        self._check_button.clicked.connect(self._on_check_clicked)
        layout.addWidget(self._check_button, 0, Qt.AlignmentFlag.AlignVCenter)

        # Tengah: judul tugas
        self._title_label = ElidedLabel(parent=self)
        title_font = QFont(config.FONT_UI_FAMILY)
        title_font.setPixelSize(config.TODO_TITLE_FONT_PX)
        self._title_label.setFont(title_font)
        layout.addWidget(self._title_label, 1)

        # Kanan: keterangan waktu / "Selesai"
        self._time_label = QLabel(self)
        time_font = QFont(config.FONT_UI_FAMILY)
        time_font.setPixelSize(config.TODO_TIME_FONT_PX)
        self._time_label.setFont(time_font)
        self._time_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._time_label.setStyleSheet(f"color: {config.COLOR_TODO_TEXT_DONE}; background: transparent;")
        layout.addWidget(self._time_label, 0, Qt.AlignmentFlag.AlignVCenter)

        self.update_item(item)

    def update_item(self, item: dict[str, Any]) -> None:
        """Memperbarui isi dan warna baris sesuai data item terbaru."""
        completed = bool(item.get("completed", False))
        self._check_button.set_completed(completed)

        text_color = config.COLOR_TODO_TEXT_DONE if completed else config.COLOR_TODO_TEXT_ACTIVE
        self._title_label.setStyleSheet(f"color: {text_color}; background: transparent;")
        self._title_label.set_full_text(str(item.get("title", "")))

        time_text = format_deadline_label(item)
        self._time_label.setText(time_text)
        self._time_label.setVisible(bool(time_text))

    def _on_check_clicked(self) -> None:
        self.toggle_requested.emit(self._task_id)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        """Menggambar garis pemisah tipis 1 px solid #3C3C3C di bagian bawah baris."""
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setPen(QPen(QColor(config.COLOR_TODO_DIVIDER), 1))
        y = self.height() - 1
        painter.drawLine(0, y, self.width(), y)

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:  # noqa: N802
        """Menu klik kanan untuk Edit atau Hapus tugas."""
        menu = QMenu(self)
        menu.setStyleSheet(
            f"""
            QMenu {{
                background-color: #2E2D2B;
                color: {config.COLOR_TODO_TEXT_ACTIVE};
                border: 1px solid #4A4946;
                border-radius: 8px;
                padding: 4px;
            }}
            QMenu::item {{
                padding: 6px 18px;
                border-radius: 4px;
            }}
            QMenu::item:selected {{
                background-color: {config.COLOR_ACCENT};
                color: #FFFFFF;
            }}
            """
        )

        edit_action = QAction("Edit", menu)
        edit_action.triggered.connect(lambda: self.edit_requested.emit(self._task_id))
        menu.addAction(edit_action)

        delete_action = QAction("Hapus", menu)
        delete_action.triggered.connect(lambda: self.delete_requested.emit(self._task_id))
        menu.addAction(delete_action)

        menu.exec(event.globalPos())


class TaskDialog(QDialog):
    """Dialog untuk menambah atau mengedit tugas (Deadline atau Aktivitas Harian)."""

    def __init__(self, existing_item: dict[str, Any] | None = None) -> None:
        # parent=None + WindowStaysOnTopHint agar dialog tidak tertutup di belakang jendela lain
        super().__init__(None)
        self._existing_item = existing_item
        self.setWindowTitle("Edit Tugas" if existing_item else "Tambah Tugas")
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowCloseButtonHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setFixedWidth(360)
        self._setup_ui()
        self._apply_styles()
        self._populate_fields()
        self._center_on_screen()

    def _setup_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 18, 20, 18)
        main_layout.setSpacing(14)

        form_layout = QFormLayout()
        form_layout.setSpacing(10)

        # Input judul tugas
        self._title_input = QLineEdit(self)
        self._title_input.setPlaceholderText("Contoh: Selesaikan laporan bulanan")
        form_layout.addRow("Judul:", self._title_input)

        # Pilihan jenis tugas
        type_container = QWidget(self)
        type_layout = QVBoxLayout(type_container)
        type_layout.setContentsMargins(0, 0, 0, 0)
        type_layout.setSpacing(6)

        self._radio_task = QRadioButton("Tugas dengan Deadline", type_container)
        self._radio_daily = QRadioButton("Aktivitas Harian", type_container)
        self._type_group = QButtonGroup(self)
        self._type_group.addButton(self._radio_task)
        self._type_group.addButton(self._radio_daily)

        type_layout.addWidget(self._radio_task)
        type_layout.addWidget(self._radio_daily)
        form_layout.addRow("Jenis:", type_container)

        # Bagian deadline (tanggal & jam)
        self._deadline_section = QWidget(self)
        deadline_layout = QFormLayout(self._deadline_section)
        deadline_layout.setContentsMargins(0, 4, 0, 0)
        deadline_layout.setSpacing(8)

        self._date_edit = QDateEdit(self._deadline_section)
        self._date_edit.setCalendarPopup(True)
        self._date_edit.setDisplayFormat("dd-MM-yyyy")
        self._date_edit.setDate(QDate.currentDate().addDays(1))
        deadline_layout.addRow("Tanggal:", self._date_edit)

        time_row = QWidget(self._deadline_section)
        time_row_layout = QHBoxLayout(time_row)
        time_row_layout.setContentsMargins(0, 0, 0, 0)
        time_row_layout.setSpacing(8)

        self._include_time_cb = QCheckBox("Jam:", time_row)
        self._include_time_cb.setChecked(True)
        self._time_edit = QTimeEdit(time_row)
        self._time_edit.setDisplayFormat("HH:mm")
        self._time_edit.setTime(QTime(18, 0))
        self._include_time_cb.toggled.connect(self._time_edit.setEnabled)

        time_row_layout.addWidget(self._include_time_cb)
        time_row_layout.addWidget(self._time_edit, 1)
        deadline_layout.addRow("Waktu:", time_row)

        main_layout.addLayout(form_layout)
        main_layout.addWidget(self._deadline_section)

        # Label pesan error validasi
        self._error_label = QLabel("", self)
        self._error_label.setStyleSheet("color: #FF7A7A; font-size: 11px;")
        self._error_label.setVisible(False)
        main_layout.addWidget(self._error_label)

        # Tombol Batal & Simpan
        btn_layout = QHBoxLayout()
        btn_layout.addStretch(1)

        cancel_btn = QPushButton("Batal", self)
        cancel_btn.setObjectName("CancelButton")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        save_btn = QPushButton("Simpan", self)
        save_btn.setObjectName("SaveButton")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self._on_save)
        btn_layout.addWidget(save_btn)

        main_layout.addLayout(btn_layout)

        self._radio_task.toggled.connect(self._update_deadline_visibility)

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            f"""
            QDialog {{
                background-color: {config.COLOR_TODO_BG};
                color: {config.COLOR_TODO_TEXT_ACTIVE};
                font-family: "{config.FONT_UI_FAMILY}";
                font-size: 13px;
            }}
            QLabel, QRadioButton, QCheckBox {{
                color: {config.COLOR_TODO_TEXT_ACTIVE};
            }}
            QLineEdit, QDateEdit, QTimeEdit {{
                background-color: #2B2A28;
                color: {config.COLOR_TODO_TEXT_ACTIVE};
                border: 1px solid #4F4E4B;
                border-radius: 6px;
                padding: 6px 8px;
            }}
            QLineEdit:focus, QDateEdit:focus, QTimeEdit:focus {{
                border: 1px solid {config.COLOR_ACCENT};
            }}
            QPushButton#CancelButton {{
                background-color: #4A4946;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 7px 16px;
            }}
            QPushButton#CancelButton:hover {{
                background-color: #5C5B57;
            }}
            QPushButton#SaveButton {{
                background-color: {config.COLOR_ACCENT};
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 7px 18px;
                font-weight: 600;
            }}
            QPushButton#SaveButton:hover {{
                background-color: #3B83FF;
            }}
            """
        )

    def _populate_fields(self) -> None:
        if not self._existing_item:
            self._radio_task.setChecked(True)
            self._update_deadline_visibility()
            return

        self._title_input.setText(str(self._existing_item.get("title", "")))
        item_type = self._existing_item.get("type", "task")
        if item_type == "daily":
            self._radio_daily.setChecked(True)
        else:
            self._radio_task.setChecked(True)

        deadline_date = self._existing_item.get("deadline_date")
        if deadline_date:
            parsed_date = QDate.fromString(deadline_date, "yyyy-MM-dd")
            if parsed_date.isValid():
                self._date_edit.setDate(parsed_date)

        deadline_time = self._existing_item.get("deadline_time")
        if deadline_time:
            parsed_time = QTime.fromString(deadline_time, "HH:mm")
            if parsed_time.isValid():
                self._include_time_cb.setChecked(True)
                self._time_edit.setTime(parsed_time)
        else:
            self._include_time_cb.setChecked(False)
            self._time_edit.setEnabled(False)

        self._update_deadline_visibility()

    def _update_deadline_visibility(self) -> None:
        self._deadline_section.setVisible(self._radio_task.isChecked())
        self.adjustSize()

    def _center_on_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            self.adjustSize()
            x = geo.x() + (geo.width() - self.width()) // 2
            y = geo.y() + (geo.height() - self.height()) // 2
            self.move(x, y)

    def _on_save(self) -> None:
        if not self._title_input.text().strip():
            self._error_label.setText("Judul tugas tidak boleh kosong.")
            self._error_label.setVisible(True)
            self._title_input.setFocus()
            return
        self.accept()

    def get_task_data(self) -> dict[str, Any]:
        """Mengembalikan dictionary item sesuai skema data/tasks_events.json."""
        title = self._title_input.text().strip()
        is_daily = self._radio_daily.isChecked()
        today_str = date.today().isoformat()

        existing_id = self._existing_item["id"] if self._existing_item else uuid.uuid4().hex[:10]
        existing_completed = bool(self._existing_item.get("completed", False)) if self._existing_item else False

        if is_daily:
            return {
                "id": existing_id,
                "title": title,
                "type": "daily",
                "deadline_date": None,
                "deadline_time": None,
                "completed": existing_completed,
                "last_reset_date": today_str,
            }

        deadline_date = self._date_edit.date().toString("yyyy-MM-dd")
        deadline_time = (
            self._time_edit.time().toString("HH:mm")
            if self._include_time_cb.isChecked()
            else None
        )
        return {
            "id": existing_id,
            "title": title,
            "type": "task",
            "deadline_date": deadline_date,
            "deadline_time": deadline_time,
            "completed": existing_completed,
            "last_reset_date": None,
        }


class TodoWidget(QWidget):
    """Kartu Widget To-Do List berukuran tetap 440 x 240 px."""

    # Sinyal agar widget lain (seperti Kalender di tahap berikutnya) bisa ikut sinkron
    data_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(config.TODO_WIDGET_WIDTH, config.TODO_WIDGET_HEIGHT)

        # Menyimpan semua item dari tasks_events.json (termasuk 'event' milik Kalender nanti)
        self._all_items: list[dict[str, Any]] = []

        self._setup_ui()
        self._load_items()
        self._refresh_list()

        # Timer tiap 1 menit untuk memperbarui sisa waktu & auto-reset aktivitas harian
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self._on_periodic_refresh)
        self._refresh_timer.start(config.TODO_REFRESH_INTERVAL_MS)

    def _setup_ui(self) -> None:
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(
            config.TODO_CARD_PADDING,
            config.TODO_CARD_PADDING,
            max(8, config.TODO_CARD_PADDING - 4),  # Beri ruang scrollbar tipis di kanan
            config.TODO_CARD_PADDING,
        )
        outer_layout.setSpacing(0)

        # Area scroll vertikal untuk daftar tugas (minimalis, tanpa panah)
        self._scroll_area = QScrollArea(self)
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)
        self._scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll_area.setStyleSheet(
            f"""
            QScrollArea {{
                background: transparent;
                border: none;
            }}
            QScrollArea > QWidget > QWidget {{
                background: transparent;
            }}
            QScrollBar:vertical {{
                background: transparent;
                width: 5px;
                margin: 2px 0px 2px 0px;
            }}
            QScrollBar::handle:vertical {{
                background: {config.COLOR_TODO_SCROLL_HANDLE};
                border-radius: 2px;
                min-height: 24px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {config.COLOR_TODO_SCROLL_HOVER};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                background: none;
                height: 0px;
            }}
            """
        )

        self._list_container = QWidget()
        self._list_container.setStyleSheet("background: transparent;")
        self._list_layout = QVBoxLayout(self._list_container)
        self._list_layout.setContentsMargins(0, 0, 6, 0)
        self._list_layout.setSpacing(0)
        self._list_layout.addStretch(1)

        self._scroll_area.setWidget(self._list_container)
        outer_layout.addWidget(self._scroll_area)

        # Tombol '+' mengambang kecil yang hanya muncul saat kursor hover di kartu
        fab_size = config.TODO_FAB_SIZE
        fab_radius = fab_size // 2
        self._add_button = QPushButton("+", self)
        self._add_button.setFixedSize(fab_size, fab_size)
        self._add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_button.setToolTip("Tambah tugas baru")
        self._add_button.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {config.COLOR_TODO_FAB_BG};
                color: #FFFFFF;
                border: 1px solid #5E5D59;
                border-radius: {fab_radius}px;
                font-family: "{config.FONT_UI_FAMILY}";
                font-size: {config.TODO_FAB_FONT_PX}px;
                font-weight: 600;
                padding-bottom: 1px;
            }}
            QPushButton:hover {{
                background-color: {config.COLOR_ACCENT};
                border-color: {config.COLOR_ACCENT};
            }}
            """
        )
        self._add_button.clicked.connect(self._open_add_dialog)
        self._add_button.move(
            self.width() - fab_size - config.TODO_FAB_MARGIN,
            self.height() - fab_size - config.TODO_FAB_MARGIN,
        )
        self._add_button.hide()
        self._add_button.raise_()

    # --- Pengelolaan Data JSON ---

    def _create_default_dummy_items(self) -> list[dict[str, Any]]:
        """Membuat 4 contoh data dummy awal agar tampilan langsung terlihat rapi."""
        now = datetime.now()
        today_str = now.date().isoformat()
        in_four_days = (now + timedelta(days=4, hours=2)).date().isoformat()
        in_six_hours_dt = now + timedelta(hours=6, minutes=15)

        return [
            {
                "id": "demo-task-1",
                "title": "Selesaikan presentasi proyek",
                "type": "task",
                "deadline_date": in_four_days,
                "deadline_time": "18:00",
                "completed": False,
                "last_reset_date": None,
            },
            {
                "id": "demo-task-2",
                "title": "Kirim laporan mingguan",
                "type": "task",
                "deadline_date": in_six_hours_dt.date().isoformat(),
                "deadline_time": in_six_hours_dt.strftime("%H:%M"),
                "completed": False,
                "last_reset_date": None,
            },
            {
                "id": "demo-daily-1",
                "title": "Belajar Python 30 menit",
                "type": "daily",
                "deadline_date": None,
                "deadline_time": None,
                "completed": False,
                "last_reset_date": today_str,
            },
            {
                "id": "demo-task-3",
                "title": "Rapikan folder dokumen kerja",
                "type": "task",
                "deadline_date": today_str,
                "deadline_time": "12:00",
                "completed": True,
                "last_reset_date": None,
            },
        ]

    def _load_items(self) -> None:
        """Membaca data/tasks_events.json, atau membuat data dummy jika file belum ada."""
        file_path = data_manager.get_data_path(config.TASKS_EVENTS_FILE)

        if not file_path.exists():
            self._all_items = self._create_default_dummy_items()
            self._save_items()
            return

        raw_data = data_manager.load_json(config.TASKS_EVENTS_FILE, default=[])
        if isinstance(raw_data, list):
            self._all_items = raw_data
        elif isinstance(raw_data, dict) and isinstance(raw_data.get("items"), list):
            self._all_items = raw_data["items"]
        else:
            self._all_items = []

        # Cek apakah ada aktivitas harian yang perlu di-reset karena ganti hari
        if self._reset_daily_tasks_if_needed():
            self._save_items()

    def reload_from_disk(self) -> None:
        """Slot Qt untuk memuat ulang data dari JSON saat widget lain (misal Kalender) mengubahnya."""
        raw_data = data_manager.load_json(config.TASKS_EVENTS_FILE, default=[])
        if isinstance(raw_data, list):
            self._all_items = raw_data
        elif isinstance(raw_data, dict) and isinstance(raw_data.get("items"), list):
            self._all_items = raw_data["items"]
        else:
            self._all_items = []
        self._refresh_list()

    def _save_items(self) -> None:
        """Menyimpan seluruh daftar item (task, daily, dan event) ke tasks_events.json."""
        data_manager.save_json(config.TASKS_EVENTS_FILE, self._all_items)
        self.data_changed.emit()

    def _reset_daily_tasks_if_needed(self) -> bool:
        """Mereset status centang aktivitas harian otomatis saat berganti tanggal."""
        today_str = date.today().isoformat()
        changed = False

        for item in self._all_items:
            if item.get("type") == "daily" and item.get("last_reset_date") != today_str:
                item["completed"] = False
                item["last_reset_date"] = today_str
                changed = True

        return changed

    def _visible_todo_items(self) -> list[dict[str, Any]]:
        """Mengambil item bertipe 'task' atau 'daily' saja (mengabaikan 'event' kalender)."""
        return [
            item
            for item in self._all_items
            if item.get("type") in ("task", "daily")
        ]

    # --- Pembaruan Tampilan ---

    def _refresh_list(self) -> None:
        """Membangun ulang baris-baris tugas di dalam area scroll."""
        while self._list_layout.count() > 0:
            layout_item = self._list_layout.takeAt(0)
            widget = layout_item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

        todo_items = self._visible_todo_items()

        if not todo_items:
            empty_label = QLabel("Belum ada tugas. Arahkan kursor dan klik +.", self._list_container)
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_label.setStyleSheet(
                f"color: {config.COLOR_TODO_TEXT_DONE}; font-family: '{config.FONT_UI_FAMILY}'; font-size: 12px;"
            )
            self._list_layout.addStretch(1)
            self._list_layout.addWidget(empty_label)
            self._list_layout.addStretch(1)
            return

        for item in todo_items:
            row = TaskRowWidget(item, parent=self._list_container)
            row.toggle_requested.connect(self._toggle_task)
            row.edit_requested.connect(self._open_edit_dialog)
            row.delete_requested.connect(self._delete_task)
            self._list_layout.addWidget(row)

        self._list_layout.addStretch(1)
        self._add_button.raise_()

    def _on_periodic_refresh(self) -> None:
        """Dipanggil setiap 1 menit untuk reset harian dan update hitung mundur deadline."""
        if self._reset_daily_tasks_if_needed():
            self._save_items()
        self._refresh_list()

    # --- Aksi Pengguna (Centang, Tambah, Edit, Hapus) ---

    def _find_item_by_id(self, task_id: str) -> dict[str, Any] | None:
        for item in self._all_items:
            if str(item.get("id")) == task_id:
                return item
        return None

    def _toggle_task(self, task_id: str) -> None:
        item = self._find_item_by_id(task_id)
        if item is None:
            return
        item["completed"] = not bool(item.get("completed", False))
        if item.get("type") == "daily":
            item["last_reset_date"] = date.today().isoformat()
        self._save_items()
        self._refresh_list()

    def _open_add_dialog(self) -> None:
        dialog = TaskDialog()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._all_items.append(dialog.get_task_data())
            self._save_items()
            self._refresh_list()

    def _open_edit_dialog(self, task_id: str) -> None:
        item = self._find_item_by_id(task_id)
        if item is None:
            return
        dialog = TaskDialog(existing_item=item)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            updated = dialog.get_task_data()
            item.clear()
            item.update(updated)
            self._save_items()
            self._refresh_list()

    def _delete_task(self, task_id: str) -> None:
        self._all_items = [item for item in self._all_items if str(item.get("id")) != task_id]
        self._save_items()
        self._refresh_list()

    # --- Event Visual & Hover Kartu ---

    def enterEvent(self, event: QEvent) -> None:  # noqa: N802
        super().enterEvent(event)
        self._add_button.show()
        self._add_button.raise_()

    def leaveEvent(self, event: QEvent) -> None:  # noqa: N802
        super().leaveEvent(event)
        self._add_button.hide()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        """Menggambar kartu gelap #383735 dengan sudut membulat 16 px."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(config.COLOR_TODO_BG))
        painter.drawRoundedRect(
            QRectF(0.0, 0.0, float(self.width()), float(self.height())),
            config.CARD_RADIUS,
            config.CARD_RADIUS,
        )
