"""Widget Jam digital 24-jam untuk Widget Raya."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QTime, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

import config


class ClockWidget(QWidget):
    """Kartu Widget Jam berukuran tetap mengikuti config.CLOCK_WIDGET_SIZE.

    Menampilkan jam (2 digit, format 24 jam) di baris atas dan menit (2 digit)
    di baris bawah, rata tengah vertikal dan horizontal, diperbarui tiap 1 detik.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        # Ukuran kartu bersifat tetap sesuai config.py
        self.setFixedSize(config.CLOCK_WIDGET_SIZE, config.CLOCK_WIDGET_SIZE)

        # Teks jam & menit yang sedang ditampilkan
        self._hour_text: str = "00"
        self._minute_text: str = "00"

        # Siapkan objek font, warna, dan pen sekali saja agar hemat RAM & CPU
        self._clock_font = QFont(
            config.FONT_CLOCK_FAMILY,
            config.FONT_CLOCK_SIZE_PT,
            QFont.Weight.DemiBold,
        )
        self._bg_color = QColor(config.COLOR_CARD_BG)
        self._border_pen = QPen(
            QColor(config.COLOR_CARD_BORDER),
            config.CARD_BORDER_WIDTH,
        )
        self._text_color = QColor(config.COLOR_CLOCK_TEXT)

        # Isi waktu pertama kali sebelum timer berjalan
        self._update_time()

        # Timer untuk memeriksa perubahan waktu setiap 1 detik
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_time)
        self._timer.start(config.CLOCK_UPDATE_INTERVAL_MS)

    def _update_time(self) -> None:
        """Membaca jam sistem saat ini dan menggambar ulang hanya jika berubah."""
        now = QTime.currentTime()
        new_hour = now.toString("HH")
        new_minute = now.toString("mm")

        if new_hour != self._hour_text or new_minute != self._minute_text:
            self._hour_text = new_hour
            self._minute_text = new_minute
            self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 (nama metode Qt)
        """Menggambar kartu membulat dan angka jam/menit dengan rapi."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        # 1. Gambar latar belakang kartu & border tipis 1 px dengan sudut membulat 16 px
        # Inset 0.5 px memastikan garis 1 px tampil tajam dan tidak terpotong di tepi
        inset = config.CARD_BORDER_WIDTH / 2.0
        card_rect = QRectF(
            inset,
            inset,
            self.width() - config.CARD_BORDER_WIDTH,
            self.height() - config.CARD_BORDER_WIDTH,
        )
        painter.setBrush(self._bg_color)
        painter.setPen(self._border_pen)
        painter.drawRoundedRect(card_rect, config.CARD_RADIUS, config.CARD_RADIUS)

        # 2. Gambar angka jam (baris atas) dan menit (baris bawah) rata tengah optis
        painter.setFont(self._clock_font)
        painter.setPen(self._text_color)

        metrics = QFontMetrics(self._clock_font)
        # Gunakan tinggi glyph "00" sebagai acuan tetap agar posisi tidak bergoyang
        glyph_rect = metrics.tightBoundingRect("00")
        glyph_height = glyph_rect.height()
        line_gap = config.CLOCK_LINE_GAP

        total_text_height = (glyph_height * 2) + line_gap
        inner_height = self.height() - (config.CLOCK_PADDING * 2)
        top_margin = config.CLOCK_PADDING + (inner_height - total_text_height) / 2.0

        hour_baseline_y = round(top_margin - glyph_rect.top())
        minute_baseline_y = round(top_margin + glyph_height + line_gap - glyph_rect.top())

        # Consolas adalah font monospace sehingga horizontalAdvance rata untuk semua 2 digit
        inner_width = self.width() - (config.CLOCK_PADDING * 2)
        hour_x = round(
            config.CLOCK_PADDING + (inner_width - metrics.horizontalAdvance(self._hour_text)) / 2.0
        )
        minute_x = round(
            config.CLOCK_PADDING + (inner_width - metrics.horizontalAdvance(self._minute_text)) / 2.0
        )

        painter.drawText(hour_x, hour_baseline_y, self._hour_text)
        painter.drawText(minute_x, minute_baseline_y, self._minute_text)
