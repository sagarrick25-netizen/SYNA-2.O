
"""SYNA 2.0 — Dock Design A: Visible Cyan-Blue Gradient Glow.

Paint order:
    1. Dark navy curved fill
    2-7. Existing six bloom layers
    8. Smooth cyan-blue gradient using native Triangle instructions
    9. Existing cyan glow and curved boundary

Five navigation buttons remain foreground child widgets.
"""

import math
import logging

from kivy.core.window import Window
from kivy.graphics import Color, Line, Mesh, Triangle
from kivy.metrics import dp
from kivy.properties import BooleanProperty
from kivy.uix.widget import Widget

from ui.buttons.chat_button import ChatButton
from ui.buttons.voice_button import VoiceButton
from ui.buttons.live_button import LiveButton
from ui.buttons.history_button import HistoryButton
from ui.buttons.settings_button import SettingsButton

__all__ = ("Dock",)


_CYAN = (0.15, 0.85, 1.0)
_BORDER_CYAN = (0.30, 0.90, 1.0)
_SURFACE_DARK = (0.03, 0.06, 0.14)


# -------------------------------------------------------------------------
# DESIGN A — STRONG CYAN-BLUE GRADIENT
# -------------------------------------------------------------------------

_GRADIENT_ROW_COUNT = 20
_GRADIENT_SEGMENT_COUNT = 16

_GRADIENT_GLOW_CENTER = 0.30
_GRADIENT_GLOW_WIDTH = 0.38
_GRADIENT_MAX_ALPHA = 0.58


# -------------------------------------------------------------------------
# EXISTING DOCK CONFIGURATION
# -------------------------------------------------------------------------

_CURVE_STEPS = 40

_BLOOM_LAYERS = (
    (0.10, 0.00, (0.05, 0.15, 0.35)),
    (0.10, 0.00, (0.06, 0.20, 0.42)),
    (0.08, 0.00, (0.07, 0.24, 0.50)),
    (0.10, 0.25, (0.10, 0.35, 0.65)),
    (0.12, 0.35, (0.13, 0.45, 0.80)),
    (0.15, 0.45, (0.20, 0.65, 1.00)),
)

_BASE_Y_DP = 12
_BASE_Y_BUMP_DP = 15

# Raise the complete five-button row slightly towards the Dock boundary.
_BUTTON_ROW_RAISE_DP = 8.0


def _hump(t):
    return math.sin(math.pi * t) ** 1.3


# -------------------------------------------------------------------------
# DOCK
# -------------------------------------------------------------------------

class Dock(Widget):

    live_active = BooleanProperty(False)

    def __init__(
        self,
        on_chat=None,
        on_voice=None,
        on_live=None,
        on_history=None,
        on_settings=None,
        **kwargs
    ):

        kwargs.setdefault("size_hint", (1, None))
        kwargs.setdefault("pos_hint", {"x": 0, "y": 0})

        super().__init__(**kwargs)

        self._cb_chat = on_chat
        self._cb_voice = on_voice
        self._cb_live = on_live
        self._cb_history = on_history
        self._cb_settings = on_settings

        self._disposed = False

        self._build_canvas()

        self._chat_btn = ChatButton(
            on_press=self._emit_chat
        )

        self._voice_btn = VoiceButton(
            on_press=self._emit_voice
        )

        self._live_btn = LiveButton(
            on_press=self._emit_live
        )

        self._history_btn = HistoryButton(
            on_press=self._emit_history
        )

        self._settings_btn = SettingsButton(
            on_press=self._emit_settings
        )

        for btn in (
            self._chat_btn,
            self._voice_btn,
            self._live_btn,
            self._history_btn,
            self._settings_btn,
        ):
            self.add_widget(btn)

        self.bind(
            size=self._on_layout_change,
            pos=self._on_layout_change,
        )

        Window.bind(
            size=self._on_window_resize
        )

        self._update_dock_height()
        self._update_geometry()

    # ------------------------------------------------------------------
    # CANVAS
    # ------------------------------------------------------------------

    def _build_canvas(self):

        with self.canvas.before:

            # 1. Existing dark navy curved fill.
            self._fill_color = Color(
                *_SURFACE_DARK,
                0.95,
            )

            self._fill_mesh = Mesh(
                vertices=[0.0] * (_CURVE_STEPS * 8),
                indices=[],
                mode="triangles",
                vertex_format=[
                    ("v_pos", 2, "float")
                ],
            )

            # 2-7. Existing six bloom layers.
            self._blooms = []

            for alpha, y_frac, rgb in _BLOOM_LAYERS:

                bloom_color = Color(
                    *rgb,
                    alpha,
                )

                bloom_mesh = Mesh(
                    vertices=[0.0] * (_CURVE_STEPS * 8),
                    indices=[],
                    mode="triangles",
                    vertex_format=[
                        ("v_pos", 2, "float")
                    ],
                )

                self._blooms.append({
                    "color": bloom_color,
                    "mesh": bloom_mesh,
                    "y_frac": y_frac,
                })

            # 8. Design A — gradient rendered using native triangles.
            self._gradient_rows = []

            for row_index in range(_GRADIENT_ROW_COUNT):

                depth = (
                    row_index + 0.5
                ) / float(_GRADIENT_ROW_COUNT)

                distance = (
                    depth - _GRADIENT_GLOW_CENTER
                ) / _GRADIENT_GLOW_WIDTH

                glow = math.exp(
                    -(distance * distance)
                )

                # Dark blue at the boundaries,
                # brighter cyan-blue around the button row.
                rgb = (
                    0.018 + 0.018 * glow,
                    0.105 + 0.430 * glow,
                    0.235 + 0.690 * glow,
                )

                alpha = (
                    0.025
                    + (_GRADIENT_MAX_ALPHA - 0.025) * glow
                )

                row_color = Color(
                    rgb[0],
                    rgb[1],
                    rgb[2],
                    alpha,
                )

                triangles = []

                for _segment in range(_GRADIENT_SEGMENT_COUNT):

                    triangle_top = Triangle(
                        points=[0.0] * 6,
                    )

                    triangle_bottom = Triangle(
                        points=[0.0] * 6,
                    )

                    triangles.append((
                        triangle_top,
                        triangle_bottom,
                    ))

                self._gradient_rows.append({
                    "color": row_color,
                    "depth0": (
                        row_index / float(_GRADIENT_ROW_COUNT)
                    ),
                    "depth1": (
                        (row_index + 1)
                        / float(_GRADIENT_ROW_COUNT)
                    ),
                    "triangles": triangles,
                })

            # 9. Existing cyan boundary glow.
            self._glow_color = Color(
                *_CYAN,
                0.18,
            )

            self._glow_line = Line(
                points=[],
                width=dp(6),
                cap="round",
                joint="round",
            )

            # 10. Existing crisp cyan boundary.
            self._border_color = Color(
                *_BORDER_CYAN,
                0.80,
            )

            self._border_line = Line(
                points=[],
                width=dp(1.3),
                cap="round",
                joint="round",
            )

        # Existing fill and bloom mesh indices.
        indices = []

        for i in range(_CURVE_STEPS):

            b = i * 4

            indices.extend([
                b,
                b + 2,
                b + 1,
                b + 1,
                b + 2,
                b + 3,
            ])

        self._fill_mesh.indices = indices

        for bloom in self._blooms:
            bloom["mesh"].indices = indices

    # ------------------------------------------------------------------
    # PUBLIC API
    # ------------------------------------------------------------------

    def set_live_active(self, active):

        self.live_active = bool(active)

        disabled = self.live_active

        for btn in (
            self._chat_btn,
            self._voice_btn,
            self._history_btn,
            self._settings_btn,
        ):

            if btn is not None:
                btn.set_disabled(disabled)

        if self._live_btn is not None:
            self._live_btn.set_disabled(False)

    def dispose(self):

        if self._disposed:
            return

        self._disposed = True

        for btn in (
            self._chat_btn,
            self._voice_btn,
            self._live_btn,
            self._history_btn,
            self._settings_btn,
        ):

            if btn is None:
                continue

            disposer = getattr(
                btn,
                "dispose",
                None,
            )

            if callable(disposer):

                try:
                    disposer()

                except Exception:
                    logging.getLogger(__name__).exception(
                        "Button dispose failed"
                    )

        try:
            Window.unbind(
                size=self._on_window_resize
            )
        except Exception:
            pass

    # ------------------------------------------------------------------
    # CALLBACK RELAY
    # ------------------------------------------------------------------

    def _safe_call(self, callback, name):

        if callback is None:
            return

        try:
            callback()

        except Exception:
            logging.getLogger(__name__).exception(
                "%s callback failed",
                name,
            )

    def _emit_chat(self):

        if self.live_active:
            return

        self._safe_call(
            self._cb_chat,
            "on_chat",
        )

    def _emit_voice(self):

        if self.live_active:
            return

        self._safe_call(
            self._cb_voice,
            "on_voice",
        )

    def _emit_live(self):

        self._safe_call(
            self._cb_live,
            "on_live",
        )

    def _emit_history(self):

        if self.live_active:
            return

        self._safe_call(
            self._cb_history,
            "on_history",
        )

    def _emit_settings(self):

        if self.live_active:
            return

        self._safe_call(
            self._cb_settings,
            "on_settings",
        )

    # ------------------------------------------------------------------
    # LAYOUT
    # ------------------------------------------------------------------

    def _on_window_resize(self, _window, _size):

        if self._disposed:
            return

        self._update_dock_height()

    def _on_layout_change(self, *_args):

        self._update_geometry()

    def _update_dock_height(self):

        height = Window.height

        new_height = min(
            max(height * 0.22, dp(150)),
            dp(200),
        )

        if abs(self.height - new_height) > 0.5:
            self.height = new_height

    # ------------------------------------------------------------------
    # DOCK GEOMETRY
    # ------------------------------------------------------------------

    def _update_geometry(self):

        if self._disposed:
            return

        w = self.width
        h = self.height

        if w <= 1 or h <= 1:
            return

        wx = self.x
        wy = self.y

        h_flat = h * 0.50
        h_peak = h * 0.80

        verts = []
        curve_pts = []

        for i in range(_CURVE_STEPS):

            t0 = i / float(_CURVE_STEPS)
            t1 = (i + 1) / float(_CURVE_STEPS)

            x0 = wx + w * t0
            x1 = wx + w * t1

            y0 = (
                wy
                + h_flat
                + (h_peak - h_flat) * _hump(t0)
            )

            y1 = (
                wy
                + h_flat
                + (h_peak - h_flat) * _hump(t1)
            )

            curve_pts.extend([
                x0, y0
            ])

            verts.extend([
                x0, wy,
                x0, y0,
                x1, wy,
                x1, y1,
            ])

        y_end = (
            wy
            + h_flat
            + (h_peak - h_flat) * _hump(1.0)
        )

        curve_pts.extend([
            wx + w,
            y_end,
        ])

        # Existing fill geometry.
        self._fill_mesh.vertices = verts

        # Existing cyan boundary geometry.
        self._glow_line.points = curve_pts
        self._border_line.points = curve_pts

        # Existing six bloom layers.
        for bloom in self._blooms:

            y_bot = wy + h * bloom["y_frac"]

            bverts = []

            for i in range(_CURVE_STEPS):

                t0 = i / float(_CURVE_STEPS)
                t1 = (i + 1) / float(_CURVE_STEPS)

                x0 = wx + w * t0
                x1 = wx + w * t1

                y0_top = (
                    wy
                    + h_flat
                    + (h_peak - h_flat) * _hump(t0)
                )

                y1_top = (
                    wy
                    + h_flat
                    + (h_peak - h_flat) * _hump(t1)
                )

                y0_bot = min(
                    y_bot,
                    y0_top - 0.5,
                )

                y1_bot = min(
                    y_bot,
                    y1_top - 0.5,
                )

                bverts.extend([
                    x0, y0_bot,
                    x0, y0_top,
                    x1, y1_bot,
                    x1, y1_top,
                ])

            bloom["mesh"].vertices = bverts

        # Update the native gradient triangles.
        self._update_gradient_geometry(wx, wy, w, h)

        self._layout_buttons(w, h)

    # ------------------------------------------------------------------
    # GRADIENT GEOMETRY
    # ------------------------------------------------------------------

    def _update_gradient_geometry(self, wx, wy, w, h):
        """Update existing triangles; do not recreate canvas instructions."""

        if w <= 1 or h <= 1:
            return

        h_flat = h * 0.50
        h_peak = h * 0.80

        for row in self._gradient_rows:

            depth0 = row["depth0"]
            depth1 = row["depth1"]

            for segment_index, pair in enumerate(row["triangles"]):

                t0 = (
                    segment_index
                    / float(_GRADIENT_SEGMENT_COUNT)
                )

                t1 = (
                    (segment_index + 1)
                    / float(_GRADIENT_SEGMENT_COUNT)
                )

                x0 = wx + w * t0
                x1 = wx + w * t1

                # Original Dock curved upper boundary.
                y0_top = (
                    wy
                    + h_flat
                    + (h_peak - h_flat) * _hump(t0)
                )

                y1_top = (
                    wy
                    + h_flat
                    + (h_peak - h_flat) * _hump(t1)
                )

                # Upper and lower edges of this gradient row.
                y0_a = y0_top + (wy - y0_top) * depth0
                y0_b = y0_top + (wy - y0_top) * depth1

                y1_a = y1_top + (wy - y1_top) * depth0
                y1_b = y1_top + (wy - y1_top) * depth1

                # First half of the quad.
                pair[0].points = [
                    x0, y0_a,
                    x1, y1_a,
                    x0, y0_b,
                ]

                # Second half of the quad.
                pair[1].points = [
                    x0, y0_b,
                    x1, y1_a,
                    x1, y1_b,
                ]

    # ------------------------------------------------------------------
    # BUTTON LAYOUT — PRESERVED
    # ------------------------------------------------------------------

    def _layout_buttons(self, w, h):

        slot_w = w / 5.0

        # Original baseline plus the requested 8dp upward adjustment.
        base_y = (
            dp(_BASE_Y_DP)
            + dp(_BASE_Y_BUMP_DP)
            + dp(_BUTTON_ROW_RAISE_DP)
        )

        base_size = min(
            slot_w * 0.62,
            dp(54),
        )

        live_size = min(
            slot_w * 0.80,
            dp(72),
        )

        max_base_y = (
            h * 0.50
            - base_size
            - dp(2)
        )

        if base_y > max_base_y:
            base_y = max_base_y

        specs = (
            (self._chat_btn,     0, base_size, 0),
            (self._voice_btn,    1, base_size, dp(12)),
            (self._live_btn,     2, live_size, dp(24)),
            (self._history_btn,  3, base_size, dp(12)),
            (self._settings_btn, 4, base_size, 0),
        )

        for btn, idx, size, y_off in specs:

            if btn is None:
                continue

            btn.size = (
                size,
                size,
            )

            btn.x = (
                idx * slot_w
                + (slot_w - size) * 0.5
            )

            btn.y = (
                base_y + y_off
            )
