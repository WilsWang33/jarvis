"""
Transparent always-on-top overlay window using PyQt6.

Design:
  - Frameless, translucent background
  - Title bar: draggable by direct left-click drag, close button on right
  - Content area: mouse click passthrough (doesn't block game input)
  - Updates from any thread via Qt signal/slot
"""

import sys
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal, QObject, QPoint, QRect, QSize
from PyQt6.QtGui import (QColor, QPainter, QFont, QMouseEvent,
                          QPainterPath, QBrush, QPen, QCursor)
from PyQt6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel, QFrame

from engine.strategy import Recommendation

# ── Colors ────────────────────────────────────────────────────────────────────
BG_COLOR        = QColor(12, 14, 26, 210)
TITLEBAR_COLOR  = QColor(20, 30, 60, 230)
BORDER_COLOR    = QColor(70, 140, 255, 200)
TEXT_COLOR      = QColor(220, 225, 255)
HIGHLIGHT_COLOR = QColor(72, 210, 120)
WARN_COLOR      = QColor(255, 185, 55)
DIM_COLOR       = QColor(130, 140, 175)
CLOSE_HOVER_BG  = QColor(200, 50, 50, 220)
CLOSE_NORMAL_BG = QColor(60, 60, 90, 180)

FONT_FAMILY    = "Microsoft YaHei"
FONT_MAIN      = 11
FONT_SMALL     = 9

WINDOW_WIDTH   = 330
TITLEBAR_H     = 30
CLOSE_BTN_SIZE = 18
RADIUS         = 10
PADDING        = 12


# ── Title bar widget ───────────────────────────────────────────────────────────

class TitleBar(QWidget):
    """
    Draggable title bar with a close button.
    Dragging this bar moves the parent window.
    """

    def __init__(self, parent: QWidget, title: str):
        super().__init__(parent)
        self.setFixedHeight(TITLEBAR_H)
        self.setCursor(QCursor(Qt.CursorShape.SizeAllCursor))

        self._title = title
        self._close_hovered = False
        self._drag_pos: Optional[QPoint] = None

        self._close_rect = QRect(0, 0, CLOSE_BTN_SIZE, CLOSE_BTN_SIZE)
        self.setMouseTracking(True)

    def _update_close_rect(self):
        x = self.width() - CLOSE_BTN_SIZE - 6
        y = (TITLEBAR_H - CLOSE_BTN_SIZE) // 2
        self._close_rect = QRect(x, y, CLOSE_BTN_SIZE, CLOSE_BTN_SIZE)

    def paintEvent(self, event):
        self._update_close_rect()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Background (top rounded corners only, via clip path)
        path = QPainterPath()
        full = QRect(0, 0, self.width(), self.height() + RADIUS)
        path.addRoundedRect(float(full.x()), float(full.y()),
                            float(full.width()), float(full.height()),
                            RADIUS, RADIUS)
        p.fillPath(path, QBrush(TITLEBAR_COLOR))

        # Title text
        p.setPen(QPen(BORDER_COLOR))
        font = QFont(FONT_FAMILY, FONT_MAIN - 1)
        font.setBold(True)
        p.setFont(font)
        text_rect = QRect(PADDING, 0, self.width() - CLOSE_BTN_SIZE - PADDING * 2, TITLEBAR_H)
        p.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   self._title)

        # Close button circle
        cr = self._close_rect
        close_bg = CLOSE_HOVER_BG if self._close_hovered else CLOSE_NORMAL_BG
        p.setBrush(QBrush(close_bg))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(cr)

        # × symbol
        p.setPen(QPen(QColor(255, 255, 255, 220), 1.5))
        pad = 5
        p.drawLine(cr.left() + pad, cr.top() + pad, cr.right() - pad, cr.bottom() - pad)
        p.drawLine(cr.right() - pad, cr.top() + pad, cr.left() + pad, cr.bottom() - pad)

    def mousePressEvent(self, event: QMouseEvent):
        self._update_close_rect()
        if event.button() == Qt.MouseButton.LeftButton:
            if self._close_rect.contains(event.pos()):
                self.window().close()
                return
            self._drag_pos = event.globalPosition().toPoint() - self.window().frameGeometry().topLeft()

    def mouseMoveEvent(self, event: QMouseEvent):
        self._update_close_rect()
        hovered = self._close_rect.contains(event.pos())
        if hovered != self._close_hovered:
            self._close_hovered = hovered
            self.update()

        if self._drag_pos and event.buttons() == Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._drag_pos = None

    def leaveEvent(self, event):
        if self._close_hovered:
            self._close_hovered = False
            self.update()


# ── Signal bridge ─────────────────────────────────────────────────────────────

class RecommendationSignal(QObject):
    updated = pyqtSignal(object)
    status_changed = pyqtSignal(str)


# ── Main overlay ──────────────────────────────────────────────────────────────

class OverlayWidget(QWidget):
    """
    Main overlay. Title bar is draggable and has a close button.
    Content area is mouse-transparent so game clicks pass through.
    """

    def __init__(self):
        super().__init__()
        self._signal = RecommendationSignal()
        self._signal.updated.connect(self._on_recommendation_updated)
        self._signal.status_changed.connect(self._status_label.setText
                                             if hasattr(self, "_status_label") else lambda _: None)

        self._setup_window()
        self._setup_ui()

        # Re-connect after UI is built
        self._signal.status_changed.connect(self._status_label.setText)

    def _setup_window(self):
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFixedWidth(WINDOW_WIDTH)

        screen = QApplication.primaryScreen().geometry()
        self.move(screen.width() - WINDOW_WIDTH - 20, 80)

    def _setup_ui(self):
        # Root layout: no margins, so title bar touches the window edges
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Title bar ──
        self._titlebar = TitleBar(self, "Dota Chess JARVIS")
        root.addWidget(self._titlebar)

        # ── Content area ──
        self._content = QWidget(self)
        self._content.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        content_layout = QVBoxLayout(self._content)
        content_layout.setContentsMargins(PADDING, 8, PADDING, PADDING)
        content_layout.setSpacing(5)

        self._formation_label = self._label("等待识别...", bold=True, color=HIGHLIGHT_COLOR)
        content_layout.addWidget(self._formation_label)

        self._divider = QFrame()
        self._divider.setFrameShape(QFrame.Shape.HLine)
        self._divider.setStyleSheet("color: rgba(70,140,255,100);")
        content_layout.addWidget(self._divider)

        self._action_label = self._label("", color=WARN_COLOR)
        content_layout.addWidget(self._action_label)

        self._buy_label = self._label("", color=HIGHLIGHT_COLOR)
        content_layout.addWidget(self._buy_label)

        self._economy_label = self._label("", small=True, color=DIM_COLOR)
        content_layout.addWidget(self._economy_label)

        self._synergy_label = self._label("", small=True, color=TEXT_COLOR)
        content_layout.addWidget(self._synergy_label)

        self._transition_label = self._label("", small=True, color=DIM_COLOR)
        content_layout.addWidget(self._transition_label)

        self._carry_label = self._label("", small=True, color=WARN_COLOR)
        content_layout.addWidget(self._carry_label)

        self._status_label = self._label("初始化中...", small=True, color=DIM_COLOR)
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        content_layout.addWidget(self._status_label)

        root.addWidget(self._content)
        self.setLayout(root)
        self.adjustSize()

    def _label(self, text: str, bold: bool = False, small: bool = False,
               color: QColor = None) -> QLabel:
        lbl = QLabel(text)
        lbl.setWordWrap(True)
        font = QFont(FONT_FAMILY, FONT_SMALL if small else FONT_MAIN)
        font.setBold(bold)
        lbl.setFont(font)
        c = color or TEXT_COLOR
        lbl.setStyleSheet(
            f"color: rgba({c.red()},{c.green()},{c.blue()},{c.alpha()}); background: transparent;"
        )
        return lbl

    def paintEvent(self, event):
        """Draw rounded background for the entire widget."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)
        p.setBrush(QBrush(BG_COLOR))
        p.setPen(QPen(BORDER_COLOR, 1.5))
        p.drawRoundedRect(rect, RADIUS, RADIUS)

    # ── Thread-safe update API ─────────────────────────────────────────────────

    def update_recommendation(self, rec: Recommendation):
        self._signal.updated.emit(rec)

    def set_status(self, text: str):
        self._signal.status_changed.emit(text)

    def _on_recommendation_updated(self, rec: Recommendation):
        self._formation_label.setText(
            f"推荐阵容: {rec.formation_name}  ({int(rec.formation_confidence * 100)}%匹配)"
        )
        self._action_label.setText(f"操作: {rec.action}  —  {rec.action_reason}")
        self._buy_label.setText(
            f"买: {' / '.join(rec.buy_suggestions)}" if rec.buy_suggestions else "商店无核心棋子"
        )
        self._economy_label.setText(rec.economy_tip)
        self._synergy_label.setText(" | ".join(rec.synergy_tips) if rec.synergy_tips else "")
        self._transition_label.setText(rec.transition_hint)
        self._carry_label.setText(
            f"优先三星: {' / '.join(rec.carry_heroes[:2])}" if rec.carry_heroes else ""
        )
        self.adjustSize()


def create_app() -> tuple[QApplication, OverlayWidget]:
    app = QApplication.instance() or QApplication(sys.argv)
    overlay = OverlayWidget()
    return app, overlay
