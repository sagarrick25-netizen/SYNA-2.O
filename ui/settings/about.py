"""SYNA 2.0 About page for the existing SettingsScreen overlay.

The page is deliberately self-contained: it renders only facts supported by
the supplied project, has no network or reporting backend, and follows the
SettingsScreen page lifecycle through ``dispose()``.
"""

from __future__ import annotations

import re
from typing import Callable

from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.checkbox import CheckBox
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput

__all__ = ("AboutPage",)


_BG = (0.008, 0.012, 0.022, 1.0)
_CARD = (0.018, 0.032, 0.052, 0.94)
_BORDER = (0.12, 0.22, 0.32, 0.52)
_TEXT = (0.91, 0.96, 1.00, 1.0)
_MUTED = (0.57, 0.68, 0.79, 1.0)
_CYAN = (0.20, 0.84, 1.00, 1.0)
_CYAN_DIM = (0.06, 0.25, 0.36, 0.60)

_SECRET_PATTERNS = (
    re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|auth(?:orization)?|password|secret)\s*[:=]\s*(?:bearer\s+)?[^\s,;]+"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]+"),
    re.compile(r"\b(?:sk|pk|AIza)[A-Za-z0-9_\-]{12,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\b"),
)


def _redact_secrets(value: object) -> str:
    """Return diagnostic text without common credential formats."""

    text = str(value or "")
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


class _SectionCard(BoxLayout):
    """A lightweight bordered card used for About content."""

    def __init__(self, title: str, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint", (1, None))
        kwargs.setdefault("padding", (dp(14), dp(13), dp(14), dp(14)))
        kwargs.setdefault("spacing", dp(8))
        super().__init__(**kwargs)

        with self.canvas.before:
            self._fill = Color(*_CARD)
            self._background = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(12)]
            )
            self._border_color = Color(*_BORDER)
            self._border = Line(
                rounded_rectangle=(self.x, self.y, self.width, self.height, dp(12)),
                width=dp(1),
            )

        self.bind(pos=self._sync_canvas, size=self._sync_canvas)
        self.add_widget(_label(title.upper(), _CYAN, 11, bold=True, height=dp(18)))

    def _sync_canvas(self, *_args):
        self._background.pos = self.pos
        self._background.size = self.size
        self._border.rounded_rectangle = (
            self.x, self.y, self.width, self.height, dp(12)
        )


class _ActionButton(ButtonBehavior, BoxLayout):
    """Small working action button used only for local draft copying."""

    def __init__(self, text: str, callback: Callable[[], None], **kwargs):
        kwargs.setdefault("size_hint", (1, None))
        kwargs.setdefault("height", dp(40))
        super().__init__(**kwargs)
        self._callback = callback

        with self.canvas.before:
            self._fill = Color(*_CYAN_DIM)
            self._background = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(9)]
            )
            self._border_color = Color(*_CYAN[:3], 0.72)
            self._border = Line(
                rounded_rectangle=(self.x, self.y, self.width, self.height, dp(9)),
                width=dp(1),
            )

        self._label = _label(text, _CYAN, 12, bold=True, height=None)
        self._label.size_hint = (1, 1)
        self.add_widget(self._label)
        self.bind(pos=self._sync_canvas, size=self._sync_canvas)

    def _sync_canvas(self, *_args):
        self._background.pos = self.pos
        self._background.size = self.size
        self._border.rounded_rectangle = (
            self.x, self.y, self.width, self.height, dp(9)
        )

    def on_release(self):
        if self._callback is not None:
            self._callback()

    def dispose(self):
        self._callback = None


def _label(
    text: str,
    color: tuple,
    font_size: float,
    *,
    bold: bool = False,
    height: float | None = None,
) -> Label:
    label = Label(
        text=text,
        color=color,
        font_size=sp(font_size),
        bold=bold,
        halign="left",
        valign="middle",
        size_hint=(1, None if height is not None else 1),
        height=height or dp(20),
    )
    label.bind(
        size=lambda instance, *_: setattr(
            instance, "text_size", (instance.width, None)
        )
    )
    return label


class AboutPage(BoxLayout):
    """Scrollable About page compatible with ``SettingsScreen``.

    Contract:
        AboutPage(diagnostics_manager=..., on_back=..., **kwargs)
    """

    def __init__(
        self,
        diagnostics_manager=None,
        on_back: Callable[[], None] | None = None,
        localization_manager=None,
        **kwargs,
    ):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint", (1, 1))
        super().__init__(**kwargs)

        self._diagnostics_manager = diagnostics_manager
        self._on_back = on_back
        self._localization_manager = localization_manager
        self._disposed = False
        self._draft_input = None
        self._draft_status = None
        self._diagnostic_consent = None
        self._report_category = None
        self._report_title = None
        self._report_description = None
        self._feedback_category = None
        self._feedback_description = None
        self._action_buttons: list[_ActionButton] = []

        scroll = ScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
            bar_width=dp(2),
            bar_color=(*_CYAN[:3], 0.40),
            bar_inactive_color=(0, 0, 0, 0),
        )
        self._content = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            padding=(dp(16), dp(14), dp(16), dp(22)),
            spacing=dp(12),
        )
        self._content.bind(minimum_height=self._content.setter("height"))
        scroll.add_widget(self._content)
        self.add_widget(scroll)

        self._build_content()

    def _build_content(self):
        self._content.add_widget(self._build_hero())
        self._content.add_widget(self._text_card("App Version", "SYNA 2.0"))
        self._content.add_widget(self._text_card(
            "What's New", "Updates and improvements will be listed here."
        ))
        self._content.add_widget(self._build_privacy_card())
        self._content.add_widget(self._text_card(
            "Terms & Conditions",
            "Not available yet. No Terms & Conditions document or verified destination has been supplied.",
        ))
        self._content.add_widget(self._build_help_card())
        self._content.add_widget(self._build_report_card())
        self._content.add_widget(self._build_feedback_card())
        self._content.add_widget(self._text_card(
            "Acknowledgements",
            "Built with Python, Kivy, and KivyMD, which are used by this project.",
        ))
        self._content.add_widget(self._text_card(
            "Developer & Credits",
            "Project origin and contributor details have not been provided in the supplied source.",
        ))
        self._content.add_widget(self._build_footer())

    def _build_hero(self):
        hero = BoxLayout(
            orientation="vertical", size_hint=(1, None), height=dp(168),
            padding=(dp(12), dp(12), dp(12), dp(12)), spacing=dp(3),
        )
        with hero.canvas.before:
            Color(*_CARD)
            self._hero_background = RoundedRectangle(
                pos=hero.pos, size=hero.size, radius=[dp(14)]
            )
            Color(*_CYAN[:3], 0.78)
            self._hero_border = Line(
                rounded_rectangle=(hero.x, hero.y, hero.width, hero.height, dp(14)),
                width=dp(1.1),
            )
        hero.bind(
            pos=lambda *_: self._sync_hero(hero),
            size=lambda *_: self._sync_hero(hero),
        )
        hero.add_widget(_label("SYNA", _TEXT, 29, bold=True, height=dp(48)))
        hero.add_widget(_label("Your Intelligent Assistant", _CYAN, 14, height=dp(24)))
        hero.add_widget(_label("Version 2.0", _MUTED, 12, height=dp(21)))
        hero.add_widget(_label("Intelligence, designed around you.", _TEXT, 13, height=dp(28)))
        return hero

    def _sync_hero(self, hero):
        self._hero_background.pos = hero.pos
        self._hero_background.size = hero.size
        self._hero_border.rounded_rectangle = (
            hero.x, hero.y, hero.width, hero.height, dp(14)
        )

    def _text_card(self, title: str, message: str):
        card = _SectionCard(title)
        message_label = _label(message, _TEXT, 12.5, height=dp(52))
        message_label.valign = "top"
        card.add_widget(message_label)
        card.height = dp(106)
        return card

    def _build_privacy_card(self):
        card = _SectionCard("Privacy & Data")
        card.add_widget(_label(
            "Verified behavior: the supplied Settings manager persists staged preferences only when Settings saves them. The Diagnostics manager keeps captured runtime records in memory.",
            _TEXT, 12, height=dp(70),
        ))
        card.add_widget(_label(
            "The supplied source does not connect an AI, speech, reporting, or feedback backend. Android permission behavior has not been documented here. Data Safety & Control remains a separate Settings menu item.",
            _MUTED, 11.5, height=dp(68),
        ))
        card.height = dp(190)
        return card

    def _build_help_card(self):
        card = _SectionCard("Help & Support")
        card.add_widget(_label(
            "Getting Started: open Chat from the dock.\nChat: use the existing chat interface.\nVoice: the Voice control exists, but its speech service is not connected yet.\nSettings: adjust available preferences and save changes.\nTroubleshooting: review captured runtime events in Diagnostics.",
            _TEXT, 12, height=dp(126),
        ))
        card.height = dp(172)
        return card

    def _build_report_card(self):
        card = _SectionCard("Report a Problem")
        card.add_widget(_label(
            "A local report draft can be prepared below. It is not submitted or uploaded.",
            _MUTED, 11.5, height=dp(34),
        ))
        self._report_category = self._spinner(
            "Problem category", ("Crash or error", "Incorrect behavior", "Performance", "Other")
        )
        self._report_title = self._input("Short title", height=dp(38), multiline=False)
        self._report_description = self._input("Description", height=dp(76), multiline=True)
        card.add_widget(self._report_category)
        card.add_widget(self._report_title)
        card.add_widget(self._report_description)

        consent_row = BoxLayout(size_hint=(1, None), height=dp(32), spacing=dp(8))
        self._diagnostic_consent = CheckBox(size_hint=(None, None), size=(dp(28), dp(28)))
        consent_row.add_widget(self._diagnostic_consent)
        consent_row.add_widget(_label(
            "Include diagnostic summaries only (optional)", _TEXT, 11.5, height=dp(30)
        ))
        card.add_widget(consent_row)
        self._add_action(card, "PREPARE LOCAL REPORT", self._prepare_report)
        card.height = dp(320)
        return card

    def _build_feedback_card(self):
        card = _SectionCard("Send Feedback")
        card.add_widget(_label(
            "Prepare a local feedback draft. It is not sent automatically.",
            _MUTED, 11.5, height=dp(32),
        ))
        self._feedback_category = self._spinner(
            "Feedback category",
            ("Feature suggestion", "UI/UX feedback", "General feedback", "Improvement idea"),
        )
        self._feedback_description = self._input("Your feedback", height=dp(76), multiline=True)
        card.add_widget(self._feedback_category)
        card.add_widget(self._feedback_description)
        self._add_action(card, "PREPARE LOCAL FEEDBACK", self._prepare_feedback)
        card.height = dp(224)
        return card

    def _build_footer(self):
        footer = BoxLayout(orientation="vertical", size_hint=(1, None), height=dp(106), spacing=dp(2))
        for text, color, size in (
            ("Designed and developed with technology", _MUTED, 11),
            ("SYNA 2.0", _TEXT, 15),
            ("Made with purpose.", _MUTED, 11),
            ("© 2026 SYNA. All rights reserved.", _MUTED, 10.5),
        ):
            label = _label(text, color, size, bold=text == "SYNA 2.0", height=dp(20))
            label.halign = "center"
            footer.add_widget(label)
        return footer

    def _spinner(self, text: str, values: tuple[str, ...]):
        return Spinner(
            text=text, values=values, size_hint=(1, None), height=dp(38),
            background_normal="", background_down="", background_color=_CYAN_DIM,
            color=_TEXT, font_size=sp(11.5),
        )

    def _input(self, hint_text: str, *, height: float, multiline: bool):
        return TextInput(
            hint_text=hint_text, multiline=multiline, size_hint=(1, None), height=height,
            background_normal="", background_active="", background_color=(0.004, 0.010, 0.018, 1),
            foreground_color=_TEXT, hint_text_color=_MUTED, cursor_color=_CYAN,
            padding=(dp(10), dp(8)), font_size=sp(11.5),
        )

    def _add_action(self, card, text: str, callback):
        button = _ActionButton(text, callback)
        self._action_buttons.append(button)
        card.add_widget(button)

    def _prepare_report(self):
        if self._disposed:
            return
        diagnostics = self._diagnostic_text() if self._diagnostic_consent.active else "Not included."
        draft = (
            "SYNA 2.0 Problem Report (local draft — not submitted)\n"
            f"App version: 2.0\nCategory: {self._report_category.text}\n"
            f"Title: {self._report_title.text.strip() or 'Not provided'}\n"
            f"Description: {self._report_description.text.strip() or 'Not provided'}\n"
            f"Diagnostics consent: {'Yes' if self._diagnostic_consent.active else 'No'}\n"
            f"Diagnostic details: {diagnostics}"
        )
        self._show_draft(draft, "Local report draft prepared. It has not been submitted.")

    def _prepare_feedback(self):
        if self._disposed:
            return
        draft = (
            "SYNA 2.0 Feedback (local draft — not submitted)\n"
            "App version: 2.0\n"
            f"Category: {self._feedback_category.text}\n"
            f"Feedback: {self._feedback_description.text.strip() or 'Not provided'}"
        )
        self._show_draft(draft, "Local feedback draft prepared. It has not been submitted.")

    def _diagnostic_text(self) -> str:
        manager = self._diagnostics_manager
        getter = getattr(manager, "get_records", None)
        if not callable(getter):
            return "No diagnostic manager is connected."
        records = getter()[:8]
        if not records:
            return "No captured runtime records."
        lines = []
        for record in records:
            lines.append(_redact_secrets(
                f"{getattr(record, 'severity', 'UNKNOWN')}: "
                f"{getattr(record, 'error_type', 'Runtime event')}"
            ))
        return "\n".join(lines)

    def _show_draft(self, draft: str, status: str):
        if self._draft_input is None:
            self._draft_input = self._input("Prepared local draft", height=dp(142), multiline=True)
            self._draft_input.readonly = True
            self._draft_status = _label("", _MUTED, 11, height=dp(26))
            copy_button = _ActionButton("COPY DRAFT", self._copy_draft)
            self._action_buttons.append(copy_button)
            self._content.add_widget(self._draft_input)
            self._content.add_widget(copy_button)
            self._content.add_widget(self._draft_status)
        self._draft_input.text = _redact_secrets(draft)
        self._draft_status.text = status

    def _copy_draft(self):
        if self._draft_input is None:
            return
        self._draft_input.select_all()
        try:
            from kivy.core.clipboard import Clipboard
            Clipboard.copy(self._draft_input.text)
        except Exception:
            self._draft_status.text = "Draft selected. Copy it using your device controls; it was not submitted."
            return
        self._draft_status.text = "Draft copied locally. It has not been submitted."

    def dispose(self):
        """Release page-owned callbacks when SettingsScreen leaves About."""
        if self._disposed:
            return
        self._disposed = True
        for button in self._action_buttons:
            button.dispose()
        self._action_buttons.clear()
        self._diagnostics_manager = None
        self._on_back = None
        self._localization_manager = None
