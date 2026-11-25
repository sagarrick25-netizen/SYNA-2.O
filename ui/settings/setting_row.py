
"""Reusable Settings menu row for SYNA 2.0.

A lightweight KivyMD-icon row with title, subtitle, divider and press
feedback. The component owns no application navigation; its caller supplies
the on_release callback.
"""

from __future__ import annotations

from typing import Callable

from kivy.animation import Animation
from kivy.graphics import Color, RoundedRectangle, Line
from kivy.metrics import dp, sp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivymd.uix.label import MDIcon


__all__ = ("SettingRow",)


# -------------------------------------------------------------------------
# SYNA settings palette
# -------------------------------------------------------------------------

_TEXT = (0.91, 0.96, 1.00, 1.0)
_MUTED = (0.57, 0.68, 0.79, 1.0)
_CYAN = (0.20, 0.84, 1.00, 1.0)
_RED = (1.00, 0.29, 0.34, 1.0)

_ROW_IDLE = (0.0, 0.0, 0.0, 0.0)
_ROW_PRESSED = (0.12, 0.30, 0.42, 0.30)
_ROW_DESTRUCTIVE_PRESSED = (0.42, 0.08, 0.12, 0.22)

_DIVIDER = (0.38, 0.53, 0.68, 0.20)

_ROW_HEIGHT_DP = 78.0
_ICON_SLOT_WIDTH_DP = 56.0
_ICON_TILE_SIZE_DP = 42.0
_ICON_SIZE_DP = 23.0
_CHEVRON_SLOT_WIDTH_DP = 28.0


class SettingRow(ButtonBehavior, BoxLayout):
    """One selectable Settings entry."""

    def __init__(
        self,
        icon: str,
        title: str,
        subtitle: str = "",
        on_release: Callable[[], None] | None = None,
        destructive: bool = False,
        **kwargs,
    ):
        kwargs.setdefault("orientation", "horizontal")
        kwargs.setdefault("size_hint", (1, None))
        kwargs.setdefault("height", dp(_ROW_HEIGHT_DP))
        kwargs.setdefault("padding", (dp(8), 0, dp(8), 0))
        kwargs.setdefault("spacing", dp(8))

        super().__init__(**kwargs)

        self._callback = on_release
        self._destructive = bool(destructive)
        self._disposed = False

        accent = _RED if self._destructive else _CYAN
        title_color = _RED if self._destructive else _TEXT

        tile_fill = (
            (0.42, 0.08, 0.12, 0.14)
            if self._destructive
            else (0.06, 0.30, 0.43, 0.20)
        )

        self._pressed_fill = (
            _ROW_DESTRUCTIVE_PRESSED
            if self._destructive
            else _ROW_PRESSED
        )

        # Row background and bottom divider.
        with self.canvas.before:
            self._background_color = Color(*_ROW_IDLE)
            self._background = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[dp(12)],
            )

        with self.canvas.after:
            self._divider_color = Color(*_DIVIDER)
            self._divider = Line(
                points=[],
                width=dp(0.7),
            )

        # Icon slot.
        icon_slot = AnchorLayout(
            anchor_x="center",
            anchor_y="center",
            size_hint=(None, 1),
            width=dp(_ICON_SLOT_WIDTH_DP),
        )

        self._icon_tile = Widget(
            size_hint=(None, None),
            size=(
                dp(_ICON_TILE_SIZE_DP),
                dp(_ICON_TILE_SIZE_DP),
            ),
        )

        with self._icon_tile.canvas.before:
            self._tile_color = Color(*tile_fill)
            self._tile_rect = RoundedRectangle(
                pos=self._icon_tile.pos,
                size=self._icon_tile.size,
                radius=[dp(12)],
            )

        self._icon_tile.bind(
            pos=self._sync_tile,
            size=self._sync_tile,
        )

        self._icon = MDIcon(
            icon=icon,
            theme_icon_color="Custom",
            icon_color=accent,
            theme_font_size="Custom",
            font_size=sp(_ICON_SIZE_DP),
            halign="center",
            valign="middle",
            size_hint=(None, None),
            size=(dp(30), dp(30)),
        )

        icon_stack = AnchorLayout(
            anchor_x="center",
            anchor_y="center",
            size_hint=(None, None),
            size=(
                dp(_ICON_TILE_SIZE_DP),
                dp(_ICON_TILE_SIZE_DP),
            ),
        )

        icon_stack.add_widget(self._icon_tile)
        icon_stack.add_widget(self._icon)
        icon_slot.add_widget(icon_stack)

        self.add_widget(icon_slot)

        # Text column.
        text_slot = AnchorLayout(
            anchor_x="left",
            anchor_y="center",
            size_hint=(1, 1),
        )

        self._text_column = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            height=dp(48),
            spacing=dp(2),
        )

        self._title_label = Label(
            text=str(title),
            color=title_color,
            font_size=sp(14),
            bold=True,
            halign="left",
            valign="middle",
            size_hint=(1, None),
            height=dp(23),
            shorten=True,
            shorten_from="right",
            markup=False,
        )

        self._subtitle_label = Label(
            text=str(subtitle),
            color=_MUTED,
            font_size=sp(11.5),
            halign="left",
            valign="middle",
            size_hint=(1, None),
            height=dp(21),
            shorten=True,
            shorten_from="right",
            markup=False,
        )

        self._title_label.bind(
            width=self._sync_label_width
        )

        self._subtitle_label.bind(
            width=self._sync_label_width
        )

        self._text_column.add_widget(self._title_label)
        self._text_column.add_widget(self._subtitle_label)
        text_slot.add_widget(self._text_column)

        self.add_widget(text_slot)

        # Trailing chevron.
        chevron_slot = AnchorLayout(
            anchor_x="center",
            anchor_y="center",
            size_hint=(None, 1),
            width=dp(_CHEVRON_SLOT_WIDTH_DP),
        )

        self._chevron = MDIcon(
            icon="chevron-right",
            theme_icon_color="Custom",
            icon_color=(
                (*_RED[:3], 0.78)
                if self._destructive
                else (0.58, 0.73, 0.86, 0.75)
            ),
            theme_font_size="Custom",
            font_size=sp(19),
            size_hint=(None, None),
            size=(dp(24), dp(24)),
            halign="center",
            valign="middle",
        )

        chevron_slot.add_widget(self._chevron)
        self.add_widget(chevron_slot)

        # Geometry and button-state bindings.
        self.bind(
            pos=self._sync_canvas,
            size=self._sync_canvas,
            state=self._on_state,
        )

        self._sync_canvas()
        self._sync_tile()
        self._sync_label_width()

        self.bind(on_release=self._dispatch_release)

    def _sync_canvas(self, *_args):
        if not hasattr(self, "_background"):
            return

        self._background.pos = self.pos
        self._background.size = self.size

        inset = dp(8)

        self._divider.points = [
            self.x + inset,
            self.y,
            self.right - inset,
            self.y,
        ]

    def _sync_tile(self, *_args):
        if not hasattr(self, "_tile_rect"):
            return

        self._tile_rect.pos = self._icon_tile.pos
        self._tile_rect.size = self._icon_tile.size

    def _sync_label_width(self, *_args):
        if not hasattr(self, "_text_column"):
            return

        width = max(
            0.0,
            self._text_column.width,
        )

        self._title_label.text_size = (
            width,
            self._title_label.height,
        )

        self._subtitle_label.text_size = (
            width,
            self._subtitle_label.height,
        )

    def set_text(
        self,
        title: str,
        subtitle: str = "",
        *,
        font_name: str = "Roboto",
    ) -> None:
        """Refresh localized text in-place without rebuilding the row."""
        if self._disposed:
            return

        selected_font = font_name or "Roboto"
        self._title_label.text = str(title)
        self._subtitle_label.text = str(subtitle)
        self._title_label.font_name = selected_font
        self._subtitle_label.font_name = selected_font
        self._sync_label_width()

    def _on_state(self, _instance, state):
        if self._disposed:
            return

        target = (
            self._pressed_fill
            if state == "down"
            else _ROW_IDLE
        )

        Animation.cancel_all(
            self._background_color,
            "rgba",
        )

        Animation(
            rgba=target,
            duration=0.09,
            t="out_quad",
        ).start(self._background_color)

    def _dispatch_release(self, *_args):
        if self._disposed or self.disabled:
            return

        callback = self._callback

        if callback is not None:
            callback()

    def dispose(self):
        """Cancel visual feedback and release the navigation callback."""

        if self._disposed:
            return

        self._disposed = True
        self._callback = None

        Animation.cancel_all(
            self._background_color,
            "rgba",
        )

        self.unbind(
            on_release=self._dispatch_release
        )
