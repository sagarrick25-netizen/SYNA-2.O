
"""SYNA 2.0 — Chat Screen controller (bottom-sheet).

Owns one ChatBox and presents it as a native-style mobile bottom sheet.
The sheet is fully measured off-screen before its first opening animation.
"""

from __future__ import annotations

import logging

from kivy.animation import Animation
from kivy.core.window import Window
from kivy.metrics import dp

from ui.chat_box import ChatBox

__all__ = ("ChatController",)

log = logging.getLogger(__name__)


# -------------------------------------------------------------------------
# Geometry
# -------------------------------------------------------------------------

_SIDE_MARGIN_DP = 8.0
_HALF_HEIGHT_FRACTION = 0.50
_FULL_TOP_GAP_DP = 8.0
_MIN_DRAG_HEIGHT_DP = 160.0
_MIN_KEYBOARD_HEIGHT_DP = 140.0


# -------------------------------------------------------------------------
# Animation
# -------------------------------------------------------------------------

_OPEN_DURATION = 0.26
_SNAP_DURATION = 0.18
_CLOSE_DURATION = 0.20

_TWEEN = "out_quart"
_CLOSE_TWEEN = "in_cubic"


# -------------------------------------------------------------------------
# Dismissal
# -------------------------------------------------------------------------

_DISMISS_FRACTION = 0.40


# -------------------------------------------------------------------------
# ChatController
# -------------------------------------------------------------------------

class ChatController:
    """Bottom-sheet controller for :class:`ChatBox`."""

    def __init__(self, parent_layout, localization_manager=None, **kwargs):
        self._parent = parent_layout
        self._localization_manager = localization_manager
        self._disposed = False
        self._mode = "hidden"
        self._keyboard_bound = False
        self._prev_softinput = ""
        self._is_dragging = False

        try:
            self._prev_softinput = getattr(
                Window,
                "softinput_mode",
                "",
            )
        except Exception:
            self._prev_softinput = ""

        self._widget = ChatBox(
            localization_manager=self._localization_manager,
            on_close=self.close,
            on_expand_toggle=self._on_expand_toggle,
            on_drag_start=self._on_drag_start,
            on_drag_move=self._on_drag_move,
            on_drag_end=self._on_drag_end,
            size_hint=(None, None),
        )

        self._widget.opacity = 0.0
        self._widget.disabled = True

        # Establish valid width, height and off-screen position before
        # adding the widget to its parent.
        self._initialize_widget_geometry("half")
        self._widget.set_size_mode("hidden")

        # Child widgets already have valid positions and sizes here.
        self._parent.add_widget(self._widget)
        self._widget.prepare_layout()

        Window.bind(
            size=self._on_window_resize
        )

    # ------------------------------------------------------------------
    # Read-only properties
    # ------------------------------------------------------------------

    @property
    def widget(self):
        return self._widget

    @property
    def is_open(self):
        return self._mode != "hidden"

    @property
    def mode(self):
        return self._mode

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def open_half(self):
        if self._disposed:
            return

        if self._mode == "hidden":
            self._show("half")
        else:
            self._snap_to("half")

    def open_full(self):
        if self._disposed:
            return

        if self._mode == "hidden":
            self._show("full")
        else:
            self._snap_to("full")

    def minimize(self):
        if self._disposed or self._mode == "hidden":
            return

        self._snap_to("half")

    def close(self):
        if self._disposed or self._mode == "hidden":
            return

        self._mode = "hidden"
        self._is_dragging = False

        self._widget.set_size_mode("hidden")
        self._widget.unfocus_input()

        try:
            Window.softinput_mode = self._prev_softinput
        except Exception:
            log.exception(
                "Could not restore Window.softinput_mode"
            )

        Animation.cancel_all(
            self._widget,
            "height",
            "y",
            "opacity",
        )

        # Keep a valid non-zero height while the sheet slides below screen.
        hidden_y = -max(
            self._widget.height,
            dp(1),
        )

        anim = Animation(
            y=hidden_y,
            opacity=0.0,
            duration=_CLOSE_DURATION,
            t=_CLOSE_TWEEN,
        )
        anim.bind(
            on_complete=self._on_close_animation_complete
        )
        anim.start(self._widget)

    def dispose(self):
        if self._disposed:
            return

        self._disposed = True

        Animation.cancel_all(
            self._widget,
            "height",
            "y",
            "opacity",
        )

        Window.unbind(
            size=self._on_window_resize
        )

        self._unbind_keyboard()

        try:
            Window.softinput_mode = self._prev_softinput
        except Exception:
            log.exception(
                "Could not restore Window.softinput_mode"
            )

        self._widget.dispose()

        if self._widget.parent is self._parent:
            self._parent.remove_widget(self._widget)

    # ------------------------------------------------------------------
    # Geometry
    # ------------------------------------------------------------------

    def _half_height(self):
        return max(
            dp(1),
            Window.height * _HALF_HEIGHT_FRACTION,
        )

    def _full_height(self):
        return max(
            dp(1),
            Window.height - dp(_FULL_TOP_GAP_DP),
        )

    def _mode_height(self, mode):
        if mode == "half":
            return self._half_height()

        if mode == "full":
            return self._full_height()

        return 0.0

    def _apply_x_width(self):
        margin = dp(_SIDE_MARGIN_DP)
        width = max(
            dp(50),
            Window.width - 2 * margin,
        )

        self._widget.x = margin
        self._widget.width = width

    def _target_geometry(self, mode, keyboard_height=None):
        target_height = self._mode_height(mode)

        if keyboard_height is None:
            keyboard_height = (
                getattr(Window, "keyboard_height", 0) or 0
            )

        keyboard_height = max(
            0.0,
            float(keyboard_height),
        )

        target_y = (
            keyboard_height
            if keyboard_height > 0
            else 0.0
        )

        if keyboard_height > 0:
            available_height = max(
                0.0,
                Window.height - keyboard_height,
            )

            minimum_height = min(
                dp(_MIN_KEYBOARD_HEIGHT_DP),
                available_height,
            )

            target_height = min(
                target_height,
                available_height,
            )

            target_height = max(
                minimum_height,
                target_height,
            )

        return target_height, target_y

    def _initialize_widget_geometry(self, mode):
        """Set valid positive geometry below the viewport before animation."""

        self._apply_x_width()

        target_height, target_y = self._target_geometry(mode)

        # The sheet starts fully below the viewport, but retains its real
        # height. This means its internal children can lay out correctly.
        self._widget.height = target_height
        self._widget.y = target_y - target_height

        self._widget.prepare_layout()

    # ------------------------------------------------------------------
    # Visibility and animation
    # ------------------------------------------------------------------

    def _show(self, mode):
        if self._disposed:
            return

        self._mode = mode

        # Prepare the complete geometry before making the panel visible.
        self._initialize_widget_geometry(mode)

        self._widget.set_size_mode(mode)
        self._widget.set_expand_glyph(
            "down" if mode == "full" else "up"
        )

        self._widget.opacity = 0.0
        self._widget.disabled = False

        self._bind_keyboard()

        try:
            Window.softinput_mode = ""
        except Exception:
            log.exception(
                "Could not reset Window.softinput_mode"
            )

        target_height, target_y = self._target_geometry(mode)

        self._widget.height = target_height
        self._widget.prepare_layout()

        Animation.cancel_all(
            self._widget,
            "height",
            "y",
            "opacity",
        )

        # Animate only Y and opacity. Height is already correct, so the
        # first opening does not build children from zero-height geometry.
        Animation(
            y=target_y,
            opacity=1.0,
            duration=_OPEN_DURATION,
            t=_TWEEN,
        ).start(self._widget)

    def _finalize_hidden(self):
        if self._mode != "hidden" or self._disposed:
            return

        self._widget.opacity = 0.0
        self._widget.disabled = True
        self._widget.y = -max(
            self._widget.height,
            dp(1),
        )

        self._unbind_keyboard()

    def _on_close_animation_complete(self, *_args):
        self._finalize_hidden()

    def _snap_to(self, mode):
        if self._disposed:
            return

        target_height, target_y = self._target_geometry(mode)

        self._mode = mode
        self._widget.set_size_mode(mode)
        self._widget.set_expand_glyph(
            "down" if mode == "full" else "up"
        )

        Animation.cancel_all(
            self._widget,
            "height",
            "y",
        )

        Animation(
            height=target_height,
            y=target_y,
            duration=_SNAP_DURATION,
            t=_TWEEN,
        ).start(self._widget)

    # ------------------------------------------------------------------
    # Expand / drag
    # ------------------------------------------------------------------

    def _on_expand_toggle(self):
        if self._disposed:
            return

        if self._mode == "full":
            self.minimize()

        elif self._mode == "half":
            self.open_full()

        else:
            self.open_half()

    def _on_drag_start(self):
        if self._disposed:
            return

        self._is_dragging = True

        Animation.cancel_all(
            self._widget,
            "height",
            "y",
        )

    def _on_drag_move(self, dy):
        if self._disposed:
            return

        minimum_height = dp(_MIN_DRAG_HEIGHT_DP)

        keyboard_height = (
            getattr(Window, "keyboard_height", 0) or 0
        )

        available_height = max(
            0.0,
            Window.height - keyboard_height,
        )

        maximum_height = min(
            self._full_height(),
            available_height,
        )
        maximum_height = max(
            minimum_height,
            maximum_height,
        )

        new_height = self._widget.height + dy

        self._widget.height = min(
            maximum_height,
            max(minimum_height, new_height),
        )

    def _on_drag_end(self):
        if self._disposed:
            return

        self._is_dragging = False

        height = self._widget.height

        half_height, _ = self._target_geometry("half")
        full_height, _ = self._target_geometry("full")

        if height < half_height * _DISMISS_FRACTION:
            self.close()

        elif height < (half_height + full_height) * 0.5:
            self._snap_to("half")

        else:
            self._snap_to("full")

    # ------------------------------------------------------------------
    # Window resize / keyboard lifecycle
    # ------------------------------------------------------------------

    def _bind_keyboard(self):
        if self._keyboard_bound or self._disposed:
            return

        Window.bind(
            keyboard_height=self._on_keyboard_height
        )
        self._keyboard_bound = True

    def _unbind_keyboard(self):
        if not self._keyboard_bound:
            return

        Window.unbind(
            keyboard_height=self._on_keyboard_height
        )
        self._keyboard_bound = False

    def _on_window_resize(self, *_args):
        if self._disposed:
            return

        self._apply_x_width()

        if self._mode == "hidden":
            Animation.cancel_all(
                self._widget,
                "height",
                "y",
                "opacity",
            )

            self._widget.opacity = 0.0
            self._widget.disabled = True
            self._initialize_widget_geometry("half")
            return

        Animation.cancel_all(
            self._widget,
            "height",
            "y",
        )

        target_height, target_y = self._target_geometry(
            self._mode
        )

        self._widget.height = target_height
        self._widget.y = target_y
        self._widget.prepare_layout()

    def _on_keyboard_height(self, _window, keyboard_height):
        if self._disposed or self._mode == "hidden":
            return

        keyboard_height = max(
            0.0,
            float(keyboard_height or 0),
        )

        if self._is_dragging:
            self._widget.y = keyboard_height
            return

        Animation.cancel_all(
            self._widget,
            "height",
            "y",
        )

        target_height, target_y = self._target_geometry(
            self._mode,
            keyboard_height,
        )

        self._widget.height = target_height
        self._widget.y = target_y
        self._widget.prepare_layout()
