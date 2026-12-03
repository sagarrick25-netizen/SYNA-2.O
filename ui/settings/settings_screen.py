"""SYNA 2.0 modular Settings overlay.

This screen is owned by the existing SynaRoot. It does not create an MDApp,
SynaRoot, Window, or a second navigation root.

Page contracts:
    LanguagePage(settings_manager=..., on_back=..., on_change=...)
    DiagnosticsPage(diagnostics_manager=..., on_back=...)

Reusable row contract:
    SettingRow(icon=..., title=..., subtitle=..., on_release=...,
               destructive=False)
"""

from __future__ import annotations

import importlib
import logging
from typing import Callable

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from kivymd.uix.label import MDIcon


log = logging.getLogger(__name__)


# -------------------------------------------------------------------------
# DESIGN TOKENS
# -------------------------------------------------------------------------

_BG = (0.008, 0.012, 0.022, 1.0)

_TEXT = (0.91, 0.96, 1.00, 1.0)
_MUTED = (0.57, 0.68, 0.79, 1.0)

_CYAN = (0.20, 0.84, 1.00, 1.0)
_RED = (1.00, 0.29, 0.34, 1.0)

_OPEN_DURATION = 0.30
_CLOSE_DURATION = 0.24
_SLIDE_FRACTION = 0.10

# Responsive menu/footer metrics (all values are dp).
_HEADER_HEIGHT_DP = 64.0
_FOOTER_HEIGHT_DP = 84.0
_ROW_HEIGHT_MAX_DP = 78.0
_ROW_HEIGHT_MIN_DP = 64.0
_MENU_VERTICAL_PADDING_DP = 12.0


# -------------------------------------------------------------------------
# MENU CONFIGURATION
# -------------------------------------------------------------------------

_MENU_ITEMS = (
    (
        "language",
        "translate",
        "Language",
        "English, Hindi, Bengali, Tamil",
        False,
    ),
    (
        "sound_vibration",
        "volume-high",
        "Sound & Vibration",
        "AI sound, alerts, vibration",
        False,
    ),
    (
        "voice",
        "microphone",
        "Voice",
        "Voice type & input/output language",
        False,
    ),
    (
        "profile",
        "account-circle",
        "Profile Info",
        "Nickname, about you, custom instructions",
        False,
    ),
    (
        "notifications",
        "bell-outline",
        "Notifications",
        "Alerts, alarms, updates",
        False,
    ),
    (
        "data_safety",
        "shield-lock-outline",
        "Data Safety & Control",
        "Chat access & delete control",
        False,
    ),
    (
        "diagnostics",
        "bug-outline",
        "Diagnostics",
        "Runtime errors and application health",
        False,
    ),
    (
        "memory",
        "brain",
        "Memory",
        "Control what Syna remembers",
        False,
    ),
    (
        "about",
        "information-outline",
        "About",
        "Help, terms, version, updates",
        False,
    ),
    (
        "reset_app",
        "restore",
        "Reset App",
        "Reset supported app preferences",
        True,
    ),
)

_MENU_TRANSLATION_KEYS = {
    "language": ("settings.language", "settings.language.subtitle"),
    "sound_vibration": ("settings.sound_vibration", "settings.sound_vibration.subtitle"),
    "voice": ("settings.voice", "settings.voice.subtitle"),
    "profile": ("settings.profile", "settings.profile.subtitle"),
    "notifications": ("settings.notifications", "settings.notifications.subtitle"),
    "data_safety": ("settings.data_safety", "settings.data_safety.subtitle"),
    "diagnostics": ("settings.diagnostics", "settings.diagnostics.subtitle"),
    "memory": ("settings.memory", "settings.memory.subtitle"),
    "about": ("settings.about", "settings.about.subtitle"),
    "reset_app": ("settings.reset_app", "settings.reset_app.subtitle"),
}


# -------------------------------------------------------------------------
# INTERNAL ICON ACTION
# -------------------------------------------------------------------------

class _IconAction(ButtonBehavior, MDIcon):
    """Small KivyMD icon action with an explicit custom colour."""

    def __init__(
        self,
        icon: str,
        callback: Callable[[], None],
        *,
        color=_CYAN,
        font_size=sp(23),
        **kwargs,
    ):
        kwargs.setdefault(
            "size_hint",
            (None, None),
        )

        super().__init__(
            icon=icon,
            theme_icon_color="Custom",
            icon_color=color,
            theme_font_size="Custom",
            font_size=font_size,
            halign="center",
            valign="middle",
            **kwargs,
        )

        self._callback = callback
        self.bind(on_release=self._dispatch)

    def _dispatch(self, *_args):
        if self._callback is not None:
            self._callback()

    def dispose(self):
        self._callback = None
        self.unbind(on_release=self._dispatch)


# -------------------------------------------------------------------------
# TEMPORARY COMING SOON PAGE
# -------------------------------------------------------------------------

class _InfoPage(BoxLayout):
    """Localized placeholder for Settings modules not implemented yet."""

    def __init__(
        self,
        title: str,
        subtitle: str,
        on_back: Callable[[], None],
        localization_manager=None,
        title_key: str | None = None,
        subtitle_key: str | None = None,
    ):
        super().__init__(
            orientation="vertical",
            padding=(dp(24), dp(26), dp(24), dp(20)),
            spacing=dp(12),
        )

        self.localization_manager = localization_manager
        self._title_key = title_key
        self._subtitle_key = subtitle_key
        self._title_fallback = title
        self._subtitle_fallback = subtitle

        self.add_widget(Widget(size_hint=(1, 0.25)))

        self._title_label = Label(
            text=title,
            color=_TEXT,
            font_size=sp(21),
            bold=True,
            size_hint=(1, None),
            height=dp(34),
            halign="center",
            valign="middle",
        )
        self.add_widget(self._title_label)

        self._description_label = Label(
            text=subtitle,
            color=_MUTED,
            font_size=sp(14),
            size_hint=(1, None),
            height=dp(54),
            halign="center",
            valign="middle",
        )
        self.add_widget(self._description_label)

        self._status_label = Label(
            text="This section is not implemented yet.",
            color=(*_CYAN[:3], 0.88),
            font_size=sp(13),
            size_hint=(1, None),
            height=dp(30),
            halign="center",
            valign="middle",
        )
        self.add_widget(self._status_label)
        self.add_widget(Widget(size_hint=(1, 0.75)))
        self.refresh_localized_texts()

    def refresh_localized_texts(self, *_args):
        localizer = self.localization_manager
        if localizer is None:
            return
        self._title_label.text = localizer.get(self._title_key) if self._title_key else self._title_fallback
        self._description_label.text = localizer.get(self._subtitle_key) if self._subtitle_key else self._subtitle_fallback
        self._status_label.text = localizer.get("settings.placeholder.not_ready")
        regular_font = localizer.font_name_for_language()
        bold_font = localizer.font_name_for_language(bold=True)
        self._title_label.font_name = bold_font
        self._description_label.font_name = regular_font
        self._status_label.font_name = regular_font


# -------------------------------------------------------------------------
# SETTINGS SCREEN
# -------------------------------------------------------------------------

class SettingsScreen(FloatLayout):
    """Full-screen Settings overlay attached to the existing SynaRoot.

    Usage:

        screen = SettingsScreen(
            settings_manager=manager,
            on_close=callback,
        )

        root.add_widget(screen)
        screen.open()

    The full-screen root is animated independently from the Chat overlay.
    Child geometry follows the root position and size bindings.
    """

    def __init__(
        self,
        settings_manager,
        diagnostics_manager=None,
        localization_manager=None,
        on_close: Callable[[], None] | None = None,
        on_saved: Callable[[], None] | None = None,
        **kwargs,
    ):
        kwargs.setdefault(
            "size_hint",
            (None, None),
        )

        super().__init__(**kwargs)

        if settings_manager is None:
            raise ValueError(
                "SettingsScreen requires a SettingsManager instance."
            )

        self.settings_manager = settings_manager
        self.diagnostics_manager = diagnostics_manager
        self.localization_manager = localization_manager

        self._on_close_callback = on_close
        self._on_saved_callback = on_saved

        self._disposed = False
        self._opened = False
        self._closing = False

        self.opacity = 0.0
        self.disabled = True

        self._transition_generation = 0
        self._bound_parent = None

        self._current_page = "menu"
        self._current_title_key = "settings.title"
        self._menu_view = None
        self._menu_entries = None
        self._menu_rows = []
        self._scroll_policy_event = None
        self._active_page = None
        self._setting_row_class = None

        # Full-screen black background.
        with self.canvas.before:
            self._background_color = Color(*_BG)
            self._background = Rectangle(
                pos=self.pos,
                size=self.size,
            )

        self.bind(
            pos=self._sync_background,
            size=self._sync_background,
        )

        # Build UI.
        self._build_header()
        self._build_body_host()
        self._build_footer()
        self._build_menu_view()

        self.add_widget(self._header)
        self.add_widget(self._body_host)
        self.add_widget(self._footer)

        self._body_host.add_widget(
            self._menu_view
        )

        self.bind(
            pos=self._layout_children,
            size=self._layout_children,
        )

        if self.localization_manager is not None:
            self.localization_manager.subscribe(self._on_locale_changed)

        self._refresh_save_state()
        self.refresh_localized_texts()
        self._sync_background()

    # ------------------------------------------------------------------
    # PARENT LIFECYCLE
    # ------------------------------------------------------------------

    def on_parent(self, _instance, parent):

        old_parent = self._bound_parent

        if old_parent is not None:
            old_parent.unbind(
                size=self._on_parent_geometry,
                pos=self._on_parent_geometry,
            )

            self._bound_parent = None

        if parent is not None:

            self._bound_parent = parent

            parent.bind(
                size=self._on_parent_geometry,
                pos=self._on_parent_geometry,
            )

            self._sync_parent_geometry()

    def _on_parent_geometry(self, *_args):
        self._sync_parent_geometry()

    def _sync_parent_geometry(self):

        parent = self.parent

        if parent is None:
            return

        if not self._opened and not self._closing:
            self.size = parent.size
            self.pos = parent.pos

        else:
            # Preserve an active slide animation during resize.
            self.size = parent.size

        self._layout_children()

    # ------------------------------------------------------------------
    # GEOMETRY
    # ------------------------------------------------------------------

    def _layout_children(self, *_args):

        if self.width <= 0 or self.height <= 0:
            return

        header_h = dp(_HEADER_HEIGHT_DP)
        footer_h = (
            self._footer.height
            if hasattr(self, "_footer")
            else 0.0
        )
        footer_h = max(0.0, min(footer_h, self.height - header_h))

        header_y = self.y + self.height - header_h
        body_h = max(0.0, self.height - header_h - footer_h)

        self._header.size = (
            self.width,
            header_h,
        )
        self._header.pos = (
            self.x,
            header_y,
        )

        self._body_host.size = (
            self.width,
            body_h,
        )
        self._body_host.pos = (
            self.x,
            self.y + footer_h,
        )

        self._footer.size = (
            self.width,
            footer_h,
        )
        self._footer.pos = (
            self.x,
            self.y,
        )

        # The title is centered against the full screen width, not the
        # remaining BoxLayout space left between the navigation buttons.
        title_width = max(0.0, self.width - dp(120))
        self._header_title.size = (
            title_width,
            header_h,
        )
        self._header_title.pos = (
            self.x + (self.width - title_width) / 2.0,
            header_y,
        )
        self._header_title.text_size = (
            title_width,
            header_h,
        )

        self._back_button.pos = (
            self.x + dp(12),
            header_y + (header_h - self._back_button.height) / 2.0,
        )
        self._close_button.pos = (
            self.right - dp(16) - self._close_button.width,
            header_y + (header_h - self._close_button.height) / 2.0,
        )

        self._sync_background()
        self._sync_footer_background()

        # The ScrollView always occupies only the body viewport. Its content
        # height is adjusted separately so it cannot paint behind header/footer.
        if self._menu_rows and self._current_page == "menu":
            self._fit_menu_rows(body_h)

        self._schedule_scroll_policy()

    def _sync_background(self, *_args):
        self._background.pos = self.pos
        self._background.size = self.size

    # ------------------------------------------------------------------
    # HEADER
    # ------------------------------------------------------------------

    def _build_header(self):

        self._header = FloatLayout(
            size_hint=(None, None),
        )

        self._back_button = _IconAction(
            "arrow-left",
            self.go_back,
            color=_TEXT,
            font_size=sp(22),
            size=(dp(42), dp(48)),
        )

        self._back_button.opacity = 0.0
        self._back_button.disabled = True

        self._header_title = Label(
            text="SETTINGS",
            color=_TEXT,
            font_size=sp(17),
            bold=False,
            halign="center",
            valign="middle",
            size_hint=(None, None),
        )

        self._close_button = _IconAction(
            "close",
            self.close,
            color=_TEXT,
            font_size=sp(24),
            size=(dp(44), dp(48)),
        )

        self._header.add_widget(self._back_button)
        self._header.add_widget(self._header_title)
        self._header.add_widget(self._close_button)

    # ------------------------------------------------------------------
    # BODY
    # ------------------------------------------------------------------

    def _build_body_host(self):

        self._body_host = FloatLayout(
            size_hint=(None, None)
        )

    # ------------------------------------------------------------------
    # FOOTER
    # ------------------------------------------------------------------

    def _build_footer(self):

        self._footer = BoxLayout(
            orientation="vertical",
            size_hint=(None, None),
            height=0,
            padding=(
                dp(18),
                dp(4),
                dp(18),
                dp(8),
            ),
            spacing=dp(4),
        )

        # Opaque background prevents menu content from showing through.
        with self._footer.canvas.before:
            self._footer_bg_color = Color(*_BG)
            self._footer_bg = Rectangle(
                pos=self._footer.pos,
                size=self._footer.size,
            )

        self._footer.bind(
            pos=self._sync_footer_background,
            size=self._sync_footer_background,
        )

        self._save_status = Label(
            text="",
            color=_MUTED,
            font_size=sp(11),
            size_hint=(1, None),
            height=dp(16),
            halign="center",
            valign="middle",
            opacity=0.0,
        )

        self._save_button = Button(
            text="Save Changes",
            size_hint=(1, None),
            height=dp(44),
            background_normal="",
            background_down="",
            background_color=(0.04, 0.48, 0.68, 1.0),
            color=_TEXT,
            font_size=sp(14),
            bold=True,
            opacity=0.0,
            disabled=True,
        )

        self._save_button.bind(
            on_release=self.save_changes
        )

        self._footer.add_widget(self._save_status)
        self._footer.add_widget(self._save_button)

    def _sync_footer_background(self, *_args):
        if not hasattr(self, "_footer_bg"):
            return

        self._footer_bg.pos = self._footer.pos
        self._footer_bg.size = self._footer.size

    # ------------------------------------------------------------------
    # REUSABLE ROW COMPONENT
    # ------------------------------------------------------------------

    def _load_setting_row_class(self):

        if self._setting_row_class is not None:
            return self._setting_row_class

        try:
            module = importlib.import_module(
                "ui.settings.setting_row"
            )

            row_class = getattr(
                module,
                "SettingRow",
            )

        except (ImportError, AttributeError) as exc:

            raise RuntimeError(
                "SettingsScreen requires ui/settings/setting_row.py. "
                "Create that reusable component before opening Settings."
            ) from exc

        self._setting_row_class = row_class

        return row_class

    # ------------------------------------------------------------------
    # MAIN MENU
    # ------------------------------------------------------------------

    def _build_menu_view(self):

        row_class = self._load_setting_row_class()

        scroll = ScrollView(
            size_hint=(1, 1),
            pos=(0, 0),
            do_scroll_x=False,
            do_scroll_y=True,
            bar_width=dp(2),
            bar_color=(*_CYAN[:3], 0.35),
            bar_inactive_color=(0, 0, 0, 0),
            scroll_type=["content", "bars"],
        )

        entries = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            spacing=0,
            padding=(
                dp(14),
                dp(6),
                dp(14),
                dp(6),
            ),
        )

        entries.bind(
            minimum_height=entries.setter("height")
        )
        entries.bind(
            minimum_height=lambda *_: self._schedule_scroll_policy()
        )

        self._menu_rows = []

        for (
            key,
            icon,
            title,
            subtitle,
            destructive,
        ) in _MENU_ITEMS:

            callback = (
                lambda selected=key:
                self.open_page(selected)
            )

            row = row_class(
                icon=icon,
                title=title,
                subtitle=subtitle,
                on_release=callback,
                destructive=destructive,
            )

            self._menu_rows.append(row)
            entries.add_widget(row)

        scroll.add_widget(entries)
        scroll.bind(
            size=lambda *_: self._schedule_scroll_policy()
        )

        self._menu_entries = entries
        self._menu_view = scroll

    def _fit_menu_rows(self, body_height: float) -> None:
        """Fit all ten rows when possible; otherwise keep a safe row height."""

        if not self._menu_rows or self._menu_entries is None:
            return

        vertical_padding = dp(_MENU_VERTICAL_PADDING_DP)
        usable_height = max(0.0, body_height - vertical_padding)

        ideal_height = usable_height / len(self._menu_rows)
        row_height = min(
            dp(_ROW_HEIGHT_MAX_DP),
            max(dp(_ROW_HEIGHT_MIN_DP), ideal_height),
        )

        for row in self._menu_rows:
            if abs(row.height - row_height) > 0.5:
                row.height = row_height

    def _schedule_scroll_policy(self) -> None:
        """Re-check overflow after Kivy has recalculated BoxLayout geometry."""

        if self._disposed or self._menu_view is None:
            return

        if self._scroll_policy_event is not None:
            self._scroll_policy_event.cancel()

        self._scroll_policy_event = Clock.schedule_once(
            self._update_scroll_policy,
            0,
        )

    def _update_scroll_policy(self, _dt=0) -> None:
        self._scroll_policy_event = None

        if (
            self._disposed
            or self._menu_view is None
            or self._menu_entries is None
        ):
            return

        if self._current_page != "menu":
            return

        content_height = max(
            self._menu_entries.height,
            self._menu_entries.minimum_height,
        )
        viewport_height = self._menu_view.height

        needs_scroll = content_height > viewport_height + dp(1)
        self._menu_view.do_scroll_y = needs_scroll

        if not needs_scroll:
            self._menu_view.scroll_y = 1.0

    # ------------------------------------------------------------------
    # OPEN ANIMATION
    # ------------------------------------------------------------------

    def open(self):
        """Open after the owner adds this widget to SynaRoot."""

        if self._disposed:
            raise RuntimeError(
                "Cannot open a disposed SettingsScreen."
            )

        if self.parent is None:
            raise RuntimeError(
                "Add SettingsScreen to the existing SynaRoot "
                "before calling open()."
            )

        if self._opened and not self._closing:
            return False

        self._transition_generation += 1
        self._closing = False

        self._sync_parent_geometry()

        Animation.cancel_all(
            self,
            "opacity",
            "y",
        )

        base_y = self.y

        offset = min(
            dp(110),
            self.height * _SLIDE_FRACTION,
        )

        self.opacity = 0.0
        self.y = base_y - offset
        self.disabled = False

        self._layout_children()
        self._opened = True

        animation = Animation(
            y=base_y,
            opacity=1.0,
            duration=_OPEN_DURATION,
            t="out_cubic",
        )

        animation.start(self)

        return True

    # ------------------------------------------------------------------
    # CLOSE ANIMATION
    # ------------------------------------------------------------------

    def close(self, *_args):

        if (
            self._disposed
            or not self._opened
            or self._closing
        ):
            return False

        self._transition_generation += 1
        generation = self._transition_generation

        self._closing = True

        Animation.cancel_all(
            self,
            "opacity",
            "y",
        )

        offset = min(
            dp(110),
            self.height * _SLIDE_FRACTION,
        )

        target_y = self.y - offset

        animation = Animation(
            y=target_y,
            opacity=0.0,
            duration=_CLOSE_DURATION,
            t="in_cubic",
        )

        animation.bind(
            on_complete=lambda *_:
            self._finish_close(generation)
        )

        animation.start(self)

        return True

    def _finish_close(self, generation):

        if (
            generation != self._transition_generation
            or self._disposed
        ):
            return

        self._opened = False
        self._closing = False
        self.opacity = 0.0
        self.disabled = True

        # Keep the Settings widget tree alive for reuse.
        callback = self._on_close_callback

        if callback is not None:
            callback()

    # ------------------------------------------------------------------
    # PAGE NAVIGATION
    # ------------------------------------------------------------------

    def open_page(self, key: str):

        if self._disposed:
            return False

        if key == "language":
            return self._open_language_page()

        if key == "diagnostics":
            return self._open_diagnostics_page()

        if key == "about":
            return self._open_about_page()

        titles = {item[0]: item[2] for item in _MENU_ITEMS}
        title_key = _MENU_TRANSLATION_KEYS.get(key, ("settings.title", ""))[0]
        title = (
            self.localization_manager.get(title_key)
            if self.localization_manager is not None
            else titles.get(key, "Settings")
        )

        page = _InfoPage(
            title,
            "This settings module will be implemented in its own file.",
            self.go_back,
            localization_manager=self.localization_manager,
            title_key=title_key,
            subtitle_key="settings.placeholder.description",
        )

        self._show_page(page, title, title_key=title_key)

        return True

    def _set_header_title_text(self, title: str) -> None:
        if not self._disposed:
            self._header_title.text = str(title).upper()

    # ---------------------------------------------------------
    # ABOUT
    # ---------------------------------------------------------

    def _open_about_page(self):

        try:
            module = importlib.import_module(
                "ui.settings.about"
            )

            page_class = getattr(
                module,
                "AboutPage",
            )

        except ModuleNotFoundError as exc:

            if exc.name != "ui.settings.about":
                raise

            log.info(
                "About page has not been added yet."
            )

            page_class = None

        except AttributeError:
            page_class = None

        if page_class is None:

            page = _InfoPage(
                "About",
                "The About page module is not available yet.",
                self.go_back,
                localization_manager=self.localization_manager,
                title_key="settings.about",
                subtitle_key="settings.placeholder.description",
            )

        else:

            try:
                page = page_class(
                    diagnostics_manager=self.diagnostics_manager,
                    on_back=self.go_back,
                    localization_manager=self.localization_manager,
                    on_title_change=self._set_header_title_text,
                )
            except TypeError:
                page = page_class(
                    diagnostics_manager=self.diagnostics_manager,
                    on_back=self.go_back,
                    localization_manager=self.localization_manager,
                )

        title = (
            self.localization_manager.get("settings.about")
            if self.localization_manager is not None
            else "About"
        )
        self._show_page(page, title, title_key="settings.about")

        return True

    # ---------------------------------------------------------
    # LANGUAGE
    # ---------------------------------------------------------

    def _open_language_page(self):

        try:
            module = importlib.import_module(
                "ui.settings.language"
            )

            page_class = getattr(
                module,
                "LanguagePage",
            )

        except ModuleNotFoundError as exc:

            if exc.name != "ui.settings.language":
                raise

            log.info(
                "Language page has not been added yet."
            )

            page_class = None

        except AttributeError:
            page_class = None

        if page_class is None:

            page = _InfoPage(
                "Language",
                "The Language page module is not available yet.",
                self.go_back,
                localization_manager=self.localization_manager,
                title_key="language.page.title",
                subtitle_key="settings.placeholder.description",
            )

        else:

            page = page_class(
                settings_manager=self.settings_manager,
                on_back=self.go_back,
                on_change=self._refresh_save_state,
                localization_manager=self.localization_manager,
            )

        title = (
            self.localization_manager.get("language.page.title")
            if self.localization_manager is not None
            else "Language"
        )
        self._show_page(page, title, title_key="language.page.title")

        return True

    # ---------------------------------------------------------
    # DIAGNOSTICS
    # ---------------------------------------------------------

    def _open_diagnostics_page(self):

        if self.diagnostics_manager is None:

            page = _InfoPage(
                "Diagnostics",
                "DiagnosticsManager has not been connected yet.",
                self.go_back,
                localization_manager=self.localization_manager,
                title_key="settings.diagnostics",
                subtitle_key="settings.diagnostics.not_connected",
            )
            title = (
                self.localization_manager.get("settings.diagnostics")
                if self.localization_manager is not None
                else "Diagnostics"
            )
            self._show_page(page, title, title_key="settings.diagnostics")

            return True

        try:
            module = importlib.import_module(
                "ui.settings.diagnostics"
            )

            page_class = getattr(
                module,
                "DiagnosticsPage",
            )

        except ModuleNotFoundError as exc:

            if exc.name != "ui.settings.diagnostics":
                raise

            log.info(
                "Diagnostics page has not been added yet."
            )

            page_class = None

        except AttributeError:
            page_class = None

        if page_class is None:

            page = _InfoPage(
                "Diagnostics",
                "The Diagnostics page module is not available yet.",
                self.go_back,
                localization_manager=self.localization_manager,
                title_key="settings.diagnostics",
                subtitle_key="settings.diagnostics.not_connected",
            )

        else:

            page = page_class(
                diagnostics_manager=self.diagnostics_manager,
                on_back=self.go_back,
                localization_manager=self.localization_manager,
            )

        title = (
            self.localization_manager.get("settings.diagnostics")
            if self.localization_manager is not None
            else "Diagnostics"
        )
        self._show_page(page, title, title_key="settings.diagnostics")

        return True

    # ---------------------------------------------------------
    # PAGE CLEANUP
    # ---------------------------------------------------------

    def _dispose_active_page(self):

        page = self._active_page

        if page is None:
            return

        disposer = getattr(
            page,
            "dispose",
            None,
        )

        if callable(disposer):
            disposer()

        self._active_page = None

    def _show_page(
        self,
        page: Widget,
        title: str,
        *,
        title_key: str | None = None,
    ):

        self._dispose_active_page()
        self._body_host.clear_widgets()

        self._active_page = page
        self._current_page = title
        self._current_title_key = title_key or "settings.title"

        self._body_host.add_widget(page)

        self._header_title.text = title.upper()

        self._back_button.opacity = 1.0
        self._back_button.disabled = False

        self._refresh_save_state()

    def _show_menu(self):

        if self._disposed:
            return

        self._dispose_active_page()
        self._body_host.clear_widgets()

        self._current_page = "menu"
        self._current_title_key = "settings.title"

        self._body_host.add_widget(
            self._menu_view
        )

        self._header_title.text = (
            self.localization_manager.get("settings.title").upper()
            if self.localization_manager is not None
            else "SETTINGS"
        )

        self._back_button.opacity = 0.0
        self._back_button.disabled = True

        self._refresh_save_state()

    def go_back(self, *_args):

        if self._current_page != "menu":
            back_handler = getattr(self._active_page, "handle_back", None)
            if callable(back_handler) and back_handler():
                return True
            self._show_menu()
            return True

        return False

    # ------------------------------------------------------------------
    # LOCALIZATION
    # ------------------------------------------------------------------

    def _on_locale_changed(self, _language: str):
        self.refresh_localized_texts()
        self._refresh_save_state()

    def refresh_localized_texts(self, *_args):
        """Refresh existing labels in place; do not recreate page widgets."""
        localizer = self.localization_manager
        if localizer is None or self._disposed:
            return

        regular_font = localizer.font_name_for_language()
        bold_font = localizer.font_name_for_language(bold=True)
        self._header_title.text = localizer.get(self._current_title_key).upper()
        self._header_title.font_name = regular_font
        self._save_button.text = localizer.get("common.save_changes")
        self._save_button.font_name = bold_font

        for item, row in zip(_MENU_ITEMS, self._menu_rows):
            key = item[0]
            title_key, subtitle_key = _MENU_TRANSLATION_KEYS[key]
            row.set_text(
                localizer.get(title_key),
                localizer.get(subtitle_key),
                font_name=regular_font,
            )

        if isinstance(self._active_page, _InfoPage):
            self._active_page.refresh_localized_texts()

    # ------------------------------------------------------------------
    # SAVE CHANGES
    # ------------------------------------------------------------------

    def _refresh_save_state(self, *_args):
        if not hasattr(self, "_save_button"):
            return

        dirty = bool(getattr(self.settings_manager, "dirty", False))

        if dirty:
            self._footer.height = dp(_FOOTER_HEIGHT_DP)
            self._footer.opacity = 1.0
            self._footer.disabled = False
            self._save_status.opacity = 1.0
            self._save_status.disabled = False
            self._save_button.opacity = 1.0
            self._save_button.disabled = False
        else:
            # Keep the existing fixed footer hidden until a setting is staged.
            self._footer.height = 0
            self._footer.opacity = 0.0
            self._footer.disabled = True
            self._save_status.text = ""
            self._save_status.opacity = 0.0
            self._save_status.disabled = True
            self._save_button.opacity = 0.0
            self._save_button.disabled = True

        if self.localization_manager is not None:
            self._save_button.text = self.localization_manager.get("common.save_changes")
            self._save_status.text = (
                self.localization_manager.get("common.unsaved_changes") if dirty else ""
            )
            self._save_status.font_name = self.localization_manager.font_name_for_language()
            self._save_button.font_name = self.localization_manager.font_name_for_language(bold=True)
        else:
            self._save_button.text = "Save Changes"
            if dirty:
                self._save_status.text = "Unsaved changes"

        self._layout_children()
        self._schedule_scroll_policy()

    def save_changes(self, *_args):

        if self._disposed:
            return False

        if not self.settings_manager.dirty:

            self._save_status.text = "No changes to save"
            self._refresh_save_state()

            return True

        success = self.settings_manager.save()

        if success:

            self._save_status.text = (
                "Changes saved successfully"
            )

            self._refresh_save_state()

            if self._on_saved_callback is not None:
                self._on_saved_callback()

            return True

        self._save_status.text = (
            self.localization_manager.get("common.save_failed")
            if self.localization_manager is not None
            else "Could not save changes. Check app storage permissions."
        )
        if self.localization_manager is not None:
            self._save_status.font_name = self.localization_manager.font_name_for_language()

        self._save_status.color = _RED

        return False

    # ------------------------------------------------------------------
    # DISPOSAL
    # ------------------------------------------------------------------

    def dispose(self):

        if self._disposed:
            return

        self._disposed = True
        self._transition_generation += 1

        if self._scroll_policy_event is not None:
            self._scroll_policy_event.cancel()
            self._scroll_policy_event = None

        Animation.cancel_all(
            self,
            "opacity",
            "y",
        )

        parent = self._bound_parent

        if parent is not None:

            parent.unbind(
                size=self._on_parent_geometry,
                pos=self._on_parent_geometry,
            )

            self._bound_parent = None

        self._back_button.dispose()
        self._close_button.dispose()

        if self.localization_manager is not None:
            self.localization_manager.unsubscribe(self._on_locale_changed)

        self._dispose_active_page()

        self._on_close_callback = None
        self._on_saved_callback = None

        if self.parent is not None:
            self.parent.remove_widget(self)
