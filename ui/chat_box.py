
"""SYNA 2.0 — Floating Chat Window (bottom-sheet visual layer).

Keeps the existing ChatBox API and layout model while providing:
- a clean empty-state greeting without circular blooms;
- left/right message bubbles with timestamps and assistant avatar;
- a single-path keyboard/on-screen send handler;
- KivyMD MDIcon glyphs for header and send controls;
- a lifecycle-managed, subtle SYNA wordmark pulse;
- a bottom-anchored conversation viewport;
- deterministic composer and Send button layout.
"""

from __future__ import annotations

import logging
import math
from datetime import datetime

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivymd.uix.label import MDIcon

__all__ = ("ChatBox",)

log = logging.getLogger(__name__)


# -------------------------------------------------------------------------
# Palette
# -------------------------------------------------------------------------

_PANEL_BG_RGB = (0.015, 0.020, 0.035)
_PANEL_ALPHA = 0.98

_BORDER_RGB = (0.30, 0.85, 1.0)
_BORDER_ALPHA = 0.25

_HANDLE_RGB = (0.62, 0.82, 0.96)
_HANDLE_ALPHA = 0.65
_HANDLE_ALPHA_ACTIVE = 1.0

_TEXT_RGB = (0.88, 0.95, 1.00)
_MUTED_RGB = (0.55, 0.66, 0.78)

_ACCENT_CYAN = (0.20, 0.85, 1.00)
_ACCENT_INDIGO = (0.40, 0.45, 0.95)

_HEADER_TITLE_RGB = (0.70, 0.91, 1.00)
_HEADER_BTN_RGB = (0.76, 0.91, 1.00)

_USER_BG_RGB_TOP = (0.15, 0.25, 0.45)
_USER_BORDER = (0.35, 0.65, 0.90, 0.4)
_USER_TEXT = (1.0, 1.0, 1.0)

_ASSIST_BG_RGB = (0.06, 0.08, 0.14)
_ASSIST_BORDER = (0.40, 0.45, 0.95, 0.2)
_ASSIST_TEXT = (0.9, 0.95, 1.0)

_COMP_BG_RGB = (0.04, 0.06, 0.10)
_COMP_BORDER_RGB = (0.30, 0.50, 0.70, 0.3)

_SEND_BG_RGB = (0.12, 0.58, 0.91)
_SEND_BG_PRESSED_RGB = (0.08, 0.43, 0.72)


# -------------------------------------------------------------------------
# Dimensions
# -------------------------------------------------------------------------

_DRAG_AREA_H_DP = 22.0
_HANDLE_W_DP = 38.0
_HANDLE_H_DP = 4.0

_HEADER_ROW_H_DP = 42.0
_HEADER_BTN_SIZE_DP = 40.0
_HEADER_BTN_GAP_DP = 6.0
_HEADER_SIDE_PAD_DP = 10.0
_HEADER_LEFT_PAD_DP = 16.0

_INPUT_AREA_H_DP = 72.0
_INPUT_PAD_DP = 10.0
_SEND_BTN_SIZE_DP = 44.0

_MSG_H_PAD_DP = 12.0
_MSG_V_PAD_DP = 6.0
_BUBBLE_RADIUS_DP = 16.0
_BUBBLE_PAD_H_DP = 14.0
_BUBBLE_PAD_V_DP = 10.0
_BUBBLE_MAX_FRAC = 0.82

_AVATAR_SIZE_DP = 32.0
_PANEL_TOP_RADIUS_DP = 24.0

_TITLE_PULSE_LOW = 0.88
_TITLE_PULSE_HIGH = 1.0
_TITLE_PULSE_SECONDS = 2.4


# -------------------------------------------------------------------------
# Empty-state greeting — text only
# -------------------------------------------------------------------------

class _EmptyStateView(Widget):
    """Centered, localizable greeting shown before the first message."""

    def __init__(self, text="Hello, Sagar", font_name="Roboto", **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        super().__init__(**kwargs)

        self._label = Label(
            text=text,
            color=(*_ACCENT_CYAN, 1.0),
            font_name=font_name or "Roboto",
            font_size=sp(25),
            bold=True,
            halign="center",
            valign="middle",
            size_hint=(None, None),
            markup=False,
        )

        self.add_widget(self._label)

        self.bind(
            pos=self._update_layout,
            size=self._update_layout,
        )

        self._update_layout()

    def set_greeting(self, text: str, font_name: str = "Roboto") -> None:
        self._label.text = text
        self._label.font_name = font_name or "Roboto"

    def _update_layout(self, *_args):
        if self.width <= 0 or self.height <= 0:
            return

        label_w = min(
            self.width - dp(24),
            dp(300),
        )

        label_h = dp(52)

        self._label.size = (
            max(0, label_w),
            label_h,
        )

        self._label.text_size = self._label.size

        self._label.pos = (
            self.center_x - self._label.width * 0.5,
            self.center_y - label_h * 0.5,
        )


# -------------------------------------------------------------------------
# SYNA assistant avatar
# -------------------------------------------------------------------------

class _SynaAvatar(Widget):
    """Small cyan crescent avatar used beside assistant messages."""

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault(
            "size",
            (
                dp(_AVATAR_SIZE_DP),
                dp(_AVATAR_SIZE_DP),
            ),
        )

        super().__init__(**kwargs)

        with self.canvas:

            Color(0.05, 0.08, 0.15, 1.0)
            self._bg = Ellipse()

            Color(*_ACCENT_CYAN, 0.30)
            self._glow = Line(
                width=dp(3),
                cap="round",
            )

            Color(*_ACCENT_CYAN, 1.0)
            self._core = Line(
                width=dp(2),
                cap="round",
            )

        self.bind(
            pos=self._redraw,
            size=self._redraw,
        )

        self._redraw()

    def _redraw(self, *_args):
        if self.width <= 0 or self.height <= 0:
            return

        cx, cy = self.center
        radius = min(self.width, self.height) * 0.5

        self._bg.pos = (
            cx - radius,
            cy - radius,
        )

        self._bg.size = (
            radius * 2,
            radius * 2,
        )

        points = []

        for index in range(25):

            angle = math.radians(
                45 + 270 * index / 24.0
            )

            points.extend((
                cx + radius * 0.65 * math.cos(angle),
                cy + radius * 0.65 * math.sin(angle),
            ))

        self._glow.points = points
        self._core.points = points


# -------------------------------------------------------------------------
# KivyMD icon action
# -------------------------------------------------------------------------

class _IconButton(Widget):
    """Small touch target that renders its glyph with KivyMD MDIcon."""

    _ICON_NAMES = {
        "up": "chevron-up",
        "down": "chevron-down",
        "close": "close",
    }

    def __init__(
        self,
        icon="close",
        color=(*_HEADER_BTN_RGB, 0.92),
        on_press=None,
        **kwargs,
    ):
        kwargs.setdefault("size_hint", (None, None))
        super().__init__(**kwargs)

        self._icon = icon
        self._base_color = tuple(color)
        self._pressed_color = (0.92, 0.98, 1.0, 1.0)

        self._on_press = on_press
        self._pressed = False

        self._glyph = MDIcon(
            icon=self._ICON_NAMES.get(icon, icon),
            theme_icon_color="Custom",
            icon_color=self._base_color,
            theme_font_size="Custom",
            font_size=sp(
                23 if icon != "close" else 25
            ),
            halign="center",
            valign="middle",
            size_hint=(None, None),
        )

        self.add_widget(self._glyph)

        self.bind(
            pos=self._relayout,
            size=self._relayout,
        )

        self._relayout()

    def _relayout(self, *_args):
        if not hasattr(self, "_glyph"):
            return

        self._glyph.pos = self.pos
        self._glyph.size = self.size
        self._glyph.text_size = self.size

    def set_icon(self, icon):
        self._icon = icon

        self._glyph.icon = self._ICON_NAMES.get(
            icon,
            icon,
        )

        self._glyph.font_size = sp(
            23 if icon != "close" else 25
        )

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False

        self._pressed = True

        Animation.cancel_all(
            self._glyph,
            "icon_color",
        )

        Animation(
            icon_color=self._pressed_color,
            duration=0.08,
        ).start(self._glyph)

        touch.grab(self)
        return True

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return super().on_touch_up(touch)

        touch.ungrab(self)

        was_pressed = self._pressed
        self._pressed = False

        Animation.cancel_all(
            self._glyph,
            "icon_color",
        )

        Animation(
            icon_color=self._base_color,
            duration=0.10,
        ).start(self._glyph)

        if (
            was_pressed
            and self.collide_point(*touch.pos)
            and self._on_press
        ):
            try:
                self._on_press()

            except Exception:
                log.exception(
                    "Chat header icon callback failed"
                )
                raise

        return True

    def dispose(self):
        Animation.cancel_all(
            self._glyph,
            "icon_color",
        )

        self._pressed = False
        self._on_press = None


# -------------------------------------------------------------------------
# Message bubble
# -------------------------------------------------------------------------

class _ChatBubble(BoxLayout):
    """Content-sized message bubble with wrapped text and timestamp."""

    def __init__(self, text, is_user, timestamp, font_name="Roboto", **kwargs):

        # Caller may supply size_hint=(0.82, None).
        # setdefault prevents duplicate size_hint arguments.
        kwargs.setdefault(
            "size_hint",
            (None, None),
        )

        super().__init__(
            orientation="vertical",
            **kwargs,
        )

        self.padding = (
            dp(_BUBBLE_PAD_H_DP),
            dp(_BUBBLE_PAD_V_DP),
            dp(_BUBBLE_PAD_H_DP),
            dp(6),
        )

        self.spacing = dp(4)

        # Background canvas.
        with self.canvas.before:

            if is_user:
                self._border_color = Color(*_USER_BORDER)
                self._bg_color = Color(
                    *_USER_BG_RGB_TOP,
                    0.96,
                )

            else:
                self._border_color = Color(*_ASSIST_BORDER)
                self._bg_color = Color(
                    *_ASSIST_BG_RGB,
                    0.96,
                )

            self._border_rect = RoundedRectangle(
                radius=[dp(_BUBBLE_RADIUS_DP)]
            )

            self._bg_rect = RoundedRectangle(
                radius=[dp(_BUBBLE_RADIUS_DP)]
            )

        # Wrapped message text.
        self._lbl = Label(
            text=text,
            font_name=font_name or "Roboto",
            color=(
                _USER_TEXT
                if is_user
                else _ASSIST_TEXT
            ),
            font_size=sp(15),
            halign="left",
            valign="top",
            size_hint=(1, None),
            markup=False,
        )

        self._lbl.bind(
            width=self._update_text_width,
            texture_size=self._update_text_height,
        )

        self.add_widget(self._lbl)

        # Timestamp footer.
        self._footer = BoxLayout(
            orientation="horizontal",
            size_hint=(1, None),
            height=dp(14),
        )

        self._footer.add_widget(
            Widget(size_hint=(1, 1))
        )

        self._time_lbl = Label(
            text=timestamp,
            color=(
                (0.68, 0.79, 0.90, 0.82)
                if not is_user
                else (0.84, 0.92, 1.0, 0.78)
            ),
            font_size=sp(11),
            halign="right",
            valign="middle",
            size_hint=(None, 1),
            markup=False,
        )

        self._time_lbl.bind(
            texture_size=self._update_timestamp_width
        )

        self._update_timestamp_width(
            self._time_lbl,
            self._time_lbl.texture_size,
        )

        self._footer.add_widget(self._time_lbl)
        self.add_widget(self._footer)

        self.bind(
            minimum_height=self.setter("height"),
            pos=self._sync_canvas,
            size=self._sync_canvas,
            width=self._update_text_width,
        )

        self._update_text_width()

    def _update_timestamp_width(
        self,
        _instance,
        texture_size,
    ):
        self._time_lbl.width = max(
            dp(34),
            texture_size[0],
        )

    def _update_text_width(self, *_args):
        if not hasattr(self, "_lbl"):
            return

        available = max(
            dp(40),
            self.width
            - self.padding[0]
            - self.padding[2],
        )

        self._lbl.text_size = (
            available,
            None,
        )

    def _update_text_height(
        self,
        _instance,
        texture_size,
    ):
        if not hasattr(self, "_lbl"):
            return

        self._lbl.height = max(
            sp(18),
            texture_size[1],
        )

    def _sync_canvas(self, *_args):
        if self.width <= 0 or self.height <= 0:
            return

        self._border_rect.pos = (
            self.x - dp(1),
            self.y - dp(1),
        )

        self._border_rect.size = (
            self.width + dp(2),
            self.height + dp(2),
        )

        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size


# -------------------------------------------------------------------------
# Integrated composer Send button
# -------------------------------------------------------------------------

class _SendButton(Widget):
    """Circular Send control with a KivyMD upward-arrow glyph."""

    def __init__(self, on_press=None, **kwargs):
        kwargs.setdefault(
            "size_hint",
            (None, None),
        )

        super().__init__(**kwargs)

        self._on_press = on_press
        self._pressed = False

        with self.canvas.before:

            self._bg_color = Color(
                *_SEND_BG_RGB,
                1.0,
            )

            self._bg = Ellipse()

        self._glyph = MDIcon(
            icon="arrow-up",
            theme_icon_color="Custom",
            icon_color=(1.0, 1.0, 1.0, 1.0),
            theme_font_size="Custom",
            font_size=sp(27),
            halign="center",
            valign="middle",
            size_hint=(None, None),
        )

        self.add_widget(self._glyph)

        self.bind(
            pos=self._redraw,
            size=self._redraw,
        )

        self._redraw()

    def _redraw(self, *_args):
        if self.width <= 0 or self.height <= 0:
            return

        diameter = min(
            self.width,
            self.height,
        )

        self._bg.size = (
            diameter,
            diameter,
        )

        self._bg.pos = (
            self.center_x - diameter * 0.5,
            self.center_y - diameter * 0.5,
        )

        glyph_size = min(
            dp(30),
            diameter * 0.72,
        )

        self._glyph.size = (
            glyph_size,
            glyph_size,
        )

        self._glyph.text_size = (
            glyph_size,
            glyph_size,
        )

        self._glyph.pos = (
            self.center_x - glyph_size * 0.5,
            self.center_y - glyph_size * 0.5,
        )

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False

        self._pressed = True

        Animation.cancel_all(
            self._bg_color,
            "rgba",
        )

        Animation(
            rgba=(*_SEND_BG_PRESSED_RGB, 1.0),
            duration=0.08,
        ).start(self._bg_color)

        Animation.cancel_all(
            self._glyph,
            "icon_color",
        )

        Animation(
            icon_color=(0.86, 0.96, 1.0, 1.0),
            duration=0.08,
        ).start(self._glyph)

        touch.grab(self)
        return True

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return super().on_touch_up(touch)

        touch.ungrab(self)

        was_pressed = self._pressed
        self._pressed = False

        Animation.cancel_all(
            self._bg_color,
            "rgba",
        )

        Animation(
            rgba=(*_SEND_BG_RGB, 1.0),
            duration=0.10,
        ).start(self._bg_color)

        Animation.cancel_all(
            self._glyph,
            "icon_color",
        )

        Animation(
            icon_color=(1.0, 1.0, 1.0, 1.0),
            duration=0.10,
        ).start(self._glyph)

        if (
            was_pressed
            and self.collide_point(*touch.pos)
            and self._on_press
        ):
            try:
                self._on_press()

            except Exception:
                log.exception("Send button callback failed")
                raise

        return True

    def dispose(self):
        Animation.cancel_all(
            self._bg_color,
            "rgba",
        )

        Animation.cancel_all(
            self._glyph,
            "icon_color",
        )

        self._pressed = False
        self._on_press = None


# -------------------------------------------------------------------------
# Header
# -------------------------------------------------------------------------

class _SheetHeader(Widget):
    def __init__(
        self,
        on_drag_start=None,
        on_drag_move=None,
        on_drag_end=None,
        on_close=None,
        on_expand_toggle=None,
        **kwargs,
    ):
        kwargs.setdefault(
            "size_hint",
            (None, None),
        )

        super().__init__(**kwargs)

        self._on_drag_start = on_drag_start
        self._on_drag_move = on_drag_move
        self._on_drag_end = on_drag_end

        self._dragging = False
        self._last_y = 0.0
        self._title_animation = None

        with self.canvas.before:
            self._border_color = Color(
                *_BORDER_RGB,
                0.15,
            )

            self._border_line = Line(
                points=[],
                width=dp(1),
            )

        with self.canvas:
            self._handle_color = Color(
                *_HANDLE_RGB,
                _HANDLE_ALPHA,
            )

            self._handle = RoundedRectangle(
                pos=self.pos,
                size=(0, 0),
                radius=[dp(2)],
            )

        # Existing SYNA wordmark.
        self._title = Label(
            text="S Y N A",
            color=(*_HEADER_TITLE_RGB, 0.98),
            font_size=sp(16),
            bold=False,
            halign="left",
            valign="middle",
            size_hint=(None, None),
            markup=False,
        )

        self.add_widget(self._title)

        self._expand_btn = _IconButton(
            icon="up",
            color=(*_HEADER_BTN_RGB, 0.95),
            on_press=on_expand_toggle,
            size_hint=(None, None),
        )

        self.add_widget(self._expand_btn)

        self._close_btn = _IconButton(
            icon="close",
            color=(0.82, 0.92, 1.0, 0.98),
            on_press=on_close,
            size_hint=(None, None),
        )

        self.add_widget(self._close_btn)

        self.bind(
            pos=self._relayout,
            size=self._relayout,
        )

        self._relayout()

    def set_expand_glyph(self, glyph):
        self._expand_btn.set_icon(
            "down"
            if glyph in ("down", "⌄")
            else "up"
        )

    def start_title_animation(self):
        if self._title_animation is not None:
            return

        pulse = (
            Animation(
                opacity=_TITLE_PULSE_LOW,
                duration=_TITLE_PULSE_SECONDS,
                t="in_out_sine",
            )
            +
            Animation(
                opacity=_TITLE_PULSE_HIGH,
                duration=_TITLE_PULSE_SECONDS,
                t="in_out_sine",
            )
        )

        pulse.repeat = True

        self._title_animation = pulse
        pulse.start(self._title)

    def stop_title_animation(self):
        if self._title_animation is None:
            return

        self._title_animation.cancel(self._title)

        self._title_animation = None
        self._title.opacity = 1.0

    def _relayout(self, *_args):
        if self.width <= 0 or self.height <= 0:
            return

        drag_h = dp(_DRAG_AREA_H_DP)
        row_h = max(
            0.0,
            self.height - drag_h,
        )

        self._border_line.points = [
            self.x,
            self.y,
            self.right,
            self.y,
        ]

        handle_w = dp(_HANDLE_W_DP)
        handle_h = dp(_HANDLE_H_DP)

        self._handle.pos = (
            self.center_x - handle_w * 0.5,
            self.y
            + self.height
            - drag_h
            + (drag_h - handle_h) * 0.5,
        )

        self._handle.size = (
            handle_w,
            handle_h,
        )

        btn_size = dp(_HEADER_BTN_SIZE_DP)
        side_pad = dp(_HEADER_SIDE_PAD_DP)
        gap = dp(_HEADER_BTN_GAP_DP)

        self._close_btn.size = (
            btn_size,
            btn_size,
        )

        self._close_btn.pos = (
            self.right - side_pad - btn_size,
            self.y + (row_h - btn_size) * 0.5,
        )

        self._expand_btn.size = (
            btn_size,
            btn_size,
        )

        self._expand_btn.pos = (
            self._close_btn.x - btn_size - gap,
            self.y + (row_h - btn_size) * 0.5,
        )

        left_pad = dp(_HEADER_LEFT_PAD_DP)

        title_w = max(
            dp(40),
            self._expand_btn.x
            - gap
            - (self.x + left_pad),
        )

        self._title.size = (
            title_w,
            row_h,
        )

        self._title.text_size = self._title.size

        self._title.pos = (
            self.x + left_pad,
            self.y,
        )

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False

        # Let the icon controls receive their own touch events.
        for child in (
            self._expand_btn,
            self._close_btn,
        ):
            if child.collide_point(*touch.pos):
                return child.on_touch_down(touch)

        self._dragging = True
        self._last_y = touch.y

        self._handle_color.rgba = (
            *_HANDLE_RGB,
            _HANDLE_ALPHA_ACTIVE,
        )

        touch.grab(self)

        if self._on_drag_start:
            self._on_drag_start()

        return True

    def on_touch_move(self, touch):
        if touch.grab_current is not self:
            return super().on_touch_move(touch)

        dy = touch.y - self._last_y
        self._last_y = touch.y

        if dy and self._on_drag_move:
            self._on_drag_move(dy)

        return True

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return super().on_touch_up(touch)

        touch.ungrab(self)

        self._dragging = False

        self._handle_color.rgba = (
            *_HANDLE_RGB,
            _HANDLE_ALPHA,
        )

        if self._on_drag_end:
            self._on_drag_end()

        return True

    def dispose(self):
        self.stop_title_animation()
        self._expand_btn.dispose()
        self._close_btn.dispose()


# -------------------------------------------------------------------------
# ChatBox — main visual/content widget
# -------------------------------------------------------------------------

class ChatBox(Widget):
    def __init__(
        self,
        on_close=None,
        on_expand_toggle=None,
        on_drag_start=None,
        on_drag_move=None,
        on_drag_end=None,
        localization_manager=None,
        **kwargs,
    ):
        kwargs.setdefault(
            "size_hint",
            (None, None),
        )

        super().__init__(**kwargs)

        self._disposed = False
        self._mode = "hidden"
        self._send_in_progress = False
        self.localization_manager = localization_manager

        self._message_layout_trigger = None

        # -------------------------------------------------------------
        # Panel surface
        # -------------------------------------------------------------

        with self.canvas.before:

            self._rim_color = Color(
                *_BORDER_RGB,
                _BORDER_ALPHA,
            )

            self._rim = RoundedRectangle(
                radius=[
                    dp(_PANEL_TOP_RADIUS_DP + 1),
                    dp(_PANEL_TOP_RADIUS_DP + 1),
                    0,
                    0,
                ]
            )

            self._bg_color = Color(
                *_PANEL_BG_RGB,
                _PANEL_ALPHA,
            )

            self._bg = RoundedRectangle(
                radius=[
                    dp(_PANEL_TOP_RADIUS_DP),
                    dp(_PANEL_TOP_RADIUS_DP),
                    0,
                    0,
                ]
            )

            self._top_glow_color = Color(
                *_ACCENT_CYAN,
                0.10,
            )

            self._top_glow = Line(
                points=[],
                width=dp(1.2),
                cap="round",
            )

        self.bind(
            pos=self._sync_canvas,
            size=self._sync_canvas,
        )

        # -------------------------------------------------------------
        # Header
        # -------------------------------------------------------------

        self._header = _SheetHeader(
            on_drag_start=on_drag_start,
            on_drag_move=on_drag_move,
            on_drag_end=on_drag_end,
            on_close=on_close,
            on_expand_toggle=on_expand_toggle,
        )

        self.add_widget(self._header)

        # -------------------------------------------------------------
        # Conversation viewport — bottom anchored
        # -------------------------------------------------------------

        self._scroll = ScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
            scroll_y=0.0,
            always_overscroll=False,
            bar_width=dp(2),
            bar_color=(*_ACCENT_CYAN, 0.30),
            bar_inactive_color=(0, 0, 0, 0),
        )

        # This wrapper is never shorter than the viewport.
        # When messages are short, AnchorLayout keeps them at its bottom.
        # When messages are long, it grows to their complete content height.
        self._scroll_content = AnchorLayout(
            anchor_x="center",
            anchor_y="bottom",
            size_hint=(1, None),
        )

        self._messages = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            spacing=dp(2),
        )

        # Actual message content height.
        self._messages.bind(
            minimum_height=self._messages.setter("height")
        )

        # Any content height change schedules one coalesced pass.
        self._messages.bind(
            minimum_height=self._schedule_message_layout
        )

        self._scroll_content.add_widget(
            self._messages
        )

        self._scroll.add_widget(
            self._scroll_content
        )

        self._message_layout_trigger = Clock.create_trigger(
            self._update_message_content_layout,
            0,
        )

        self._scroll.bind(
            size=self._schedule_message_layout,
        )

        self.add_widget(self._scroll)

        # -------------------------------------------------------------
        # Empty state
        # -------------------------------------------------------------

        initial_greeting = (
            self.localization_manager.get("chat.empty.greeting")
            if self.localization_manager is not None
            else "Hello, Sagar"
        )
        initial_greeting_font = (
            self.localization_manager.font_name_for_language(bold=True)
            if self.localization_manager is not None
            else "Roboto"
        )
        self._empty_state = _EmptyStateView(
            text=initial_greeting,
            font_name=initial_greeting_font,
        )
        self.add_widget(self._empty_state)

        # -------------------------------------------------------------
        # Integrated composer
        # -------------------------------------------------------------

        self._composer = BoxLayout(
            orientation="horizontal",
            size_hint=(None, None),
            padding=[
                dp(16),
                0,
                dp(6),
                0,
            ],
            spacing=dp(8),
        )

        with self._composer.canvas.before:

            self._comp_border_color = Color(
                *_COMP_BORDER_RGB
            )

            self._comp_border = RoundedRectangle(
                radius=[dp(28)]
            )

            self._comp_bg_color = Color(
                *_COMP_BG_RGB,
                0.98,
            )

            self._comp_bg = RoundedRectangle(
                radius=[dp(28)]
            )

        self._composer.bind(
            pos=self._sync_composer_canvas,
            size=self._sync_composer_canvas,
        )

        input_hint = (
            self.localization_manager.get("chat.input.placeholder")
            if self.localization_manager is not None
            else "Ask Syna Anything..."
        )
        input_font = (
            self.localization_manager.font_name_for_language()
            if self.localization_manager is not None
            else "Roboto"
        )
        self._text_input = TextInput(
            hint_text=input_hint,
            font_name=input_font,
            multiline=False,
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            foreground_color=(*_TEXT_RGB, 1.0),
            hint_text_color=(*_MUTED_RGB, 0.80),
            cursor_color=(*_ACCENT_CYAN, 1.0),
            cursor_width=dp(1.4),
            padding=[0, dp(18)],
            font_size=sp(15),
            size_hint=(1, 1),
        )

        # Android Enter and on-screen Send share the same handler.
        self._text_input.bind(
            on_text_validate=self._do_send
        )
        if self.localization_manager is not None:
            self._text_input.bind(text=self._on_input_text)

        self._composer.add_widget(
            self._text_input
        )

        # Fixed-size Send button. The horizontal BoxLayout owns its position.
        # center_y=0.5 aligns the 44dp button inside the 56dp capsule.
        self._send_btn = _SendButton(
            on_press=self._do_send,
            size_hint=(None, None),
            pos_hint={"center_y": 0.5},
        )

        self._composer.add_widget(
            self._send_btn
        )

        self.add_widget(self._composer)

        # -------------------------------------------------------------
        # Final layout wiring
        # -------------------------------------------------------------

        self.bind(
            pos=self._relayout_children,
            size=self._relayout_children,
        )

        self._relayout_children()
        self._sync_canvas()

        if self.localization_manager is not None:
            self.localization_manager.subscribe(self._on_locale_changed)
            self.refresh_localized_texts()

    def _on_locale_changed(self, _language):
        self.refresh_localized_texts()

    def refresh_localized_texts(self, *_args):
        """Refresh Chat-owned UI labels only; conversation text is untouched."""
        if self._disposed or self.localization_manager is None:
            return

        localizer = self.localization_manager
        if self._empty_state is not None:
            self._empty_state.set_greeting(
                localizer.get("chat.empty.greeting"),
                localizer.font_name_for_language(bold=True),
            )

        self._text_input.hint_text = localizer.get("chat.input.placeholder")
        self._text_input.font_name = localizer.font_name_for_language()
        self._update_input_font(self._text_input, self._text_input.text)

    def _on_input_text(self, _instance, text):
        self._update_input_font(self._text_input, text)

    def _update_input_font(self, text_input, text):
        if self.localization_manager is None:
            return
        if text:
            font_name = self.localization_manager.font_name_for_text(text)
        else:
            font_name = self.localization_manager.font_name_for_language()
        if text_input.font_name != font_name:
            text_input.font_name = font_name

    # ------------------------------------------------------------------
    # Touch
    # ------------------------------------------------------------------

    def on_touch_down(self, touch):
        if self.opacity <= 0.01 or self._mode == "hidden":
            return False

        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if self.opacity <= 0.01 or self._mode == "hidden":
            return False

        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if self.opacity <= 0.01 or self._mode == "hidden":
            return False

        return super().on_touch_up(touch)

    # ------------------------------------------------------------------
    # Explicit layout preparation
    # ------------------------------------------------------------------

    def prepare_layout(self):
        """Synchronously prepare the first visible frame."""

        if (
            self._disposed
            or self.width <= 0
            or self.height <= 0
        ):
            return False

        self._sync_canvas()
        self._relayout_children()
        self._header._relayout()

        if self._empty_state is not None:
            self._empty_state._update_layout()

        self._sync_composer_canvas()
        self._sync_messages_width()
        self._update_message_content_layout()

        return True

    # ------------------------------------------------------------------
    # Panel geometry
    # ------------------------------------------------------------------

    def _sync_canvas(self, *_args):
        if self.width <= 0 or self.height <= 0:
            return

        self._rim.pos = (
            self.x - dp(1),
            self.y - dp(1),
        )

        self._rim.size = (
            self.width + dp(2),
            self.height + dp(2),
        )

        self._bg.pos = self.pos
        self._bg.size = self.size

        top = self.top - dp(0.6)

        self._top_glow.points = [
            self.x + dp(4),
            top,
            self.right - dp(4),
            top,
        ]

    # ------------------------------------------------------------------
    # Message content sizing and bottom anchoring
    # ------------------------------------------------------------------

    def _sync_messages_width(self, *_args):
        if not hasattr(self, "_scroll_content"):
            return

        viewport_width = max(
            0.0,
            float(self._scroll.width),
        )

        if viewport_width <= 0:
            return

        if abs(
            self._scroll_content.width - viewport_width
        ) > 0.5:

            self._scroll_content.width = viewport_width

        self._schedule_message_layout()

    def _schedule_message_layout(self, *_args):
        """Coalesce content and viewport changes into one layout pass."""

        trigger = self._message_layout_trigger

        if self._disposed or trigger is None:
            return

        trigger()

    def _update_message_content_layout(self, *_args):
        """Keep short conversations bottom anchored and long ones scrollable."""

        if (
            self._disposed
            or not hasattr(self, "_messages")
        ):
            return

        viewport_height = max(
            0.0,
            float(self._scroll.height),
        )

        viewport_width = max(
            0.0,
            float(self._scroll.width),
        )

        minimum_content_height = max(
            0.0,
            float(self._messages.minimum_height),
        )

        # Scroll child must be at least viewport height.
        # AnchorLayout aligns the shorter message column to the bottom.
        content_height = max(
            viewport_height,
            minimum_content_height,
        )

        if abs(
            self._scroll_content.width - viewport_width
        ) > 0.5:

            self._scroll_content.width = viewport_width

        if abs(
            self._scroll_content.height - content_height
        ) > 0.5:

            self._scroll_content.height = content_height

        # Recalculate the anchor and vertical message positions before
        # requesting the bottom scroll position.
        self._scroll_content.do_layout()
        self._messages.do_layout()

        # scroll_y=0 means the bottom of the content.
        self._scroll.scroll_y = 0.0

    # ------------------------------------------------------------------
    # Composer canvas
    # ------------------------------------------------------------------

    def _sync_composer_canvas(self, *_args):
        if (
            self._composer.width <= 0
            or self._composer.height <= 0
        ):
            return

        x, y = self._composer.pos
        w, h = self._composer.size

        self._comp_border.pos = (
            x - dp(1),
            y - dp(1),
        )

        self._comp_border.size = (
            w + dp(2),
            h + dp(2),
        )

        self._comp_bg.pos = self._composer.pos
        self._comp_bg.size = self._composer.size

    # ------------------------------------------------------------------
    # Child layout
    # ------------------------------------------------------------------

    def _relayout_children(self, *_args):
        w, h = self.width, self.height

        if w <= 0 or h <= 0:
            return

        header_h = dp(
            _DRAG_AREA_H_DP + _HEADER_ROW_H_DP
        )

        input_h = dp(_INPUT_AREA_H_DP)

        scroll_h = max(
            0.0,
            h - header_h - input_h,
        )

        # Header.
        self._header.size = (
            w,
            header_h,
        )

        self._header.pos = (
            self.x,
            self.y + h - header_h,
        )

        # Conversation viewport.
        self._scroll.size = (
            w,
            scroll_h,
        )

        self._scroll.pos = (
            self.x,
            self.y + input_h,
        )

        # Greeting occupies the visible conversation area.
        if self._empty_state is not None:

            self._empty_state.size = (
                w,
                scroll_h,
            )

            self._empty_state.pos = (
                self.x,
                self.y + input_h,
            )

        # Composer capsule.
        comp_h = dp(56)
        comp_pad = dp(_INPUT_PAD_DP)

        self._composer.size = (
            max(0.0, w - comp_pad * 2),
            comp_h,
        )

        self._composer.pos = (
            self.x + comp_pad,
            self.y + (input_h - comp_h) * 0.5,
        )

        # Fixed Send button size; BoxLayout positions it using center_y.
        sb = dp(_SEND_BTN_SIZE_DP)

        self._send_btn.size = (
            sb,
            sb,
        )

        # Synchronous BoxLayout pass prevents stale first-frame coordinates.
        self._composer.do_layout()

        self._sync_composer_canvas()
        self._sync_messages_width()
        self._schedule_message_layout()

    # ------------------------------------------------------------------
    # Message API
    # ------------------------------------------------------------------

    def add_message(self, text, sender="user"):
        """Add a chronological message and keep the newest message visible."""

        text = (text or "").strip()

        if not text or self._disposed:
            return False

        # Hide greeting on the first actual conversation message.
        if self._empty_state is not None:

            if self._empty_state.parent is self:
                self.remove_widget(self._empty_state)

            self._empty_state = None

        timestamp = datetime.now().strftime(
            "%I:%M %p"
        ).lstrip("0")

        if not timestamp:
            timestamp = "12:00 PM"

        is_user = sender == "user"

        row = BoxLayout(
            orientation="horizontal",
            size_hint=(1, None),
            padding=[
                dp(_MSG_H_PAD_DP),
                dp(_MSG_V_PAD_DP),
                dp(_MSG_H_PAD_DP),
                dp(_MSG_V_PAD_DP),
            ],
            spacing=dp(8),
        )

        row.bind(
            minimum_height=row.setter("height")
        )

        message_font = (
            self.localization_manager.font_name_for_text(text)
            if self.localization_manager is not None
            else "Roboto"
        )
        bubble = _ChatBubble(
            text,
            is_user,
            timestamp,
            font_name=message_font,
            size_hint=(_BUBBLE_MAX_FRAC, None),
        )

        spacer_fraction = 1.0 - _BUBBLE_MAX_FRAC

        if is_user:

            row.add_widget(
                Widget(
                    size_hint=(spacer_fraction, 1)
                )
            )

            row.add_widget(bubble)

        else:

            avatar_wrap = BoxLayout(
                orientation="vertical",
                size_hint=(None, None),
                width=dp(_AVATAR_SIZE_DP),
                height=dp(_AVATAR_SIZE_DP),
                pos_hint={"top": 1},
            )

            avatar = _SynaAvatar(
                size_hint=(None, None),
                size=(
                    dp(_AVATAR_SIZE_DP),
                    dp(_AVATAR_SIZE_DP),
                ),
            )

            avatar_wrap.add_widget(avatar)

            row.add_widget(avatar_wrap)
            row.add_widget(bubble)

            row.add_widget(
                Widget(
                    size_hint=(spacer_fraction, 1)
                )
            )

        # Kivy vertical BoxLayout:
        # index=0 inserts at the bottom of the layout order.
        # Older messages remain above newer messages.
        self._messages.add_widget(
            row,
            index=0,
        )

        self._schedule_message_layout()
        return True

    # ------------------------------------------------------------------
    # Public state API
    # ------------------------------------------------------------------

    def set_size_mode(self, mode):
        self._mode = mode

        if mode == "hidden":
            self._header.stop_title_animation()

        else:
            self._header.start_title_animation()

    def set_expand_glyph(self, glyph):
        self._header.set_expand_glyph(glyph)

    def focus_input(self):
        if not self._disposed:
            self._text_input.focus = True

    def unfocus_input(self):
        self._text_input.focus = False

    # ------------------------------------------------------------------
    # Disposal
    # ------------------------------------------------------------------

    def dispose(self):
        if self._disposed:
            return

        self._disposed = True
        self._send_in_progress = False

        # Cancel the single coalesced layout event.
        if self._message_layout_trigger is not None:

            self._message_layout_trigger.cancel()
            self._message_layout_trigger = None

        if self.localization_manager is not None:
            self.localization_manager.unsubscribe(self._on_locale_changed)
            self._text_input.unbind(text=self._on_input_text)

        self._header.dispose()
        self._send_btn.dispose()

        self._text_input.unbind(
            on_text_validate=self._do_send
        )

        self._text_input.focus = False
        self.clear_widgets()

    # ------------------------------------------------------------------
    # Sending
    # ------------------------------------------------------------------

    def _do_send(self, *_args):
        """Single send path for Android Enter and the on-screen Send button."""

        if self._disposed or self._send_in_progress:
            return False

        text = (
            self._text_input.text or ""
        ).strip()

        if not text:
            return False

        self._send_in_progress = True

        # Clear before inserting to prevent re-entrant duplicate sends.
        self._text_input.text = ""

        try:

            added = self.add_message(
                text,
                sender="user",
            )

            if not added:
                self._text_input.text = text
                return False

            return True

        except Exception:

            # Preserve the user's draft if message insertion fails.
            self._text_input.text = text

            log.exception(
                "Chat message send failed; input restored"
            )

            raise

        finally:
            self._send_in_progress = False
