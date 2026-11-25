"""ui/orb_ring.py — SYNA 2.0 advanced orbital formation & rotation system.

Two concentric circular tracks, four arcs each (eight total) — but with a
three-stage animation:

    IDLE   →  arcs hidden, no rotation
    FORMING→  eight luminous dots appear, then draw their arcs
              progressively along the circular tracks (cubic ease-out)
    ACTIVE →  continuous smooth rotation:
                 outer track: clockwise,   ~12°/s
                 inner track: anti-clockwise, ~16°/s
              plus the existing alpha breathing

Any transition to "idle" decelerates rotation and fades everything out
before returning to the hidden idle state. The next IDLE → ACTIVE
transition replays the formation from scratch.

Public interface (unchanged):
    OrbRing(**kwargs)
    state (StringProperty)
    set_state(state)
    start_animation()
    stop_animation()
    dispose()

Compatible with Python 3.13 + Kivy 2.3.1 (Android / Pydroid 3).
Pure Kivy. No KivyMD, no external dependencies, no images.
"""

from __future__ import annotations

import math

from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Line, PopMatrix, PushMatrix, Rotate
from kivy.properties import StringProperty
from kivy.uix.widget import Widget

__all__ = ("OrbRing",)


# ---------------------------------------------------------------------------
# Frame & easing
# ---------------------------------------------------------------------------

_TAU = math.pi * 2.0
_FRAME_INTERVAL = 1.0 / 30.0
_MAX_DT = 0.05
_EASE_RATE = 5.5               # colour / glow / pulse smoothing
_ROT_EASE_RATE = 4.0           # rotation speed smoothing

# ---------------------------------------------------------------------------
# Formation timing (seconds)
# ---------------------------------------------------------------------------

_DOT_APPEAR_DUR = 0.35
_ARC_DRAW_DUR = 1.75
_SETTLE_DUR = 0.25
_TOTAL_FORM_TIME = _DOT_APPEAR_DUR + _ARC_DRAW_DUR + _SETTLE_DUR  # 2.35s

_FADE_OUT_DUR = 0.5            # active → idle fade duration

# ---------------------------------------------------------------------------
# Rotation speeds (degrees per second; negative = clockwise)
# ---------------------------------------------------------------------------

_OUTER_ROT_SPEED = -12.0
_INNER_ROT_SPEED = 16.0

# ---------------------------------------------------------------------------
# Geometry — preserved exactly from the approved design
# ---------------------------------------------------------------------------
# With main.py sizing this widget at 1.30× the orb, the orb boundary sits
# at ~0.769 of the ring's half-size. Both ring radii are above that, so no
# arc intersects the orb.

_OUTER_RADIUS_FRAC = 0.98
_INNER_RADIUS_FRAC = 0.86

_ARC_SPAN_DEG = 62.0
_ARC_SPAN_RAD = math.radians(_ARC_SPAN_DEG)

_OUTER_OFFSET_RAD = 0.0
_INNER_OFFSET_RAD = math.radians(45.0)

_ARC_POINTS = max(8, int(_ARC_SPAN_RAD * 22.0) + 1)

_GLOW_RATIO = 0.28
_DOT_SIZE = 7.0


# ---------------------------------------------------------------------------
# State palette (unchanged)
# ---------------------------------------------------------------------------

_STATES: dict[str, dict] = {
    "idle": {
        "colors": {
            "outer_a": (0.10, 0.70, 1.00),
            "outer_b": (0.22, 0.48, 1.00),
            "inner_a": (0.32, 0.42, 1.00),
            "inner_b": (0.55, 0.35, 0.95),
        },
        "glow": 1.00, "pulse": 0.30, "freq": 0.55,
    },
    "listening": {
        "colors": {
            "outer_a": (0.15, 0.95, 1.00),
            "outer_b": (0.28, 0.62, 1.00),
            "inner_a": (0.40, 0.55, 1.00),
            "inner_b": (0.60, 0.42, 1.00),
        },
        "glow": 1.20, "pulse": 0.34, "freq": 0.80,
    },
    "thinking": {
        "colors": {
            "outer_a": (0.35, 0.50, 1.00),
            "outer_b": (0.55, 0.35, 1.00),
            "inner_a": (0.62, 0.32, 1.00),
            "inner_b": (0.78, 0.38, 1.00),
        },
        "glow": 1.12, "pulse": 0.36, "freq": 0.95,
    },
    "speaking": {
        "colors": {
            "outer_a": (0.12, 0.90, 1.00),
            "outer_b": (0.30, 0.72, 1.00),
            "inner_a": (0.40, 0.58, 1.00),
            "inner_b": (0.58, 0.48, 1.00),
        },
        "glow": 1.18, "pulse": 0.42, "freq": 1.30,
    },
    "processing": {
        "colors": {
            "outer_a": (0.15, 0.85, 1.00),
            "outer_b": (0.30, 0.58, 1.00),
            "inner_a": (0.42, 0.50, 1.00),
            "inner_b": (0.65, 0.45, 1.00),
        },
        "glow": 1.10, "pulse": 0.32, "freq": 1.15,
    },
    "error": {
        "colors": {
            "outer_a": (1.00, 0.28, 0.15),
            "outer_b": (1.00, 0.45, 0.10),
            "inner_a": (1.00, 0.55, 0.15),
            "inner_b": (1.00, 0.68, 0.25),
        },
        "glow": 1.20, "pulse": 0.44, "freq": 1.70,
    },
}


# ---------------------------------------------------------------------------
# Widget
# ---------------------------------------------------------------------------

class OrbRing(Widget):
    """Two concentric tracks, four arcs each, with a full formation sequence."""

    state = StringProperty("idle")

    # -- construction -----------------------------------------------------

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (320.0, 320.0))
        super().__init__(**kwargs)

        # Lifecycle
        self._disposed = False
        self._wants_running = True
        self._event = None
        self._center_cache = None

        # Animation phase state machine
        self._phase = "idle"           # "idle" | "forming" | "active" | "fading"
        self._formation_elapsed = 0.0
        self._fade_t = 0.0             # 1 → 0 while fading

        # Rotation state
        self._outer_angle = 0.0        # degrees
        self._inner_angle = 0.0        # degrees
        self._outer_speed = 0.0        # degrees per second (current)
        self._inner_speed = 0.0
        self._target_outer_speed = 0.0
        self._target_inner_speed = 0.0

        # Colors / glow / pulse (eased toward *_target)
        self._time = 0.0
        base = _STATES.get(self.state, _STATES["idle"])
        self._glow_mul = base["glow"]
        self._pulse_amp = base["pulse"]
        self._pulse_freq = base["freq"]
        self._target_glow = base["glow"]
        self._target_pulse = base["pulse"]
        self._target_freq = base["freq"]
        self._current_colors = {k: list(v) for k, v in base["colors"].items()}
        self._target_colors = dict(base["colors"])

        # Canvas
        self._arcs: list[dict] = []
        self._dots: list[dict] = []
        self._outer_rotate = None
        self._inner_rotate = None
        self._build_instructions()

        self.bind(pos=self._on_geometry, size=self._on_geometry)
        self._on_geometry()

    # -- canvas construction ----------------------------------------------

    def _build_instructions(self) -> None:
        """Create all Canvas instructions once."""
        self._outer_rotate = self._build_track(
            _OUTER_RADIUS_FRAC, _OUTER_OFFSET_RAD, 6.0, 1.6,
            "outer_a", "outer_b",
        )
        self._inner_rotate = self._build_track(
            _INNER_RADIUS_FRAC, _INNER_OFFSET_RAD, 4.5, 1.3,
            "inner_a", "inner_b",
        )

        # Dots drawn after both tracks (outside rotation transforms) so
        # their positions stay predictable during formation.
        canvas = self.canvas
        for _ in range(len(self._arcs)):
            c = Color(0.0, 0.0, 0.0, 0.0)
            e = Ellipse(pos=(0.0, 0.0), size=(0.0, 0.0))
            canvas.add(c)
            canvas.add(e)
            self._dots.append({"color": c, "ellipse": e})

    def _build_track(self, radius_frac, offset_rad, glow_width, core_width,
                     slot_a, slot_b):
        """Create one track (PushMatrix / Rotate / 4× [Color+Line]×2 / Pop)."""
        canvas = self.canvas
        canvas.add(PushMatrix())
        rotate = Rotate(angle=0.0, origin=(0.0, 0.0))
        canvas.add(rotate)

        for i in range(4):
            start_rad = offset_rad + i * (math.pi / 2.0)

            c_glow = Color(0.0, 0.0, 0.0, 0.0)
            l_glow = Line(
                points=[], width=glow_width,
                cap="round", joint="round", close=False,
            )
            c_core = Color(0.0, 0.0, 0.0, 0.0)
            l_core = Line(
                points=[], width=core_width,
                cap="round", joint="round", close=False,
            )
            canvas.add(c_glow)
            canvas.add(l_glow)
            canvas.add(c_core)
            canvas.add(l_core)

            self._arcs.append({
                "radius_frac": radius_frac,
                "start_rad": start_rad,
                "phase": start_rad,
                "color_slot": slot_a if i % 2 == 0 else slot_b,
                "c_glow": c_glow, "l_glow": l_glow,
                "c_core": c_core, "l_core": l_core,
            })

        canvas.add(PopMatrix())
        return rotate

    # -- public API -------------------------------------------------------

    def set_state(self, state: str) -> None:
        """Switch visual behaviour. Unknown values fall back to ``idle``."""
        if self._disposed:
            return
        if state not in _STATES:
            state = "idle"
        if state == self.state:
            return
        self.state = state            # triggers on_state → retargets colors
        self._on_state_transition(state)

    def start_animation(self) -> None:
        if self._disposed:
            return
        self._wants_running = True
        self._ensure_clock()

    def stop_animation(self) -> None:
        self._wants_running = False
        self._cancel_clock()

    def dispose(self) -> None:
        if self._disposed:
            return
        self._disposed = True
        self._wants_running = False
        self._cancel_clock()
        try:
            self.unbind(pos=self._on_geometry, size=self._on_geometry)
        except Exception:
            pass
        self._arcs = []
        self._dots = []
        self.canvas.clear()

    # -- state application ------------------------------------------------

    def on_state(self, _instance, value: str) -> None:
        spec = _STATES.get(value) or _STATES["idle"]
        self._target_glow = spec["glow"]
        self._target_pulse = spec["pulse"]
        self._target_freq = spec["freq"]
        self._target_colors = dict(spec["colors"])

    def _on_state_transition(self, new_state: str) -> None:
        """Drive the phase machine after a state change."""
        is_idle = (new_state == "idle")

        if is_idle:
            # → idle: begin fade-out from any active phase
            if self._phase != "idle":
                self._phase = "fading"
                self._fade_t = 1.0
                self._target_outer_speed = 0.0
                self._target_inner_speed = 0.0
                self._hide_dots()
        else:
            # → active state: only start formation if not already running
            if self._phase in ("idle", "fading"):
                self._phase = "forming"
                self._formation_elapsed = 0.0
                self._outer_angle = 0.0
                self._inner_angle = 0.0
                self._outer_speed = 0.0
                self._inner_speed = 0.0
                self._outer_rotate.angle = 0.0
                self._inner_rotate.angle = 0.0
                self._hide_dots()
                # Don't render arcs now — first forming update will
            # else: already forming or active → continue, colors ease

    # -- lifecycle --------------------------------------------------------

    def on_parent(self, _instance, parent) -> None:
        if parent is None:
            self._cancel_clock()
        elif self._wants_running and not self._disposed:
            self._ensure_clock()

    def _ensure_clock(self) -> None:
        if self._disposed or self._event is not None:
            return
        if self.parent is None:
            return
        self._event = Clock.schedule_interval(self._update, _FRAME_INTERVAL)

    def _cancel_clock(self) -> None:
        event = self._event
        if event is not None:
            self._event = None
            event.cancel()

    # -- geometry ---------------------------------------------------------

    def _on_geometry(self, *_args) -> None:
        """Recompute static arc points and rotation origins; re-arm clock."""
        if self._disposed:
            return

        half = min(self.width, self.height) * 0.5
        cx = self.x + self.width * 0.5
        cy = self.y + self.height * 0.5
        self._center_cache = (cx, cy)

        if half >= 2.0:
            self._outer_rotate.origin = (cx, cy)
            self._inner_rotate.origin = (cx, cy)

            if self._phase == "forming":
                arc_progress, dot_alpha = self._formation_progress()
                self._render_arcs(arc_progress)
                self._render_dots(arc_progress, dot_alpha)
            elif self._phase in ("active", "fading"):
                self._render_arcs(1.0)
            # idle: nothing visible, no need to render

            self.canvas.ask_update()

        # Defensive clock hook
        if (
            self._wants_running
            and not self._disposed
            and self._event is None
            and self.parent is not None
        ):
            self._ensure_clock()

    def _formation_progress(self):
        """Return (arc_progress, dot_alpha) at current formation time."""
        t = self._formation_elapsed
        if t < _DOT_APPEAR_DUR:
            return 0.0, t / _DOT_APPEAR_DUR
        elif t < _DOT_APPEAR_DUR + _ARC_DRAW_DUR:
            raw = (t - _DOT_APPEAR_DUR) / _ARC_DRAW_DUR
            return 1.0 - (1.0 - raw) ** 3, 1.0
        else:
            raw = (t - _DOT_APPEAR_DUR - _ARC_DRAW_DUR) / _SETTLE_DUR
            return 1.0, max(0.0, 1.0 - raw)

    # -- per-frame update -------------------------------------------------

    def _update(self, dt: float) -> bool:
        if self._disposed:
            self._event = None
            return False
        if dt <= 0.0:
            return True
        if dt > _MAX_DT:
            dt = _MAX_DT

        self._time += dt

        # Smooth state parameter easing
        k = 1.0 - math.exp(-dt * _EASE_RATE)
        self._glow_mul += (self._target_glow - self._glow_mul) * k
        self._pulse_amp += (self._target_pulse - self._pulse_amp) * k
        self._pulse_freq += (self._target_freq - self._pulse_freq) * k

        for slot, cur in self._current_colors.items():
            tgt = self._target_colors.get(slot)
            if tgt is None:
                continue
            cur[0] += (tgt[0] - cur[0]) * k
            cur[1] += (tgt[1] - cur[1]) * k
            cur[2] += (tgt[2] - cur[2]) * k

        # Phase-specific update
        if self._phase == "forming":
            self._update_forming(dt)
        elif self._phase == "active":
            self._update_active(dt)
        elif self._phase == "fading":
            self._update_fading(dt)
        # idle: nothing to update

        self.canvas.ask_update()
        return True

    def _update_forming(self, dt: float) -> None:
        self._formation_elapsed += dt

        if self._formation_elapsed >= _TOTAL_FORM_TIME:
            self._formation_elapsed = _TOTAL_FORM_TIME
            # Settle: full arcs, dots gone
            self._render_arcs(1.0)
            self._hide_dots()
            self._update_alpha_breathing(fade_mult=1.0)
            # Begin rotation
            self._phase = "active"
            self._outer_speed = 0.0
            self._inner_speed = 0.0
            self._target_outer_speed = _OUTER_ROT_SPEED
            self._target_inner_speed = _INNER_ROT_SPEED
            return

        arc_progress, dot_alpha = self._formation_progress()
        self._render_arcs(arc_progress)
        self._render_dots(arc_progress, dot_alpha)
        self._update_alpha_breathing(fade_mult=1.0)

    def _update_active(self, dt: float) -> None:
        # Ease speeds toward targets
        k = 1.0 - math.exp(-dt * _ROT_EASE_RATE)
        self._outer_speed += (self._target_outer_speed - self._outer_speed) * k
        self._inner_speed += (self._target_inner_speed - self._inner_speed) * k

        # Advance angles (degrees)
        self._outer_angle += self._outer_speed * dt
        self._inner_angle += self._inner_speed * dt

        # Apply via Rotate instructions — arcs' points stay at rest
        self._outer_rotate.angle = self._outer_angle
        self._inner_rotate.angle = self._inner_angle

        self._update_alpha_breathing(fade_mult=1.0)

    def _update_fading(self, dt: float) -> None:
        self._fade_t -= dt / _FADE_OUT_DUR

        if self._fade_t <= 0.0:
            self._fade_t = 0.0
            self._phase = "idle"
            # Reset rotation
            self._outer_angle = 0.0
            self._inner_angle = 0.0
            self._outer_speed = 0.0
            self._inner_speed = 0.0
            self._outer_rotate.angle = 0.0
            self._inner_rotate.angle = 0.0
            # Hide everything
            self._hide_alpha()
            return

        # Decelerate rotation
        k = 1.0 - math.exp(-dt * _ROT_EASE_RATE)
        self._outer_speed += (0.0 - self._outer_speed) * k
        self._inner_speed += (0.0 - self._inner_speed) * k
        self._outer_angle += self._outer_speed * dt
        self._inner_angle += self._inner_speed * dt
        self._outer_rotate.angle = self._outer_angle
        self._inner_rotate.angle = self._inner_angle

        # Fade arc alpha
        self._update_alpha_breathing(fade_mult=self._fade_t)

    # -- rendering --------------------------------------------------------

    def _render_arcs(self, progress: float) -> None:
        """Set every arc's Line.points from start_rad to start_rad + span*p."""
        half = min(self.width, self.height) * 0.5
        if half < 2.0:
            return
        cx = self.x + self.width * 0.5
        cy = self.y + self.height * 0.5

        cos = math.cos
        sin = math.sin
        denom = _ARC_POINTS - 1

        for arc in self._arcs:
            if progress <= 0.0:
                arc["l_core"].points = []
                arc["l_glow"].points = []
                continue

            r = arc["radius_frac"] * half
            start = arc["start_rad"]
            span = _ARC_SPAN_RAD * progress

            points = []
            add = points.append
            for i in range(_ARC_POINTS):
                ang = start + span * i / denom
                add(cx + r * cos(ang))
                add(cy + r * sin(ang))

            arc["l_core"].points = points
            arc["l_glow"].points = points

    def _render_dots(self, progress: float, dot_alpha: float) -> None:
        """Place each dot at its arc's leading edge with the given alpha."""
        half = min(self.width, self.height) * 0.5
        if half < 2.0:
            return
        cx = self.x + self.width * 0.5
        cy = self.y + self.height * 0.5

        cos = math.cos
        sin = math.sin
        half_size = _DOT_SIZE * 0.5

        for i, arc in enumerate(self._arcs):
            r = arc["radius_frac"] * half
            lead_ang = arc["start_rad"] + _ARC_SPAN_RAD * progress
            x = cx + r * cos(lead_ang)
            y = cy + r * sin(lead_ang)

            dot = self._dots[i]
            dot["ellipse"].pos = (x - half_size, y - half_size)
            dot["ellipse"].size = (_DOT_SIZE, _DOT_SIZE)

            r_col, g_col, b_col = self._current_colors[arc["color_slot"]]
            dot["color"].rgba = (r_col, g_col, b_col, dot_alpha)

    def _update_alpha_breathing(self, fade_mult: float) -> None:
        pulse_amp = self._pulse_amp
        omega = _TAU * self._pulse_freq
        glow_mul = self._glow_mul
        sin = math.sin
        t = self._time
        colors = self._current_colors

        for arc in self._arcs:
            r, g, b = colors[arc["color_slot"]]
            breath = 1.0 + pulse_amp * sin(t * omega + arc["phase"])
            a_core = 0.92 * breath * glow_mul * fade_mult
            if a_core > 1.0:
                a_core = 1.0
            elif a_core < 0.0:
                a_core = 0.0

            arc["c_core"].rgba = (r, g, b, a_core)
            arc["c_glow"].rgba = (r, g, b, a_core * _GLOW_RATIO)

    def _hide_alpha(self) -> None:
        for arc in self._arcs:
            c_core = arc["c_core"].rgba
            c_glow = arc["c_glow"].rgba
            arc["c_core"].rgba = (c_core[0], c_core[1], c_core[2], 0.0)
            arc["c_glow"].rgba = (c_glow[0], c_glow[1], c_glow[2], 0.0)
        self._hide_dots()

    def _hide_dots(self) -> None:
        for dot in self._dots:
            c = dot["color"].rgba
            dot["color"].rgba = (c[0], c[1], c[2], 0.0)