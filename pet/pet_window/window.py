import ctypes
import json
import os
import random
import sys

from PySide6.QtCore import Qt, QPoint, QTimer, Signal, Slot
from PySide6.QtGui import QAction, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QWidget

from pet_core.events import EVENT_STATE_CHANGED
from pet_core.state_machine import PetState, StateMachine
from .sprite import SpriteAnimator


DISPLAY_SCALE = 0.75


class PetWindow(QWidget):
    _state_signal  = Signal(str, str)  # (state_name, message) — thread-safe bridge
    _reload_signal = Signal(str)       # pet_dir — thread-safe pet switch

    def __init__(self, sm: StateMachine, pet_dir: str):
        super().__init__()
        self._sm = sm
        self._drag_pos: QPoint | None = None
        self._drag_last_x: float = 0.0
        self._drag_prev_state: str = "idle"
        self._current_pixmap: QPixmap | None = None

        self._disp_w = int(SpriteAnimator.CELL_W * DISPLAY_SCALE)
        self._disp_h = int(SpriteAnimator.CELL_H * DISPLAY_SCALE)
        self._bubble_h = int(28 * DISPLAY_SCALE)

        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool |
            Qt.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setAutoFillBackground(False)

        # Message bubble
        self._bubble = QLabel(self)
        self._bubble.setStyleSheet(
            "QLabel {"
            "  background-color: rgba(20, 20, 20, 190);"
            "  color: #ffffff;"
            "  border-radius: 6px;"
            "  padding: 3px 8px;"
            "  font-size: 11px;"
            "}"
        )
        self._bubble.setWordWrap(True)
        self._bubble.setMaximumWidth(self._disp_w + 40)
        self._bubble.move(0, 2)
        self._bubble.hide()

        self.setFixedSize(self._disp_w, self._disp_h + self._bubble_h)

        # Load sprite assets
        self._animator = self._load_animator(pet_dir)

        # Animation timer (12 FPS)
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(1000 // SpriteAnimator.FPS)
        self._anim_timer.timeout.connect(self._tick)
        self._anim_timer.start()

        # Bubble auto-hide timer
        self._bubble_timer = QTimer(self)
        self._bubble_timer.setSingleShot(True)
        self._bubble_timer.timeout.connect(self._bubble.hide)

        # Random action timer (when idle)
        self._random_timer = QTimer(self)
        self._random_timer.setSingleShot(True)
        self._random_timer.timeout.connect(self._do_random_action)
        self._random_actions = ["sit", "turn", "fall", "landing", "running-right", "running-left"]
        self._random_return_timer = QTimer(self)
        self._random_return_timer.setSingleShot(True)
        self._random_return_timer.timeout.connect(self._return_to_idle)
        self._is_random_action = False  # guard so manual menu picks aren't reverted

        # Thread-safe bridges: server thread → Qt main thread
        self._state_signal.connect(self._apply_state)
        self._reload_signal.connect(self._reload_pet)
        sm.subscribe(EVENT_STATE_CHANGED, self._on_state_changed)

    def _load_animator(self, pet_dir: str) -> SpriteAnimator:
        with open(os.path.join(pet_dir, "pet.json"), encoding="utf-8") as f:
            pet_json = json.load(f)
        return SpriteAnimator(os.path.join(pet_dir, "spritesheet.webp"), pet_json)

    # ── Called from server thread ──────────────────────────────────────────
    def _on_state_changed(self, data: dict) -> None:
        self._state_signal.emit(data["to"], data.get("message", ""))

    # ── Runs on Qt main thread ─────────────────────────────────────────────
    @Slot(str, str)
    def _apply_state(self, state_name: str, message: str) -> None:
        # Cancel random return if a manual state change comes in
        if not self._is_random_action:
            self._random_return_timer.stop()
        self._is_random_action = False
        self._animator.set_state(state_name)
        if message:
            self._show_bubble(message)
        # Start random action timer when entering idle
        if state_name == "idle" and not self._random_timer.isActive():
            interval = random.randint(30000, 120000)  # 30s - 120s
            self._random_timer.start(interval)

    def _do_random_action(self) -> None:
        if self._sm.current_state() == PetState.IDLE:
            action = random.choice(self._random_actions)
            messages = {
                "sit": "坐一会儿~",
                "turn": "转一圈~",
                "fall": "跳一下~",
                "landing": "安全着陆~",
                "running-right": "往右跑~",
                "running-left": "往左跑~",
            }
            state_name = action.upper().replace("-", "_")
            target = getattr(PetState, state_name, PetState.IDLE)
            self._is_random_action = True
            self._sm.transition(target, messages.get(action, ""))
            self._random_return_timer.start(3000)

    def _return_to_idle(self) -> None:
        if self._is_random_action and self._sm.current_state().value in self._random_actions:
            self._is_random_action = False
            self._sm.transition(PetState.IDLE)

    def _show_bubble(self, text: str) -> None:
        self._bubble.setText(text)
        self._bubble.adjustSize()
        self._bubble.show()
        self._bubble_timer.start(3000)

    def _tick(self) -> None:
        pixmap, loop_done = self._animator.next_frame()
        self._current_pixmap = pixmap
        self.update()  # schedule a single paintEvent — no intermediate clear
        if loop_done and self._animator.is_one_shot():
            self._sm.transition(PetState.IDLE)

    def switch_pet(self, pet_dir: str) -> None:
        """Thread-safe: can be called from any thread to hot-swap the pet."""
        self._reload_signal.emit(pet_dir)

    @Slot(str)
    def _reload_pet(self, pet_dir: str) -> None:
        self._animator = self._load_animator(pet_dir)
        self._animator.set_state(self._sm.current_state().value)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if sys.platform == "win32":
            try:
                # Disable Windows 11 DWM rounded corners so the window
                # doesn't appear as an opaque rounded rectangle.
                DWMWA_WINDOW_CORNER_PREFERENCE = 33
                DWMWCP_DONOTROUND = 1
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    int(self.winId()),
                    DWMWA_WINDOW_CORNER_PREFERENCE,
                    ctypes.byref(ctypes.c_int(DWMWCP_DONOTROUND)),
                    ctypes.sizeof(ctypes.c_int),
                )
            except Exception:
                pass

    def paintEvent(self, event) -> None:
        if self._current_pixmap is None:
            return
        painter = QPainter(self)
        painter.setCompositionMode(QPainter.CompositionMode_Source)
        painter.fillRect(self.rect(), Qt.transparent)
        painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
        scaled = self._current_pixmap.scaled(
            self._disp_w, self._disp_h,
            Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        painter.drawPixmap(0, self._bubble_h, scaled)
        painter.end()

    # ── Drag support ───────────────────────────────────────────────────────
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.pos()
            self._drag_last_x = event.globalPosition().x()
            self._drag_prev_state = self._animator.current_state()
        event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None and event.buttons() == Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            dx = event.globalPosition().x() - self._drag_last_x
            if abs(dx) > 2:
                target = "running-right" if dx > 0 else "running-left"
                if self._animator.current_state() != target:
                    self._animator.set_state(target)
                self._drag_last_x = event.globalPosition().x()
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if self._drag_pos is not None:
            self._animator.set_state(self._drag_prev_state)
        self._drag_pos = None
        event.accept()

    # ── Right-click context menu ───────────────────────────────────────────
    _ACTION_ITEMS = [
        # (label, PetState)
        ("空闲",     PetState.IDLE),
        ("向右跑",   PetState.RUNNING_RIGHT),
        ("向左跑",   PetState.RUNNING_LEFT),
        ("坐下",     PetState.SIT),
        ("睡觉",     PetState.SLEEP),
        ("醒来",     PetState.WAKEUP),
        ("转身",     PetState.TURN),
        ("落地",     PetState.LANDING),
        ("跳一下",   PetState.FALL),
    ]

    def contextMenuEvent(self, event) -> None:
        menu = QMenu(self)
        for label, pet_state in self._ACTION_ITEMS:
            action = QAction(label, self)
            action.triggered.connect(lambda checked, s=pet_state: self._sm.transition(s))
            menu.addAction(action)
        menu.addSeparator()
        act_quit = QAction("退出桌宠", self)
        act_quit.triggered.connect(QApplication.quit)
        menu.addAction(act_quit)
        menu.exec(event.globalPos())
