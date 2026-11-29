"""ui/settings/diagnostics.py — SYNA 2.0 Diagnostics Screen.

Futuristic, responsive Android-compatible diagnostics overlay providing:
- Overall application health and error summary
- Severity badges (CRITICAL, ERROR, WARNING)
- Filterable/scrollable list of real captured runtime errors
- Detailed traceback inspection modal
- Refresh and clear errors with confirmation dialog
- Clean empty-state view when no errors are present

Adheres to SYNA 2.0 design tokens and SettingsScreen contracts.
"""

from __future__ import annotations

import logging
from typing import Callable, Optional

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from core.diagnostics_manager import DiagnosticRecord, DiagnosticsManager

log = logging.getLogger(__name__)

__all__ = ("DiagnosticsPage",)

# -----------------------------------------------------------------------------
# Design Tokens
# -----------------------------------------------------------------------------

_BG_DARK = (0.008, 0.012, 0.022, 1.0)
_CARD_BG = (0.018, 0.032, 0.052, 0.92)
_CARD_BORDER = (0.12, 0.22, 0.32, 0.45)
_CARD_DOWN = (0.035, 0.18, 0.28, 0.85)

_TEXT = (0.91, 0.96, 1.00, 1.0)
_MUTED = (0.57, 0.68, 0.79, 1.0)
_CYAN = (0.20, 0.84, 1.00, 1.0)
_RED = (1.00, 0.29, 0.34, 1.0)
_AMBER = (1.00, 0.75, 0.20, 1.0)
_GREEN = (0.20, 0.90, 0.45, 1.0)

_MODAL_BG = (0.015, 0.025, 0.042, 0.98)
_MODAL_BORDER = (0.18, 0.32, 0.45, 0.8)

_CODE_BG = (0.005, 0.010, 0.018, 1.0)
_CODE_BORDER = (0.10, 0.18, 0.28, 0.6)

_DIVIDER = (0.38, 0.53, 0.68, 0.20)


# -----------------------------------------------------------------------------
# Action Button Component
# -----------------------------------------------------------------------------

class _ActionButton(ButtonBehavior, BoxLayout):
    """Futuristic styled button with rounded cyan or neutral border."""

    def __init__(
        self,
        text: str,
        on_release_callback: Callable[[], None],
        destructive: bool = False,
        **kwargs,
    ):
        kwargs.setdefault("orientation", "horizontal")
        kwargs.setdefault("size_hint", (1, None))
        kwargs.setdefault("height", dp(38))
        kwargs.setdefault("padding", (dp(12), dp(4), dp(12), dp(4)))
        super().__init__(**kwargs)

        self._callback = on_release_callback
        self._destructive = destructive

        accent = _RED if destructive else _CYAN
        self._base_color = (0.42, 0.08, 0.12, 0.25) if destructive else (0.05, 0.20, 0.30, 0.40)
        self._down_color = (0.60, 0.12, 0.16, 0.60) if destructive else (0.08, 0.35, 0.50, 0.75)

        with self.canvas.before:
            self._bg_color = Color(*self._base_color)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(8)])
            self._border_color = Color(*accent[:3], 0.7)
            self._border = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(8)), width=dp(1.0))

        self.bind(pos=self._sync_graphics, size=self._sync_graphics)

        self._label = Label(
            text=text,
            color=accent,
            font_size=sp(12.5),
            bold=True,
            halign="center",
            valign="middle",
            size_hint=(1, 1),
        )
        self.add_widget(self._label)

    def _sync_graphics(self, *_args):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(8))

    def on_press(self):
        Animation.cancel_all(self._bg_color, "rgba")
        Animation(rgba=self._down_color, duration=0.06).start(self._bg_color)

    def on_release(self):
        Animation.cancel_all(self._bg_color, "rgba")
        Animation(rgba=self._base_color, duration=0.10).start(self._bg_color)
        if self._callback is not None:
            self._callback()

    def dispose(self):
        self._callback = None


# -----------------------------------------------------------------------------
# Confirmation Modal Dialog
# -----------------------------------------------------------------------------

class _ConfirmClearModal(ModalView):
    """Confirmation dialog before clearing diagnostic records."""

    def __init__(self, on_confirm: Callable[[], None], **kwargs):
        kwargs.setdefault("size_hint", (0.88, None))
        kwargs.setdefault("height", dp(180))
        kwargs.setdefault("auto_dismiss", True)
        kwargs.setdefault("background_color", (0, 0, 0, 0.65))
        super().__init__(**kwargs)

        self._on_confirm = on_confirm

        container = BoxLayout(
            orientation="vertical",
            padding=(dp(20), dp(18), dp(20), dp(18)),
            spacing=dp(14),
            size_hint=(1, 1),
        )

        with container.canvas.before:
            Color(*_MODAL_BG)
            self._bg = RoundedRectangle(pos=container.pos, size=container.size, radius=[dp(14)])
            Color(*_RED[:3], 0.6)
            self._border = Line(rounded_rectangle=(container.x, container.y, container.width, container.height, dp(14)), width=dp(1.2))

        container.bind(
            pos=lambda *_: setattr(self._bg, "pos", container.pos) or setattr(self._border, "rounded_rectangle", (container.x, container.y, container.width, container.height, dp(14))),
            size=lambda *_: setattr(self._bg, "size", container.size) or setattr(self._border, "rounded_rectangle", (container.x, container.y, container.width, container.height, dp(14))),
        )

        title_lbl = Label(
            text="CLEAR ALL DIAGNOSTICS",
            color=_RED,
            font_size=sp(15),
            bold=True,
            size_hint=(1, None),
            height=dp(24),
            halign="center",
            valign="middle",
        )

        msg_lbl = Label(
            text="Are you sure you want to clear all captured runtime errors? This action cannot be undone.",
            color=_TEXT,
            font_size=sp(12.5),
            size_hint=(1, 1),
            halign="center",
            valign="middle",
        )
        msg_lbl.bind(size=lambda *_: setattr(msg_lbl, "text_size", (msg_lbl.width - dp(8), None)))

        btn_row = BoxLayout(
            orientation="horizontal",
            spacing=dp(12),
            size_hint=(1, None),
            height=dp(38),
        )

        cancel_btn = _ActionButton("CANCEL", self.dismiss, destructive=False)
        clear_btn = _ActionButton("CLEAR ERRORS", self._handle_confirm, destructive=True)

        btn_row.add_widget(cancel_btn)
        btn_row.add_widget(clear_btn)

        container.add_widget(title_lbl)
        container.add_widget(msg_lbl)
        container.add_widget(btn_row)

        self.add_widget(container)

    def _handle_confirm(self):
        self.dismiss()
        if self._on_confirm:
            self._on_confirm()


# -----------------------------------------------------------------------------
# Full Traceback Modal View
# -----------------------------------------------------------------------------

class _TracebackModal(ModalView):
    """Full-screen modal displaying comprehensive error information and traceback."""

    def __init__(self, record: DiagnosticRecord, **kwargs):
        kwargs.setdefault("size_hint", (0.94, 0.88))
        kwargs.setdefault("auto_dismiss", True)
        kwargs.setdefault("background_color", (0, 0, 0, 0.75))
        super().__init__(**kwargs)

        severity_color = _RED if record.severity == "CRITICAL" else (_AMBER if record.severity == "WARNING" else _RED)

        container = BoxLayout(
            orientation="vertical",
            padding=(dp(16), dp(16), dp(16), dp(16)),
            spacing=dp(10),
            size_hint=(1, 1),
        )

        with container.canvas.before:
            Color(*_MODAL_BG)
            self._bg = RoundedRectangle(pos=container.pos, size=container.size, radius=[dp(14)])
            Color(*_MODAL_BORDER)
            self._border = Line(rounded_rectangle=(container.x, container.y, container.width, container.height, dp(14)), width=dp(1.2))

        container.bind(
            pos=lambda *_: setattr(self._bg, "pos", container.pos) or setattr(self._border, "rounded_rectangle", (container.x, container.y, container.width, container.height, dp(14))),
            size=lambda *_: setattr(self._bg, "size", container.size) or setattr(self._border, "rounded_rectangle", (container.x, container.y, container.width, container.height, dp(14))),
        )

        # Header row: Title + Severity badge
        header = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(32), spacing=dp(8))
        type_lbl = Label(
            text=record.error_type,
            color=_TEXT,
            font_size=sp(16),
            bold=True,
            halign="left",
            valign="middle",
            size_hint=(1, 1),
        )
        type_lbl.bind(size=lambda *_: setattr(type_lbl, "text_size", type_lbl.size))

        sev_badge = Label(
            text=record.severity,
            color=severity_color,
            font_size=sp(11),
            bold=True,
            size_hint=(None, 1),
            width=dp(80),
            halign="center",
            valign="middle",
        )
        header.add_widget(type_lbl)
        header.add_widget(sev_badge)

        # Metadata row: Timestamp + File + Line
        meta = BoxLayout(orientation="vertical", size_hint=(1, None), height=dp(40), spacing=dp(2))
        time_lbl = Label(
            text=f"Time: {record.timestamp}  |  Source: {record.source}",
            color=_MUTED,
            font_size=sp(11),
            halign="left",
            valign="middle",
            size_hint=(1, None),
            height=dp(18),
        )
        time_lbl.bind(size=lambda *_: setattr(time_lbl, "text_size", time_lbl.size))

        loc_lbl = Label(
            text=f"Location: {record.source_file}:{record.line_number}",
            color=_CYAN,
            font_size=sp(12),
            bold=True,
            halign="left",
            valign="middle",
            size_hint=(1, None),
            height=dp(20),
        )
        loc_lbl.bind(size=lambda *_: setattr(loc_lbl, "text_size", loc_lbl.size))

        meta.add_widget(time_lbl)
        meta.add_widget(loc_lbl)

        # Message preview box
        msg_box = BoxLayout(size_hint=(1, None), height=dp(50), padding=(dp(8), dp(4), dp(8), dp(4)))
        with msg_box.canvas.before:
            Color(*_CARD_BG)
            self._mbg = RoundedRectangle(pos=msg_box.pos, size=msg_box.size, radius=[dp(6)])
        msg_box.bind(pos=lambda *_: setattr(self._mbg, "pos", msg_box.pos), size=lambda *_: setattr(self._mbg, "size", msg_box.size))

        msg_lbl = Label(
            text=record.message or "(no error message)",
            color=_TEXT,
            font_size=sp(12),
            halign="left",
            valign="middle",
            size_hint=(1, 1),
        )
        msg_lbl.bind(size=lambda *_: setattr(msg_lbl, "text_size", msg_lbl.size))
        msg_box.add_widget(msg_lbl)

        # Traceback viewer
        tb_title = Label(
            text="TRACEBACK",
            color=_MUTED,
            font_size=sp(11),
            bold=True,
            halign="left",
            size_hint=(1, None),
            height=dp(18),
        )
        tb_title.bind(size=lambda *_: setattr(tb_title, "text_size", tb_title.size))

        tb_scroll = ScrollView(size_hint=(1, 1), do_scroll_x=True, do_scroll_y=True)
        tb_container = BoxLayout(size_hint=(1, None), padding=(dp(10), dp(10), dp(10), dp(10)))
        with tb_container.canvas.before:
            Color(*_CODE_BG)
            self._cbg = RoundedRectangle(pos=tb_container.pos, size=tb_container.size, radius=[dp(8)])
            Color(*_CODE_BORDER)
            self._cbd = Line(rounded_rectangle=(tb_container.x, tb_container.y, tb_container.width, tb_container.height, dp(8)), width=dp(1))

        tb_container.bind(
            pos=lambda *_: setattr(self._cbg, "pos", tb_container.pos) or setattr(self._cbd, "rounded_rectangle", (tb_container.x, tb_container.y, tb_container.width, tb_container.height, dp(8))),
            size=lambda *_: setattr(self._cbg, "size", tb_container.size) or setattr(self._cbd, "rounded_rectangle", (tb_container.x, tb_container.y, tb_container.width, tb_container.height, dp(8))),
        )

        traceback_content = record.traceback_text.strip() or "No traceback was recorded for this event."
        tb_label = Label(
            text=traceback_content,
            color=_TEXT,
            font_name="Roboto",
            font_size=sp(11),
            size_hint=(1, None),
            halign="left",
            valign="top",
        )
        tb_label.bind(
            width=lambda *_: setattr(tb_label, "text_size", (tb_label.width, None)),
            texture_size=lambda *_: setattr(tb_label, "height", tb_label.texture_size[1] + dp(10)) or setattr(tb_container, "height", tb_label.texture_size[1] + dp(24)),
        )
        tb_container.add_widget(tb_label)
        tb_scroll.add_widget(tb_container)

        # Close button
        close_btn = _ActionButton("CLOSE DETAILS", self.dismiss, destructive=False)

        container.add_widget(header)
        container.add_widget(meta)
        container.add_widget(msg_box)
        container.add_widget(tb_title)
        container.add_widget(tb_scroll)
        container.add_widget(close_btn)

        self.add_widget(container)


# -----------------------------------------------------------------------------
# Diagnostic Record Card Widget
# -----------------------------------------------------------------------------

class _RecordCard(ButtonBehavior, BoxLayout):
    """Clickable card displaying one captured error with severity badge."""

    def __init__(self, record: DiagnosticRecord, on_select: Callable[[DiagnosticRecord], None], **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint", (1, None))
        kwargs.setdefault("height", dp(84))
        kwargs.setdefault("padding", (dp(14), dp(10), dp(14), dp(10)))
        kwargs.setdefault("spacing", dp(4))
        super().__init__(**kwargs)

        self.record = record
        self._on_select = on_select

        severity_color = _RED if record.severity == "CRITICAL" else (_AMBER if record.severity == "WARNING" else _RED)

        with self.canvas.before:
            self._bg_color = Color(*_CARD_BG)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            self._border_color = Color(*_CARD_BORDER)
            self._border = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(10)), width=dp(0.9))

        self.bind(pos=self._sync_graphics, size=self._sync_graphics)

        # Top row: Error type + Severity Chip
        top_row = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(20), spacing=dp(8))
        self._type_lbl = Label(
            text=record.error_type,
            color=_TEXT,
            font_size=sp(14),
            bold=True,
            halign="left",
            valign="middle",
            size_hint=(1, 1),
        )
        self._type_lbl.bind(size=lambda *_: setattr(self._type_lbl, "text_size", self._type_lbl.size))

        self._sev_lbl = Label(
            text=f"[{record.severity}]",
            color=severity_color,
            font_size=sp(11),
            bold=True,
            halign="right",
            valign="middle",
            size_hint=(None, 1),
            width=dp(74),
        )
        top_row.add_widget(self._type_lbl)
        top_row.add_widget(self._sev_lbl)

        # Middle: Message snippet
        self._msg_lbl = Label(
            text=record.message.replace("\n", " ").strip() or "(no message)",
            color=_TEXT,
            font_size=sp(12),
            halign="left",
            valign="middle",
            size_hint=(1, None),
            height=dp(18),
        )
        self._msg_lbl.bind(size=lambda *_: setattr(self._msg_lbl, "text_size", (self.width - dp(28), dp(18))))

        # Bottom: Location and Timestamp
        loc_text = f"{record.source_file}:{record.line_number}  •  {record.timestamp}"
        self._loc_lbl = Label(
            text=loc_text,
            color=_MUTED,
            font_size=sp(10.5),
            halign="left",
            valign="middle",
            size_hint=(1, None),
            height=dp(16),
        )
        self._loc_lbl.bind(size=lambda *_: setattr(self._loc_lbl, "text_size", (self.width - dp(28), dp(16))))

        self.add_widget(top_row)
        self.add_widget(self._msg_lbl)
        self.add_widget(self._loc_lbl)

    def _sync_graphics(self, *_args):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(10))

    def on_press(self):
        Animation.cancel_all(self._bg_color, "rgba")
        Animation(rgba=_CARD_DOWN, duration=0.06).start(self._bg_color)

    def on_release(self):
        Animation.cancel_all(self._bg_color, "rgba")
        Animation(rgba=_CARD_BG, duration=0.10).start(self._bg_color)
        if self._on_select:
            self._on_select(self.record)


# -----------------------------------------------------------------------------
# Diagnostics Page (Attached to SettingsScreen)
# -----------------------------------------------------------------------------

class DiagnosticsPage(BoxLayout):
    """Full Diagnostics screen compatible with SettingsScreen contract.

    Contract:
        DiagnosticsPage(diagnostics_manager=..., on_back=..., **kwargs)
    """

    def __init__(
        self,
        diagnostics_manager: DiagnosticsManager,
        on_back: Callable[[], None],
        localization_manager=None,
        **kwargs,
    ):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint", (1, 1))
        kwargs.setdefault("padding", (dp(16), dp(10), dp(16), dp(12)))
        kwargs.setdefault("spacing", dp(10))
        super().__init__(**kwargs)

        self._manager = diagnostics_manager
        self._on_back = on_back
        self._localization_manager = localization_manager
        self._disposed = False

        self._build_health_card()
        self._build_toolbar()
        self._build_error_list_viewport()

        if self._manager is not None:
            self._manager.subscribe(self._on_manager_updated)

        self.refresh_view()

    # -------------------------------------------------------------------------
    # Health Overview Card
    # -------------------------------------------------------------------------

    def _build_health_card(self):
        self._health_card = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            height=dp(105),
            padding=(dp(14), dp(12), dp(14), dp(12)),
            spacing=dp(6),
        )

        with self._health_card.canvas.before:
            Color(*_CARD_BG)
            self._hbg = RoundedRectangle(pos=self._health_card.pos, size=self._health_card.size, radius=[dp(12)])
            Color(*_CARD_BORDER)
            self._hbd = Line(rounded_rectangle=(self._health_card.x, self._health_card.y, self._health_card.width, self._health_card.height, dp(12)), width=dp(1.0))

        self._health_card.bind(
            pos=lambda *_: setattr(self._hbg, "pos", self._health_card.pos) or setattr(self._hbd, "rounded_rectangle", (self._health_card.x, self._health_card.y, self._health_card.width, self._health_card.height, dp(12))),
            size=lambda *_: setattr(self._hbg, "size", self._health_card.size) or setattr(self._hbd, "rounded_rectangle", (self._health_card.x, self._health_card.y, self._health_card.width, self._health_card.height, dp(12))),
        )

        # Health status row
        status_row = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(24), spacing=dp(8))
        title_lbl = Label(
            text="SYSTEM HEALTH",
            color=_MUTED,
            font_size=sp(11),
            bold=True,
            halign="left",
            valign="middle",
            size_hint=(1, 1),
        )
        title_lbl.bind(size=lambda *_: setattr(title_lbl, "text_size", title_lbl.size))

        self._status_badge = Label(
            text="HEALTHY",
            color=_GREEN,
            font_size=sp(12),
            bold=True,
            halign="right",
            valign="middle",
            size_hint=(None, 1),
            width=dp(140),
        )
        status_row.add_widget(title_lbl)
        status_row.add_widget(self._status_badge)

        # Counts row
        counts_row = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(26), spacing=dp(12))
        self._total_lbl = Label(text="Total: 0", color=_TEXT, font_size=sp(13), bold=True, halign="left", size_hint=(0.34, 1))
        self._crit_lbl = Label(text="Critical: 0", color=_RED, font_size=sp(13), bold=True, halign="left", size_hint=(0.33, 1))
        self._warn_lbl = Label(text="Warnings: 0", color=_AMBER, font_size=sp(13), bold=True, halign="left", size_hint=(0.33, 1))
        for lbl in (self._total_lbl, self._crit_lbl, self._warn_lbl):
            lbl.bind(size=lambda instance, *_: setattr(instance, "text_size", instance.size))

        counts_row.add_widget(self._total_lbl)
        counts_row.add_widget(self._crit_lbl)
        counts_row.add_widget(self._warn_lbl)

        # Storage info row
        self._storage_lbl = Label(
            text="Storage: Active",
            color=_MUTED,
            font_size=sp(10.5),
            halign="left",
            valign="middle",
            size_hint=(1, None),
            height=dp(18),
        )
        self._storage_lbl.bind(size=lambda *_: setattr(self._storage_lbl, "text_size", (self._health_card.width - dp(28), dp(18))))

        self._health_card.add_widget(status_row)
        self._health_card.add_widget(counts_row)
        self._health_card.add_widget(self._storage_lbl)

        self.add_widget(self._health_card)

    # -------------------------------------------------------------------------
    # Actions Toolbar
    # -------------------------------------------------------------------------

    def _build_toolbar(self):
        toolbar = BoxLayout(
            orientation="horizontal",
            size_hint=(1, None),
            height=dp(38),
            spacing=dp(12),
        )

        refresh_btn = _ActionButton("REFRESH", self._on_refresh_pressed, destructive=False)
        clear_btn = _ActionButton("CLEAR ALL", self._on_clear_pressed, destructive=True)

        toolbar.add_widget(refresh_btn)
        toolbar.add_widget(clear_btn)

        self.add_widget(toolbar)

    # -------------------------------------------------------------------------
    # Scrollable Error List Viewport
    # -------------------------------------------------------------------------

    def _build_error_list_viewport(self):
        section_title = Label(
            text="RECORDED RUNTIME EVENTS",
            color=_MUTED,
            font_size=sp(11),
            bold=True,
            halign="left",
            valign="middle",
            size_hint=(1, None),
            height=dp(20),
        )
        section_title.bind(size=lambda *_: setattr(section_title, "text_size", section_title.size))
        self.add_widget(section_title)

        self._scroll = ScrollView(
            size_hint=(1, 1),
            do_scroll_x=False,
            do_scroll_y=True,
            bar_width=dp(2),
            bar_color=(*_CYAN[:3], 0.4),
            bar_inactive_color=(0, 0, 0, 0),
        )

        self._list_container = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            spacing=dp(8),
        )
        self._list_container.bind(minimum_height=self._list_container.setter("height"))

        self._scroll.add_widget(self._list_container)
        self.add_widget(self._scroll)

    # -------------------------------------------------------------------------
    # View State Updates
    # -------------------------------------------------------------------------

    def _get_text(self, key: str, fallback: str) -> str:
        if self._localization_manager is not None:
            return self._localization_manager.get(key)
        return fallback

    def _on_manager_updated(self):
        Clock.schedule_once(lambda _dt: self.refresh_view(), 0)

    def refresh_view(self):
        """Update health summary numbers and list cards."""
        if self._disposed or self._manager is None:
            return

        summary = self._manager.get_summary()

        # Update status badge
        health = summary.get("health", "HEALTHY")
        if health == "CRITICAL":
            self._status_badge.text = self._get_text("diagnostics.health.critical", "CRITICAL")
            self._status_badge.color = _RED
        elif health == "ISSUES DETECTED":
            self._status_badge.text = self._get_text("diagnostics.health.issues", "ISSUES DETECTED")
            self._status_badge.color = _RED
        elif health == "WARNINGS":
            self._status_badge.text = self._get_text("diagnostics.health.warnings", "WARNINGS")
            self._status_badge.color = _AMBER
        else:
            self._status_badge.text = self._get_text("diagnostics.health.healthy", "HEALTHY")
            self._status_badge.color = _GREEN

        self._total_lbl.text = f"Total: {summary.get('total_errors', 0)}"
        self._crit_lbl.text = f"Critical: {summary.get('critical_count', 0)}"
        self._warn_lbl.text = f"Warnings: {summary.get('warning_count', 0)}"

        storage_desc = summary.get("storage_type", "Standard")
        self._storage_lbl.text = f"Storage: {storage_desc}"

        # Rebuild error list
        records = self._manager.get_records()
        self._list_container.clear_widgets()

        if not records:
            # Clean empty state
            empty_box = BoxLayout(
                orientation="vertical",
                size_hint=(1, None),
                height=dp(180),
                padding=(dp(20), dp(30), dp(20), dp(20)),
                spacing=dp(10),
            )
            empty_title = Label(
                text=self._get_text("diagnostics.no_errors", "NO RUNTIME ERRORS"),
                color=_TEXT,
                font_size=sp(15),
                bold=True,
                halign="center",
                valign="middle",
                size_hint=(1, None),
                height=dp(26),
            )
            empty_desc = Label(
                text=self._get_text("diagnostics.no_errors_desc", "SYNA 2.0 is operating normally. No uncaught exceptions or runtime warnings have been captured."),
                color=_MUTED,
                font_size=sp(12),
                halign="center",
                valign="middle",
                size_hint=(1, None),
                height=dp(44),
            )
            empty_desc.bind(size=lambda *_: setattr(empty_desc, "text_size", (self.width - dp(60), None)))

            empty_box.add_widget(empty_title)
            empty_box.add_widget(empty_desc)
            self._list_container.add_widget(empty_box)
        else:
            for rec in records:
                card = _RecordCard(record=rec, on_select=self._show_traceback_modal)
                self._list_container.add_widget(card)

    def _show_traceback_modal(self, record: DiagnosticRecord):
        modal = _TracebackModal(record=record)
        modal.open()

    def _on_refresh_pressed(self):
        if self._manager is not None:
            self._manager.refresh()
            self.refresh_view()

    def _on_clear_pressed(self):
        modal = _ConfirmClearModal(on_confirm=self._confirm_clear)
        modal.open()

    def _confirm_clear(self):
        if self._manager is not None:
            self._manager.clear_errors()
            self.refresh_view()

    # -------------------------------------------------------------------------
    # Cleanup & Disposal
    # -------------------------------------------------------------------------

    def dispose(self):
        """Clean up subscribers when navigating away."""
        if self._disposed:
            return
        self._disposed = True

        if self._manager is not None:
            self._manager.unsubscribe(self._on_manager_updated)
            self._manager = None
