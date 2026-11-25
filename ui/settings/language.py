"""Responsive Language Settings page for SYNA 2.0.

The three language preferences are staged through SettingsManager and are
persisted only by the existing SettingsScreen Save Changes action.
"""

from __future__ import annotations

from typing import Callable

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView

from core.localization_manager import LocalizationManager


# -----------------------------------------------------------------------------
# SYNA visual tokens
# -----------------------------------------------------------------------------

_TEXT = (0.91, 0.96, 1.00, 1.0)
_MUTED = (0.57, 0.68, 0.79, 1.0)
_CYAN = (0.20, 0.84, 1.00, 1.0)
_CARD = (0.018, 0.032, 0.052, 0.92)
_FIELD = (0.025, 0.055, 0.080, 1.0)
_FIELD_DOWN = (0.035, 0.22, 0.31, 0.88)
_MODAL = (0.035, 0.052, 0.070, 0.99)
_MODAL_BORDER = (0.11, 0.19, 0.24, 1.0)
_OPTION_IDLE = (0.025, 0.045, 0.068, 0.30)
_OPTION_SELECTED = (0.035, 0.22, 0.31, 0.72)

_CARD_RADIUS = dp(13)
_FIELD_HEIGHT = dp(48)
_OPTION_HEIGHT = dp(50)

_SYSTEM_OPTIONS = (
    ("English", "language.option.english"),
    ("Hindi", "language.option.hindi"),
    ("Bengali", "language.option.bengali"),
    ("Tamil", "language.option.tamil"),
)
_CHAT_OPTIONS = _SYSTEM_OPTIONS
_VOICE_OPTIONS = (*_SYSTEM_OPTIONS, ("Mixed", "language.option.mixed"))


# -----------------------------------------------------------------------------
# Compact selector field
# -----------------------------------------------------------------------------

class _SelectorField(ButtonBehavior, BoxLayout):
    """A compact field that opens the language picker modal."""

    def __init__(
        self,
        text: str,
        on_release_callback: Callable[[], None],
        *,
        font_name: str = "Roboto",
        **kwargs,
    ):
        kwargs.setdefault("orientation", "horizontal")
        kwargs.setdefault("size_hint", (1, None))
        kwargs.setdefault("height", _FIELD_HEIGHT)
        kwargs.setdefault("padding", (dp(14), 0, dp(16), 0))
        kwargs.setdefault("spacing", dp(10))
        super().__init__(**kwargs)

        self._callback = on_release_callback
        self._pressed = False

        with self.canvas.before:
            self._bg_color = Color(*_FIELD)
            self._bg = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[dp(11)],
            )

        self._value_label = Label(
            text=text,
            color=_TEXT,
            font_name=font_name or "Roboto",
            font_size=sp(15),
            halign="left",
            valign="middle",
            size_hint=(1, 1),
            markup=False,
        )
        self.add_widget(self._value_label)

        # Draw a chevron rather than using a text glyph, so it is independent
        # of the selected Indic font's glyph coverage.
        with self.canvas.after:
            self._chevron_color = Color(*_CYAN)
            self._chevron = Line(points=(0, 0, 0, 0, 0, 0), width=dp(1.8))

        self.bind(pos=self._sync_graphics, size=self._sync_graphics)
        self._sync_graphics()

    def _sync_graphics(self, *_args):
        if not hasattr(self, "_bg"):
            return
        self._bg.pos = self.pos
        self._bg.size = self.size
        cx = self.right - dp(18)
        cy = self.center_y
        self._chevron.points = (
            cx - dp(5), cy + dp(2),
            cx, cy - dp(3),
            cx + dp(5), cy + dp(2),
        )

    def set_value(self, text: str, font_name: str):
        self._value_label.text = text
        self._value_label.font_name = font_name or "Roboto"

    def on_press(self):
        self._pressed = True
        Animation.cancel_all(self._bg_color, "rgba")
        Animation(rgba=_FIELD_DOWN, duration=0.08, t="out_quad").start(self._bg_color)

    def on_release(self):
        self._pressed = False
        Animation.cancel_all(self._bg_color, "rgba")
        Animation(rgba=_FIELD, duration=0.10, t="out_quad").start(self._bg_color)
        if self._callback is not None:
            self._callback()

    def dispose(self):
        self._callback = None
        Animation.cancel_all(self._bg_color, "rgba")


# -----------------------------------------------------------------------------
# Modal language option
# -----------------------------------------------------------------------------

class _LanguageOption(ButtonBehavior, BoxLayout):
    """One option row inside the centered modal."""

    def __init__(
        self,
        value: str,
        label: str,
        on_select: Callable[[str], None],
        *,
        selected: bool = False,
        font_name: str = "Roboto",
        **kwargs,
    ):
        kwargs.setdefault("orientation", "horizontal")
        kwargs.setdefault("size_hint", (1, None))
        kwargs.setdefault("height", _OPTION_HEIGHT)
        kwargs.setdefault("padding", (dp(12), 0, dp(12), 0))
        kwargs.setdefault("spacing", dp(10))
        super().__init__(**kwargs)

        self.value = value
        self._on_select = on_select
        self._selected = bool(selected)
        self._disposed = False

        with self.canvas.before:
            self._bg_color = Color(*(_OPTION_SELECTED if selected else _OPTION_IDLE))
            self._bg = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[dp(10)],
            )

        self._label = Label(
            text=label,
            color=_TEXT,
            font_name=font_name or "Roboto",
            font_size=sp(15),
            halign="left",
            valign="middle",
            size_hint=(1, 1),
            markup=False,
        )
        self.add_widget(self._label)

        with self.canvas.after:
            self._indicator_color = Color(*_CYAN)
            self._indicator_ring = Line(circle=(0, 0, dp(7)), width=dp(1.5))
            self._indicator_fill_color = Color(*_CYAN)
            self._indicator_fill = Ellipse(pos=(0, 0), size=(0, 0))

        self.bind(pos=self._sync_graphics, size=self._sync_graphics)
        self._sync_graphics()

    def _sync_graphics(self, *_args):
        if not hasattr(self, "_bg"):
            return
        self._bg.pos = self.pos
        self._bg.size = self.size
        center = (self.right - dp(21), self.center_y)
        self._indicator_ring.circle = (*center, dp(7))
        dot = dp(7) if self._selected else 0
        self._indicator_fill.size = (dot, dot)
        self._indicator_fill.pos = (center[0] - dot / 2, center[1] - dot / 2)
        self._indicator_fill_color.a = 1.0 if self._selected else 0.0

    def set_selected(self, selected: bool):
        if self._disposed:
            return
        selected = bool(selected)
        if selected == self._selected:
            return
        self._selected = selected
        target = _OPTION_SELECTED if selected else _OPTION_IDLE
        Animation.cancel_all(self._bg_color, "rgba")
        Animation(rgba=target, duration=0.10, t="out_quad").start(self._bg_color)
        self._sync_graphics()

    def set_label(self, label: str, font_name: str):
        self._label.text = label
        self._label.font_name = font_name or "Roboto"

    def on_release(self):
        if not self._disposed and self._on_select is not None:
            self._on_select(self.value)

    def dispose(self):
        if self._disposed:
            return
        self._disposed = True
        self._on_select = None
        Animation.cancel_all(self._bg_color, "rgba")


class _ModalCloseButton(ButtonBehavior, Label):
    """Small close affordance drawn with a standard UI glyph."""

    def __init__(self, callback: Callable[[], None], **kwargs):
        kwargs.setdefault("text", "×")
        kwargs.setdefault("font_name", "Roboto")
        kwargs.setdefault("font_size", sp(25))
        kwargs.setdefault("color", _MUTED)
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(36), dp(40)))
        super().__init__(**kwargs)
        self._callback = callback

    def on_release(self):
        if self._callback is not None:
            self._callback()

    def dispose(self):
        self._callback = None


class _LanguagePickerModal(ModalView):
    """Centered, responsive modal with an internally scrollable option list."""

    def __init__(
        self,
        *,
        title: str,
        options: tuple[tuple[str, str], ...],
        selected: str,
        localizer: LocalizationManager,
        on_select: Callable[[str], None],
        **kwargs,
    ):
        kwargs.setdefault("size_hint", (1, 1))
        kwargs.setdefault("auto_dismiss", True)
        kwargs.setdefault("background", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("overlay_color", (0.0, 0.0, 0.0, 0.76))
        super().__init__(**kwargs)

        self._localizer = localizer
        self._on_select_callback = on_select
        self._rows: dict[str, _LanguageOption] = {}
        self._disposed = False

        # ModalView is an AnchorLayout; its single panel remains centered in
        # the application window on open and when the window is resized.
        self.anchor_x = "center"
        self.anchor_y = "center"

        self._panel = BoxLayout(
            orientation="vertical",
            size_hint=(None, None),
            padding=(dp(16), dp(14), dp(16), dp(14)),
            spacing=dp(8),
        )
        with self._panel.canvas.before:
            self._panel_bg_color = Color(*_MODAL)
            self._panel_bg = RoundedRectangle(
                pos=self._panel.pos,
                size=self._panel.size,
                radius=[dp(19)],
            )
            self._panel_border_color = Color(*_MODAL_BORDER)
            self._panel_border = Line(
                rounded_rectangle=(
                    self._panel.x,
                    self._panel.y,
                    self._panel.width,
                    self._panel.height,
                    dp(19),
                ),
                width=dp(0.8),
            )
        self._panel.bind(pos=self._sync_panel_graphics, size=self._sync_panel_graphics)

        header = BoxLayout(
            orientation="horizontal",
            size_hint=(1, None),
            height=dp(42),
            spacing=dp(6),
        )
        self._title_label = Label(
            text=title,
            color=_TEXT,
            font_name=localizer.font_name_for_language(bold=True),
            font_size=sp(17),
            bold=True,
            halign="left",
            valign="middle",
            size_hint=(1, 1),
            markup=False,
        )
        self._close_button = _ModalCloseButton(self.dismiss)
        header.add_widget(self._title_label)
        header.add_widget(self._close_button)

        self._options_scroll = ScrollView(
            size_hint=(1, 1),
            do_scroll_x=False,
            do_scroll_y=True,
            bar_width=dp(2),
            bar_color=(*_CYAN[:3], 0.35),
            bar_inactive_color=(0, 0, 0, 0),
            scroll_type=["content", "bars"],
        )
        self._options_box = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            spacing=dp(5),
        )
        self._options_box.bind(minimum_height=self._options_box.setter("height"))
        self._options_scroll.add_widget(self._options_box)

        for value, label_key in options:
            row = _LanguageOption(
                value=value,
                label=localizer.get(label_key),
                selected=(value == selected),
                font_name=localizer.font_name_for_language(),
                on_select=self._choose,
            )
            self._rows[value] = row
            self._options_box.add_widget(row)

        self._panel.add_widget(header)
        self._panel.add_widget(self._options_scroll)
        self.add_widget(self._panel)

        self.bind(size=self._sync_panel_size, on_dismiss=self._on_dismiss)
        self._sync_panel_size()

    def _sync_panel_graphics(self, *_args):
        if not hasattr(self, "_panel_bg"):
            return
        self._panel_bg.pos = self._panel.pos
        self._panel_bg.size = self._panel.size
        self._panel_border.rounded_rectangle = (
            self._panel.x,
            self._panel.y,
            self._panel.width,
            self._panel.height,
            dp(19),
        )

    def _sync_panel_size(self, *_args):
        if self._disposed or self.width <= 0 or self.height <= 0:
            return

        available_width = max(dp(1), self.width - dp(36))
        panel_width = min(dp(420), available_width)

        available_height = max(dp(150), self.height - dp(40))
        max_height = min(self.height * 0.82, available_height)
        fixed_height = dp(42 + 8 + 28)  # header + spacing + vertical padding
        wanted_options_height = len(self._rows) * _OPTION_HEIGHT + max(
            0, len(self._rows) - 1
        ) * dp(5)
        panel_height = min(max_height, fixed_height + wanted_options_height)
        panel_height = max(dp(150), panel_height)

        self._panel.size = (panel_width, panel_height)
        visible_options_height = max(dp(64), panel_height - fixed_height)
        self._options_scroll.do_scroll_y = (
            wanted_options_height > visible_options_height + dp(1)
        )

    def _choose(self, value: str):
        if self._disposed:
            return
        callback = self._on_select_callback
        if callback is not None:
            callback(value)
        self.dismiss()

    def _on_dismiss(self, *_args):
        self.dispose()

    def dispose(self):
        if self._disposed:
            return
        self._disposed = True
        self._on_select_callback = None
        for row in self._rows.values():
            row.dispose()
        self._rows.clear()
        self._close_button.dispose()


# -----------------------------------------------------------------------------
# Language page
# -----------------------------------------------------------------------------

class LanguagePage(BoxLayout):
    """Three independent language preferences, staged until Save Changes."""

    def __init__(
        self,
        settings_manager,
        on_back: Callable[[], None] | None = None,
        on_change: Callable[[], None] | None = None,
        localization_manager: LocalizationManager | None = None,
        **kwargs,
    ):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint", (1, 1))
        kwargs.setdefault("padding", (dp(14), dp(8), dp(14), dp(12)))
        super().__init__(**kwargs)

        if settings_manager is None:
            raise ValueError("LanguagePage requires SettingsManager.")

        self.settings_manager = settings_manager
        self.on_back = on_back
        self.on_change = on_change
        self.localization_manager = localization_manager or LocalizationManager(settings_manager)
        self._owns_localizer = localization_manager is None
        self._disposed = False
        self._sections: dict[str, dict[str, object]] = {}
        self._active_modal: _LanguagePickerModal | None = None
        self._pending_scroll_anchor: float | None = None
        self._scroll_restore_event = None

        self._scroll = ScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
            bar_width=dp(2),
            bar_color=(*_CYAN[:3], 0.35),
            bar_inactive_color=(0, 0, 0, 0),
            scroll_type=["content", "bars"],
        )
        self._content = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            spacing=dp(11),
            padding=(dp(2), dp(4), dp(2), dp(12)),
        )
        self._content.bind(minimum_height=self._content.setter("height"))
        self._scroll.add_widget(self._content)
        self.add_widget(self._scroll)

        self._scroll.bind(size=self._on_scroll_geometry_changed)
        self._content.bind(height=self._on_scroll_geometry_changed)

        self._build_section(
            key="system_language",
            title_key="language.system.title",
            description_key="language.system.description",
            note_key="language.system.hint",
            options=_SYSTEM_OPTIONS,
            getter=self.settings_manager.get_system_language,
            setter=self.settings_manager.set_system_language,
        )
        self._build_section(
            key="chat_language",
            title_key="language.chat.title",
            description_key="language.chat.description",
            note_key="language.chat.hint",
            options=_CHAT_OPTIONS,
            getter=self.settings_manager.get_chat_language,
            setter=self.settings_manager.set_chat_language,
        )
        self._build_section(
            key="voice_live_language",
            title_key="language.voice.title",
            description_key="language.voice.description",
            note_key="language.voice.hint",
            options=_VOICE_OPTIONS,
            getter=self.settings_manager.get_voice_live_language,
            setter=self.settings_manager.set_voice_live_language,
        )

        self.localization_manager.subscribe(self._on_locale_changed)
        self.refresh_localized_texts()

    # ------------------------------------------------------------------
    # Card construction
    # ------------------------------------------------------------------

    def _build_section(
        self,
        *,
        key,
        title_key,
        description_key,
        note_key,
        options,
        getter,
        setter,
    ):
        section = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            padding=(dp(13), dp(11), dp(13), dp(10)),
            spacing=dp(6),
        )
        section.bind(minimum_height=section.setter("height"))

        with section.canvas.before:
            bg_color = Color(*_CARD)
            bg_rect = RoundedRectangle(
                pos=section.pos,
                size=section.size,
                radius=[_CARD_RADIUS],
            )
        section.bind(
            pos=lambda widget, *_: setattr(bg_rect, "pos", widget.pos),
            size=lambda widget, *_: setattr(bg_rect, "size", widget.size),
        )

        title = Label(
            text="",
            color=_TEXT,
            font_size=sp(15),
            bold=True,
            halign="left",
            valign="middle",
            size_hint=(1, None),
            height=dp(26),
            markup=False,
        )
        description = Label(
            text="",
            color=_MUTED,
            font_size=sp(12),
            halign="left",
            valign="middle",
            size_hint=(1, None),
            height=dp(32),
            markup=False,
        )
        field = _SelectorField(
            text="",
            on_release_callback=lambda pref_key=key: self.open_selector(pref_key),
        )
        note = Label(
            text="",
            color=(*_MUTED[:3], 0.90),
            font_size=sp(11),
            halign="left",
            valign="middle",
            size_hint=(1, None),
            height=dp(28),
            markup=False,
        )

        section.add_widget(title)
        section.add_widget(description)
        section.add_widget(field)
        section.add_widget(note)
        self._content.add_widget(section)

        self._bind_wrapped_label(title, minimum=dp(26))
        self._bind_wrapped_label(description, minimum=dp(30))
        self._bind_wrapped_label(note, minimum=dp(24))

        self._sections[key] = {
            "section": section,
            "title": title,
            "title_key": title_key,
            "description": description,
            "description_key": description_key,
            "field": field,
            "note": note,
            "note_key": note_key,
            "options": options,
            "getter": getter,
            "setter": setter,
        }

    @staticmethod
    def _bind_wrapped_label(label: Label, *, minimum: float):
        def update_width(widget, width):
            widget.text_size = (max(0.0, width), None)

        def update_height(widget, texture_size):
            widget.height = max(minimum, texture_size[1] + dp(3))

        label.bind(width=update_width, texture_size=update_height)
        if label.width > 0:
            update_width(label, label.width)

    # ------------------------------------------------------------------
    # Modal selection
    # ------------------------------------------------------------------

    def open_selector(self, preference_key: str):
        if self._disposed:
            return False
        if self._active_modal is not None:
            # Ignore repeated taps until the current modal is dismissed.
            return False

        section = self._sections.get(preference_key)
        if section is None:
            return False

        option_values = section["options"]
        title = self.localization_manager.get(section["title_key"])
        modal = _LanguagePickerModal(
            title=title,
            options=option_values,
            selected=section["getter"](),
            localizer=self.localization_manager,
            on_select=lambda value, key=preference_key: self._on_option_selected(key, value),
            attach_to=self,
        )
        self._active_modal = modal
        modal.bind(on_dismiss=lambda *_: self._clear_active_modal(modal))
        modal.open()
        return True

    def _clear_active_modal(self, modal):
        if self._active_modal is modal:
            self._active_modal = None

    def _on_option_selected(self, preference_key: str, value: str):
        if self._disposed:
            return

        section = self._sections.get(preference_key)
        if section is None:
            return

        getter = section["getter"]
        setter = section["setter"]
        if getter() == value:
            return

        # Capture the visible pixel offset before on_change expands the existing
        # SettingsScreen footer. This preserves the same content location when
        # the parent reduces the page viewport after the first staged change.
        self._capture_scroll_anchor()

        # Stage only. SettingsManager.save() remains owned by SettingsScreen.
        setter(value)
        self._refresh_selector_value(preference_key)

        if callable(self.on_change):
            self.on_change()

        self._schedule_scroll_anchor_restore()

    # ------------------------------------------------------------------
    # Scroll position preservation
    # ------------------------------------------------------------------

    def _scroll_extent(self) -> float:
        return max(0.0, self._content.height - self._scroll.height)

    def _capture_scroll_anchor(self):
        extent = self._scroll_extent()
        scroll_y = min(1.0, max(0.0, self._scroll.scroll_y))
        self._pending_scroll_anchor = (1.0 - scroll_y) * extent

    def _on_scroll_geometry_changed(self, *_args):
        if self._pending_scroll_anchor is not None:
            self._schedule_scroll_anchor_restore()

    def _schedule_scroll_anchor_restore(self):
        if self._disposed or self._pending_scroll_anchor is None:
            return
        if self._scroll_restore_event is not None:
            self._scroll_restore_event.cancel()
        self._scroll_restore_event = Clock.schedule_once(
            self._restore_scroll_anchor,
            0,
        )

    def _restore_scroll_anchor(self, _dt=0):
        self._scroll_restore_event = None
        if self._disposed or self._pending_scroll_anchor is None:
            return

        old_pixel_offset = self._pending_scroll_anchor
        self._pending_scroll_anchor = None
        new_extent = self._scroll_extent()

        if new_extent <= 0:
            # The page now fits; there is no scroll distance to preserve.
            self._scroll.scroll_y = 1.0
            return

        preserved_offset = min(max(0.0, old_pixel_offset), new_extent)
        self._scroll.scroll_y = 1.0 - (preserved_offset / new_extent)

    # ------------------------------------------------------------------
    # Localization
    # ------------------------------------------------------------------

    def _refresh_selector_value(self, preference_key: str):
        section = self._sections.get(preference_key)
        if section is None:
            return
        value = section["getter"]()
        label_key = next(
            (key for option_value, key in section["options"] if option_value == value),
            None,
        )
        if label_key is not None:
            section["field"].set_value(
                self.localization_manager.get(label_key),
                self.localization_manager.font_name_for_language(),
            )

    def _on_locale_changed(self, _language: str):
        self.refresh_localized_texts()

    def refresh_localized_texts(self, *_args):
        if self._disposed:
            return

        # Text texture changes can alter wrapped card heights. Preserve the
        # current pixel anchor across the resulting layout pass as well.
        self._capture_scroll_anchor()

        localizer = self.localization_manager
        regular_font = localizer.font_name_for_language()
        bold_font = localizer.font_name_for_language(bold=True)

        for key, section in self._sections.items():
            section["title"].text = localizer.get(section["title_key"])
            section["title"].font_name = bold_font
            section["description"].text = localizer.get(section["description_key"])
            section["description"].font_name = regular_font
            section["note"].text = localizer.get(section["note_key"])
            section["note"].font_name = regular_font
            self._refresh_selector_value(key)

        self._schedule_scroll_anchor_restore()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def dispose(self):
        if self._disposed:
            return
        self._disposed = True

        self.localization_manager.unsubscribe(self._on_locale_changed)

        if self._scroll_restore_event is not None:
            self._scroll_restore_event.cancel()
            self._scroll_restore_event = None
        self._pending_scroll_anchor = None

        modal = self._active_modal
        self._active_modal = None
        if modal is not None:
            modal.dismiss(animation=False)
            modal.dispose()

        for section in self._sections.values():
            section["field"].dispose()
        self._sections.clear()

        if self._owns_localizer:
            self.localization_manager.dispose()

        self.on_back = None
        self.on_change = None
