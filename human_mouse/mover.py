"""Background worker that moves the cursor until it is stopped."""

from __future__ import annotations

import random
import threading

from .backends import create_mouse
from .motion import Bounds, HumanPlanner


class Mover:
    """Move the cursor in a loop on a daemon thread."""

    def __init__(
        self,
        bounds: Bounds,
        speed: float = 1.0,
        on_error=None,
        mouse_factory=None,
        seed: int | None = None,
    ) -> None:
        self._bounds = bounds
        self._speed = float(speed)
        self._on_error = on_error
        self._mouse_factory = mouse_factory or create_mouse
        self._seed = seed
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event = threading.Event()
            self._thread = threading.Thread(
                target=self._run,
                args=(self._stop_event,),
                name="human-mouse-mover",
                daemon=True,
            )
            self._thread.start()

    def stop(self, timeout: float = 1.5) -> None:
        with self._lock:
            stop_event = self._stop_event
            thread = self._thread
        stop_event.set()
        if thread is not None and thread.is_alive():
            thread.join(timeout=timeout)

    def set_speed(self, speed: float) -> None:
        if speed <= 0:
            raise ValueError("speed must be greater than zero")
        with self._lock:
            self._speed = float(speed)

    def is_running(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def _run(self, stop_event: threading.Event) -> None:
        try:
            mouse = self._mouse_factory()
            rng = random.Random(self._seed)
            planner = HumanPlanner(self._bounds, rng, self._speed)
            position = mouse.position()

            while not stop_event.is_set():
                with self._lock:
                    planner.speed = max(0.25, min(3.0, self._speed))

                leg = planner.next_leg(position)
                for step in leg.steps:
                    if stop_event.wait(max(0.0, step.delay)):
                        return
                    mouse.move_to(step.x, step.y)
                    position = (step.x, step.y)

                if stop_event.wait(max(0.0, leg.rest)):
                    return
        except Exception as exc:
            if not stop_event.is_set() and self._on_error is not None:
                message = str(exc) or exc.__class__.__name__
                self._on_error(message)
