"""Qt control window for Human Mouse."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .backends import (
    DEFAULT_HOTKEY,
    HOTKEYS,
    create_hotkeys,
    create_mouse,
    permission_warning,
    prepare_platform,
    screen_bounds,
    session_warning,
)
from .motion import Bounds
from .mover import Mover

APP_NAME = "Human Mouse"
_ASSETS = Path(__file__).resolve().parent / "assets"
_CHEVRON = (_ASSETS / "chevron-down.svg").as_posix()
_ICON = _ASSETS / "icon.png"

STYLE = """
QWidget#root {
    background-color: #0b1218;
    color: #e6edf3;
    font-family: "Segoe UI", "SF Pro Text", "Helvetica Neue", "DejaVu Sans", sans-serif;
    font-size: 13px;
}
QLabel#brand {
    color: #5eead4;
    font-size: 11px;
    font-weight: 700;
    background: transparent;
}
QLabel#title {
    color: #f4f8fb;
    font-size: 25px;
    font-weight: 700;
    background: transparent;
}
QLabel#desc {
    color: #93a5b8;
    font-size: 13px;
    background: transparent;
}
QLabel#statusPill {
    color: #93a5b8;
    background-color: #1b2732;
    border: 1px solid #2b3c4d;
    border-radius: 11px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#statusPill[state="running"] {
    color: #6ee7d3;
    background-color: #103c36;
    border: 1px solid #1f6f63;
}
QFrame#card {
    background-color: #131d27;
    border: 1px solid #223243;
    border-radius: 14px;
}
QFrame#card QLabel {
    background: transparent;
}
QPushButton#actionButton {
    background-color: #2dd4bf;
    color: #06211d;
    border: 1px solid #2dd4bf;
    border-radius: 12px;
    font-size: 15px;
    font-weight: 700;
    padding: 13px 18px;
}
QPushButton#actionButton:hover {
    background-color: #5eead4;
    border-color: #5eead4;
}
QPushButton#actionButton:pressed {
    background-color: #14b8a6;
    border-color: #14b8a6;
}
QPushButton#actionButton[running="true"] {
    background-color: #2a1a1f;
    color: #fecdd3;
    border: 1px solid #6d3740;
}
QPushButton#actionButton[running="true"]:hover {
    background-color: #3a2229;
    border-color: #8a4652;
}
QPushButton#actionButton[running="true"]:pressed {
    background-color: #211317;
}
QLabel#caption {
    color: #93a5b8;
    font-size: 12px;
}
QLabel#fieldLabel {
    color: #a9b8c7;
    font-size: 13px;
    background: transparent;
}
QLabel#speedValue {
    color: #5eead4;
    font-size: 13px;
    font-weight: 700;
    background: transparent;
}
QComboBox {
    background-color: #0f1821;
    color: #e6edf3;
    border: 1px solid #2a3a4a;
    border-radius: 8px;
    padding: 6px 10px;
    min-height: 20px;
}
QComboBox:hover {
    border-color: #3d566d;
}
QComboBox:focus {
    border-color: #2dd4bf;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox::down-arrow {
    image: url("__CHEVRON__");
    width: 12px;
    height: 12px;
}
QComboBox QAbstractItemView {
    background-color: #111c26;
    color: #e6edf3;
    border: 1px solid #2a3a4a;
    selection-background-color: #1c4b45;
    selection-color: #f2fffc;
    outline: 0;
    padding: 4px;
}
QSlider::groove:horizontal {
    height: 4px;
    background-color: #243241;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background-color: #2dd4bf;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background-color: #eafffb;
    border: 2px solid #2dd4bf;
    width: 14px;
    height: 14px;
    margin: -7px 0;
    border-radius: 9px;
}
QLabel#hint {
    color: #7f93a6;
    font-size: 12px;
    background: transparent;
}
""".replace("__CHEVRON__", _CHEVRON)

# Applied directly to the hint label when it becomes a warning. Repolishing a
# renamed label does not re-run parent style-sheet rules reliably, so this
# style is set on the widget itself and cleared when the warning goes away.
WARNING_STYLE = """
color: #fcd34d;
background-color: #2b2312;
border: 1px solid #5a4717;
border-radius: 9px;
padding: 10px 12px;
font-size: 12px;
"""


def _repolish(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def _short(message: str, limit: int = 160) -> str:
    text = " ".join(str(message).split())
    if len(text) > limit:
        text = text[: limit - 3].rstrip() + "..."
    return text


class _Bridge(QObject):
    """Carries calls from background threads onto the Qt main thread."""

    toggle_requested = Signal()
    hotkey_failed = Signal(int, str)
    mover_failed = Signal(int, str)


class MainWindow(QWidget):
    def __init__(
        self,
        bounds: Bounds,
        mouse_factory=None,
        hotkey_factory=None,
    ) -> None:
        super().__init__()
        self._bounds = bounds
        self._mouse_factory = mouse_factory or create_mouse
        self._hotkey_factory = hotkey_factory or create_hotkeys
        self._permission_note = permission_warning()
        self._wayland_note = session_warning()

        self._active = False
        self._speed = 1.0
        self._mover: Mover | None = None
        self._hotkeys = None
        self._run_id = 0
        self._hotkey_run_id = 0
        self._hotkey_error = ""
        self._mover_error = ""
        self._closing = False

        self._bridge = _Bridge(self)
        self._bridge.toggle_requested.connect(self.toggle)
        self._bridge.hotkey_failed.connect(self._on_hotkey_failed)
        self._bridge.mover_failed.connect(self._on_mover_failed)

        self._build_ui()
        self._start_hotkeys()
        self._update_ui()

    # -- layout ---------------------------------------------------------

    def _build_ui(self) -> None:
        self.setObjectName("root")
        self.setWindowTitle(APP_NAME)
        self.setFixedWidth(470)
        self.setStyleSheet(STYLE)

        root = QVBoxLayout(self)
        root.setContentsMargins(26, 24, 26, 22)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(10)
        brand = QLabel("HUMAN MOUSE")
        brand.setObjectName("brand")
        self._status = QLabel("STOPPED")
        self._status.setObjectName("statusPill")
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status.setProperty("state", "stopped")
        header.addWidget(brand)
        header.addStretch(1)
        header.addWidget(self._status, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header)

        title = QLabel("Keep your screen active.")
        title.setObjectName("title")
        title.setWordWrap(True)
        desc = QLabel(
            "Your cursor crosses the screen with natural curves, uneven speed "
            "and short random pauses."
        )
        desc.setObjectName("desc")
        desc.setWordWrap(True)
        root.addWidget(title)
        root.addSpacing(2)
        root.addWidget(desc)
        root.addSpacing(6)

        control_card = QFrame()
        control_card.setObjectName("card")
        control_layout = QVBoxLayout(control_card)
        control_layout.setContentsMargins(18, 18, 18, 16)
        control_layout.setSpacing(12)

        self._action = QPushButton("Start moving")
        self._action.setObjectName("actionButton")
        self._action.setCursor(Qt.CursorShape.PointingHandCursor)
        self._action.setMinimumHeight(56)
        self._action.setAutoDefault(False)
        self._action.setDefault(False)
        self._action.clicked.connect(self.toggle)
        control_layout.addWidget(self._action)

        self._caption = QLabel("")
        self._caption.setObjectName("caption")
        self._caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._caption.setWordWrap(True)
        control_layout.addWidget(self._caption)
        root.addWidget(control_card)

        settings = QFrame()
        settings.setObjectName("card")
        grid = QGridLayout(settings)
        grid.setContentsMargins(18, 14, 18, 14)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(12)

        key_label = QLabel("Toggle key")
        key_label.setObjectName("fieldLabel")
        self._key_combo = QComboBox()
        self._key_combo.addItems(HOTKEYS)
        self._key_combo.setCurrentText(DEFAULT_HOTKEY)
        self._key_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self._key_combo.setMinimumWidth(132)
        self._key_combo.setToolTip("Global key that starts and stops the cursor.")
        self._key_combo.currentTextChanged.connect(self._change_hotkey)
        grid.addWidget(key_label, 0, 0)
        grid.addWidget(self._key_combo, 0, 1, Qt.AlignmentFlag.AlignRight)

        speed_label = QLabel("Speed")
        speed_label.setObjectName("fieldLabel")
        speed_box = QHBoxLayout()
        speed_box.setSpacing(10)
        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(50, 200)
        self._slider.setValue(100)
        self._slider.setSingleStep(10)
        self._slider.setPageStep(25)
        self._slider.setFixedWidth(160)
        self._slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self._slider.setToolTip("Changes travel speed. Rests between trips scale too.")
        self._slider.valueChanged.connect(self._change_speed)
        self._speed_value = QLabel("1.0\u00d7")
        self._speed_value.setObjectName("speedValue")
        self._speed_value.setFixedWidth(44)
        self._speed_value.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        speed_box.addWidget(self._slider)
        speed_box.addWidget(self._speed_value)
        grid.addWidget(speed_label, 1, 0)
        grid.addLayout(speed_box, 1, 1, Qt.AlignmentFlag.AlignRight)
        grid.setColumnStretch(1, 1)
        root.addWidget(settings)

        self._hint = QLabel("")
        self._hint.setObjectName("hint")
        self._hint.setWordWrap(True)
        root.addWidget(self._hint)
        root.addStretch(1)

    # -- hotkeys --------------------------------------------------------

    def _start_hotkeys(self) -> None:
        if self._hotkeys is not None:
            try:
                self._hotkeys.stop()
            except Exception:
                pass
            self._hotkeys = None

        self._hotkey_run_id += 1
        run_id = self._hotkey_run_id
        name = self._key_combo.currentText()

        def on_error(message: str, token: int = run_id) -> None:
            self._bridge.hotkey_failed.emit(token, message)

        try:
            listener = self._hotkey_factory(
                name,
                self._bridge.toggle_requested.emit,
                on_error,
            )
            listener.start()
        except Exception as exc:
            self._hotkey_error = _short(exc) or exc.__class__.__name__
            self._hotkeys = None
            self._update_ui()
            return

        self._hotkeys = listener
        self._hotkey_error = ""
        self._update_ui()

    def _on_hotkey_failed(self, run_id: int, message: str) -> None:
        if run_id != self._hotkey_run_id or self._closing:
            return
        listener = self._hotkeys
        self._hotkeys = None
        if listener is not None:
            try:
                listener.stop()
            except Exception:
                pass
        self._hotkey_error = _short(message) or "Unknown error"
        self._update_ui()

    def _change_hotkey(self, _name: str) -> None:
        self._start_hotkeys()

    # -- speed and movement --------------------------------------------

    def _change_speed(self, value: int) -> None:
        self._speed = value / 100.0
        self._speed_value.setText(f"{self._speed:.1f}\u00d7")
        if self._mover is not None:
            self._mover.set_speed(self._speed)

    def toggle(self) -> None:
        if self._closing:
            return
        if self._active:
            self._stop_moving()
            self._active = False
        else:
            self._start_moving()
        self._update_ui()

    def _start_moving(self) -> None:
        self._stop_moving()
        self._mover_error = ""

        self._run_id += 1
        run_id = self._run_id

        def on_error(message: str, token: int = run_id) -> None:
            self._bridge.mover_failed.emit(token, message)

        mover = Mover(
            self._bounds,
            speed=self._speed,
            on_error=on_error,
            mouse_factory=self._mouse_factory,
        )
        self._mover = mover
        self._active = True
        try:
            mover.start()
        except Exception as exc:
            self._mover = None
            self._active = False
            self._mover_error = self._format_mover_error(str(exc) or exc.__class__.__name__)

    def _stop_moving(self) -> None:
        self._run_id += 1
        mover = self._mover
        self._mover = None
        if mover is not None:
            try:
                mover.stop()
            except Exception:
                pass

    def _on_mover_failed(self, run_id: int, message: str) -> None:
        if run_id != self._run_id or self._closing:
            return
        self._active = False
        self._run_id += 1
        mover = self._mover
        self._mover = None
        if mover is not None:
            try:
                mover.stop()
            except Exception:
                pass
        self._mover_error = self._format_mover_error(message)
        self._update_ui()

    @staticmethod
    def _format_mover_error(message: str) -> str:
        detail = _short(message) or "Unknown error"
        if sys.platform == "darwin":
            if getattr(sys, "frozen", False):
                target = "Human Mouse"
            else:
                target = "Python or Human Mouse"
            return (
                f"Mouse control was blocked. Give {target} access in "
                "System Settings \u2192 Privacy & Security \u2192 Accessibility, "
                "then press Start again. "
                f"({detail})"
            )
        return f"Mouse control could not start: {detail}"

    # -- state display --------------------------------------------------

    def _update_ui(self) -> None:
        key = self._key_combo.currentText()

        if self._active:
            self._status.setText("RUNNING")
            self._status.setProperty("state", "running")
            self._action.setText("Stop moving")
            self._action.setProperty("running", "true")
            self._caption.setText(f"Cursor is moving. Press {key} or click here to stop.")
        else:
            self._status.setText("STOPPED")
            self._status.setProperty("state", "stopped")
            self._action.setText("Start moving")
            self._action.setProperty("running", "false")
            self._caption.setText(f"Press {key} in any app, or click the button to start.")

        _repolish(self._status)
        _repolish(self._action)

        warnings: list[str] = []
        if self._mover_error:
            warnings.append(self._mover_error)
        if self._hotkey_error:
            warnings.append(
                f"The global key {key} could not start. The button still works. "
                f"({self._hotkey_error})"
            )
        if not warnings and self._permission_note:
            warnings.append(self._permission_note)
        if not warnings and self._wayland_note:
            warnings.append(self._wayland_note)

        if warnings:
            text = "\n\n".join(warnings)
            self._hint.setObjectName("warning")
            self._hint.setStyleSheet(WARNING_STYLE)
            self._hint.setText(text)
        else:
            self._hint.setObjectName("hint")
            self._hint.setStyleSheet("")
            self._hint.setText(
                f"{key} works in any app. Keep this window open while you record."
            )
        self._hint.updateGeometry()

        if not self._closing:
            self.layout().invalidate()
            self.layout().activate()
            self.adjustSize()
            self.layout().activate()

    # -- shutdown -------------------------------------------------------

    def closeEvent(self, event: QCloseEvent) -> None:
        self._closing = True
        self._active = False
        self._stop_moving()
        if self._hotkeys is not None:
            try:
                self._hotkeys.stop()
            except Exception:
                pass
            self._hotkeys = None
        event.accept()


def main() -> int:
    prepare_platform()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app.setStyle("Fusion")
    if _ICON.exists():
        app.setWindowIcon(QIcon(str(_ICON)))

    try:
        bounds = screen_bounds()
    except Exception as exc:
        QMessageBox.critical(
            None,
            APP_NAME,
            "Could not read the screen size.\n\n"
            f"{_short(exc)}\n\n"
            "On Linux, start Human Mouse in an X11 (Xorg) session.",
        )
        return 1

    window = MainWindow(bounds)
    window.show()
    return app.exec()
