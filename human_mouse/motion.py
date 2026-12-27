"""Generate human-like cursor paths.

This module has no GUI or OS dependencies, so the path logic can be checked on
its own. The main pieces are:

* a curved cubic Bezier path between two points,
* a minimum-jerk speed profile (slow start, faster middle, slow finish),
* small timing changes, a gentle sideways drift, and occasional short pauses,
* random endpoints in a left band and a right band of the screen.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Bounds:
    """Rectangle in screen pixels."""

    left: float
    top: float
    width: float
    height: float

    def __post_init__(self) -> None:
        if self.width < 40 or self.height < 40:
            raise ValueError("Screen bounds are too small.")

    @property
    def right(self) -> float:
        return self.left + self.width

    @property
    def bottom(self) -> float:
        return self.top + self.height


@dataclass(frozen=True)
class Step:
    """One cursor move. Wait ``delay`` seconds, then go to (x, y)."""

    x: int
    y: int
    delay: float


@dataclass(frozen=True)
class Leg:
    """One trip across the screen, followed by a rest at the end."""

    steps: tuple[Step, ...]
    rest: float


# Endpoints stay near the left and right edges, but never on the exact edge.
LEFT_BAND = (0.035, 0.16)
RIGHT_BAND = (0.84, 0.965)
Y_BAND = (0.14, 0.86)
EDGE_INSET = 2.0
SAMPLE_RATE = 85.0  # positions per second before the speed setting is applied


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _min_jerk(u: float) -> float:
    """Smooth 0..1 progress curve with zero speed at both ends."""
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))


def choose_target(
    side: str,
    bounds: Bounds,
    rng: random.Random,
    previous_y: float | None = None,
) -> tuple[int, int]:
    """Pick a random point in the left or right band."""
    if side == "left":
        x_low, x_high = LEFT_BAND
    elif side == "right":
        x_low, x_high = RIGHT_BAND
    else:
        raise ValueError("side must be 'left' or 'right'")

    x = bounds.left + bounds.width * rng.uniform(x_low, x_high)

    y_low = bounds.top + bounds.height * Y_BAND[0]
    y_high = bounds.top + bounds.height * Y_BAND[1]
    y = rng.uniform(y_low, y_high)

    # Avoid returning to almost the same height as last time.
    if previous_y is not None:
        min_change = bounds.height * 0.16
        if abs(y - previous_y) < min_change:
            shift = rng.uniform(min_change, bounds.height * 0.30)
            if rng.random() < 0.5:
                y = previous_y - shift
                if y < y_low:
                    y = previous_y + shift
            else:
                y = previous_y + shift
                if y > y_high:
                    y = previous_y - shift
            y = _clamp(y, y_low, y_high)

    x = _clamp(x, bounds.left + EDGE_INSET, bounds.right - EDGE_INSET)
    y = _clamp(y, bounds.top + EDGE_INSET, bounds.bottom - EDGE_INSET)
    return int(round(x)), int(round(y))


def plan_leg(
    start: tuple[float, float],
    end: tuple[float, float],
    bounds: Bounds,
    rng: random.Random,
    speed: float = 1.0,
) -> Leg:
    """Build the timed points for one human-like move from start to end."""
    if speed <= 0:
        raise ValueError("speed must be greater than zero")

    sx, sy = float(start[0]), float(start[1])
    ex, ey = int(round(end[0])), int(round(end[1]))
    dx, dy = ex - sx, ey - sy
    distance = math.hypot(dx, dy)

    rest = rng.uniform(0.35, 1.15) / speed

    if distance < 2.0:
        return Leg((Step(ex, ey, 0.0),), rest)

    # Unit vector along the move and its left-hand normal.
    ux, uy = dx / distance, dy / distance
    nx, ny = -uy, ux

    # Most moves bow to one side. A few flatten out or curve gently the
    # other way near the end, which gives an S-shaped path.
    bend = distance * rng.uniform(0.045, 0.13)
    direction = rng.choice((-1.0, 1.0))
    bend1 = direction * bend * rng.uniform(0.8, 1.2)
    bend2 = direction * bend * rng.uniform(0.3, 1.0)
    if rng.random() < 0.22:
        bend2 *= -rng.uniform(0.25, 0.55)

    c1x = sx + dx * 0.30 + nx * bend1
    c1y = sy + dy * 0.30 + ny * bend1
    c2x = sx + dx * 0.70 + nx * bend2
    c2y = sy + dy * 0.70 + ny * bend2

    # Longer trips take longer, but the time is always varied a little.
    duration = (rng.uniform(0.90, 1.55) + 0.00042 * distance) / speed
    count = max(16, min(600, int(round(duration * SAMPLE_RATE))))

    # Timing changes: a slow ripple plus small per-step noise keeps the
    # cursor from moving at a perfectly even pace.
    ripple_cycles = rng.uniform(0.8, 1.8)
    ripple_phase = rng.uniform(0.0, math.tau)
    weights = []
    for i in range(count):
        u = i / max(1, count - 1)
        ripple = 1.0 + 0.10 * math.sin(math.tau * ripple_cycles * u + ripple_phase)
        weights.append(ripple * rng.uniform(0.95, 1.05))
    total_weight = sum(weights)

    skew = rng.uniform(0.94, 1.06)
    wobble_amp = min(1.8, 0.35 + distance * 0.001)
    wobble_cycles = rng.uniform(1.2, 2.6)
    wobble_phase = rng.uniform(0.0, math.tau)

    # Sometimes the hand hesitates briefly in the middle of a move.
    micro_index = -1
    micro_pause = 0.0
    if rng.random() < 0.40:
        micro_index = rng.randint(max(1, int(count * 0.30)), max(1, int(count * 0.75)))
        micro_pause = rng.uniform(0.07, 0.22) / speed

    x_low, x_high = bounds.left + EDGE_INSET, bounds.right - EDGE_INSET
    y_low, y_high = bounds.top + EDGE_INSET, bounds.bottom - EDGE_INSET

    steps: list[Step] = []
    for i in range(1, count + 1):
        u = i / count
        e = _min_jerk(u**skew)

        inv = 1.0 - e
        bx = (
            inv**3 * sx
            + 3.0 * inv * inv * e * c1x
            + 3.0 * inv * e * e * c2x
            + e**3 * ex
        )
        by = (
            inv**3 * sy
            + 3.0 * inv * inv * e * c1y
            + 3.0 * inv * e * e * c2y
            + e**3 * ey
        )

        # Sideways drift is largest in the middle of the move and fades to
        # zero at both ends, so the cursor lands exactly on the target.
        envelope = math.sin(math.pi * e)
        wobble = wobble_amp * envelope * math.sin(
            math.tau * wobble_cycles * e + wobble_phase
        )
        wobble += rng.gauss(0.0, 0.15) * envelope
        px = _clamp(bx + nx * wobble, x_low, x_high)
        py = _clamp(by + ny * wobble, y_low, y_high)

        delay = duration * weights[i - 1] / total_weight
        if i == micro_index:
            delay += micro_pause

        steps.append(Step(int(round(px)), int(round(py)), delay))

    steps[-1] = Step(ex, ey, steps[-1].delay)
    return Leg(tuple(steps), rest)


class HumanPlanner:
    """Plans one leg at a time, alternating between the two screen sides."""

    def __init__(
        self,
        bounds: Bounds,
        rng: random.Random | None = None,
        speed: float = 1.0,
    ) -> None:
        if speed <= 0:
            raise ValueError("speed must be greater than zero")
        self.bounds = bounds
        self.rng = rng if rng is not None else random.Random()
        self.speed = float(speed)
        self._next_side: str | None = None
        self._last_target_y: float | None = None

    def next_leg(self, current: tuple[float, float]) -> Leg:
        """Return the next leg, starting from the current cursor position."""
        b = self.bounds
        cx = _clamp(float(current[0]), b.left + EDGE_INSET, b.right - EDGE_INSET)
        cy = _clamp(float(current[1]), b.top + EDGE_INSET, b.bottom - EDGE_INSET)

        # The first leg goes to the far side, so movement starts right away.
        if self._next_side is None:
            self._next_side = "right" if cx <= b.left + b.width * 0.5 else "left"

        target = choose_target(self._next_side, b, self.rng, self._last_target_y)
        self._next_side = "left" if self._next_side == "right" else "right"
        self._last_target_y = float(target[1])

        leg = plan_leg((cx, cy), target, b, self.rng, self.speed)
        return leg
