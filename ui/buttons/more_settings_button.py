"""SYNA 2.0 — More Settings button (top-right holographic control).

A minimal two-line neon control rendered with pure Kivy Canvas
primitives (no KivyMD dependency).

Visual model
------------
* Top line  : cyan  (#25DFFF), longer  — 30 dp wide.
* Bottom line: violet (#966BFF), shorter — 22 dp wide.
* Each line has a translucent glow layer and a crisp core layer.
* Gentle 4.2 s breathing pulse, π phase offset between the two lines.
* Transparent widget background; only the two strokes are visible.

Canvas coordinate model
-----------------------
Kivy renders widget canvas instructions in *parent/window* coordinates
by default. So that the two lines can be authored in **widget-local**
coordinates — ``(0, 0)`` at the widget's bottom-left, ``(w, h)`` at its
top-right — the canvas is wrapped in::

    PushMatrix()
    Translate(self.x, self.y)
    <lines drawn in local coords>
    PopMatrix()

The Translate instruction is updated whenever ``pos`` changes, so the
lines track the widget correctly under ``FloatLayout``'s ``pos_hint``
driven placement and on screen rotation.

Positioning
-----------
The widget defaults to ``pos_hint={"right": 0.96, "top": 0.93}`` which
on a typical phone gives ~16 dp margin from the right edge and
~48–56 dp from the top — clearing status bars and most display cutouts.
``FloatLayout`` handles resizing automatically via ``pos_hint``.

Lifecycle
---------
* One Clock event per widget (guarded by ``_event``).
* Started on ``on_parent``, cancelled on detach.
* ``dispose()`` permanently cancels the event and unbinds geometry
  handlers; idempotent and safe to call repeatedly.
"""

from __future__ import annotations

import logging
import math

from kivy.clock import Clock
from kivy.graphics import Color, Line, PopMatrix, PushMatrix, Translate
from kivy.metrics import dp
from kivy.uix.widget import Widget

__all__ = ("MoreSettingsButton",)

log = logging.getLogger(__name__)


# ---- Palette ------------------------------------------------------------

# #25DFFF — cyan / electric blue
_CYAN_RGB = (0x25 / 255.0, 0xDF / 255.0, 0xFF / 255.0)
# #966BFF — violet / purple
_VIOLET_RGB = (0x96 / 255.0, 0x6B / 255.0, 0xFF / 255.0)


# ---- Geometry -----------------------------------------------------------

# Icon widths / offsets (all in dp).
_CYAN_HALF_LEN_DP = 15.0         # full width 30 dp
_VIOLET_HALF_LEN_DP = 11.0       # full width 22 dp
_LINE_VERTICAL_OFFSET_DP = 4.5   # ± from widget vertical centre
_CORE_WIDTH_DP = 1.6
_GLOW_WIDTH_DP = 4.2


# ---- Animation ----------------------------------------------------------

_FPS = 30
_MAX_DT = 0.1
# Angular frequency: sin(t · ω) with ω = 1.5 rad/s → period ≈ 4.19 s.
_PULSE_OMEGA = 1.5

_CORE_ALPHA_BASE = 0.92
_CORE_ALPHA_AMP = 0.06
_GLOW_ALPHA_BASE = 0.15
_GLOW_ALPHA_AMP = 0.10

_PRESS_CORE_ALPHA = 1.0
_PRESS_GLOW_ALPHA = 0.42


# -------------------------------------------------------------------------
# Widget
# -------------------------------------------------------------------------

class MoreSettingsButton(Widget):
    """Two-line holographic More Settings control at the top-right corner."""

    def __init__(self, on_more_settings=None, **kwargs):
        # 56 dp touch target — comfortably above the 48 dp Android minimum.
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(56), dp(56)))
        # ~4 % from the right, ~7 % from the top on typical phones.
        kwargs.setdefault("pos_hint", {"right": 0.96, "top": 1.01})
        super().__init__(**kwargs)

        self._callback = on_more_settings
        self._disposed = False
        self._pressed = False
        self._time = 0.0
        self._event = None

        # ------------------------------------------------------------------
        # Attach all Canvas instructions to self.canvas, and wrap them in
        # PushMatrix / Translate / PopMatrix so local coordinates work.
        # ------------------------------------------------------------------
        with self.canvas:
            PushMatrix()
            self._translate = Translate(self.x, self.y)

            # ---- Cyan line (top, longer) -------------------------------
            self._cyan_glow_color = Color(*_CYAN_RGB, _GLOW_ALPHA_BASE)
            self._cyan_glow_line = Line(
                points=[], width=dp(_GLOW_WIDTH_DP), cap="round",
            )
            self._cyan_core_color = Color(*_CYAN_RGB, _CORE_ALPHA_BASE)
            self._cyan_core_line = Line(
                points=[], width=dp(_CORE_WIDTH_DP), cap="round",
            )

            # ---- Violet line (bottom, shorter) -------------------------
            self._violet_glow_color = Color(*_VIOLET_RGB, _GLOW_ALPHA_BASE)
            self._violet_glow_line = Line(
                points=[], width=dp(_GLOW_WIDTH_DP), cap="round",
            )
            self._violet_core_color = Color(*_VIOLET_RGB, _CORE_ALPHA_BASE)
            self._violet_core_line = Line(
                points=[], width=dp(_CORE_WIDTH_DP), cap="round",
            )

            PopMatrix()

        # ---- Geometry and lifecycle ------------------------------------
        self.bind(pos=self._update_geometry, size=self._update_geometry)
        self._update_geometry()

    # ------------------------------------------------------------------
    # Geometry
    # ------------------------------------------------------------------

    def _update_geometry(self, *_args) -> None:
        """Rebuild the four lines when the widget moves or resizes.

        The canvas is wrapped in PushMatrix / Translate / PopMatrix, so
        the ``points`` values here are in **widget-local** coordinates:
        (0, 0) is the widget's bottom-left; (w, h) is its top-right.
        The Translate instruction is kept in sync with ``self.pos``.
        """
        if self._disposed:
            return

        # Sync the translate matrix — this positions the local-coord
        # graphics at the widget's actual screen location.
        self._translate.xy = (self.x, self.y)

        w, h = self.width, self.height
        if w <= 0 or h <= 0:
            return

        # Local coordinates.
        cx = w * 0.5
        cy = h * 0.5

        # Cyan — longer, above centre.
        cyan_y = cy + dp(_LINE_VERTICAL_OFFSET_DP)
        cyan_half = dp(_CYAN_HALF_LEN_DP)
        cyan_pts = [
            cx - cyan_half, cyan_y,
            cx + cyan_half, cyan_y,
        ]
        self._cyan_glow_line.points = cyan_pts
        self._cyan_core_line.points = cyan_pts

        # Violet — shorter, below centre.
        violet_y = cy - dp(_LINE_VERTICAL_OFFSET_DP)
        violet_half = dp(_VIOLET_HALF_LEN_DP)
        violet_pts = [
            cx - violet_half, violet_y,
            cx + violet_half, violet_y,
        ]
        self._violet_glow_line.points = violet_pts
        self._violet_core_line.points = violet_pts

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def on_parent(self, _inst, parent) -> None:
        if parent is None:
            self._cancel_clock()
        elif not self._disposed:
            self._ensure_clock()

    def _ensure_clock(self) -> None:
        if self._disposed or self._event is not None:
            return
        if self.parent is None:
            return
        self._event = Clock.schedule_interval(
            self._animate, 1.0 / _FPS,
        )

    def _cancel_clock(self) -> None:
        event = self._event
        if event is not None:
            self._event = None
            event.cancel()

    # ------------------------------------------------------------------
    # Animation
    # ------------------------------------------------------------------

    def _animate(self, dt: float) -> bool:
        if self._disposed or self.parent is None:
            self._event = None
            return False
        if dt <= 0.0:
            return True
        if dt > _MAX_DT:
            dt = _MAX_DT

        self._time += dt

        # Do not fight press feedback while the finger is down.
        if not self._pressed:
            phase = self._time * _PULSE_OMEGA
            cyan_pulse = 0.5 + 0.5 * math.sin(phase)
            violet_pulse = 0.5 + 0.5 * math.sin(phase + math.pi)

            self._cyan_core_color.a = (
                _CORE_ALPHA_BASE
                + _CORE_ALPHA_AMP * (cyan_pulse - 0.5) * 2.0
            )
            self._violet_core_color.a = (
                _CORE_ALPHA_BASE
                + _CORE_ALPHA_AMP * (violet_pulse - 0.5) * 2.0
            )
            self._cyan_glow_color.a = (
                _GLOW_ALPHA_BASE
                + _GLOW_ALPHA_AMP * (cyan_pulse - 0.5) * 2.0
            )
            self._violet_glow_color.a = (
                _GLOW_ALPHA_BASE
                + _GLOW_ALPHA_AMP * (violet_pulse - 0.5) * 2.0
            )
        return True

    # ------------------------------------------------------------------
    # Touch handling
    # ------------------------------------------------------------------

    def on_touch_down(self, touch):
        if self._disposed or not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)

        self._pressed = True
        self._cyan_core_color.a = _PRESS_CORE_ALPHA
        self._violet_core_color.a = _PRESS_CORE_ALPHA
        self._cyan_glow_color.a = _PRESS_GLOW_ALPHA
        self._violet_glow_color.a = _PRESS_GLOW_ALPHA
        return True

    def on_touch_up(self, touch):
        if not self._pressed:
            return super().on_touch_up(touch)

        self._pressed = False
        # Restore baseline; the animation loop will re-modulate from here.
        self._cyan_core_color.a = _CORE_ALPHA_BASE
        self._violet_core_color.a = _CORE_ALPHA_BASE
        self._cyan_glow_color.a = _GLOW_ALPHA_BASE
        self._violet_glow_color.a = _GLOW_ALPHA_BASE

        if self.collide_point(*touch.pos):
            if self._callback is not None:
                try:
                    self._callback()
                except Exception:
                    log.exception("MoreSettingsButton callback failed")
            return True
        return super().on_touch_up(touch)

    # ------------------------------------------------------------------
    # Disposal
    # ------------------------------------------------------------------

    def dispose(self) -> None:
        """Permanently stop the animation. Idempotent and safe to call."""
        if self._disposed:
            return
        self._disposed = True
        self._cancel_clock()
        try:
            self.unbind(
                pos=self._update_geometry,
                size=self._update_geometry,
            )
        except Exception:
            pass