"""Widget Pengelompokan Aplikasi untuk Kolom Kiri Widget Raya.

Menampilkan kartu kelompok aplikasi (248 x 180 px) dengan grid 3x2 ikon asli
Windows lewat QFileIconProvider, pop-up daftar lengkap melayang di sebelah kanan
kartu, serta penyimpanan metadata shortcut ke data/apps.json.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
import uuid

from PySide6.QtCore import QEvent, QFileInfo, QPoint, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QContextMenuEvent,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QIcon,
    QPainter,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QDialog,
    QFileDialog,
    QFileIconProvider,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

import config
import data_manager

# Cache ikon aplikasi di memori agar hemat RAM & tidak memanggil Shell Windows berulang kali
_ICON_PROVIDER: QFileIconProvider | None = None
_ICON_CACHE: dict[str, QIcon] = {}


def get_app_icon(app_path: str) -> QIcon:
    """Mengambil ikon asli aplikasi Windows (.exe atau .lnk) memakai QFileIconProvider."""
    global _ICON_PROVIDER
    if app_path in _ICON_CACHE:
        return _ICON_CACHE[app_path]

    if _ICON_PROVIDER is None:
        _ICON_PROVIDER = QFileIconProvider()

    file_info = QFileInfo(app_path)
    icon = _ICON_PROVIDER.icon(file_info)
    _ICON_CACHE[app_path] = icon
    return icon


def launch_app_safely(app_path: str, app_name: str = "") -> bool:
    """Membuka aplikasi atau shortcut Windows menggunakan os.startfile secara aman."""
    if not app_path or not Path(app_path).exists():
        msg = QMessageBox(None)
        msg.setWindowFlags(msg.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setWindowTitle(config.APP_NAME)
        label = app_name or Path(app_path).name
        msg.setText(f"File aplikasi '{label}' tidak ditemukan.")
        msg.setInformativeText(f"Path: {app_path}")
        msg.exec()
        return False

    try:
        os.startfile(app_path)  # type: ignore[attr-defined]
        return True
    except OSError as err:
        msg = QMessageBox(None)
        msg.setWindowFlags(msg.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setWindowTitle(config.APP_NAME)
        msg.setText(f"Gagal membuka aplikasi '{app_name or Path(app_path).name}'.")
        msg.setInformativeText(str(err))
        msg.exec()
        return False


class GroupNameDialog(QDialog):
    """Dialog sederhana untuk menambah kelompok baru atau mengubah nama kelompok."""

    def __init__(self, dialog_title: str, initial_name: str = "") -> None:
        super().__init__(None)
        self.setWindowTitle(dialog_title)
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowCloseButtonHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setFixedWidth(320)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        label = QLabel("Nama kelompok aplikasi:", self)
        layout.addWidget(label)

        self._name_input = QLineEdit(initial_name, self)
        self._name_input.setPlaceholderText("Contoh: Desain, Kerja, Hobi")
        self._name_input.selectAll()
        layout.addWidget(self._name_input)

        self._error_label = QLabel("", self)
        self._error_label.setStyleSheet("color: #D93025; font-size: 11px;")
        self._error_label.setVisible(False)
        layout.addWidget(self._error_label)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)

        cancel_btn = QPushButton("Batal", self)
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        save_btn = QPushButton("Simpan", self)
        save_btn.setObjectName("PrimaryButton")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(save_btn)

        layout.addLayout(btn_row)

        self.setStyleSheet(
            f"""
            QDialog {{
                background-color: {config.COLOR_CARD_BG};
                color: {config.COLOR_APP_TITLE};
                font-family: "{config.FONT_UI_FAMILY}";
                font-size: 12px;
            }}
            QLineEdit {{
                background-color: #FFFFFF;
                color: {config.COLOR_APP_TITLE};
                border: 1px solid {config.COLOR_CARD_BORDER};
                border-radius: 6px;
                padding: 6px 8px;
            }}
            QLineEdit:focus {{
                border: 1px solid {config.COLOR_ACCENT};
            }}
            QPushButton#PrimaryButton {{
                background-color: {config.COLOR_ACCENT};
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 6px 16px;
                font-weight: 600;
            }}
            QPushButton#PrimaryButton:hover {{
                background-color: #3B83FF;
            }}
            QPushButton#SecondaryButton {{
                background-color: #EFEFEF;
                color: {config.COLOR_APP_TITLE};
                border: none;
                border-radius: 6px;
                padding: 6px 14px;
            }}
            QPushButton#SecondaryButton:hover {{
                background-color: #E2E2E2;
            }}
            """
        )

        self._center_on_screen()

    def _center_on_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            self.adjustSize()
            self.move(
                geo.x() + (geo.width() - self.width()) // 2,
                geo.y() + (geo.height() - self.height()) // 2,
            )

    def _on_save(self) -> None:
        if not self._name_input.text().strip():
            self._error_label.setText("Nama kelompok tidak boleh kosong.")
            self._error_label.setVisible(True)
            self._name_input.setFocus()
            return
        self.accept()

    def group_name(self) -> str:
        return self._name_input.text().strip()


class AppIconSlotButton(QAbstractButton):
    """Satu slot ikon aplikasi (52 x 52 px) pada kartu kelompok (Slot 1-5)."""

    remove_requested = Signal(str)  # app_id

    def __init__(self, app_item: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._app_id = str(app_item["id"])
        self._app_name = str(app_item.get("name", ""))
        self._app_path = str(app_item.get("path", ""))
        self._icon = get_app_icon(self._app_path)
        self._hovered = False

        self.setFixedSize(config.APP_SLOT_SIZE, config.APP_SLOT_SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(self._app_name)
        self.clicked.connect(self._on_clicked)

    def _on_clicked(self) -> None:
        launch_app_safely(self._app_path, self._app_name)

    def enterEvent(self, event: QEvent) -> None:  # noqa: N802
        super().enterEvent(event)
        self._hovered = True
        self.update()

    def leaveEvent(self, event: QEvent) -> None:  # noqa: N802
        super().leaveEvent(event)
        self._hovered = False
        self.update()

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:  # noqa: N802
        menu = QMenu(self)
        remove_action = QAction("Hapus dari Kelompok", menu)
        remove_action.triggered.connect(lambda: self.remove_requested.emit(self._app_id))
        menu.addAction(remove_action)
        menu.exec(event.globalPos())

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        if self._hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(29, 37, 49, 18))
            r = float(config.APP_SLOT_RADIUS)
            painter.drawRoundedRect(QRectF(0.0, 0.0, self.width(), self.height()), r, r)

        icon_size = config.APP_ICON_SIZE
        offset = (self.width() - icon_size) // 2
        self._icon.paint(painter, QRect(offset, offset, icon_size, icon_size))


class MoreAppsSlotButton(QAbstractButton):
    """Slot ke-6 (pojok kanan bawah) abu-abu lembut #E8E8E8 untuk membuka pop-up daftar lengkap."""

    def __init__(self, preview_apps: list[dict[str, Any]], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._preview_icons: list[QIcon] = [
            get_app_icon(str(app.get("path", ""))) for app in preview_apps[:4]
        ]
        self._hovered = False

        self.setFixedSize(config.APP_SLOT_SIZE, config.APP_SLOT_SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Lihat semua aplikasi / tambah aplikasi")

    def enterEvent(self, event: QEvent) -> None:  # noqa: N802
        super().enterEvent(event)
        self._hovered = True
        self.update()

    def leaveEvent(self, event: QEvent) -> None:  # noqa: N802
        super().leaveEvent(event)
        self._hovered = False
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        bg_hex = config.COLOR_APP_MORE_HOVER if self._hovered else config.COLOR_APP_MORE_BG
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(bg_hex))
        r = float(config.APP_SLOT_RADIUS)
        painter.drawRoundedRect(QRectF(0.0, 0.0, self.width(), self.height()), r, r)

        if self._preview_icons:
            # Pratinjau mini 2x2 ikon aplikasi tambahan di dalam kotak abu-abu
            mini_size = config.APP_MINI_ICON_SIZE
            gap = config.APP_MINI_ICON_GAP
            total = mini_size * 2 + gap
            start = (self.width() - total) // 2
            for idx, icon in enumerate(self._preview_icons):
                row = idx // 2
                col = idx % 2
                x = start + col * (mini_size + gap)
                y = start + row * (mini_size + gap)
                icon.paint(painter, QRect(x, y, mini_size, mini_size))
        else:
            # Ikon '+' minimalis proporsional jika aplikasi masih sedikit (<= 5)
            plus_pen = QPen(QColor("#6E7781"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(plus_pen)
            cx = self.width() / 2.0
            cy = self.height() / 2.0
            arm = self.width() * 0.15
            painter.drawLine(QPointF(cx - arm, cy), QPointF(cx + arm, cy))
            painter.drawLine(QPointF(cx, cy - arm), QPointF(cx, cy + arm))


class PopupAppTile(QAbstractButton):
    """Satu ubin aplikasi (ikon + nama singkat) di dalam pop-up daftar lengkap."""

    launch_requested = Signal(str, str)  # (path, name)
    remove_requested = Signal(str)       # app_id

    def __init__(self, app_item: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._app_id = str(app_item["id"])
        self._app_name = str(app_item.get("name", ""))
        self._app_path = str(app_item.get("path", ""))
        self._icon = get_app_icon(self._app_path)
        self._hovered = False

        self.setFixedSize(config.APP_POPUP_TILE_W, config.APP_POPUP_TILE_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(self._app_name)
        self.clicked.connect(lambda: self.launch_requested.emit(self._app_path, self._app_name))

    def enterEvent(self, event: QEvent) -> None:  # noqa: N802
        super().enterEvent(event)
        self._hovered = True
        self.update()

    def leaveEvent(self, event: QEvent) -> None:  # noqa: N802
        super().leaveEvent(event)
        self._hovered = False
        self.update()

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:  # noqa: N802
        menu = QMenu(self)
        remove_action = QAction("Hapus dari Kelompok", menu)
        remove_action.triggered.connect(lambda: self.remove_requested.emit(self._app_id))
        menu.addAction(remove_action)
        menu.exec(event.globalPos())

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        if self._hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(29, 37, 49, 16))
            r = float(config.APP_SLOT_RADIUS)
            painter.drawRoundedRect(QRectF(0.0, 0.0, self.width(), self.height()), r, r)

        icon_size = config.APP_POPUP_TILE_ICON
        icon_x = (self.width() - icon_size) // 2
        self._icon.paint(painter, QRect(icon_x, 6, icon_size, icon_size))

        font = QFont(config.FONT_UI_FAMILY)
        font.setPixelSize(config.APP_POPUP_TILE_FONT_PX)
        painter.setFont(font)
        painter.setPen(QColor("#505B6B"))
        metrics = QFontMetrics(font)
        elided = metrics.elidedText(self._app_name, Qt.TextElideMode.ElideRight, self.width() - 6)
        text_y = 6 + icon_size + 3
        painter.drawText(
            QRect(3, text_y, self.width() - 6, self.height() - text_y - 2),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
            elided,
        )


class AppGroupPopup(QWidget):
    """Pop-up melayang (Qt.Popup | Qt.FramelessWindowHint) tepat 12 px di kanan kartu."""

    add_app_requested = Signal(str)          # group_id
    remove_app_requested = Signal(str, str)  # (group_id, app_id)

    def __init__(self, group_data: dict[str, Any]) -> None:
        super().__init__(None)
        self._group_id = str(group_data["id"])
        self._group_data = group_data

        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(config.APP_POPUP_WIDTH)
        self.setMaximumHeight(config.APP_POPUP_MAX_HEIGHT)

        self._setup_ui()

    def _setup_ui(self) -> None:
        pad = config.APP_POPUP_PAD
        root = QVBoxLayout(self)
        root.setContentsMargins(pad, pad, max(8, pad - 2), pad)
        root.setSpacing(8)

        # Judul kelompok di atas pop-up
        title_label = QLabel(str(self._group_data.get("name", "")), self)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet(
            f"""
            color: {config.COLOR_APP_TITLE};
            font-family: "{config.FONT_UI_FAMILY}";
            font-size: {config.APP_GROUP_TITLE_FONT_PX}px;
            font-weight: 700;
            background: transparent;
            """
        )
        root.addWidget(title_label)

        # Area grid semua aplikasi (scrollable jika tinggi melebihi batas maksimal)
        apps: list[dict[str, Any]] = self._group_data.get("apps", [])

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setStyleSheet(
            """
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollArea > QWidget > QWidget {
                background: transparent;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 4px;
                margin: 2px 0px;
            }
            QScrollBar::handle:vertical {
                background: #D0D5DD;
                border-radius: 2px;
                min-height: 20px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
                height: 0px;
            }
            """
        )

        grid_host = QWidget()
        grid_host.setStyleSheet("background: transparent;")

        if not apps:
            empty_layout = QVBoxLayout(grid_host)
            empty_layout.setContentsMargins(6, 14, 6, 14)
            empty_lbl = QLabel("Belum ada aplikasi di kelompok ini.", grid_host)
            empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_lbl.setWordWrap(True)
            empty_lbl.setStyleSheet(
                f"color: #7A818A; font-family: '{config.FONT_UI_FAMILY}'; font-size: 10px;"
            )
            empty_layout.addWidget(empty_lbl)
            content_height = 54
        else:
            grid = QGridLayout(grid_host)
            grid.setContentsMargins(0, 0, 2, 0)
            grid.setHorizontalSpacing(4)
            grid.setVerticalSpacing(4)

            for idx, app_item in enumerate(apps):
                tile = PopupAppTile(app_item, grid_host)
                tile.launch_requested.connect(self._on_launch_app)
                tile.remove_requested.connect(self._on_remove_app)
                grid.addWidget(tile, idx // 3, idx % 3, Qt.AlignmentFlag.AlignCenter)

            rows = (len(apps) + 2) // 3
            content_height = rows * config.APP_POPUP_TILE_H + max(0, rows - 1) * 4 + 4

        scroll.setWidget(grid_host)
        max_scroll_height = config.APP_POPUP_MAX_HEIGHT - 84
        scroll.setFixedHeight(min(content_height, max_scroll_height))
        root.addWidget(scroll)

        # Tombol "+ Tambah Aplikasi" di bawah pop-up
        add_btn = QPushButton("+ Tambah Aplikasi", self)
        add_btn.setFixedHeight(config.APP_POPUP_ADD_BTN_HEIGHT)
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.setStyleSheet(
            f"""
            QPushButton {{
                background-color: #EFEFEF;
                color: {config.COLOR_APP_TITLE};
                border: 1px solid {config.COLOR_CARD_BORDER};
                border-radius: {config.APP_SLOT_RADIUS}px;
                font-family: "{config.FONT_UI_FAMILY}";
                font-size: 10px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: {config.COLOR_ACCENT};
                border-color: {config.COLOR_ACCENT};
                color: #FFFFFF;
            }}
            """
        )
        add_btn.clicked.connect(self._on_add_clicked)
        root.addWidget(add_btn)

        self.adjustSize()

    def _on_launch_app(self, app_path: str, app_name: str) -> None:
        self.close()
        launch_app_safely(app_path, app_name)

    def _on_add_clicked(self) -> None:
        self.close()
        self.add_app_requested.emit(self._group_id)

    def _on_remove_app(self, app_id: str) -> None:
        self.close()
        self.remove_app_requested.emit(self._group_id, app_id)

    def show_next_to_card(self, card: QWidget) -> None:
        """Menempatkan pop-up tepat 12 px di sebelah kanan kartu tanpa terpotong taskbar."""
        self.adjustSize()
        top_right = card.mapToGlobal(QPoint(card.width(), 0))
        x = top_right.x() + config.APP_POPUP_GAP
        y = top_right.y()

        screen = QGuiApplication.screenAt(top_right) or QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            if y + self.height() > avail.bottom():
                y = max(avail.top() + 8, avail.bottom() - self.height() - 8)
            if x + self.width() > avail.right():
                x = max(avail.left() + 8, avail.right() - self.width() - 8)

        self.move(x, y)
        self.show()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        inset = config.CARD_BORDER_WIDTH / 2.0
        rect = QRectF(
            inset,
            inset,
            self.width() - config.CARD_BORDER_WIDTH,
            self.height() - config.CARD_BORDER_WIDTH,
        )
        painter.setBrush(QColor(config.COLOR_CARD_BG))
        painter.setPen(QPen(QColor(config.COLOR_CARD_BORDER), config.CARD_BORDER_WIDTH))
        painter.drawRoundedRect(rect, config.CARD_RADIUS, config.CARD_RADIUS)


class GroupTitleButton(QPushButton):
    """Tombol judul kelompok di bagian atas kartu: klik kiri buka pop-up, klik kanan kelola."""

    rename_requested = Signal()
    delete_requested = Signal()

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(title, parent)
        self.setFixedHeight(config.APP_GROUP_TITLE_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(
            f"""
            QPushButton {{
                color: {config.COLOR_APP_TITLE};
                font-family: "{config.FONT_UI_FAMILY}";
                font-size: {config.APP_GROUP_TITLE_FONT_PX}px;
                font-weight: 700;
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px 4px;
            }}
            QPushButton:hover {{
                background-color: rgba(29, 37, 49, 12);
            }}
            """
        )

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:  # noqa: N802
        menu = QMenu(self)
        rename_action = QAction("Ubah Nama", menu)
        rename_action.triggered.connect(self.rename_requested.emit)
        menu.addAction(rename_action)

        delete_action = QAction("Hapus Kelompok", menu)
        delete_action.triggered.connect(self.delete_requested.emit)
        menu.addAction(delete_action)

        menu.exec(event.globalPos())


class AppGroupCard(QWidget):
    """Satu kartu kelompok aplikasi berukuran tetap 248 x 180 px."""

    open_popup_requested = Signal(str, object)  # (group_id, card_widget)
    rename_requested = Signal(str)              # group_id
    delete_requested = Signal(str)              # group_id
    remove_app_requested = Signal(str, str)     # (group_id, app_id)

    def __init__(self, group_data: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.group_id = str(group_data["id"])
        self._group_data = group_data

        self.setFixedSize(config.APP_GROUP_WIDTH, config.APP_GROUP_HEIGHT)
        self._build_contents()

    def _build_contents(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            config.APP_GROUP_PAD_X,
            config.APP_GROUP_PAD_TOP,
            config.APP_GROUP_PAD_X,
            config.APP_GROUP_PAD_BOTTOM,
        )
        layout.setSpacing(config.APP_GROUP_TITLE_GAP)

        # Judul kelompok rata tengah (klik kiri buka pop-up, klik kanan Ubah Nama / Hapus)
        title_btn = GroupTitleButton(str(self._group_data.get("name", "")), self)
        title_btn.clicked.connect(lambda: self.open_popup_requested.emit(self.group_id, self))
        title_btn.rename_requested.connect(lambda: self.rename_requested.emit(self.group_id))
        title_btn.delete_requested.connect(lambda: self.delete_requested.emit(self.group_id))
        layout.addWidget(title_btn)

        # Grid 3 kolom x 2 baris: 3*40 + 2*24 = 168 px + padding kiri/kanan 12*2 = 192 px
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(config.APP_GRID_HGAP)
        grid.setVerticalSpacing(config.APP_GRID_VGAP)

        apps: list[dict[str, Any]] = self._group_data.get("apps", [])
        for slot_idx in range(5):
            row = slot_idx // 3
            col = slot_idx % 3
            if slot_idx < len(apps):
                btn = AppIconSlotButton(apps[slot_idx], self)
                btn.remove_requested.connect(
                    lambda app_id, gid=self.group_id: self.remove_app_requested.emit(gid, app_id)
                )
                grid.addWidget(btn, row, col, Qt.AlignmentFlag.AlignCenter)
            else:
                empty_slot = QWidget(self)
                empty_slot.setFixedSize(config.APP_SLOT_SIZE, config.APP_SLOT_SIZE)
                empty_slot.setStyleSheet("background: transparent;")
                grid.addWidget(empty_slot, row, col, Qt.AlignmentFlag.AlignCenter)

        # Slot ke-6 (pojok kanan bawah): pratinjau ikon mini jika >5 aplikasi, atau '+' jika <=5
        overflow_apps = apps[5:] if len(apps) > 5 else []
        more_btn = MoreAppsSlotButton(overflow_apps, self)
        more_btn.clicked.connect(lambda: self.open_popup_requested.emit(self.group_id, self))
        grid.addWidget(more_btn, 1, 2, Qt.AlignmentFlag.AlignCenter)

        layout.addLayout(grid)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        inset = config.CARD_BORDER_WIDTH / 2.0
        rect = QRectF(
            inset,
            inset,
            self.width() - config.CARD_BORDER_WIDTH,
            self.height() - config.CARD_BORDER_WIDTH,
        )
        painter.setBrush(QColor(config.COLOR_CARD_BG))
        painter.setPen(QPen(QColor(config.COLOR_CARD_BORDER), config.CARD_BORDER_WIDTH))
        painter.drawRoundedRect(rect, config.CARD_RADIUS, config.CARD_RADIUS)


class AppGroupsColumn(QWidget):
    """Kolom Kiri scrollable yang mengelola seluruh kartu Kelompok Aplikasi & data/apps.json."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        # Lebar kartu + ruang scrollbar tipis di sisi kanan agar kartu tetap tepat config.APP_GROUP_WIDTH
        self.setFixedWidth(config.LEFT_COLUMN_WIDTH + config.LEFT_COLUMN_SCROLL_PAD)
        self._groups: list[dict[str, Any]] = []
        self._cards: dict[str, AppGroupCard] = {}
        self._active_popup: AppGroupPopup | None = None

        self._setup_ui()
        self._load_groups()
        self._rebuild_cards()

    def _setup_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._scroll_area = QScrollArea(self)
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)
        self._scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll_area.setStyleSheet(
            """
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollArea > QWidget > QWidget {
                background: transparent;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 4px;
                margin: 4px 0px;
            }
            QScrollBar::handle:vertical {
                background: rgba(120, 130, 145, 110);
                border-radius: 2px;
                min-height: 28px;
            }
            QScrollBar::handle:vertical:hover {
                background: rgba(90, 100, 115, 175);
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
                height: 0px;
            }
            """
        )

        self._list_host = QWidget()
        self._list_host.setStyleSheet("background: transparent;")
        self._cards_layout = QVBoxLayout(self._list_host)
        self._cards_layout.setContentsMargins(0, 0, 4, 0)
        self._cards_layout.setSpacing(config.WIDGET_GUTTER)
        self._cards_layout.addStretch(1)

        self._scroll_area.setWidget(self._list_host)
        outer.addWidget(self._scroll_area)

    # --- Pengelolaan Data data/apps.json ---

    def _create_default_groups(self) -> list[dict[str, Any]]:
        """Membuat 3 kelompok default awal: Creativity, Game, dan Productivity."""
        return [
            {
                "id": f"group-{name.lower()}",
                "name": name,
                "apps": [],
            }
            for name in config.DEFAULT_APP_GROUPS
        ]

    def _load_groups(self) -> None:
        file_path = data_manager.get_data_path(config.APPS_FILE)
        if not file_path.exists():
            self._groups = self._create_default_groups()
            self._save_groups()
            return

        raw = data_manager.load_json(config.APPS_FILE, default=[])
        if isinstance(raw, list):
            self._groups = raw
        elif isinstance(raw, dict) and isinstance(raw.get("groups"), list):
            self._groups = raw["groups"]
        else:
            self._groups = []

    def _save_groups(self) -> None:
        """Menyimpan metadata kelompok & path shortcut ke data/apps.json."""
        data_manager.save_json(config.APPS_FILE, self._groups)

    def _find_group(self, group_id: str) -> dict[str, Any] | None:
        for group in self._groups:
            if str(group.get("id")) == group_id:
                return group
        return None

    # --- Penyusunan Kartu & Tombol "+ Tambah Kelompok" ---

    def _rebuild_cards(self) -> None:
        while self._cards_layout.count() > 0:
            item = self._cards_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self._cards.clear()

        for group in self._groups:
            card = AppGroupCard(group, self._list_host)
            card.open_popup_requested.connect(self._open_group_popup)
            card.rename_requested.connect(self._rename_group)
            card.delete_requested.connect(self._delete_group)
            card.remove_app_requested.connect(self._remove_app_from_group)
            self._cards_layout.addWidget(card, 0, Qt.AlignmentFlag.AlignLeft)
            self._cards[card.group_id] = card

        # Tombol kecil "+ Tambah Kelompok" rapi tepat di bawah kartu terakhir
        add_group_btn = QPushButton("+ Tambah Kelompok", self._list_host)
        add_group_btn.setFixedSize(config.APP_GROUP_WIDTH, config.APP_ADD_GROUP_BTN_HEIGHT)
        add_group_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_group_btn.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {config.COLOR_CARD_BG};
                color: #505B6B;
                border: 1px solid {config.COLOR_CARD_BORDER};
                border-radius: {config.CARD_RADIUS}px;
                font-family: "{config.FONT_UI_FAMILY}";
                font-size: {config.APP_ADD_GROUP_BTN_FONT_PX}px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: #EBF1F8;
                color: {config.COLOR_APP_TITLE};
                border-color: #CBD6E4;
            }}
            """
        )
        add_group_btn.clicked.connect(self.prompt_add_group)
        self._cards_layout.addWidget(add_group_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self._cards_layout.addStretch(1)

    # --- Aksi Pengguna ---

    def _open_group_popup(self, group_id: str, card: AppGroupCard) -> None:
        group = self._find_group(group_id)
        if group is None:
            return

        if self._active_popup is not None:
            self._active_popup.close()

        popup = AppGroupPopup(group)
        popup.add_app_requested.connect(self._add_app_to_group)
        popup.remove_app_requested.connect(self._remove_app_from_group)
        self._active_popup = popup
        popup.show_next_to_card(card)

    def _add_app_to_group(self, group_id: str) -> None:
        group = self._find_group(group_id)
        if group is None:
            return

        # DontResolveSymlinks menjaga path .lnk tetap utuh (tidak diubah paksa ke target .exe)
        file_path, _ = QFileDialog.getOpenFileName(
            None,
            f"Tambah Aplikasi ke '{group.get('name', '')}'",
            str(Path.home() / "Desktop"),
            "Aplikasi & Shortcut (*.lnk *.exe);;Semua File (*.*)",
            options=QFileDialog.Option.DontResolveSymlinks,
        )
        if not file_path:
            return

        app_name = Path(file_path).stem
        apps: list[dict[str, Any]] = group.setdefault("apps", [])
        apps.append(
            {
                "id": f"app-{uuid.uuid4().hex[:8]}",
                "name": app_name,
                "path": file_path,
            }
        )
        self._save_groups()
        self._rebuild_cards()

        # Buka kembali pop-up agar aplikasi yang baru ditambahkan langsung terlihat
        updated_card = self._cards.get(group_id)
        if updated_card is not None:
            self._open_group_popup(group_id, updated_card)

    def _remove_app_from_group(self, group_id: str, app_id: str) -> None:
        """Menghapus aplikasi dari daftar JSON saja (TIDAK menghapus file asli di laptop)."""
        group = self._find_group(group_id)
        if group is None:
            return
        group["apps"] = [a for a in group.get("apps", []) if str(a.get("id")) != app_id]
        self._save_groups()
        self._rebuild_cards()

    def prompt_add_group(self) -> None:
        """Membuka dialog untuk menambahkan kelompok aplikasi baru."""
        dialog = GroupNameDialog("Tambah Kelompok Aplikasi")
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.add_group(dialog.group_name())

    def add_group(self, name: str) -> dict[str, Any]:
        """Menambahkan kelompok baru ke data/apps.json dan memperbarui kolom kiri."""
        new_group = {
            "id": f"group-{uuid.uuid4().hex[:8]}",
            "name": name.strip(),
            "apps": [],
        }
        self._groups.append(new_group)
        self._save_groups()
        self._rebuild_cards()
        return new_group

    def _rename_group(self, group_id: str) -> None:
        group = self._find_group(group_id)
        if group is None:
            return
        dialog = GroupNameDialog("Ubah Nama Kelompok", str(group.get("name", "")))
        if dialog.exec() == QDialog.DialogCode.Accepted:
            group["name"] = dialog.group_name()
            self._save_groups()
            self._rebuild_cards()

    def _delete_group(self, group_id: str) -> None:
        """Menghapus kelompok dari data/apps.json saja (file shortcut asli tetap aman)."""
        group = self._find_group(group_id)
        if group is None:
            return

        confirm = QMessageBox(None)
        confirm.setWindowFlags(confirm.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        confirm.setIcon(QMessageBox.Icon.Question)
        confirm.setWindowTitle("Hapus Kelompok")
        confirm.setText(f"Hapus kelompok '{group.get('name', '')}' dari Widget Raya?")
        confirm.setInformativeText("File aplikasi dan shortcut asli di laptop Anda tidak akan dihapus.")
        confirm.setStandardButtons(
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        confirm.setDefaultButton(QMessageBox.StandardButton.No)

        if confirm.exec() == QMessageBox.StandardButton.Yes:
            self._groups = [g for g in self._groups if str(g.get("id")) != group_id]
            self._save_groups()
            self._rebuild_cards()
