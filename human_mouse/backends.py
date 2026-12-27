"""OS input layer: screen size, cursor control, and global hotkeys.

Windows and macOS use pynput. Linux uses python-xlib directly, because
pynput's Linux install pulls in native packages that need a compiler.
"""

from __future__ import annotations

import os
import queue
import select
import sys
import threading
import time

from .motion import Bounds

HOTKEYS = ("F6", "F7", "F8", "F9", "F10", "F11", "F12", "Pause", "Scroll Lock")
DEFAULT_HOTKEY = "F8"

_X11_KEYSYMS = {
    **{f"F{i}": f"F{i}" for i in range(6, 13)},
    "Pause": "Pause",
    "Scroll Lock": "Scroll_Lock",
}


def prepare_platform() -> None:
    """Call before creating the Qt application."""
    if sys.platform != "win32":
        return
    import ctypes

    # Use real screen pixels for Qt and for cursor calls on scaled displays.
    try:
        if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def screen_bounds() -> Bounds:
    """Return the primary screen rectangle in cursor coordinates."""
    if sys.platform == "win32":
        prepare_platform()
        import ctypes

        user32 = ctypes.windll.user32
        width = int(user32.GetSystemMetrics(0))
        height = int(user32.GetSystemMetrics(1))
        return Bounds(0, 0, width, height)

    if sys.platform == "darwin":
        from PySide6.QtGui import QGuiApplication

        app = QGuiApplication.instance()
        screen = app.primaryScreen() if app is not None else None
        if screen is None:
            raise RuntimeError("No primary screen was found.")
        geometry = screen.geometry()
        return Bounds(geometry.x(), geometry.y(), geometry.width(), geometry.height())

    if sys.platform.startswith("linux"):
        from Xlib import display

        connection = display.Display()
        try:
            screen = connection.screen()
            return Bounds(0, 0, screen.width_in_pixels, screen.height_in_pixels)
        finally:
            connection.close()

    raise RuntimeError(f"Unsupported platform: {sys.platform}")


def session_warning() -> str:
    """Return a warning when the desktop session can block global input."""
    if sys.platform.startswith("linux") and os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland":
        return (
            "This looks like a Wayland session. Wayland can block global keys and cursor "
            "control. Log in with an X11 (Xorg) session if the key or mouse does not work."
        )
    return ""


def permission_warning() -> str:
    """Return a warning when macOS has not granted Accessibility access."""
    if sys.platform != "darwin":
        return ""

    trusted = None
    try:
        from ApplicationServices import AXIsProcessTrusted

        trusted = bool(AXIsProcessTrusted())
    except Exception:
        try:
            import HIServices

            trusted = bool(HIServices.AXIsProcessTrusted())
        except Exception:
            return ""

    if trusted:
        return ""
    if getattr(sys, "frozen", False):
        return (
            "macOS has not allowed input control yet. Open System Settings \u2192 Privacy & Security "
            "\u2192 Accessibility, turn on Human Mouse, then quit and open Human Mouse again. "
            "If Human Mouse is not in the list, click + and add it from Applications."
        )
    return (
        "macOS has not allowed input control yet. Open System Settings \u2192 Privacy & Security "
        "\u2192 Accessibility, turn on the app that runs Python (Terminal or Python), then "
        "restart Human Mouse."
    )


# ---------------------------------------------------------------------------
# Cursor control


class _PynputMouse:
    """Cursor control for Windows and macOS."""

    def __init__(self) -> None:
        from pynput.mouse import Controller

        self._controller = Controller()

    def position(self) -> tuple[int, int]:
        x, y = self._controller.position
        return int(round(x)), int(round(y))

    def move_to(self, x: int, y: int) -> None:
        self._controller.position = (int(x), int(y))


class _X11Mouse:
    """Cursor control for Linux X11 sessions."""

    def __init__(self) -> None:
        from Xlib import display

        self._display = display.Display()
        self._root = self._display.screen().root

    def position(self) -> tuple[int, int]:
        pointer = self._root.query_pointer()
        return int(pointer.root_x), int(pointer.root_y)

    def move_to(self, x: int, y: int) -> None:
        self._root.warp_pointer(int(x), int(y))
        self._display.sync()


def create_mouse():
    if sys.platform.startswith("linux"):
        return _X11Mouse()
    if sys.platform in ("win32", "darwin"):
        return _PynputMouse()
    raise RuntimeError(f"Unsupported platform: {sys.platform}")


# ---------------------------------------------------------------------------
# Global hotkeys


def _pynput_key(name: str):
    from pynput import keyboard

    mapping = {f"F{i}": getattr(keyboard.Key, f"f{i}") for i in range(6, 13)}
    mapping["Pause"] = keyboard.Key.pause
    mapping["Scroll Lock"] = keyboard.Key.scroll_lock
    try:
        return mapping[name]
    except KeyError as exc:
        raise ValueError(f"Unknown hotkey: {name}") from exc


class _PynputHotkeys:
    """Global hotkey listener for Windows and macOS.

    Auto-repeat is ignored by tracking which keys are held down.
    """

    def __init__(self, hotkey: str, on_toggle, on_error=None) -> None:
        self._hotkey = hotkey
        self._on_toggle = on_toggle
        self._on_error = on_error
        self._target = None
        self._held: set = set()
        self._lock = threading.Lock()
        self._listener = None

    def start(self) -> None:
        from pynput import keyboard

        self._target = _pynput_key(self._hotkey)
        self._held.clear()

        def on_press(key) -> None:
            with self._lock:
                fire = key == self._target and key not in self._held
                if fire:
                    self._held.add(key)
            if fire:
                self._on_toggle()

        def on_release(key) -> None:
            with self._lock:
                self._held.discard(key)

        listener = keyboard.Listener(on_press=on_press, on_release=on_release)
        listener.daemon = True
        listener.start()
        self._listener = listener

    def set_hotkey(self, name: str) -> None:
        target = _pynput_key(name)
        with self._lock:
            self._hotkey = name
            self._target = target
            self._held.clear()

    def stop(self) -> None:
        listener = self._listener
        self._listener = None
        if listener is not None:
            try:
                listener.stop()
                listener.join(timeout=0.6)
            except Exception:
                pass


class _X11Hotkeys:
    """Global hotkey listener for Linux X11.

    It grabs the chosen key on the root window, so the key works in any app.
    Key grabs are handled by one background thread. Commands to change the
    key travel through a queue and are applied by that same thread.
    """

    def __init__(self, hotkey: str, on_toggle, on_error=None) -> None:
        self._hotkey = hotkey
        self._on_toggle = on_toggle
        self._on_error = on_error
        self._commands: queue.SimpleQueue = queue.SimpleQueue()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._display = None

    def start(self) -> None:
        from Xlib import display

        self._validate(self._hotkey)
        if self._thread is not None and self._thread.is_alive():
            return
        connection = display.Display()
        self._display = connection
        self._stop_event.clear()
        self._commands.put(("set", self._hotkey))
        self._thread = threading.Thread(
            target=self._run,
            args=(connection,),
            name="human-mouse-hotkeys",
            daemon=True,
        )
        self._thread.start()

    def set_hotkey(self, name: str) -> None:
        self._validate(name)
        self._hotkey = name
        self._commands.put(("set", name))

    def stop(self) -> None:
        thread = self._thread
        if thread is None:
            return
        self._stop_event.set()
        thread.join(timeout=0.7)
        if not thread.is_alive():
            connection = self._display
            self._display = None
            self._thread = None
            if connection is not None:
                try:
                    connection.close()
                except Exception:
                    pass

    @staticmethod
    def _validate(name: str) -> str:
        try:
            return _X11_KEYSYMS[name]
        except KeyError as exc:
            raise ValueError(f"Unknown hotkey: {name}") from exc

    def _run(self, connection) -> None:
        from Xlib import X, XK

        try:
            root = connection.screen().root
            grabbed_code: int | None = None
            last_press = 0.0

            while not self._stop_event.is_set():
                changed = False
                while True:
                    try:
                        _, name = self._commands.get_nowait()
                    except queue.Empty:
                        break

                    keysym = XK.string_to_keysym(self._validate(name))
                    code = connection.keysym_to_keycode(keysym) if keysym else 0
                    if grabbed_code is not None:
                        root.ungrab_key(grabbed_code, X.AnyModifier)
                    grabbed_code = None
                    if code:
                        # owner_events=False sends the key to this connection
                        # even when one of our own windows has focus.
                        root.grab_key(
                            code,
                            X.AnyModifier,
                            False,
                            X.GrabModeAsync,
                            X.GrabModeAsync,
                        )
                        grabbed_code = int(code)
                    last_press = 0.0
                    changed = True

                if changed:
                    connection.sync()

                if connection.pending_events() > 0:
                    event = connection.next_event()
                    if (
                        event.type == X.KeyPress
                        and grabbed_code is not None
                        and event.detail == grabbed_code
                    ):
                        now = time.monotonic()
                        # X11 key repeat sends release/press pairs. This
                        # debounce ignores repeats while the key is held.
                        if now - last_press >= 0.35:
                            last_press = now
                            self._on_toggle()
                    continue

                select.select([connection.fileno()], [], [], 0.05)
        except Exception as exc:
            if not self._stop_event.is_set() and self._on_error is not None:
                message = str(exc) or exc.__class__.__name__
                self._on_error(message)


def create_hotkeys(hotkey: str, on_toggle, on_error=None):
    if sys.platform.startswith("linux"):
        return _X11Hotkeys(hotkey, on_toggle, on_error)
    if sys.platform in ("win32", "darwin"):
        return _PynputHotkeys(hotkey, on_toggle, on_error)
    raise RuntimeError(f"Unsupported platform: {sys.platform}")
