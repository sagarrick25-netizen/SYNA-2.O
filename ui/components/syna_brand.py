"""SYNA 2.0 — top-left branding component.

Renders the SYNA identity mark:

    [ glowing cyan crescent ] [ SYNA ] [ network status dot ]

Alignment contract
------------------
``MoreSettingsButton`` is created with:
    size       = (56, 56) dp
    pos_hint   = {"right": 0.96, "top": 0.93}

To sit on the *same horizontal row*, this widget matches:
    _HEIGHT_DP = 56.0       (same height → same vertical centre)
    pos_hint   = {"left": 0.04, "top": 0.93}   (same top anchor)

Because FloatLayout anchors on ``top``, identical heights + identical
``top`` produce identical vertical centres. The wordmark, crescent and
dot are all centred at ``h / 2`` inside the widget, so they line up
precisely with the More Settings icon's two-line centre.

Crescent sizing
---------------
The crescent core radius (10 dp) and glow widths are chosen so the
crescent's *total visible height* (core + outer glow) is approximately
equal to the visible capital height of the SYNA wordmark at 34 sp
Roboto Bold (~24.5 dp). This keeps the crescent from dominating the
text.

Coordinate model
----------------
Kivy renders widget canvas instructions in **parent/window**
coordinates by default, so the canvas is wrapped in::

    PushMatrix()
    Translate(self.x, self.y)
    <crescent + dot drawn in widget-local coords>
    PopMatrix()

``Translate`` is updated on every ``pos`` change so the graphics track
the widget correctly under FloatLayout's ``pos_hint`` placement and on
screen rotation.

Lifecycle
---------
Static graphics — no Clock events scheduled. ``dispose()`` unbinds the
geometry handlers and is idempotent.
"""

from __future__ import annotations

import logging
import math
import os

from kivy.graphics import Color, Ellipse, Line, PopMatrix, PushMatrix, Translate
from kivy.metrics import dp
from kivy.uix.label import Label
from kivy.uix.widget import Widget

__all__ = ("SynaBrand",)

log = logging.getLogger(__name__)


# ---- Palette ------------------------------------------------------------

_CYAN_RGB = (0x35 / 255.0, 0xDF / 255.0, 0xFF / 255.0)   # #35DFFF
_TEXT_RGB = (0.85, 0.97, 1.0)

# Network status indicator colours.
_STATUS_COLORS = {
    "connected":    (0.00, 0.96, 0.16, 1.00),   # #00F52A bright green
    "disconnected": (1.00, 0.25, 0.20, 1.00),   # red
    "connecting":   (1.00, 0.75, 0.10, 1.00),   # amber
    "unknown":      (0.55, 0.60, 0.65, 0.85),   # subdued grey
}


# ---- Font ---------------------------------------------------------------

# Michroma Regular (400) — geometric futuristic sans (Concept B).
# syna_brand.py lives at <root>/ui/components/, so two ".." hops reach
# the project root, then descend into assets/fonts/.
_FONT_PATH = os.path.abspath(os.path.join(
    os.path.dirname(__file__),
    "..",
    "..",
    "assets",
    "fonts",
    "Michroma-Regular.ttf",
))


# ---- Geometry -----------------------------------------------------------

# Widget total size.
# Height MUST match MoreSettingsButton's 56 dp so that the two
# top-anchored widgets share a vertical centre.
_WIDTH_DP = 200.0
_HEIGHT_DP = 56.0

# Crescent — sized so that core diameter + glow ≈ wordmark capital height.
_CRESCENT_CX_DP = 22.0
_CRESCENT_RADIUS_DP = 10.0
_CRESCENT_ANGLE_START_DEG = 60.0    # upper-right
_CRESCENT_ANGLE_END_DEG = 300.0     # lower-right
_CRESCENT_POINTS = 28
_CRESCENT_CORE_WIDTH_DP = 1.4
_CRESCENT_MID_WIDTH_DP = 3.0
_CRESCENT_OUTER_WIDTH_DP = 4.4
_CRESCENT_CORE_ALPHA = 0.95
_CRESCENT_MID_ALPHA = 0.22
_CRESCENT_OUTER_ALPHA = 0.10

# Wordmark.
_TEXT_X_DP = 40.0
_TEXT_W_DP = 110.0
_TEXT_H_DP = 40.0
_TEXT_FONT_SP_DP = 22.0

# Network dot — placed just past the visual end of "SYNA".
_DOT_CX_DP = 23.0
_DOT_GLOW_SIZE_DP = 16.0
_DOT_CORE_SIZE_DP = 8.0
_DOT_GLOW_ALPHA_MUL = 0.32


# -------------------------------------------------------------------------
# Widget
# -------------------------------------------------------------------------

class SynaBrand(Widget):
    """Top-left SYNA identity mark."""

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(_WIDTH_DP), dp(_HEIGHT_DP)))
        # Symmetric with MoreSettingsButton (right=0.96, top=0.93).
        kwargs.setdefault("pos_hint", {"left": 0.04, "top": 0.93})
        super().__init__(**kwargs)

        self._disposed = False
        self._network_status = "unknown"

        # ------------------------------------------------------------------
        # Canvas — created once, wrapped in PushMatrix/Translate/PopMatrix
        # so all draws below are in widget-local coordinates.
        # ------------------------------------------------------------------
        with self.canvas:
            PushMatrix()
            self._translate = Translate(self.x, self.y)

            # ---- Crescent: outer glow layer ---------------------------
            self._crescent_outer_color = Color(
                *_CYAN_RGB, _CRESCENT_OUTER_ALPHA,
            )
            self._crescent_outer_line = Line(
                points=[],
                width=dp(_CRESCENT_OUTER_WIDTH_DP),
                cap="round",
                joint="round",
                close=False,
            )

            # ---- Crescent: mid glow layer -----------------------------
            self._crescent_mid_color = Color(
                *_CYAN_RGB, _CRESCENT_MID_ALPHA,
            )
            self._crescent_mid_line = Line(
                points=[],
                width=dp(_CRESCENT_MID_WIDTH_DP),
                cap="round",
                joint="round",
                close=False,
            )

            # ---- Crescent: bright core --------------------------------
            self._crescent_core_color = Color(
                *_CYAN_RGB, _CRESCENT_CORE_ALPHA,
            )
            self._crescent_core_line = Line(
                points=[],
                width=dp(_CRESCENT_CORE_WIDTH_DP),
                cap="round",
                joint="round",
                close=False,
            )

            # ---- Network dot: glow ------------------------------------
            self._dot_glow_color = Color(
                *_STATUS_COLORS["unknown"][:3],
                _STATUS_COLORS["unknown"][3] * _DOT_GLOW_ALPHA_MUL,
            )
            self._dot_glow = Ellipse(pos=(0, 0), size=(0, 0))

            # ---- Network dot: core ------------------------------------
            self._dot_core_color = Color(*_STATUS_COLORS["unknown"])
            self._dot_core = Ellipse(pos=(0, 0), size=(0, 0))

            PopMatrix()

        # ------------------------------------------------------------------
        # Wordmark (child widget — parent-relative coordinates).
        # ------------------------------------------------------------------
        if os.path.isfile(_FONT_PATH):
            font_name = _FONT_PATH
        else:
            log.warning(
                "Michroma font not found at %s — falling back to Kivy "
                "default font. Place Michroma-Regular.ttf there to enable "
                "Concept B typography.",
                _FONT_PATH,
            )
            font_name = None

        self._label = Label(
            text="SYNA",
            font_size=dp(_TEXT_FONT_SP_DP),
            font_name=font_name,
            bold=False,
            color=(*_TEXT_RGB, 1.0),
            halign="left",
            valign="middle",
            size_hint=(None, None),
            markup=False,
        )
        self._label.size = (dp(_TEXT_W_DP), dp(_TEXT_H_DP))
        self._label.text_size = (dp(_TEXT_W_DP), dp(_TEXT_H_DP))
        self.add_widget(self._label)

        # ------------------------------------------------------------------
        # Geometry lifecycle.
        # ------------------------------------------------------------------
        self.bind(pos=self._update_geometry, size=self._update_geometry)
        self._update_geometry()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_network_status(self, status: str) -> None:
        """Update the network status indicator colour.

        Accepted values: ``"connected"``, ``"disconnected"``,
        ``"connecting"``, ``"unknown"``. Any other value is coerced to
        ``"unknown"``.
        """
        if self._disposed:
            return
        if status not in _STATUS_COLORS:
            status = "unknown"
        self._network_status = status
        rgba = _STATUS_COLORS[status]
        try:
            self._dot_core_color.rgba = rgba
            self._dot_glow_color.rgba = (
                rgba[0], rgba[1], rgba[2],
                rgba[3] * _DOT_GLOW_ALPHA_MUL,
            )
        except Exception:
            log.exception("Failed to update network dot colour")

    def dispose(self) -> None:
        """Release geometry bindings. Idempotent and safe to call."""
        if self._disposed:
            return
        self._disposed = True
        try:
            self.unbind(
                pos=self._update_geometry,
                size=self._update_geometry,
            )
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Geometry
    # ------------------------------------------------------------------

    def _update_geometry(self, *_args) -> None:
        """Rebuild crescent + dot geometry in widget-local coordinates."""
        if self._disposed:
            return

        # Sync the translate matrix to the widget's actual screen position.
        try:
            self._translate.xy = (self.x, self.y)
        except Exception:
            pass

        w, h = self.width, self.height
        if w <= 0 or h <= 0:
            return

        # All three elements share the widget's vertical centre.
        cy = h * 0.5

        # ---- Crescent arc points (local coords) ------------------------
        cx_crescent = dp(_CRESCENT_CX_DP)
        r = dp(_CRESCENT_RADIUS_DP)
        a0 = math.radians(_CRESCENT_ANGLE_START_DEG)
        a1 = math.radians(_CRESCENT_ANGLE_END_DEG)
        n = _CRESCENT_POINTS
        denom = n - 1 if n > 1 else 1

        crescent_pts = []
        add = crescent_pts.extend
        for i in range(n):
            t = i / denom
            ang = a0 + (a1 - a0) * t
            add([
                cx_crescent + r * math.cos(ang),
                cy + dp(70) + r * math.sin(ang),
            ])

        self._crescent_outer_line.points = crescent_pts
        self._crescent_mid_line.points = crescent_pts
        self._crescent_core_line.points = crescent_pts

        # ---- Wordmark position (parent-relative to this widget) --------
        label_h = dp(_TEXT_H_DP)
        label_w = dp(_TEXT_W_DP)
        self._label.size = (label_w, label_h)
        self._label.text_size = (label_w, label_h)
        self._label.pos = (
            self.x + dp(_TEXT_X_DP),
            self.y + cy - label_h * 0.5 + dp(72),
        )

        # ---- Network dot (local coords) --------------------------------
        cx_dot = dp(_DOT_CX_DP)

        glow_sz = dp(_DOT_GLOW_SIZE_DP)
        glow_half = glow_sz * 0.5
        self._dot_glow.pos = (cx_dot - glow_half, cy + dp(70.5) - glow_half)
        self._dot_glow.size = (glow_sz, glow_sz)

        core_sz = dp(_DOT_CORE_SIZE_DP)
        core_half = core_sz * 0.5
        self._dot_core.pos = (cx_dot - core_half, cy + dp(70.5) - core_half)
        self._dot_core.size = (core_sz, core_sz)