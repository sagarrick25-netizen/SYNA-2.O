"""SYNA 2.0 About page for the existing SettingsScreen overlay.

Features:
- Centered SYNA hero with shader aura + circular "S" emblem
  (or optional PNG asset when present)
- KivyMD MDIcon icons for all rows and chevrons
- Smooth vertical scrolling with DampedScrollEffect
- In-page detail sub-pages that integrate with SettingsScreen's back button
"""

from __future__ import annotations

import logging
import os
from typing import Callable

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.effects.dampedscroll import DampedScrollEffect
from kivy.graphics import Color, Ellipse, Line, Rectangle, RenderContext, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from kivymd.uix.label import MDIcon

__all__ = ("AboutPage",)

log = logging.getLogger(__name__)


# -------------------------------------------------------------------------
# DESIGN TOKENS
# -------------------------------------------------------------------------

_BG = (0.008, 0.012, 0.022, 1.0)
_ROW_PRESS = (0.04, 0.14, 0.21, 0.45)
_DIVIDER = (0.14, 0.23, 0.32, 0.34)
_PILL_BG = (0.03, 0.14, 0.22, 0.85)
_PILL_BORDER = (0.20, 0.84, 1.00, 0.36)

_TEXT = (0.93, 0.97, 1.00, 1.0)
_MUTED = (0.55, 0.65, 0.75, 1.0)
_CYAN = (0.20, 0.84, 1.00, 1.0)
_CHEVRON = (0.50, 0.60, 0.70, 0.85)

_OPTIONAL_LOGO_PATHS = (
    os.path.join("assets", "images", "syna_logo.png"),
    os.path.join("assets", "syna_logo.png"),
)


# -------------------------------------------------------------------------
# EXACT 8 APPROVED ROWS (KivyMD Material icon names)
# -------------------------------------------------------------------------

_ABOUT_ROWS: tuple[tuple[str, str, str, str], ...] = (
    (
        "app_version",
        "information-outline",
        "App Version",
        "Version, build and release information",
    ),
    (
        "whats_new",
        "creation",  # Replaced 'auto-awesome' with valid KivyMD MDI icon
        "What's New",
        "Latest changes and improvements",
    ),
    (
        "privacy_data",
        "shield-check-outline",
        "Privacy & Data",
        "Privacy policy and data controls",
    ),
    (
        "terms_policies",
        "file-document-outline",
        "Terms & Policies",
        "Terms of use and legal information",
    ),
    (
        "help_support",
        "help-circle-outline",
        "Help & Support",
        "Help center and frequently asked questions",
    ),
    (
        "report_problem",
        "bug-outline",
        "Report a Problem",
        "Bug reports and technical feedback",
    ),
    (
        "acknowledgements",
        "heart-outline",
        "Acknowledgements",
        "Thanks and third-party contributions",
    ),
    (
        "developer_credits",
        "code-tags",
        "Developer & Credits",
        "Project story and development credits",
    ),
)


# -------------------------------------------------------------------------
# SUBTLE CYAN ORB / AURA FRAGMENT SHADER
# -------------------------------------------------------------------------

_SHADER_HEADER = """
$HEADER$
uniform float u_time;
uniform vec2 u_resolution;
"""

_AURA_FS = _SHADER_HEADER + """
void main(void) {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_resolution.xy) / max(min(u_resolution.x, u_resolution.y), 1.0);
    float dist = length(uv);
    float angle = atan(uv.y, uv.x);

    float pulse = 0.03 * sin(u_time * 1.8);
    float ring = exp(-pow((dist - (0.36 + pulse)) * 18.0, 2.0));
    float wave = 0.5 + 0.5 * sin(angle * 4.0 - u_time * 1.6 + dist * 10.0);
    float core = smoothstep(0.45, 0.05, dist) * 0.16;

    vec3 cyan = vec3(0.20, 0.84, 1.00);
    float intensity = clamp(ring * (0.35 + 0.35 * wave) + core, 0.0, 0.65);

    gl_FragColor = vec4(cyan * intensity, intensity * frag_color.a);
}
"""


def _find_optional_logo() -> str | None:
    """Return path to an optional PNG brand asset if present on disk."""
    base_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..")
    )
    for rel_path in _OPTIONAL_LOGO_PATHS:
        candidate = os.path.join(base_dir, rel_path)
        if os.path.isfile(candidate):
            return candidate
    return None


def _make_label(
    text: str,
    color: tuple,
    font_size: float,
    *,
    bold: bool = False,
    halign: str = "left",
    height: float | None = None,
) -> Label:
    h = height if height is not None else dp(20)
    lbl = Label(
        text=text,
        color=color,
        font_size=sp(font_size),
        bold=bold,
        halign=halign,
        valign="middle",
        size_hint=(1, None),
        height=h,
    )
    lbl.bind(
        width=lambda inst, w: setattr(inst, "text_size", (w, inst.height))
    )
    return lbl


# -------------------------------------------------------------------------
# KIVYMD ICON HELPER
# -------------------------------------------------------------------------

def _make_md_icon(icon_name: str, color=_CYAN, size_sp: float = 20) -> MDIcon:
    icon = MDIcon(
        icon=icon_name,
        theme_icon_color="Custom",
        icon_color=color,
        theme_font_size="Custom",
        font_size=sp(size_sp),
        size_hint=(None, None),
        size=(dp(24), dp(24)),
        halign="center",
        valign="middle",
    )
    # Bind text_size to size so valign="middle" correctly centers the glyph
    icon.bind(size=lambda inst, val: setattr(inst, "text_size", val))
    return icon


# -------------------------------------------------------------------------
# BRAND LOGO WITH SHADER AURA
# -------------------------------------------------------------------------

class _BrandLogo(AnchorLayout):
    """Centered SYNA emblem with a lightweight cyan shader aura."""

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(92), dp(92)))
        kwargs.setdefault("anchor_x", "center")
        kwargs.setdefault("anchor_y", "center")
        super().__init__(**kwargs)

        self._time = 0.0
        self._shader_enabled = False
        self._tick_event = None

        self._shader_ctx = RenderContext(
            fs=_AURA_FS,
        )
        with self._shader_ctx:
            Color(1, 1, 1, 1)
            self._shader_rect = Rectangle(pos=self.pos, size=self.size)

        with self.canvas:
            Color(0.015, 0.045, 0.072, 0.55)
            self._circle_fill = Ellipse(
                pos=(self.x + dp(8), self.y + dp(8)),
                size=(max(dp(1), self.width - dp(16)), max(dp(1), self.height - dp(16))),
            )
            Color(*_CYAN[:3], 0.78)
            self._circle_ring = Line(
                circle=(
                    self.center_x,
                    self.center_y,
                    max(dp(1), min(self.width, self.height) * 0.5 - dp(8)),
                ),
                width=dp(1.2),
            )

        self.canvas.before.add(self._shader_ctx)
        self._shader_enabled = True
        self._sync_geometry()

        self.bind(pos=self._sync_geometry, size=self._sync_geometry)

        logo_path = _find_optional_logo()
        if logo_path is not None:
            self.add_widget(
                Image(
                    source=logo_path,
                    size_hint=(None, None),
                    size=(dp(54), dp(54)),
                    fit_mode="contain",
                )
            )
        else:
            self.add_widget(
                Label(
                    text="S",
                    color=_CYAN,
                    font_size=sp(32),
                    bold=True,
                    halign="center",
                    valign="middle",
                    size_hint=(1, 1),
                )
            )

        self.set_active(True)

    def _sync_geometry(self, *_args):
        w, h = self.size
        if w <= 1 or h <= 1:
            return

        self._shader_rect.pos = self.pos
        self._shader_rect.size = self.size

        if self._shader_enabled:
            self._shader_ctx["u_resolution"] = (float(w), float(h))
            self._shader_ctx["u_time"] = float(self._time)

        inset = dp(8)
        inner_w = max(dp(1), w - inset * 2.0)
        inner_h = max(dp(1), h - inset * 2.0)
        self._circle_fill.pos = (self.x + inset, self.y + inset)
        self._circle_fill.size = (inner_w, inner_h)
        self._circle_ring.circle = (
            self.center_x,
            self.center_y,
            min(inner_w, inner_h) * 0.5,
        )

    def _step_shader(self, dt: float):
        if not self._shader_enabled:
            return
        self._time += min(dt, 0.05)
        self._shader_ctx["u_time"] = float(self._time)

    def set_active(self, active: bool) -> None:
        if active and self._shader_enabled:
            if self._tick_event is None:
                self._tick_event = Clock.schedule_interval(self._step_shader, 1.0 / 30.0)
        else:
            if self._tick_event is not None:
                self._tick_event.cancel()
                self._tick_event = None

    def dispose(self) -> None:
        self.set_active(False)
        self._shader_enabled = False
        self.unbind(pos=self._sync_geometry, size=self._sync_geometry)


# -------------------------------------------------------------------------
# VERSION PILL BADGE
# -------------------------------------------------------------------------

class _VersionPill(AnchorLayout):
    """Compact rounded pill displaying 'Version 2.0'."""

    def __init__(self, text: str = "Version 2.0", **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(94), dp(24)))
        kwargs.setdefault("anchor_x", "center")
        kwargs.setdefault("anchor_y", "center")
        super().__init__(**kwargs)

        with self.canvas.before:
            Color(*_PILL_BG)
            self._bg = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(12)]
            )
            Color(*_PILL_BORDER)
            self._border = Line(
                rounded_rectangle=(
                    self.x, self.y, self.width, self.height, dp(12)
                ),
                width=dp(0.9),
            )

        self.bind(pos=self._sync_pill, size=self._sync_pill)

        self.add_widget(
            Label(
                text=text,
                color=_CYAN,
                font_size=sp(11),
                bold=False,
                halign="center",
                valign="middle",
                size_hint=(1, 1),
            )
        )

    def _sync_pill(self, *_args):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._border.rounded_rectangle = (
            self.x, self.y, self.width, self.height, dp(12)
        )


# -------------------------------------------------------------------------
# SINGLE NAVIGATION ROW (KivyMD MDIcon)
# -------------------------------------------------------------------------

class _AboutListRow(ButtonBehavior, BoxLayout):
    """Single clean row with KivyMD icon, title, subtitle, and chevron."""

    def __init__(
        self,
        key: str,
        icon_name: str,
        title: str,
        subtitle: str,
        on_select: Callable[[str, str], None],
        *,
        show_divider: bool = True,
        **kwargs,
    ):
        kwargs.setdefault("orientation", "horizontal")
        kwargs.setdefault("size_hint", (1, None))
        kwargs.setdefault("height", dp(68))
        kwargs.setdefault("padding", (dp(2), dp(10), dp(2), dp(10)))
        kwargs.setdefault("spacing", dp(14))
        super().__init__(**kwargs)

        self._key = key
        self._title_text = title
        self._on_select = on_select
        self._show_divider = show_divider

        with self.canvas.before:
            self._press_color = Color(0, 0, 0, 0)
            self._press_bg = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(10)]
            )
            Color(*(_DIVIDER if show_divider else (0, 0, 0, 0)))
            self._div_line = Line(
                points=[self.x, self.y, self.right, self.y],
                width=dp(0.8),
            )

        self.bind(pos=self._sync_canvas, size=self._sync_canvas)

        icon_wrap = AnchorLayout(
            size_hint=(None, 1),
            width=dp(26),
            anchor_x="center",
            anchor_y="center",
        )
        icon_wrap.add_widget(_make_md_icon(icon_name, color=_CYAN, size_sp=21))
        self.add_widget(icon_wrap)

        # Fixed-height text column centered precisely with pos_hint
        text_col = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            height=dp(41), # 20 (title) + 17 (subtitle) + 4 (spacing)
            spacing=dp(4),
            pos_hint={"center_y": 0.5},
        )
        text_col.add_widget(_make_label(title, _TEXT, 14.5, bold=True, height=dp(20)))
        text_col.add_widget(_make_label(subtitle, _MUTED, 11.5, bold=False, height=dp(17)))
        self.add_widget(text_col)

        chev_wrap = AnchorLayout(
            size_hint=(None, 1),
            width=dp(22),
            anchor_x="right",
            anchor_y="center",
        )
        chev_wrap.add_widget(
            _make_md_icon("chevron-right", color=_CHEVRON, size_sp=20)
        )
        self.add_widget(chev_wrap)

    def _sync_canvas(self, *_args):
        self._press_bg.pos = self.pos
        self._press_bg.size = self.size
        if self._show_divider:
            self._div_line.points = [self.x, self.y, self.right, self.y]

    def on_press(self):
        self._press_color.rgba = _ROW_PRESS

    def on_release(self):
        self._press_color.rgba = (0, 0, 0, 0)
        if self._on_select is not None:
            self._on_select(self._key, self._title_text)

    def on_touch_cancel(self, touch):
        self._press_color.rgba = (0, 0, 0, 0)
        return super().on_touch_cancel(touch)

    def dispose(self):
        self._on_select = None


# -------------------------------------------------------------------------
# HORIZONTAL DIVIDER
# -------------------------------------------------------------------------

class _Divider(Widget):
    """Subtle horizontal divider."""

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint", (1, None))
        kwargs.setdefault("height", dp(1))
        super().__init__(**kwargs)
        with self.canvas:
            Color(*_DIVIDER)
            self._line = Line(
                points=[self.x, self.center_y, self.right, self.center_y],
                width=dp(0.8),
            )
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *_args):
        self._line.points = [self.x, self.center_y, self.right, self.center_y]


# -------------------------------------------------------------------------
# DETAIL SUB-PAGE VIEW (Ready for your own detailed content later)
# -------------------------------------------------------------------------

class _AboutDetailView(ScrollView):
    """Lightweight detail view for a tapped About row."""

    def __init__(
        self,
        title: str,
        icon_name: str,
        sections: list[tuple[str, str]],
        **kwargs,
    ):
        kwargs.setdefault("size_hint", (1, 1))
        kwargs.setdefault("do_scroll_x", False)
        kwargs.setdefault("do_scroll_y", True)
        kwargs.setdefault("effect_cls", DampedScrollEffect)
        kwargs.setdefault("scroll_type", ["content", "bars"])
        kwargs.setdefault("bar_width", dp(2))
        kwargs.setdefault("bar_color", (*_CYAN[:3], 0.35))
        kwargs.setdefault("bar_inactive_color", (0, 0, 0, 0))
        super().__init__(**kwargs)

        if isinstance(self.effect_y, DampedScrollEffect):
            self.effect_y.friction = 0.045

        container = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            padding=(dp(20), dp(18), dp(20), dp(28)),
            spacing=dp(14),
        )
        container.bind(minimum_height=container.setter("height"))

        header_row = BoxLayout(
            orientation="horizontal",
            size_hint=(1, None),
            height=dp(32),
            spacing=dp(10),
        )
        
        # Wrap icon to center vertically with the heading
        icon_wrap = AnchorLayout(
            size_hint=(None, 1),
            width=dp(24),
            anchor_y="center",
        )
        icon_wrap.add_widget(_make_md_icon(icon_name, color=_CYAN, size_sp=22))
        
        header_row.add_widget(icon_wrap)
        header_row.add_widget(_make_label(title, _TEXT, 19, bold=True, height=dp(32)))
        container.add_widget(header_row)
        container.add_widget(_Divider())

        for sec_heading, body in sections:
            block = BoxLayout(
                orientation="vertical",
                size_hint=(1, None),
                spacing=dp(4),
            )
            block.bind(minimum_height=block.setter("height"))

            if sec_heading:
                block.add_widget(
                    _make_label(sec_heading.upper(), _CYAN, 11, bold=True, height=dp(18))
                )

            b_lbl = Label(
                text=body,
                color=_TEXT if body != "Not available yet." else _MUTED,
                font_size=sp(13.5),
                halign="left",
                valign="top",
                size_hint=(1, None),
            )
            b_lbl.bind(
                width=lambda inst, w: setattr(inst, "text_size", (w, None)),
                texture_size=lambda inst, ts: setattr(
                    inst, "height", max(dp(22), ts[1] + dp(4))
                ),
            )
            block.add_widget(b_lbl)
            container.add_widget(block)

        self.add_widget(container)


# -------------------------------------------------------------------------
# MAIN ABOUT PAGE
# -------------------------------------------------------------------------

class AboutPage(FloatLayout):
    """Scrollable About screen matching the approved SYNA 2.0 layout."""

    def __init__(
        self,
        diagnostics_manager=None,
        on_back: Callable[[], None] | None = None,
        localization_manager=None,
        on_title_change: Callable[[str], None] | None = None,
        **kwargs,
    ):
        kwargs.setdefault("size_hint", (1, 1))
        super().__init__(**kwargs)

        self._diagnostics_manager = diagnostics_manager
        self._on_back = on_back
        self._localization_manager = localization_manager
        self._on_title_change = on_title_change

        self._disposed = False
        self._rows: list[_AboutListRow] = []
        self._row_icons: dict[str, str] = {
            key: icon_name for key, icon_name, _, _ in _ABOUT_ROWS
        }
        self._brand_logo: _BrandLogo | None = None
        self._detail_view: _AboutDetailView | None = None
        self._saved_scroll_y = 1.0

        self._main_scroll = ScrollView(
            size_hint=(1, 1),
            pos_hint={"x": 0, "y": 0},
            do_scroll_x=False,
            do_scroll_y=True,
            effect_cls=DampedScrollEffect,
            bar_width=dp(2),
            bar_color=(*_CYAN[:3], 0.35),
            bar_inactive_color=(0, 0, 0, 0),
            scroll_type=["content", "bars"],
        )
        if isinstance(self._main_scroll.effect_y, DampedScrollEffect):
            self._main_scroll.effect_y.friction = 0.045

        self._content = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            padding=(dp(20), dp(14), dp(20), dp(32)),
            spacing=dp(0),
        )
        self._content.bind(minimum_height=self._content.setter("height"))

        self._build_content()
        self._main_scroll.add_widget(self._content)
        self.add_widget(self._main_scroll)

    def _build_content(self) -> None:
        self._content.add_widget(self._build_hero())

        div_wrap = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            height=dp(22),
            padding=(0, dp(10), 0, dp(11)),
        )
        div_wrap.add_widget(_Divider())
        self._content.add_widget(div_wrap)

        self._content.add_widget(
            _make_label(
                "ABOUT & INFORMATION",
                _TEXT,
                12,
                bold=True,
                halign="left",
                height=dp(26),
            )
        )
        self._content.add_widget(Widget(size_hint=(1, None), height=dp(4)))

        total = len(_ABOUT_ROWS)
        for idx, (key, icon_name, title, subtitle) in enumerate(_ABOUT_ROWS):
            row = _AboutListRow(
                key=key,
                icon_name=icon_name,
                title=title,
                subtitle=subtitle,
                on_select=self._open_detail,
                show_divider=(idx < total - 1),
            )
            self._rows.append(row)
            self._content.add_widget(row)

        self._content.add_widget(Widget(size_hint=(1, None), height=dp(28)))
        self._content.add_widget(self._build_footer())

    def _build_hero(self) -> BoxLayout:
        hero = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            padding=(dp(8), dp(6), dp(8), dp(6)),
            spacing=dp(6),
        )
        hero.bind(minimum_height=hero.setter("height"))

        logo_holder = AnchorLayout(
            size_hint=(1, None),
            height=dp(96),
            anchor_x="center",
            anchor_y="center",
        )
        self._brand_logo = _BrandLogo()
        logo_holder.add_widget(self._brand_logo)
        hero.add_widget(logo_holder)

        hero.add_widget(
            _make_label("SYNA", _TEXT, 23, bold=True, halign="center", height=dp(30))
        )
        hero.add_widget(
            _make_label(
                "Your Intelligent Assistant",
                _CYAN,
                13,
                bold=False,
                halign="center",
                height=dp(20),
            )
        )

        pill_holder = AnchorLayout(
            size_hint=(1, None),
            height=dp(30),
            anchor_x="center",
            anchor_y="center",
        )
        pill_holder.add_widget(_VersionPill("Version 2.0"))
        hero.add_widget(pill_holder)

        hero.add_widget(
            _make_label(
                "Intelligence, designed around you.",
                _MUTED,
                11.5,
                bold=False,
                halign="center",
                height=dp(20),
            )
        )

        return hero

    def _build_footer(self) -> BoxLayout:
        footer = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            spacing=dp(4),
        )
        footer.bind(minimum_height=footer.setter("height"))

        lines = (
            ("Designed and developed with technology", _MUTED, 11, False, dp(18)),
            ("SYNA 2.0", _TEXT, 14, True, dp(22)),
            ("Made with purpose.", _MUTED, 11, False, dp(18)),
            ("© 2026 SYNA. All rights reserved.", _MUTED, 10.5, False, dp(18)),
        )
        for text, color, size, is_bold, h in lines:
            footer.add_widget(
                _make_label(text, color, size, bold=is_bold, halign="center", height=h)
            )

        return footer

    def _detail_sections_for(self, key: str) -> list[tuple[str, str]]:
        """Return lightweight detail sections; you can expand text in each later."""
        if key == "app_version":
            return [
                ("Application", "SYNA 2.0"),
                ("Version", "2.0"),
                (
                    "Build & Runtime",
                    "Built for Python 3.13, Kivy 2.3.1, and KivyMD 2.0.1.dev0 on Android.",
                ),
            ]

        if key == "privacy_data":
            return [
                (
                    "Local Preferences & Diagnostics",
                    "Settings preferences are persisted locally when saved, and runtime "
                    "diagnostics are managed by DiagnosticsManager.",
                ),
                (
                    "Data Controls",
                    "Manage chat access and deletion controls from Data Safety & Control "
                    "in Settings.",
                ),
            ]

        if key == "help_support":
            return [
                (
                    "Getting Started",
                    "Use Chat to interact with SYNA and Settings to customize language, "
                    "preferences, and diagnostics.",
                ),
            ]

        if key == "acknowledgements":
            return [
                (
                    "Built With",
                    "Python, Kivy, and KivyMD.",
                ),
            ]

        return [
            ("", "Not available yet."),
        ]

    def _open_detail(self, key: str, title: str) -> None:
        if self._disposed:
            return

        if self._detail_view is not None:
            Animation.cancel_all(self._detail_view, "opacity")
            if self._detail_view.parent is self:
                self.remove_widget(self._detail_view)
            self._detail_view = None

        self._saved_scroll_y = self._main_scroll.scroll_y
        self._main_scroll.opacity = 0.0
        self._main_scroll.disabled = True
        if self._brand_logo is not None:
            self._brand_logo.set_active(False)

        sections = self._detail_sections_for(key)
        icon_name = self._row_icons.get(key, "information-outline")
        detail = _AboutDetailView(title=title, icon_name=icon_name, sections=sections)
        detail.opacity = 0.0
        self._detail_view = detail
        self.add_widget(detail)

        Animation(opacity=1.0, duration=0.14, t="out_quad").start(detail)

        if self._on_title_change is not None:
            self._on_title_change(title.upper())

    def handle_back(self) -> bool:
        """Return from a detail page to the main About list if one is open."""
        if self._disposed or self._detail_view is None:
            return False

        detail = self._detail_view
        self._detail_view = None
        Animation.cancel_all(detail, "opacity")
        if detail.parent is self:
            self.remove_widget(detail)

        self._main_scroll.disabled = False
        self._main_scroll.scroll_y = self._saved_scroll_y
        if self._brand_logo is not None:
            self._brand_logo.set_active(True)

        Animation.cancel_all(self._main_scroll, "opacity")
        Animation(opacity=1.0, duration=0.14, t="out_quad").start(self._main_scroll)

        if self._on_title_change is not None:
            about_title = (
                self._localization_manager.get("settings.about").upper()
                if self._localization_manager is not None
                else "ABOUT"
            )
            self._on_title_change(about_title)

        return True

    def dispose(self) -> None:
        """Release widgets, shader tick, and callbacks safely."""
        if self._disposed:
            return
        self._disposed = True

        if self._brand_logo is not None:
            self._brand_logo.dispose()
            self._brand_logo = None

        Animation.cancel_all(self._main_scroll, "opacity")
        if self._detail_view is not None:
            Animation.cancel_all(self._detail_view, "opacity")
            if self._detail_view.parent is self:
                self.remove_widget(self._detail_view)
            self._detail_view = None

        for row in self._rows:
            row.dispose()
        self._rows.clear()

        self._diagnostics_manager = None
        self._on_back = None
        self._localization_manager = None
        self._on_title_change = None