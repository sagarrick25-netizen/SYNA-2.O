"""ui/particles.py — SYNA 2.0 floating particle atmosphere.

Subtle holographic particle field: small glowing dots that drift around the
AI orb, creating a digital-energy atmosphere without dominating the scene.

Rendering is intentionally lightweight:
    * two layered Ellipse instructions per particle (core + halo),
      giving the impression of a soft glow without any shader,
    * all Canvas instructions are created once and only their properties
      are mutated each frame,
    * an "edge fade" makes wrapping invisible and adds a soft vignette.

Pure Kivy. No images, no shaders, no numpy, no external assets.
Compatible with Python 3.13 + Kivy 2.3.1 (Android / Pydroid 3).
"""

from __future__ import annotations

import math
import random

from kivy.clock import Clock
from kivy.graphics import Color, Ellipse
from kivy.uix.widget import Widget

__all__ = ("ParticleSystem",)

# ---------------------------------------------------------------------------
# Tuning
# ---------------------------------------------------------------------------

_TAU = math.tau
_FRAME_INTERVAL = 1.0 / 30.0      # ~30 FPS target on Android
_MAX_DT = 0.05                    # clamp after stalls / app resume

# (blue, cyan, light-blue, purple) — matches the OrbRing palette
_PALETTE = (
    (0.25, 0.75, 1.00),
    (0.10, 0.90, 0.95),
    (0.30, 0.60, 1.00),
    (0.60, 0.40, 1.00),
)


# ---------------------------------------------------------------------------
# Widget
# ---------------------------------------------------------------------------

class ParticleSystem(Widget):
    """Transparent particle layer for the SYNA background.

    Typical usage::

        particles = ParticleSystem(count=45)
        root.add_widget(particles)

    The widget is fully transparent; the background handled by
    ``ui.background`` remains visible underneath.
    """

    # -- construction -----------------------------------------------------

    def __init__(self, count: int = 45, **kwargs):
        kwargs.setdefault("size_hint", (1, 1))
        super().__init__(**kwargs)

        # lifecycle
        self._disposed = False
        self._wants_running = True
        self._event = None

        # animation state
        self._elapsed = 0.0
        self._intensity = 1.0
        self._intensity_target = 1.0
        self._initialized = False
        self._last_size = (0.0, 0.0)

        # particle data + canvas references
        self._count = max(0, int(count))
        self._particles: list[dict] = []

        self._build_instructions()
        self.bind(size=self._on_size, parent=self._on_parent_changed)
        # Initialise immediately if a size was passed to __init__.
        self._on_size()

    def _build_instructions(self) -> None:
        """Create every Canvas instruction exactly once."""
        canvas = self.canvas
        for _ in range(self._count):
            halo_color = Color(0.0, 0.0, 0.0, 0.0)
            halo_ellipse = Ellipse(pos=(0.0, 0.0), size=(0.0, 0.0))
            core_color = Color(0.0, 0.0, 0.0, 0.0)
            core_ellipse = Ellipse(pos=(0.0, 0.0), size=(0.0, 0.0))
            canvas.add(halo_color)
            canvas.add(halo_ellipse)
            canvas.add(core_color)
            canvas.add(core_ellipse)

            self._particles.append({
                # motion
                "x": 0.0, "y": 0.0,
                "vx": 0.0, "vy": 0.0,
                # appearance
                "size": 0.0,
                "base_alpha": 0.0,
                "twinkle_speed": 0.0,
                "twinkle_phase": 0.0,
                "color": (1.0, 1.0, 1.0),
                # precomputed edge-fade distance (px)
                "fade_margin": 20.0,
                # canvas refs
                "halo_color": halo_color,
                "halo_ellipse": halo_ellipse,
                "core_color": core_color,
                "core_ellipse": core_ellipse,
            })

    def _init_particles(self) -> None:
        """Randomise particle parameters for the current widget size."""
        w, h = self.width, self.height
        rnd = random.random

        for p in self._particles:
            p["x"] = random.uniform(0.0, w)
            p["y"] = random.uniform(0.0, h)

            angle = random.uniform(0.0, _TAU)
            speed = random.uniform(4.0, 14.0)
            p["vx"] = math.cos(angle) * speed
            # horizontal bias -> calmer, more elegant drift
            p["vy"] = math.sin(angle) * speed * 0.55

            p["size"] = random.uniform(2.0, 5.5)
            p["base_alpha"] = random.uniform(0.45, 0.90)
            p["twinkle_speed"] = random.uniform(0.30, 1.20)
            p["twinkle_phase"] = random.uniform(0.0, _TAU)
            p["fade_margin"] = max(
                10.0, math.hypot(p["vx"], p["vy"]) * 1.5
            )

            r = rnd()
            if r < 0.40:
                p["color"] = _PALETTE[0]      # blue
            elif r < 0.75:
                p["color"] = _PALETTE[1]      # cyan
            elif r < 0.90:
                p["color"] = _PALETTE[2]      # light blue
            else:
                p["color"] = _PALETTE[3]      # purple

        self._initialized = True
        self._intensity = self._intensity_target

    # -- geometry ---------------------------------------------------------

    def _on_size(self, *_args) -> None:
        if self._disposed:
            return
        w, h = self.width, self.height
        if w < 1 or h < 1:
            return

        new_size = (w, h)
        if new_size == self._last_size:
            return

        lw, lh = self._last_size
        if not self._initialized or lw < 1 or lh < 1:
            self._init_particles()
        else:
            sx = w / lw
            sy = h / lh
            for p in self._particles:
                p["x"] *= sx
                p["y"] *= sy

        self._last_size = new_size
        self._paint()

    # -- public API -------------------------------------------------------

    def set_intensity(self, value: float) -> None:
        """Adjust overall brightness (0.0 – 1.5) without rebuilding canvas."""
        if self._disposed:
            return
        self._intensity_target = max(0.0, min(1.5, float(value)))

    def start_animation(self) -> None:
        """Resume animation (no-op after ``dispose()``)."""
        if self._disposed:
            return
        self._wants_running = True
        if self.parent is not None:
            self._ensure_clock()

    def stop_animation(self) -> None:
        """Pause animation; call :meth:`start_animation` to resume."""
        self._wants_running = False
        self._cancel_clock()

    def dispose(self) -> None:
        """Permanently tear the widget down."""
        if self._disposed:
            return
        self._disposed = True
        self._wants_running = False
        self._cancel_clock()
        self.unbind(size=self._on_size, parent=self._on_parent_changed)
        self._particles = []
        self.canvas.clear()

    # -- lifecycle --------------------------------------------------------

    def _on_parent_changed(self, _inst, parent) -> None:
        if self._disposed:
            return
        if parent is None:
            self._cancel_clock()
        elif self._wants_running:
            self._ensure_clock()

    def _ensure_clock(self) -> None:
        if self._disposed or self._event is not None:
            return
        self._event = Clock.schedule_interval(self._update, _FRAME_INTERVAL)

    def _cancel_clock(self) -> None:
        event = self._event
        if event is not None:
            self._event = None
            event.cancel()

    # -- per-frame update -------------------------------------------------

    def _update(self, dt: float) -> bool:
        if self._disposed:
            self._event = None
            return False
        if dt <= 0.0:
            return True
        if dt > _MAX_DT:
            dt = _MAX_DT

        # Smooth intensity transitions (state changes never snap)
        k = 1.0 - math.exp(-dt * 6.0)
        self._intensity += (self._intensity_target - self._intensity) * k
        self._elapsed += dt

        if not self._initialized or self.width < 1 or self.height < 1:
            return True

        w, h = self.width, self.height
        for p in self._particles:
            x = p["x"] + p["vx"] * dt
            y = p["y"] + p["vy"] * dt
            if x < 0.0:
                x += w
            elif x >= w:
                x -= w
            if y < 0.0:
                y += h
            elif y >= h:
                y -= h
            p["x"] = x
            p["y"] = y

        self._paint()
        return True

    # -- rendering --------------------------------------------------------

    def _paint(self) -> None:
        w, h = self.width, self.height
        t = self._elapsed
        intensity = self._intensity
        sin = math.sin
        tau = _TAU

        for p in self._particles:
            x = p["x"]
            y = p["y"]
            margin = p["fade_margin"]

            # Edge fade — hides wrapping AND acts as a soft vignette.
            dx = x if x < w - x else w - x
            dy = y if y < h - y else h - y
            edge = dx if dx < dy else dy
            if edge < margin:
                edge_fade = edge / margin if edge > 0.0 else 0.0
            else:
                edge_fade = 1.0

            # Per-particle twinkle — never synchronised.
            tw = 0.65 + 0.35 * sin(
                t * p["twinkle_speed"] * tau + p["twinkle_phase"]
            )

            alpha = p["base_alpha"] * tw * edge_fade * intensity
            if alpha < 0.0:
                alpha = 0.0
            elif alpha > 1.0:
                alpha = 1.0

            r, g, b = p["color"]
            core_size = p["size"]
            half_core = core_size * 0.5
            p["core_color"].rgba = (r, g, b, alpha)
            p["core_ellipse"].pos = (x - half_core, y - half_core)
            p["core_ellipse"].size = (core_size, core_size)

            halo_size = core_size * 2.8
            half_halo = halo_size * 0.5
            p["halo_color"].rgba = (r, g, b, alpha * 0.30)
            p["halo_ellipse"].pos = (x - half_halo, y - half_halo)
            p["halo_ellipse"].size = (halo_size, halo_size)

        self.canvas.ask_update()