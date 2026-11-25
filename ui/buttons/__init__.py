"""SYNA 2.0 bottom dock buttons package.

Provides BaseDockButton — a defensive wrapper around KivyMD's
MDIconButton — plus lazy re-exports of the five concrete dock buttons,
the Dock container, and the MoreSettingsButton (top-right control).

Visual model
------------
* High-contrast cyan-white icon colours using KivyMD Custom mode.
* Five buttons use a restricted cyan-to-electric-blue gradient.
* Each ring uses 72 independent Kivy Color + Line arc segments.
* Every Line receives coordinate pairs only.
* Gradient rotates around the fixed circumference (~8 s per cycle).
* Disabled state uses a separate readable cyan-white icon colour.
* Canvas instructions are created once; animation updates colours only.
* MoreSettingsButton is a pure-Kivy, Dock-independent widget.
"""

import logging
import math

from kivy.clock import Clock
from kivy.graphics import Color, Line
from kivy.metrics import dp
from kivymd.uix.button import MDIconButton

__all__ = (
    "BaseDockButton",
    "ChatButton", "VoiceButton", "LiveButton",
    "HistoryButton", "SettingsButton", "Dock",
    "MoreSettingsButton",
    "BUTTON_BOTTOM_MARGIN",
)

log = logging.getLogger(__name__)


# ---- Shared icon palette -----------------------------------------------

ICON_COLOR = (0.92, 0.985, 1.0, 1.0)
ICON_COLOR_DISABLED = (0.70, 0.86, 0.98, 0.88)


# ---- Gradient configuration --------------------------------------------

_RAINBOW_SEGMENTS = 72
_RAINBOW_FPS = 30
_HUE_CYCLE_SECONDS = 8.0

_GRADIENT_STOPS_HEX = (
    "#21E6FF",  # Bright Cyan
    "#20CFFF",  # Aqua
    "#27A9FF",  # Sky Blue
    "#397BFF",  # Electric Blue
    "#625CFF",  # Indigo Blue
)


def _hex_to_rgb(value):
    value = value.lstrip("#")
    return tuple(
        int(value[index:index + 2], 16) / 255.0
        for index in (0, 2, 4)
    )


_GRADIENT_STOPS = tuple(
    _hex_to_rgb(value) for value in _GRADIENT_STOPS_HEX
)
_GRADIENT_STOP_COUNT = len(_GRADIENT_STOPS)


def _gradient_rgb(position):
    position = position % 1.0
    scaled = position * _GRADIENT_STOP_COUNT
    index = int(scaled)
    fraction = scaled - index
    start = _GRADIENT_STOPS[index % _GRADIENT_STOP_COUNT]
    end = _GRADIENT_STOPS[(index + 1) % _GRADIENT_STOP_COUNT]
    return (
        start[0] + (end[0] - start[0]) * fraction,
        start[1] + (end[1] - start[1]) * fraction,
        start[2] + (end[2] - start[2]) * fraction,
    )


# ---- Ring geometry ------------------------------------------------------

_RING_RADIUS_FRACTION = 0.48
_RING_CORE_WIDTH_DP = 1.5
_RING_SEGMENT_OVERLAP = 0.10


# ---- Icon sizing --------------------------------------------------------

_ICON_SIZE_FRACTION = 0.65
_MAX_DT = 0.1


# ---- Ring brightness ----------------------------------------------------

_RING_CORE_ALPHA = 0.92
_RING_DISABLED_ALPHA_CORE = 0.30
_RING_DISABLED_VAL = 0.55

BUTTON_BOTTOM_MARGIN = dp(4)


# -------------------------------------------------------------------------
# Base button
# -------------------------------------------------------------------------

class BaseDockButton(MDIconButton):
    """Icon-only circular button with a rotating cyan-blue energy ring."""

    ICON_COLOR = ICON_COLOR
    ICON_COLOR_DISABLED = ICON_COLOR_DISABLED
    _RAINBOW_CORE_ALPHA = _RING_CORE_ALPHA
    _PHASE_COUNTER = 0

    def __init__(self, on_press=None, **kwargs):
        icon = kwargs.pop("icon", "")
        kwargs.setdefault("size_hint", (None, None))

        try:
            super().__init__(**kwargs)
        except TypeError:
            log.warning(
                "MDIconButton rejected kwargs %s; "
                "retrying with safe defaults",
                list(kwargs.keys()),
            )
            super().__init__(size_hint=(None, None))

        self._on_press_callback = on_press
        self._icon_color_default = tuple(type(self).ICON_COLOR)
        self._icon_color_disabled = tuple(type(self).ICON_COLOR_DISABLED)

        BaseDockButton._PHASE_COUNTER += 1
        self._rainbow_phase = (BaseDockButton._PHASE_COUNTER * 0.2) % 1.0
        self._rainbow_time = 0.0
        self._rainbow_event = None
        self._rainbow_wants_running = True
        self._rainbow_disposed = False
        self._last_geom = None

        if icon:
            self._try_set("icon", icon)

        for attr in ("md_bg_color", "_md_bg_color", "background_color"):
            if self._try_set(attr, (0, 0, 0, 0)):
                break

        self._try_set("theme_icon_color", "Custom")
        self._try_set("icon_color_disabled", self._icon_color_disabled)
        self._apply_icon_color(self._icon_color_default)

        self._rainbow_segments = []
        with self.canvas.before:
            for _index in range(_RAINBOW_SEGMENTS):
                color_instruction = Color(1.0, 1.0, 1.0, 0.0)
                line_instruction = Line(
                    points=[0.0, 0.0, 0.0, 0.0],
                    width=dp(_RING_CORE_WIDTH_DP),
                    cap="round",
                )
                self._rainbow_segments.append(
                    (color_instruction, line_instruction)
                )

        self._try_bind_press()
        self.bind(
            size=self._update_size_dependent,
            pos=self._update_size_dependent,
        )
        self._update_size_dependent()

    def _try_set(self, attr, value):
        try:
            setattr(self, attr, value)
            return True
        except Exception:
            return False

    def _apply_icon_color(self, color):
        for attr in ("icon_color", "text_color", "color"):
            if self._try_set(attr, color):
                return True
        return False

    def _try_bind_press(self):
        for event in ("on_release", "on_press"):
            try:
                self.bind(**{event: self._handle_press})
                return event
            except Exception:
                continue
        log.warning(
            "MDIconButton has neither on_release nor on_press; "
            "button will not be clickable."
        )
        return None

    def _handle_press(self, *_args):
        if self.disabled:
            return
        if self._on_press_callback is None:
            return
        try:
            self._on_press_callback()
        except Exception:
            log.exception("Dock button callback failed")

    def _update_size_dependent(self, *_args):
        side = min(self.width, self.height)
        if side <= 0:
            return
        radius = side * 0.5
        if not self._try_set(
            "radius", [radius, radius, radius, radius]
        ):
            self._try_set(
                "_radius", [radius, radius, radius, radius]
            )
        self._try_set("font_size", side * _ICON_SIZE_FRACTION)
        self._try_set("padding", [0, 0, 0, 0])

        geom = (self.x, self.y, self.width, self.height)
        if geom != self._last_geom:
            self._last_geom = geom
            self._update_ring_geometry()
            self._update_ring_colors()

    def _update_ring_geometry(self):
        if self._rainbow_disposed:
            return
        side = min(self.width, self.height)
        if side <= 0:
            return
        cx = self.x + self.width * 0.5
        cy = self.y + self.height * 0.5
        radius = side * _RING_RADIUS_FRACTION
        step = (2.0 * math.pi) / _RAINBOW_SEGMENTS
        overlap = step * _RING_SEGMENT_OVERLAP

        for index, (_color, line) in enumerate(self._rainbow_segments):
            a0 = index * step - overlap
            a1 = (index + 1) * step + overlap
            x1 = cx + radius * math.cos(a0)
            y1 = cy + radius * math.sin(a0)
            x2 = cx + radius * math.cos(a1)
            y2 = cy + radius * math.sin(a1)
            line.points = [x1, y1, x2, y2]

    def _update_ring_colors(self):
        if self._rainbow_disposed:
            return
        if self.disabled:
            alpha = _RING_DISABLED_ALPHA_CORE
            brightness = _RING_DISABLED_VAL
        else:
            alpha = self._RAINBOW_CORE_ALPHA
            brightness = 1.0

        phase = (self._rainbow_phase + self._rainbow_time) % 1.0
        for index, (color, _line) in enumerate(self._rainbow_segments):
            position = ((index + 0.5) / _RAINBOW_SEGMENTS + phase) % 1.0
            r, g, b = _gradient_rgb(position)
            color.rgba = (
                r * brightness, g * brightness, b * brightness, alpha,
            )

    def _rebuild_rainbow(self):
        self._update_ring_geometry()
        self._update_ring_colors()

    def _ensure_clock(self):
        if self._rainbow_disposed or self._rainbow_event is not None:
            return
        if self.parent is None:
            return
        self._rainbow_event = Clock.schedule_interval(
            self._animate_rainbow, 1.0 / _RAINBOW_FPS,
        )

    def _cancel_clock(self):
        event = self._rainbow_event
        if event is not None:
            self._rainbow_event = None
            event.cancel()

    def _animate_rainbow(self, dt):
        if (
            self._rainbow_disposed
            or not self._rainbow_wants_running
            or self.parent is None
        ):
            self._rainbow_event = None
            return False
        if dt <= 0.0:
            return True
        dt = min(float(dt), _MAX_DT)
        self._rainbow_time += dt / _HUE_CYCLE_SECONDS
        if self._rainbow_time >= 1.0:
            self._rainbow_time %= 1.0
        self._update_ring_colors()
        return True

    def on_parent(self, _instance, parent):
        if parent is None:
            self._cancel_clock()
        elif (
            self._rainbow_wants_running
            and not self._rainbow_disposed
        ):
            self._ensure_clock()

    def set_disabled(self, value):
        value = bool(value)
        if self.disabled == value:
            return
        self.disabled = value
        self._try_set("theme_icon_color", "Custom")
        self._try_set("icon_color_disabled", self._icon_color_disabled)
        self._apply_icon_color(
            self._icon_color_disabled if value
            else self._icon_color_default
        )
        self._update_ring_colors()

    def dispose(self):
        if self._rainbow_disposed:
            return
        self._rainbow_disposed = True
        self._rainbow_wants_running = False
        self._cancel_clock()
        try:
            self.unbind(size=self._update_size_dependent)
            self.unbind(pos=self._update_size_dependent)
        except Exception:
            pass


# -------------------------------------------------------------------------
# Lazy re-exports (circular-import safe)
# -------------------------------------------------------------------------

_LAZY_EXPORTS = {
    "ChatButton":         "ui.buttons.chat_button",
    "VoiceButton":        "ui.buttons.voice_button",
    "LiveButton":         "ui.buttons.live_button",
    "HistoryButton":      "ui.buttons.history_button",
    "SettingsButton":     "ui.buttons.settings_button",
    "Dock":               "ui.buttons.dock",
    "MoreSettingsButton": "ui.buttons.more_settings_button",
}


def __getattr__(name):
    target = _LAZY_EXPORTS.get(name)
    if target is None:
        raise AttributeError(
            f"module {__name__!r} has no attribute {name!r}"
        )
    import importlib
    mod = importlib.import_module(target)
    value = getattr(mod, name)
    globals()[name] = value
    return value