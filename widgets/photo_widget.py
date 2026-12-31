"""Widget Foto untuk Widget Raya.

Menampilkan gambar dari folder lokal laptop dengan center-crop otomatis
ke ukuran 212 x 212 px dan sudut membulat 16 px. Satu class PhotoWidget ini
dipakai berulang (multi-instance) untuk slot foto utama maupun foto tambahan.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QImageReader,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

import config


def scan_image_files(folder_path: str) -> list[Path]:
    """Memindai file gambar yang didukung (.jpg, .jpeg, .png, .webp) secara read-only."""
    if not folder_path:
        return []

    directory = Path(folder_path)
    if not directory.exists() or not directory.is_dir():
        return []

    supported = set(config.PHOTO_SUPPORTED_EXTS)
    images: list[Path] = []
    try:
        for entry in directory.iterdir():
            if entry.is_file() and entry.suffix.lower() in supported:
                images.append(entry)
    except OSError:
        return []

    images.sort(key=lambda p: p.name.lower())
    return images


def load_center_cropped_pixmap(
    image_path: Path,
    logical_size: int,
    dpr: float = 1.0,
) -> QPixmap | None:
    """Memuat gambar secara read-only lalu melakukan center-crop proporsional menjadi persegi.

    Langkah:
    1. Baca gambar dengan auto-transform EXIF agar foto vertikal dari HP tidak miring.
    2. Perbesar/perkecil proporsional sampai sisi terpendek tepat sama dengan target
       (KeepAspectRatioByExpanding) sehingga tidak pernah gepeng atau menyisakan ruang kosong.
    3. Potong tepat di bagian tengah (center-crop) menjadi persegi target x target.
    """
    reader = QImageReader(str(image_path))
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        return None

    pixel_size = max(1, round(logical_size * max(1.0, dpr)))
    scaled = image.scaled(
        pixel_size,
        pixel_size,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )

    crop_x = max(0, (scaled.width() - pixel_size) // 2)
    crop_y = max(0, (scaled.height() - pixel_size) // 2)
    cropped = scaled.copy(crop_x, crop_y, pixel_size, pixel_size)

    pixmap = QPixmap.fromImage(cropped)
    pixmap.setDevicePixelRatio(max(1.0, dpr))
    return pixmap


class PhotoWidget(QWidget):
    """Satu kartu bingkai foto berukuran tetap 212 x 212 px dengan kontrol hover."""

    folder_changed = Signal(str, str)       # (widget_id, folder_path)
    slideshow_changed = Signal(str, bool)   # (widget_id, enabled)
    add_photo_requested = Signal()          # Meminta kanvas menambah widget foto baru
    remove_requested = Signal(str)          # (widget_id) menghapus bingkai tambahan ini

    def __init__(
        self,
        widget_id: str,
        folder_path: str = "",
        is_primary: bool = False,
        slideshow_enabled: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.widget_id = widget_id
        self.is_primary = is_primary
        self._folder_path = folder_path
        self._slideshow_enabled = slideshow_enabled

        self._image_files: list[Path] = []
        self._current_index: int = 0
        self._current_pixmap: QPixmap | None = None
        self._is_hovered: bool = False

        self.setFixedSize(config.PHOTO_WIDGET_SIZE, config.PHOTO_WIDGET_SIZE)
        self.setMouseTracking(True)

        self._setup_overlay_controls()

        # Timer slideshow ringan (aktif hanya jika pengguna menyalakannya & foto > 1)
        self._slideshow_timer = QTimer(self)
        self._slideshow_timer.setInterval(config.PHOTO_SLIDESHOW_INTERVAL_MS)
        self._slideshow_timer.timeout.connect(self.next_photo)

        self.set_folder(folder_path, emit_signal=False)
        self._sync_slideshow_timer()

    def _setup_overlay_controls(self) -> None:
        """Menyiapkan tombol-tombol kontrol kecil yang hanya muncul saat kartu di-hover."""
        m = config.PHOTO_OVERLAY_MARGIN
        overlay_layout = QVBoxLayout(self)
        overlay_layout.setContentsMargins(m, m, m, m)
        overlay_layout.setSpacing(0)

        btn_h = config.PHOTO_BTN_HEIGHT
        btn_r = config.PHOTO_BTN_RADIUS
        btn_font = config.PHOTO_BTN_FONT_PX
        arrow_sz = config.PHOTO_ARROW_SIZE
        arrow_r = arrow_sz // 2

        pill_style = f"""
            QPushButton {{
                background-color: rgba(24, 24, 24, 155);
                color: #FFFFFF;
                border: none;
                border-radius: {btn_r}px;
                font-family: "{config.FONT_UI_FAMILY}";
                font-size: {btn_font}px;
                font-weight: 600;
                padding: 2px 6px;
            }}
            QPushButton:hover {{
                background-color: rgba(32, 114, 255, 225);
            }}
        """

        delete_pill_style = f"""
            QPushButton {{
                background-color: rgba(24, 24, 24, 155);
                color: #FFFFFF;
                border: none;
                border-radius: {btn_r}px;
                font-family: "{config.FONT_UI_FAMILY}";
                font-size: {btn_font}px;
                font-weight: 600;
                padding: 2px 6px;
            }}
            QPushButton:hover {{
                background-color: rgba(220, 53, 69, 225);
            }}
        """

        arrow_style = f"""
            QPushButton {{
                background-color: rgba(24, 24, 24, 145);
                color: #FFFFFF;
                border: none;
                border-radius: {arrow_r}px;
                font-family: "{config.FONT_UI_FAMILY}";
                font-size: 11px;
                font-weight: 700;
                padding-bottom: 1px;
            }}
            QPushButton:hover {{
                background-color: rgba(32, 114, 255, 225);
            }}
        """

        # --- Baris Atas: Slideshow (kiri, jika >1 foto) & Hapus (kanan, jika foto tambahan) ---
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(4)

        self._slideshow_btn = QPushButton("", self)
        self._slideshow_btn.setFixedHeight(btn_h)
        self._slideshow_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._slideshow_btn.setStyleSheet(pill_style)
        self._slideshow_btn.clicked.connect(self._toggle_slideshow)
        self._update_slideshow_button_label()
        top_row.addWidget(self._slideshow_btn)

        top_row.addStretch(1)

        self._remove_btn = QPushButton("Hapus", self)
        self._remove_btn.setFixedHeight(btn_h)
        self._remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._remove_btn.setToolTip("Hapus bingkai foto ini (file asli di laptop tetap aman)")
        self._remove_btn.setStyleSheet(delete_pill_style)
        self._remove_btn.clicked.connect(lambda: self.remove_requested.emit(self.widget_id))
        top_row.addWidget(self._remove_btn)

        overlay_layout.addLayout(top_row)
        overlay_layout.addStretch(1)

        # --- Baris Tengah: Panah kiri & kanan untuk ganti foto manual ---
        mid_row = QHBoxLayout()
        mid_row.setContentsMargins(0, 0, 0, 0)

        self._prev_btn = QPushButton("<", self)
        self._prev_btn.setFixedSize(arrow_sz, arrow_sz)
        self._prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._prev_btn.setToolTip("Foto sebelumnya")
        self._prev_btn.setStyleSheet(arrow_style)
        self._prev_btn.clicked.connect(self.prev_photo)
        mid_row.addWidget(self._prev_btn)

        mid_row.addStretch(1)

        self._next_btn = QPushButton(">", self)
        self._next_btn.setFixedSize(arrow_sz, arrow_sz)
        self._next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._next_btn.setToolTip("Foto berikutnya")
        self._next_btn.setStyleSheet(arrow_style)
        self._next_btn.clicked.connect(self.next_photo)
        mid_row.addWidget(self._next_btn)

        overlay_layout.addLayout(mid_row)
        overlay_layout.addStretch(1)

        # --- Baris Bawah: "Ganti Folder" dan "+ Foto" ---
        bottom_row = QHBoxLayout()
        bottom_row.setContentsMargins(0, 0, 0, 0)
        bottom_row.setSpacing(4)
        bottom_row.addStretch(1)

        self._folder_btn = QPushButton("Ganti Folder", self)
        self._folder_btn.setFixedHeight(btn_h)
        self._folder_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._folder_btn.setStyleSheet(pill_style)
        self._folder_btn.clicked.connect(self.choose_folder)
        bottom_row.addWidget(self._folder_btn)

        self._add_btn = QPushButton("+ Foto", self)
        self._add_btn.setFixedHeight(btn_h)
        self._add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_btn.setToolTip("Tambah bingkai foto baru")
        self._add_btn.setStyleSheet(pill_style)
        self._add_btn.clicked.connect(self.add_photo_requested.emit)
        bottom_row.addWidget(self._add_btn)

        bottom_row.addStretch(1)
        overlay_layout.addLayout(bottom_row)

        self._update_overlay_visibility()

    # --- Pengelolaan Folder & Gambar ---

    @property
    def folder_path(self) -> str:
        return self._folder_path

    @property
    def slideshow_enabled(self) -> bool:
        return self._slideshow_enabled

    def set_folder(self, folder_path: str, emit_signal: bool = True) -> None:
        """Memuat ulang daftar file gambar dari folder lokal yang dipilih."""
        self._folder_path = folder_path or ""
        self._image_files = scan_image_files(self._folder_path)
        self._current_index = 0
        self._load_current_photo()
        self._sync_slideshow_timer()
        self._update_overlay_visibility()

        if emit_signal:
            self.folder_changed.emit(self.widget_id, self._folder_path)

    def choose_folder(self) -> None:
        """Membuka dialog pemilihan folder lokal Windows secara aman (di atas jendela lain)."""
        start_dir = self._folder_path if self._folder_path and Path(self._folder_path).exists() else str(Path.home())
        selected = QFileDialog.getExistingDirectory(
            None,
            "Pilih Folder Foto — Widget Raya",
            start_dir,
        )
        if selected:
            self.set_folder(selected, emit_signal=True)

        self._is_hovered = self.underMouse()
        self._update_overlay_visibility()

    def _load_current_photo(self) -> None:
        """Memuat dan memotong (center-crop) gambar pada indeks saat ini."""
        self._current_pixmap = None
        if not self._image_files:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.update()
            return

        dpr = self.devicePixelRatioF() if self.devicePixelRatioF() > 0 else 1.0
        total = len(self._image_files)

        # Coba muat gambar saat ini; jika satu file korup, lompat ke file berikutnya
        for offset in range(total):
            idx = (self._current_index + offset) % total
            pix = load_center_cropped_pixmap(
                self._image_files[idx],
                config.PHOTO_WIDGET_SIZE,
                dpr=dpr,
            )
            if pix is not None:
                self._current_index = idx
                self._current_pixmap = pix
                break

        self.setCursor(
            Qt.CursorShape.ArrowCursor
            if self._current_pixmap is not None
            else Qt.CursorShape.PointingHandCursor
        )
        self.update()

    def next_photo(self) -> None:
        """Berpindah ke foto berikutnya dalam folder."""
        if len(self._image_files) <= 1:
            return
        self._current_index = (self._current_index + 1) % len(self._image_files)
        self._load_current_photo()

    def prev_photo(self) -> None:
        """Berpindah ke foto sebelumnya dalam folder."""
        if len(self._image_files) <= 1:
            return
        self._current_index = (self._current_index - 1) % len(self._image_files)
        self._load_current_photo()

    def _toggle_slideshow(self) -> None:
        self._slideshow_enabled = not self._slideshow_enabled
        self._update_slideshow_button_label()
        self._sync_slideshow_timer()
        self.slideshow_changed.emit(self.widget_id, self._slideshow_enabled)

    def _update_slideshow_button_label(self) -> None:
        if self._slideshow_enabled:
            self._slideshow_btn.setText("Auto: ON")
            self._slideshow_btn.setToolTip("Matikan slideshow otomatis")
        else:
            self._slideshow_btn.setText("Auto")
            self._slideshow_btn.setToolTip("Nyalakan slideshow otomatis tiap 8 detik")

    def _sync_slideshow_timer(self) -> None:
        if self._slideshow_enabled and len(self._image_files) > 1:
            if not self._slideshow_timer.isActive():
                self._slideshow_timer.start()
        else:
            self._slideshow_timer.stop()

    def _update_overlay_visibility(self) -> None:
        """Menampilkan tombol aksi hanya saat kursor mengarah (hover) ke kartu."""
        has_multiple = len(self._image_files) > 1
        show = self._is_hovered

        self._folder_btn.setVisible(show)
        self._add_btn.setVisible(show)
        self._remove_btn.setVisible(show and not self.is_primary)
        self._prev_btn.setVisible(show and has_multiple)
        self._next_btn.setVisible(show and has_multiple)
        self._slideshow_btn.setVisible(show and has_multiple)

    # --- Event Mouse & Penggambaran Kartu ---

    def enterEvent(self, event: QEvent) -> None:  # noqa: N802
        super().enterEvent(event)
        self._is_hovered = True
        self._update_overlay_visibility()

    def leaveEvent(self, event: QEvent) -> None:  # noqa: N802
        super().leaveEvent(event)
        self._is_hovered = False
        self._update_overlay_visibility()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        # Saat masih placeholder (belum ada gambar), klik di mana saja membuka pemilih folder
        if event.button() == Qt.MouseButton.LeftButton and self._current_pixmap is None:
            self.choose_folder()
            return
        super().mousePressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        """Menggambar foto dengan sudut membulat 16 px, atau placeholder rapi #FBFBFB."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        full_rect = QRectF(0.0, 0.0, float(self.width()), float(self.height()))

        if self._current_pixmap is not None:
            # Potong area gambar mengikuti sudut membulat 16 px tanpa bingkai tebal
            clip_path = QPainterPath()
            clip_path.addRoundedRect(full_rect, config.CARD_RADIUS, config.CARD_RADIUS)
            painter.setClipPath(clip_path)
            painter.drawPixmap(0, 0, self._current_pixmap)
            return

        # Placeholder rapi #FBFBFB saat folder belum dipilih atau kosong
        inset = config.CARD_BORDER_WIDTH / 2.0
        card_rect = QRectF(
            inset,
            inset,
            self.width() - config.CARD_BORDER_WIDTH,
            self.height() - config.CARD_BORDER_WIDTH,
        )
        painter.setBrush(QColor(config.COLOR_CARD_BG))
        painter.setPen(QPen(QColor(config.COLOR_CARD_BORDER), config.CARD_BORDER_WIDTH))
        painter.drawRoundedRect(card_rect, config.CARD_RADIUS, config.CARD_RADIUS)

        # Ikon bingkai gambar minimalis proporsional di tengah atas teks placeholder
        w = float(self.width())
        h = float(self.height())
        icon_w = w * 0.20
        icon_h = icon_w * 0.80
        icon_x = (w - icon_w) / 2.0
        icon_y = h * 0.28

        icon_pen = QPen(
            QColor("#B6BDC6"),
            1.5,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin,
        )
        painter.setPen(icon_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(icon_x, icon_y, icon_w, icon_h), 4.0, 4.0)
        painter.drawEllipse(QPointF(icon_x + icon_w * 0.28, icon_y + icon_h * 0.34), 2.4, 2.4)
        painter.drawLine(
            QPointF(icon_x + icon_w * 0.08, icon_y + icon_h * 0.88),
            QPointF(icon_x + icon_w * 0.38, icon_y + icon_h * 0.53),
        )
        painter.drawLine(
            QPointF(icon_x + icon_w * 0.38, icon_y + icon_h * 0.53),
            QPointF(icon_x + icon_w * 0.58, icon_y + icon_h * 0.75),
        )
        painter.drawLine(
            QPointF(icon_x + icon_w * 0.58, icon_y + icon_h * 0.75),
            QPointF(icon_x + icon_w * 0.75, icon_y + icon_h * 0.56),
        )
        painter.drawLine(
            QPointF(icon_x + icon_w * 0.75, icon_y + icon_h * 0.56),
            QPointF(icon_x + icon_w * 0.92, icon_y + icon_h * 0.88),
        )

        # Teks petunjuk placeholder
        placeholder_text = (
            "Folder foto kosong\nKlik untuk ganti folder"
            if self._folder_path
            else "Klik untuk pilih\nfolder foto"
        )
        painter.setPen(QColor(config.COLOR_PHOTO_PLACEHOLDER_TEXT))
        placeholder_font = QFont(config.FONT_UI_FAMILY)
        placeholder_font.setPixelSize(config.PHOTO_PLACEHOLDER_FONT_PX)
        painter.setFont(placeholder_font)
        text_rect = QRectF(12.0, icon_y + icon_h + 10.0, w - 24.0, h - (icon_y + icon_h + 20.0))
        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap,
            placeholder_text,
        )
