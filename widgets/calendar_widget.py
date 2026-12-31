"""Widget Kalender Bulanan untuk Widget Raya.

Terhubung langsung dengan data/tasks_events.json dan tersinkronisasi dua arah
dengan Widget To-Do List melalui Qt Signal.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Any
import uuid

from PySide6.QtCore import QDate, QPointF, QRectF, Qt, QTime, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QPainter,
    QPainterPath,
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
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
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

# Nama hari & bulan Bahasa Indonesia (tidak bergantung pada locale Windows)
BULAN_ID = (
    "",
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)
BULAN_SINGKAT_ID = (
    "",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "Mei",
    "Jun",
    "Jul",
    "Agu",
    "Sep",
    "Okt",
    "Nov",
    "Des",
)
HARI_ID = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu")
HARI_SINGKAT_ID = ("Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min")


def parse_iso_date(value: Any) -> date | None:
    """Mengubah string 'YYYY-MM-DD' menjadi objek date, atau None jika tidak valid."""
    if not value or not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def get_event_date_range(item: dict[str, Any]) -> tuple[date | None, date | None]:
    """Mengembalikan pasangan (tanggal_mulai, tanggal_selesai) untuk sebuah event."""
    start = parse_iso_date(item.get("deadline_date"))
    if start is None:
        return None, None
    end = parse_iso_date(item.get("end_date"))
    if end is None or end < start:
        end = start
    return start, end


def format_today_subtitle(target: date) -> str:
    """Format subjudul header, contoh: 'Sabtu, 26 Desember'."""
    return f"{HARI_ID[target.weekday()]}, {target.day} {BULAN_ID[target.month]}"


def format_today_short(target: date) -> str:
    """Format tanggal info Hari Ini, contoh: '26-Des-2026'."""
    return f"{target.day:02d}-{BULAN_SINGKAT_ID[target.month]}-{target.year}"


def format_event_range(start: date, end: date) -> str:
    """Format tanggal/rentang acara di panel info, contoh: '18 Des - 19 Des'."""
    start_str = f"{start.day} {BULAN_SINGKAT_ID[start.month]}"
    if end <= start:
        return start_str
    end_str = f"{end.day} {BULAN_SINGKAT_ID[end.month]}"
    return f"{start_str} - {end_str}"


def format_task_remaining_days(target: date, today: date) -> str:
    """Format sisa hari untuk baris Tugas di panel info bawah."""
    delta = (target - today).days
    if delta > 0:
        return f"{delta} hari lagi"
    if delta == 0:
        return "Hari ini"
    return "Terlewat"


class DayCellButton(QAbstractButton):
    """Tombol satu tanggal berbentuk lingkaran 32 x 32 px pada grid kalender."""

    date_clicked = Signal(object)  # Mengirim objek datetime.date

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(config.CALENDAR_DAY_SIZE, config.CALENDAR_DAY_SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._cell_date: date | None = None
        self._in_current_month: bool = True
        self._is_weekend: bool = False
        self._is_today: bool = False
        self._markers: list[str] = []  # Urutan prioritas: [Hari Ini, Tugas, Acara]
        self._hovered: bool = False

        self._font_regular = QFont(config.FONT_UI_FAMILY)
        self._font_regular.setPixelSize(config.CALENDAR_DAY_FONT_PX)
        self._font_bold = QFont(config.FONT_UI_FAMILY)
        self._font_bold.setPixelSize(config.CALENDAR_DAY_FONT_PX)
        self._font_bold.setWeight(QFont.Weight.Bold)

        self.clicked.connect(self._emit_date)

    def set_cell_state(
        self,
        cell_date: date,
        in_current_month: bool,
        is_today: bool,
        has_task: bool,
        has_event: bool,
    ) -> None:
        """Memperbarui tanggal dan penanda warna sel ini."""
        self._cell_date = cell_date
        self._in_current_month = in_current_month
        self._is_weekend = cell_date.weekday() >= 5
        self._is_today = is_today

        # Prioritas penanda: Hari Ini > Tugas (merah) > Acara (hijau)
        markers: list[str] = []
        if in_current_month:
            if is_today:
                markers.append(config.COLOR_CAL_TODAY)
            if has_task:
                markers.append(config.COLOR_CAL_TASK)
            if has_event:
                markers.append(config.COLOR_CAL_EVENT)
        self._markers = markers
        self.update()

    def _emit_date(self) -> None:
        if self._cell_date is not None:
            self.date_clicked.emit(self._cell_date)

    def enterEvent(self, event) -> None:  # noqa: N802
        super().enterEvent(event)
        self._hovered = True
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        super().leaveEvent(event)
        self._hovered = False
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        if self._cell_date is None:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        w = float(self.width())
        h = float(self.height())
        circle_rect = QRectF(1.0, 1.0, w - 2.0, h - 2.0)

        if not self._in_current_month:
            # Tanggal di luar bulan aktif ditampilkan redup tanpa border berat
            if self._hovered:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#EFF2F6"))
                painter.drawEllipse(circle_rect)
            painter.setFont(self._font_regular)
            painter.setPen(QColor(config.COLOR_CAL_DAY_MUTED))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, str(self._cell_date.day))
            return

        if self._markers:
            # Lingkaran penuh memakai warna prioritas tertinggi
            primary_color = QColor(self._markers[0])
            if self._hovered:
                primary_color = primary_color.darker(108)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(primary_color)
            painter.drawEllipse(circle_rect)

            painter.setFont(self._font_bold if self._is_today else self._font_regular)
            painter.setPen(QColor("#FFFFFF"))
            # Geser angka sedikit ke atas (1 px) jika ada titik penanda kedua di tepi bawah
            text_rect = self.rect().adjusted(0, -1, 0, -1) if len(self._markers) > 1 else self.rect()
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, str(self._cell_date.day))

            # Titik kecil penanda warna kedua (dan ketiga jika semua ada) di tepi bawah lingkaran
            extra_colors = self._markers[1:]
            dot_radius = config.CALENDAR_DOT_RADIUS
            dot_y = h - (dot_radius + 1.0)
            if len(extra_colors) == 1:
                positions = [w / 2.0]
            else:
                offset = dot_radius + 1.2
                positions = [w / 2.0 - offset, w / 2.0 + offset]

            for cx, hex_color in zip(positions, extra_colors):
                painter.setPen(QPen(QColor(config.COLOR_CAL_BODY_BG), 1.0))
                painter.setBrush(QColor(hex_color))
                painter.drawEllipse(QPointF(cx, dot_y), dot_radius, dot_radius)
            return

        # Tanggal biasa (hari kerja / akhir pekan)
        if self._is_weekend:
            bg_color = QColor(config.COLOR_CAL_WEEKEND_BG)
            text_color = QColor(config.COLOR_CAL_WEEKEND_TEXT)
        else:
            bg_color = QColor(config.COLOR_CAL_BODY_BG)
            text_color = QColor(config.COLOR_CAL_DAY_TEXT)

        if self._hovered:
            bg_color = bg_color.darker(104)

        border_color = QColor(config.COLOR_CAL_TODAY if self._hovered else config.COLOR_CAL_BORDER)
        painter.setPen(QPen(border_color, 1.0))
        painter.setBrush(bg_color)
        painter.drawEllipse(circle_rect)

        painter.setFont(self._font_regular)
        painter.setPen(text_color)
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, str(self._cell_date.day))


class ElidedInfoText(QLabel):
    """Label satu baris untuk judul di panel informasi bawah dengan potongan '...'."""

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full_text = text
        self.setToolTip(text)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(30)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setFont(self.font())
        painter.setPen(QColor(config.COLOR_CAL_WEEKDAY_HDR))
        metrics = QFontMetrics(self.font())
        elided = metrics.elidedText(self._full_text, Qt.TextElideMode.ElideRight, self.width())
        painter.drawText(
            self.rect(),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            elided,
        )


class ColorDot(QWidget):
    """Titik warna kecil untuk baris panel informasi bawah."""

    def __init__(self, color_hex: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = QColor(color_hex)
        dot = config.CALENDAR_INFO_DOT_SIZE
        self.setFixedSize(dot, dot)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._color)
        d = float(self.width())
        painter.drawEllipse(QRectF(0.5, 0.5, d - 1.0, d - 1.0))


class InfoRowWidget(QWidget):
    """Satu baris informasi di panel bawah kalender dengan garis pemisah tipis #D7DFEA."""

    def __init__(
        self,
        dot_color: str,
        left_text: str,
        right_text: str,
        show_divider: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._show_divider = show_divider
        self.setFixedHeight(config.CALENDAR_INFO_ROW_HEIGHT)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 2, 1)
        layout.setSpacing(6)

        layout.addWidget(ColorDot(dot_color, self), 0, Qt.AlignmentFlag.AlignVCenter)

        info_font = QFont(config.FONT_UI_FAMILY)
        info_font.setPixelSize(config.CALENDAR_INFO_FONT_PX)

        title_label = ElidedInfoText(left_text, self)
        title_label.setFont(info_font)
        layout.addWidget(title_label, 1)

        right_label = QLabel(right_text, self)
        right_label.setFont(info_font)
        right_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        right_label.setStyleSheet(f"color: {config.COLOR_CAL_WEEKDAY_HDR}; background: transparent;")
        layout.addWidget(right_label, 0, Qt.AlignmentFlag.AlignVCenter)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        super().paintEvent(event)
        if not self._show_divider:
            return
        painter = QPainter(self)
        painter.setPen(QPen(QColor(config.COLOR_CAL_BORDER), 1))
        y = self.height() - 1
        painter.drawLine(0, y, self.width(), y)


class DateScheduleDialog(QDialog):
    """Dialog kecil saat mengklik tanggal untuk tambah/edit/hapus Tugas atau Acara."""

    def __init__(
        self,
        selected_date: date,
        calendar_widget: CalendarWidget,
    ) -> None:
        super().__init__(None)
        self._selected_date = selected_date
        self._calendar_widget = calendar_widget
        self._editing_id: str | None = None

        date_title = f"{HARI_ID[selected_date.weekday()]}, {selected_date.day} {BULAN_ID[selected_date.month]} {selected_date.year}"
        self.setWindowTitle(f"Jadwal — {date_title}")
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowCloseButtonHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setFixedWidth(380)
        self._setup_ui(date_title)
        self._apply_styles()
        self._refresh_day_items()
        self._center_on_screen()

    def _setup_ui(self, date_title: str) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        # Header tanggal terpilih
        header_lbl = QLabel(date_title, self)
        header_lbl.setObjectName("DialogDateTitle")
        root.addWidget(header_lbl)

        # Daftar item yang sudah ada pada tanggal ini
        list_caption = QLabel("Daftar pada tanggal ini:", self)
        list_caption.setObjectName("SectionLabel")
        root.addWidget(list_caption)

        self._items_container = QWidget(self)
        self._items_layout = QVBoxLayout(self._items_container)
        self._items_layout.setContentsMargins(0, 0, 0, 0)
        self._items_layout.setSpacing(6)
        root.addWidget(self._items_container)

        # Garis pemisah sebelum form tambah/edit
        divider = QFrame(self)
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setStyleSheet(f"color: {config.COLOR_CAL_BORDER};")
        root.addWidget(divider)

        self._form_heading = QLabel("Tambah Baru:", self)
        self._form_heading.setObjectName("SectionLabel")
        root.addWidget(self._form_heading)

        form = QFormLayout()
        form.setSpacing(8)

        # Jenis: Tugas (Merah) atau Acara (Hijau)
        type_row = QWidget(self)
        type_layout = QHBoxLayout(type_row)
        type_layout.setContentsMargins(0, 0, 0, 0)
        type_layout.setSpacing(14)

        self._radio_task = QRadioButton("Tugas (Merah)", type_row)
        self._radio_event = QRadioButton("Acara (Hijau)", type_row)
        self._radio_task.setChecked(True)
        self._type_group = QButtonGroup(self)
        self._type_group.addButton(self._radio_task)
        self._type_group.addButton(self._radio_event)
        type_layout.addWidget(self._radio_task)
        type_layout.addWidget(self._radio_event)
        type_layout.addStretch(1)
        form.addRow("Jenis:", type_row)

        self._title_input = QLineEdit(self)
        self._title_input.setPlaceholderText("Masukkan judul tugas atau acara...")
        form.addRow("Judul:", self._title_input)

        # Opsi jam khusus untuk Tugas
        self._task_time_widget = QWidget(self)
        task_time_layout = QHBoxLayout(self._task_time_widget)
        task_time_layout.setContentsMargins(0, 0, 0, 0)
        task_time_layout.setSpacing(8)
        self._include_time_cb = QCheckBox("Sertakan jam:", self._task_time_widget)
        self._include_time_cb.setChecked(True)
        self._time_edit = QTimeEdit(self._task_time_widget)
        self._time_edit.setDisplayFormat("HH:mm")
        self._time_edit.setTime(QTime(18, 0))
        self._include_time_cb.toggled.connect(self._time_edit.setEnabled)
        task_time_layout.addWidget(self._include_time_cb)
        task_time_layout.addWidget(self._time_edit, 1)
        form.addRow("Waktu:", self._task_time_widget)

        # Opsi tanggal selesai khusus untuk Acara multi-hari
        self._event_end_widget = QWidget(self)
        event_end_layout = QHBoxLayout(self._event_end_widget)
        event_end_layout.setContentsMargins(0, 0, 0, 0)
        event_end_layout.setSpacing(8)
        self._multiday_cb = QCheckBox("Multi-hari s/d:", self._event_end_widget)
        self._multiday_cb.setChecked(False)
        self._end_date_edit = QDateEdit(self._event_end_widget)
        self._end_date_edit.setCalendarPopup(True)
        self._end_date_edit.setDisplayFormat("dd-MM-yyyy")
        q_selected = QDate(self._selected_date.year, self._selected_date.month, self._selected_date.day)
        self._end_date_edit.setMinimumDate(q_selected)
        self._end_date_edit.setDate(q_selected.addDays(1))
        self._end_date_edit.setEnabled(False)
        self._multiday_cb.toggled.connect(self._end_date_edit.setEnabled)
        event_end_layout.addWidget(self._multiday_cb)
        event_end_layout.addWidget(self._end_date_edit, 1)
        form.addRow("Selesai:", self._event_end_widget)

        root.addLayout(form)

        # Pesan error validasi
        self._error_label = QLabel("", self)
        self._error_label.setStyleSheet("color: #D93025; font-size: 11px;")
        self._error_label.setVisible(False)
        root.addWidget(self._error_label)

        # Baris tombol aksi
        btn_row = QHBoxLayout()
        self._cancel_edit_btn = QPushButton("Batal Edit", self)
        self._cancel_edit_btn.setObjectName("SecondaryButton")
        self._cancel_edit_btn.clicked.connect(self._reset_form)
        self._cancel_edit_btn.setVisible(False)
        btn_row.addWidget(self._cancel_edit_btn)

        btn_row.addStretch(1)

        close_btn = QPushButton("Tutup", self)
        close_btn.setObjectName("SecondaryButton")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)

        self._save_btn = QPushButton("Tambah", self)
        self._save_btn.setObjectName("PrimaryButton")
        self._save_btn.setDefault(True)
        self._save_btn.clicked.connect(self._on_submit)
        btn_row.addWidget(self._save_btn)

        root.addLayout(btn_row)

        self._radio_task.toggled.connect(self._sync_type_fields)
        self._sync_type_fields()

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            f"""
            QDialog {{
                background-color: {config.COLOR_CAL_BODY_BG};
                color: {config.COLOR_CAL_DAY_TEXT};
                font-family: "{config.FONT_UI_FAMILY}";
                font-size: 12px;
            }}
            QLabel#DialogDateTitle {{
                color: {config.COLOR_CAL_HEADER_BG};
                font-size: 15px;
                font-weight: 700;
            }}
            QLabel#SectionLabel {{
                color: {config.COLOR_CAL_WEEKDAY_HDR};
                font-weight: 600;
                font-size: 11px;
            }}
            QLineEdit, QDateEdit, QTimeEdit {{
                background-color: #FFFFFF;
                color: {config.COLOR_CAL_DAY_TEXT};
                border: 1px solid {config.COLOR_CAL_BORDER};
                border-radius: 6px;
                padding: 5px 8px;
            }}
            QLineEdit:focus, QDateEdit:focus, QTimeEdit:focus {{
                border: 1px solid {config.COLOR_CAL_TODAY};
            }}
            QPushButton#PrimaryButton {{
                background-color: {config.COLOR_CAL_HEADER_BG};
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 6px 16px;
                font-weight: 600;
            }}
            QPushButton#PrimaryButton:hover {{
                background-color: {config.COLOR_CAL_TODAY};
            }}
            QPushButton#SecondaryButton {{
                background-color: {config.COLOR_CAL_WEEKEND_BG};
                color: {config.COLOR_CAL_WEEKEND_TEXT};
                border: 1px solid {config.COLOR_CAL_BORDER};
                border-radius: 6px;
                padding: 6px 14px;
            }}
            QPushButton#SecondaryButton:hover {{
                background-color: #DCE6F2;
            }}
            QPushButton#MiniActionButton {{
                background-color: transparent;
                color: {config.COLOR_CAL_WEEKEND_TEXT};
                border: 1px solid {config.COLOR_CAL_BORDER};
                border-radius: 4px;
                padding: 2px 8px;
                font-size: 11px;
            }}
            QPushButton#MiniActionButton:hover {{
                background-color: {config.COLOR_CAL_WEEKEND_BG};
            }}
            QPushButton#MiniDeleteButton {{
                background-color: transparent;
                color: #D93025;
                border: 1px solid #F3C6C6;
                border-radius: 4px;
                padding: 2px 8px;
                font-size: 11px;
            }}
            QPushButton#MiniDeleteButton:hover {{
                background-color: #FDECEC;
            }}
            """
        )

    def _sync_type_fields(self) -> None:
        is_task = self._radio_task.isChecked()
        self._task_time_widget.setVisible(is_task)
        self._event_end_widget.setVisible(not is_task)
        self.adjustSize()

    def _center_on_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            self.adjustSize()
            self.move(
                geo.x() + (geo.width() - self.width()) // 2,
                geo.y() + (geo.height() - self.height()) // 2,
            )

    def _refresh_day_items(self) -> None:
        while self._items_layout.count() > 0:
            child = self._items_layout.takeAt(0)
            widget = child.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

        day_items = self._calendar_widget.get_items_for_date(self._selected_date)
        if not day_items:
            empty = QLabel("Belum ada tugas atau acara pada tanggal ini.", self._items_container)
            empty.setStyleSheet(f"color: {config.COLOR_CAL_WEEKDAY_HDR}; font-style: italic;")
            self._items_layout.addWidget(empty)
            self.adjustSize()
            return

        for item in day_items:
            row = QWidget(self._items_container)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(6, 4, 6, 4)
            row_layout.setSpacing(8)
            row.setStyleSheet(
                f"background-color: #FFFFFF; border: 1px solid {config.COLOR_CAL_BORDER}; border-radius: 6px;"
            )

            dot_hex = config.COLOR_CAL_TASK if item.get("type") == "task" else config.COLOR_CAL_EVENT
            row_layout.addWidget(ColorDot(dot_hex, row), 0, Qt.AlignmentFlag.AlignVCenter)

            title_text = str(item.get("title", ""))
            if item.get("type") == "task" and item.get("completed"):
                title_text += " (Selesai)"
            elif item.get("type") == "event":
                start, end = get_event_date_range(item)
                if start and end and end > start:
                    title_text += f" ({format_event_range(start, end)})"

            lbl = ElidedInfoText(title_text, row)
            lbl.setStyleSheet("border: none; background: transparent;")
            row_layout.addWidget(lbl, 1)

            item_id = str(item["id"])
            edit_btn = QPushButton("Edit", row)
            edit_btn.setObjectName("MiniActionButton")
            edit_btn.clicked.connect(lambda _checked=False, iid=item_id: self._start_edit(iid))
            row_layout.addWidget(edit_btn)

            del_btn = QPushButton("Hapus", row)
            del_btn.setObjectName("MiniDeleteButton")
            del_btn.clicked.connect(lambda _checked=False, iid=item_id: self._delete_item(iid))
            row_layout.addWidget(del_btn)

            self._items_layout.addWidget(row)

        self.adjustSize()

    def _start_edit(self, item_id: str) -> None:
        item = self._calendar_widget.find_item_by_id(item_id)
        if item is None:
            return
        self._editing_id = item_id
        self._form_heading.setText("Edit Item:")
        self._save_btn.setText("Simpan Perubahan")
        self._cancel_edit_btn.setVisible(True)

        self._title_input.setText(str(item.get("title", "")))
        if item.get("type") == "event":
            self._radio_event.setChecked(True)
            start, end = get_event_date_range(item)
            if start and end and end > start:
                self._multiday_cb.setChecked(True)
                self._end_date_edit.setDate(QDate(end.year, end.month, end.day))
            else:
                self._multiday_cb.setChecked(False)
        else:
            self._radio_task.setChecked(True)
            time_str = item.get("deadline_time")
            if time_str:
                parsed = QTime.fromString(time_str, "HH:mm")
                if parsed.isValid():
                    self._include_time_cb.setChecked(True)
                    self._time_edit.setTime(parsed)
            else:
                self._include_time_cb.setChecked(False)

        self._sync_type_fields()
        self._title_input.setFocus()

    def _reset_form(self) -> None:
        self._editing_id = None
        self._form_heading.setText("Tambah Baru:")
        self._save_btn.setText("Tambah")
        self._cancel_edit_btn.setVisible(False)
        self._title_input.clear()
        self._error_label.setVisible(False)
        self._multiday_cb.setChecked(False)
        self._sync_type_fields()

    def _delete_item(self, item_id: str) -> None:
        if self._editing_id == item_id:
            self._reset_form()
        self._calendar_widget.delete_item_by_id(item_id)
        self._refresh_day_items()

    def _on_submit(self) -> None:
        title = self._title_input.text().strip()
        if not title:
            self._error_label.setText("Judul tidak boleh kosong.")
            self._error_label.setVisible(True)
            self._title_input.setFocus()
            return
        self._error_label.setVisible(False)

        is_task = self._radio_task.isChecked()
        existing = self._calendar_widget.find_item_by_id(self._editing_id) if self._editing_id else None

        # Pertahankan tanggal mulai asli jika mengedit event multi-hari dari hari keduanya
        start_date_str = (
            existing.get("deadline_date")
            if existing and existing.get("type") == "event" and not is_task and existing.get("deadline_date")
            else self._selected_date.isoformat()
        )

        if is_task:
            new_item: dict[str, Any] = {
                "id": existing["id"] if existing else uuid.uuid4().hex[:10],
                "title": title,
                "type": "task",
                "deadline_date": start_date_str,
                "deadline_time": (
                    self._time_edit.time().toString("HH:mm")
                    if self._include_time_cb.isChecked()
                    else None
                ),
                "completed": bool(existing.get("completed", False)) if existing else False,
                "last_reset_date": None,
            }
        else:
            end_date_str = (
                self._end_date_edit.date().toString("yyyy-MM-dd")
                if self._multiday_cb.isChecked()
                else None
            )
            new_item = {
                "id": existing["id"] if existing else uuid.uuid4().hex[:10],
                "title": title,
                "type": "event",
                "deadline_date": start_date_str,
                "deadline_time": None,
                "end_date": end_date_str,
                "completed": False,
                "last_reset_date": None,
            }

        self._calendar_widget.upsert_item(new_item)
        self._reset_form()
        self._refresh_day_items()


class CalendarWidget(QWidget):
    """Kartu Widget Kalender Bulanan berukuran tetap 312 x 468 px."""

    # Sinyal Qt agar To-Do List ikut update otomatis saat Kalender mengubah tasks_events.json
    data_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(config.CALENDAR_WIDGET_WIDTH, config.CALENDAR_WIDGET_HEIGHT)

        today = date.today()
        self._today: date = today
        self._view_year: int = today.year
        self._view_month: int = today.month
        self._all_items: list[dict[str, Any]] = []
        self._day_cells: list[DayCellButton] = []

        self._setup_ui()
        self.reload_from_disk()

        # Timer cek pergantian hari setiap 1 menit
        self._day_timer = QTimer(self)
        self._day_timer.timeout.connect(self._check_day_change)
        self._day_timer.start(config.TODO_REFRESH_INTERVAL_MS)

    def _setup_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # --- 1. BAGIAN HEADER (tinggi 68 px, latar #17365C) ---
        header_widget = QWidget(self)
        header_widget.setFixedHeight(config.CALENDAR_HEADER_HEIGHT)
        header_widget.setStyleSheet("background: transparent;")
        header_layout = QVBoxLayout(header_widget)
        header_layout.setContentsMargins(
            config.CALENDAR_HEADER_PAD_X,
            config.CALENDAR_HEADER_PAD_Y,
            config.CALENDAR_HEADER_PAD_X,
            config.CALENDAR_HEADER_PAD_Y,
        )
        header_layout.setSpacing(0)

        # Baris atas header: "KALENDER BULANAN" di kiri + "< 2026 >" di kanan
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(3)

        tag_label = QLabel("KALENDER BULANAN", header_widget)
        tag_label.setStyleSheet(
            f"""
            color: {config.COLOR_CAL_HEADER_TAG};
            font-family: "{config.FONT_UI_FAMILY}";
            font-size: {config.CALENDAR_TAG_FONT_PX}px;
            font-weight: 600;
            letter-spacing: 0.6px;
            background: transparent;
            """
        )
        top_row.addWidget(tag_label)
        top_row.addStretch(1)

        nav_btn_style = f"""
            QPushButton {{
                background: transparent;
                color: {config.COLOR_CAL_HEADER_SUB};
                border: none;
                border-radius: 4px;
                font-family: "{config.FONT_UI_FAMILY}";
                font-size: {config.CALENDAR_YEAR_FONT_PX}px;
                font-weight: 600;
                padding: 0px;
            }}
            QPushButton:hover {{
                background-color: rgba(255, 255, 255, 0.14);
                color: #FFFFFF;
            }}
        """

        self._prev_btn = QPushButton("<", header_widget)
        self._prev_btn.setFixedSize(config.CALENDAR_NAV_BTN_W, config.CALENDAR_NAV_BTN_H)
        self._prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._prev_btn.setToolTip("Bulan sebelumnya")
        self._prev_btn.setStyleSheet(nav_btn_style)
        self._prev_btn.clicked.connect(self._go_prev_month)
        top_row.addWidget(self._prev_btn)

        self._year_label = QLabel(str(self._view_year), header_widget)
        self._year_label.setStyleSheet(
            f"""
            color: {config.COLOR_CAL_HEADER_SUB};
            font-family: "{config.FONT_UI_FAMILY}";
            font-size: {config.CALENDAR_YEAR_FONT_PX}px;
            font-weight: 600;
            background: transparent;
            """
        )
        top_row.addWidget(self._year_label)

        self._next_btn = QPushButton(">", header_widget)
        self._next_btn.setFixedSize(config.CALENDAR_NAV_BTN_W, config.CALENDAR_NAV_BTN_H)
        self._next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._next_btn.setToolTip("Bulan berikutnya")
        self._next_btn.setStyleSheet(nav_btn_style)
        self._next_btn.clicked.connect(self._go_next_month)
        top_row.addWidget(self._next_btn)

        header_layout.addLayout(top_row)

        # Judul utama: nama bulan Bahasa Indonesia
        self._month_label = QLabel("", header_widget)
        self._month_label.setStyleSheet(
            f"""
            color: {config.COLOR_CAL_HEADER_TITLE};
            font-family: "{config.FONT_UI_FAMILY}";
            font-size: {config.CALENDAR_MONTH_FONT_PX}px;
            font-weight: 700;
            background: transparent;
            """
        )
        header_layout.addWidget(self._month_label)

        # Subjudul bawah: hari & tanggal hari ini (klik untuk kembali ke bulan ini)
        self._subtitle_btn = QPushButton("", header_widget)
        self._subtitle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._subtitle_btn.setToolTip("Kembali ke bulan ini")
        self._subtitle_btn.setStyleSheet(
            f"""
            QPushButton {{
                color: {config.COLOR_CAL_HEADER_SUB};
                font-family: "{config.FONT_UI_FAMILY}";
                font-size: {config.CALENDAR_SUBTITLE_FONT_PX}px;
                background: transparent;
                border: none;
                text-align: left;
                padding: 0px;
            }}
            QPushButton:hover {{
                color: #FFFFFF;
            }}
            """
        )
        self._subtitle_btn.clicked.connect(self._go_to_today)
        header_layout.addWidget(self._subtitle_btn, 0, Qt.AlignmentFlag.AlignLeft)

        root_layout.addWidget(header_widget)

        # --- 2. BAGIAN GRID TANGGAL (7 kolom x 6 baris terkunci, latar #FAF9F6) ---
        grid_container = QWidget(self)
        grid_container.setStyleSheet("background: transparent;")
        grid_wrapper = QVBoxLayout(grid_container)
        grid_wrapper.setContentsMargins(
            config.CALENDAR_GRID_PAD_X,
            config.CALENDAR_GRID_PAD_Y,
            config.CALENDAR_GRID_PAD_X,
            config.CALENDAR_GRID_PAD_Y,
        )
        grid_wrapper.setSpacing(config.CALENDAR_GRID_VGAP)

        # Header nama hari (Sen..Min)
        weekday_row = QHBoxLayout()
        weekday_row.setContentsMargins(0, 0, 0, 0)
        weekday_row.setSpacing(config.CALENDAR_GRID_HGAP)

        for col_idx, day_name in enumerate(HARI_SINGKAT_ID):
            hdr = QLabel(day_name, grid_container)
            hdr.setFixedSize(config.CALENDAR_DAY_SIZE, config.CALENDAR_WEEKDAY_HEIGHT)
            hdr.setAlignment(Qt.AlignmentFlag.AlignCenter)
            color_hex = (
                config.COLOR_CAL_WEEKEND_TEXT if col_idx >= 5 else config.COLOR_CAL_WEEKDAY_HDR
            )
            hdr.setStyleSheet(
                f"""
                color: {color_hex};
                font-family: "{config.FONT_UI_FAMILY}";
                font-size: {config.CALENDAR_WEEKDAY_FONT_PX}px;
                font-weight: 600;
                background: transparent;
                """
            )
            weekday_row.addWidget(hdr)

        grid_wrapper.addLayout(weekday_row)

        # Grid custom 7 kolom x 6 baris memakai QGridLayout
        dates_grid = QGridLayout()
        dates_grid.setContentsMargins(0, 0, 0, 0)
        dates_grid.setHorizontalSpacing(config.CALENDAR_GRID_HGAP)
        dates_grid.setVerticalSpacing(config.CALENDAR_GRID_VGAP)

        for row_idx in range(6):
            for col_idx in range(7):
                cell = DayCellButton(grid_container)
                cell.date_clicked.connect(self._on_date_clicked)
                dates_grid.addWidget(cell, row_idx, col_idx)
                self._day_cells.append(cell)

        grid_wrapper.addLayout(dates_grid)
        root_layout.addWidget(grid_container, 1)

        # Garis pemisah tipis 1 px #D7DFEA sebelum panel informasi bawah
        info_divider = QWidget(self)
        info_divider.setFixedHeight(1)
        info_divider.setStyleSheet(f"background-color: {config.COLOR_CAL_BORDER};")
        root_layout.addWidget(info_divider)

        # --- 3. PANEL INFORMASI BAWAH (tinggi 71 px, bisa di-scroll jika >3 baris) ---
        info_panel = QWidget(self)
        info_panel.setFixedHeight(config.CALENDAR_INFO_HEIGHT)
        info_panel.setStyleSheet("background: transparent;")
        info_panel_layout = QVBoxLayout(info_panel)
        info_panel_layout.setContentsMargins(
            config.CALENDAR_INFO_PAD_X,
            config.CALENDAR_INFO_PAD_Y,
            max(8, config.CALENDAR_INFO_PAD_X - 4),
            config.CALENDAR_INFO_PAD_Y,
        )
        info_panel_layout.setSpacing(0)

        self._info_scroll = QScrollArea(info_panel)
        self._info_scroll.setWidgetResizable(True)
        self._info_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._info_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._info_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._info_scroll.setStyleSheet(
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
                width: 4px;
                margin: 2px 0px;
            }}
            QScrollBar::handle:vertical {{
                background: {config.COLOR_CAL_BORDER};
                border-radius: 2px;
                min-height: 18px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: #B5C2D3;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                background: none;
                height: 0px;
            }}
            """
        )

        self._info_container = QWidget()
        self._info_container.setStyleSheet("background: transparent;")
        self._info_layout = QVBoxLayout(self._info_container)
        self._info_layout.setContentsMargins(0, 0, 4, 0)
        self._info_layout.setSpacing(0)
        self._info_layout.addStretch(1)

        self._info_scroll.setWidget(self._info_container)
        info_panel_layout.addWidget(self._info_scroll)
        root_layout.addWidget(info_panel)

    # --- Pengelolaan Data & Sinkronisasi ---

    def reload_from_disk(self) -> None:
        """Slot Qt untuk memuat ulang data/tasks_events.json tanpa memicu loop sinyal."""
        raw_data = data_manager.load_json(config.TASKS_EVENTS_FILE, default=[])
        if isinstance(raw_data, list):
            self._all_items = raw_data
        elif isinstance(raw_data, dict) and isinstance(raw_data.get("items"), list):
            self._all_items = raw_data["items"]
        else:
            self._all_items = []
        self._refresh_view()

    def _save_and_notify(self) -> None:
        """Menyimpan perubahan ke tasks_events.json dan memberi tahu To-Do List via Signal."""
        data_manager.save_json(config.TASKS_EVENTS_FILE, self._all_items)
        self._refresh_view()
        self.data_changed.emit()

    def find_item_by_id(self, item_id: str) -> dict[str, Any] | None:
        for item in self._all_items:
            if str(item.get("id")) == item_id:
                return item
        return None

    def upsert_item(self, new_item: dict[str, Any]) -> None:
        """Menambah item baru atau memperbarui item yang sudah ada berdasarkan id."""
        existing = self.find_item_by_id(str(new_item["id"]))
        if existing is not None:
            existing.clear()
            existing.update(new_item)
        else:
            self._all_items.append(new_item)
        self._save_and_notify()

    def delete_item_by_id(self, item_id: str) -> None:
        """Menghapus item berdasarkan id lalu menyinkronkan ke JSON dan To-Do List."""
        self._all_items = [item for item in self._all_items if str(item.get("id")) != item_id]
        self._save_and_notify()

    def get_items_for_date(self, target_date: date) -> list[dict[str, Any]]:
        """Mengembalikan daftar Tugas & Acara yang jatuh pada tanggal tertentu."""
        matched: list[dict[str, Any]] = []
        for item in self._all_items:
            item_type = item.get("type")
            if item_type == "task":
                d = parse_iso_date(item.get("deadline_date"))
                if d == target_date:
                    matched.append(item)
            elif item_type == "event":
                start, end = get_event_date_range(item)
                if start and end and start <= target_date <= end:
                    matched.append(item)
        return matched

    # --- Navigasi Bulan ---

    def _go_prev_month(self) -> None:
        if self._view_month == 1:
            self._view_month = 12
            self._view_year -= 1
        else:
            self._view_month -= 1
        self._refresh_view()

    def _go_next_month(self) -> None:
        if self._view_month == 12:
            self._view_month = 1
            self._view_year += 1
        else:
            self._view_month += 1
        self._refresh_view()

    def _go_to_today(self) -> None:
        self._today = date.today()
        self._view_year = self._today.year
        self._view_month = self._today.month
        self._refresh_view()

    def _check_day_change(self) -> None:
        current = date.today()
        if current != self._today:
            self._today = current
            self._refresh_view()

    def _on_date_clicked(self, clicked_date: date) -> None:
        # Jika mengklik tanggal redup dari bulan sebelah, langsung pindah ke bulan itu
        if clicked_date.year != self._view_year or clicked_date.month != self._view_month:
            self._view_year = clicked_date.year
            self._view_month = clicked_date.month
            self._refresh_view()
            return

        dialog = DateScheduleDialog(clicked_date, self)
        dialog.exec()

    # --- Pembaruan Tampilan Header, Grid, & Panel Info ---

    def _build_42_dates(self, year: int, month: int) -> list[date]:
        """Menghasilkan tepat 42 tanggal (6 baris x 7 kolom) mulai hari Senin."""
        cal = calendar.Calendar(firstweekday=0)
        dates: list[date] = []
        for week in cal.monthdatescalendar(year, month):
            dates.extend(week)
        while len(dates) < 42:
            dates.append(dates[-1] + timedelta(days=1))
        return dates[:42]

    def _collect_month_markers(self) -> tuple[set[date], set[date]]:
        """Mengumpulkan set tanggal yang memiliki Tugas belum selesai dan Acara."""
        task_dates: set[date] = set()
        event_dates: set[date] = set()

        for item in self._all_items:
            item_type = item.get("type")
            if item_type == "task" and not item.get("completed", False):
                d = parse_iso_date(item.get("deadline_date"))
                if d is not None:
                    task_dates.add(d)
            elif item_type == "event":
                start, end = get_event_date_range(item)
                if start and end:
                    cursor = start
                    while cursor <= end:
                        event_dates.add(cursor)
                        cursor += timedelta(days=1)

        return task_dates, event_dates

    def _refresh_view(self) -> None:
        # 1. Perbarui teks header
        self._year_label.setText(str(self._view_year))
        self._month_label.setText(BULAN_ID[self._view_month])
        self._subtitle_btn.setText(format_today_subtitle(self._today))

        # 2. Perbarui 42 sel grid tanggal
        task_dates, event_dates = self._collect_month_markers()
        grid_dates = self._build_42_dates(self._view_year, self._view_month)

        for cell, cell_date in zip(self._day_cells, grid_dates):
            in_month = (cell_date.year == self._view_year) and (cell_date.month == self._view_month)
            cell.set_cell_state(
                cell_date=cell_date,
                in_current_month=in_month,
                is_today=(cell_date == self._today),
                has_task=(cell_date in task_dates),
                has_event=(cell_date in event_dates),
            )

        # 3. Perbarui panel informasi bawah
        self._refresh_info_panel()

    def _refresh_info_panel(self) -> None:
        while self._info_layout.count() > 0:
            child = self._info_layout.takeAt(0)
            widget = child.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

        first_day = date(self._view_year, self._view_month, 1)
        last_day = date(
            self._view_year,
            self._view_month,
            calendar.monthrange(self._view_year, self._view_month)[1],
        )

        rows_data: list[tuple[str, str, str]] = [
            (config.COLOR_CAL_TODAY, "Hari ini", format_today_short(self._today))
        ]

        # Tugas (belum selesai) pada bulan yang sedang ditampilkan
        month_tasks: list[tuple[date, dict[str, Any]]] = []
        for item in self._all_items:
            if item.get("type") == "task" and not item.get("completed", False):
                d = parse_iso_date(item.get("deadline_date"))
                if d and first_day <= d <= last_day:
                    month_tasks.append((d, item))
        month_tasks.sort(key=lambda pair: pair[0])

        for d, item in month_tasks:
            rows_data.append(
                (
                    config.COLOR_CAL_TASK,
                    str(item.get("title", "")),
                    format_task_remaining_days(d, self._today),
                )
            )

        # Acara yang masuk/bersinggungan dengan bulan yang sedang ditampilkan
        month_events: list[tuple[date, date, dict[str, Any]]] = []
        for item in self._all_items:
            if item.get("type") == "event":
                start, end = get_event_date_range(item)
                if start and end and start <= last_day and end >= first_day:
                    month_events.append((start, end, item))
        month_events.sort(key=lambda triple: triple[0])

        for start, end, item in month_events:
            rows_data.append(
                (
                    config.COLOR_CAL_EVENT,
                    str(item.get("title", "")),
                    format_event_range(start, end),
                )
            )

        total_rows = len(rows_data)
        for idx, (dot_color, left_text, right_text) in enumerate(rows_data):
            row_widget = InfoRowWidget(
                dot_color=dot_color,
                left_text=left_text,
                right_text=right_text,
                show_divider=(idx < total_rows - 1),
                parent=self._info_container,
            )
            self._info_layout.addWidget(row_widget)

        self._info_layout.addStretch(1)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        """Menggambar kartu membulat 16 px dengan header #17365C dan badan #FAF9F6 terpotong rapi."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        full_rect = QRectF(0.0, 0.0, float(self.width()), float(self.height()))
        clip_path = QPainterPath()
        clip_path.addRoundedRect(full_rect, config.CARD_RADIUS, config.CARD_RADIUS)
        painter.setClipPath(clip_path)

        # Badan kalender (#FAF9F6)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(config.COLOR_CAL_BODY_BG))
        painter.drawRect(full_rect)

        # Header kalender (#17365C) di bagian atas, otomatis mengikuti sudut membulat 16 px
        header_rect = QRectF(0.0, 0.0, float(self.width()), float(config.CALENDAR_HEADER_HEIGHT))
        painter.setBrush(QColor(config.COLOR_CAL_HEADER_BG))
        painter.drawRect(header_rect)
