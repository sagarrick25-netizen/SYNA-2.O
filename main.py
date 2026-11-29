
"""main.py — SYNA 2.0 application entry point.

Wires together every existing module into a single working Kivy app.

Compatible with Python 3.13 + Kivy 2.3.1 and KivyMD 2.0.1.dev0
(Android / Pydroid 3). KivyMD is used by Dock and Settings icon components.
"""

from __future__ import annotations

# ===========================================================================
# ---- SHIELD: Bypass KivyMD 2.0.1.dev0's materialshapes → cairo chain ----
# ===========================================================================

import sys
import types
import traceback

# Initialize diagnostics before importing Kivy or KivyMD.
# Android-specific APIs are imported only when the diagnostic engine needs them.
startup_diagnostics = None
try:
    from startup_diagnostics import initialize_diagnostics
    startup_diagnostics = initialize_diagnostics()
    if startup_diagnostics is not None:
        startup_diagnostics.checkpoint(
            "main.py started; diagnostic engine connected before Kivy imports"
        )
except Exception:
    sys.stderr.write(
        "SYNA startup diagnostics initialization failed:\n"
        + traceback.format_exc()
    )

# ---- Layer 1: replace kivymd.uix.fitimage before KivyMD is imported ----
if "kivymd.uix.fitimage" not in sys.modules:
    try:
        from kivy.uix.image import AsyncImage

        class _SynaFitImage(AsyncImage):
            """Lightweight FitImage replacement that never touches cairo."""

            def __init__(self, **kwargs):
                kwargs.pop("radius", None)
                kwargs.pop("shape", None)
                kwargs.pop("fill_color", None)
                super().__init__(**kwargs)

        _fi_pkg = types.ModuleType("kivymd.uix.fitimage")
        _fi_pkg.__path__ = []
        _fi_pkg.FitImage = _SynaFitImage
        sys.modules["kivymd.uix.fitimage"] = _fi_pkg

        _fi_inner = types.ModuleType("kivymd.uix.fitimage.fitimage")
        _fi_inner.__path__ = []
        _fi_inner.FitImage = _SynaFitImage
        sys.modules["kivymd.uix.fitimage.fitimage"] = _fi_inner

    except Exception:
        pass


# ---- Layer 2: materialshapes package safety stub -----------------------
if "materialshapes" not in sys.modules:
    try:
        _ms = types.ModuleType("materialshapes")
        _ms.__path__ = []
        sys.modules["materialshapes"] = _ms

        from kivy.uix.widget import Widget as _KivyWidget

        class _MaterialShape(_KivyWidget):
            """Minimal stand-in for materialshapes.kivy_widget.MaterialShape."""

            def __init__(self, **kwargs):
                kwargs.pop("shape", None)
                kwargs.pop("fill_color", None)
                super().__init__(**kwargs)

        _kw = types.ModuleType("materialshapes.kivy_widget")
        _kw.__path__ = []
        _kw.MaterialShape = _MaterialShape

        sys.modules["materialshapes.kivy_widget"] = _kw
        _ms.kivy_widget = _kw

    except Exception:
        pass


# ===========================================================================
# Startup / crash diagnostics
# Log file: /storage/emulated/0/SYNA_crash.log
# ===========================================================================

import traceback
from datetime import datetime


ERROR_LOG = "/storage/emulated/0/SYNA_crash.log"


def _write_diagnostic(message: str) -> None:
    """Append a diagnostic message without allowing logging to crash the app."""

    try:
        with open(ERROR_LOG, "a", encoding="utf-8") as _file:
            _file.write(
                f"[{datetime.now().isoformat(timespec='seconds')}] "
                f"{message}\n"
            )
            _file.flush()

    except Exception:
        pass


def _diagnostic_excepthook(exc_type, exc_value, exc_tb) -> None:

    try:
        with open(ERROR_LOG, "a", encoding="utf-8") as _file:

            _file.write(
                "\n========== UNCAUGHT PYTHON EXCEPTION ==========\n"
            )

            traceback.print_exception(
                exc_type,
                exc_value,
                exc_tb,
                file=_file,
            )

            _file.write(
                "========== END EXCEPTION ==========\n"
            )

            _file.flush()

    except Exception:
        pass


_write_diagnostic("\n========== SYNA STARTUP ==========")

if startup_diagnostics is not None:
    startup_diagnostics.checkpoint(
        "Kivy compatibility shield completed"
    )


# ===========================================================================
# Application imports
# ===========================================================================

import logging

from kivymd.app import MDApp

from kivy.core.window import Window
from kivy.uix.floatlayout import FloatLayout

from core.state_manager import StateManager
from core.settings_manager import SettingsManager
from core.localization_manager import LocalizationManager
from core.animation_controller import AnimationController
from core.state_simulator import (
    StateSimulator,
    ENABLE_STATE_SIMULATOR,
)
from core.network_monitor import NetworkMonitor
from core.diagnostics_manager import DiagnosticsManager

from ui.background import AnimatedBackground
from ui.particles import ParticleSystem
from ui.orb import PlasmaOrb
from ui.orb_ring import OrbRing

from ui.buttons.dock import Dock
from ui.buttons.more_settings_button import MoreSettingsButton

from ui.components import SynaBrand
from ui.home_screen import HomeScreen
from ui.settings.settings_screen import SettingsScreen

if startup_diagnostics is not None:
    startup_diagnostics.checkpoint(
        "All SYNA application modules imported successfully"
    )


__all__ = ("SynaRoot", "SynaApp")

log = logging.getLogger(__name__)


# ===========================================================================
# Root layout
# ===========================================================================

class SynaRoot(FloatLayout):
    """The one and only full-screen root of SYNA 2.0.

    SynaRoot owns the existing Home UI, Chat adapter, Settings manager
    and reusable Settings overlay. No second application root is created.
    """

    def __init__(self, **kwargs):

        super().__init__(**kwargs)

        self._disposed = False
        self._live_ui_active = False

        self._setup_components()

        Window.bind(
            size=self._on_window_resize
        )

        self._apply_sizes()

    # ------------------------------------------------------------------
    # COMPONENT CONSTRUCTION
    # ------------------------------------------------------------------

    def _setup_components(self) -> None:

        # 1. Existing application state manager.
        self.state_manager = StateManager()

        # 1b. Persistent user preferences.
        # SettingsManager resolves App.user_data_dir.
        self.settings_manager = SettingsManager()

        # One shared Localizer reads System Language from SettingsManager.
        self.localization_manager = LocalizationManager(self.settings_manager)

        # 2. Animated background.
        self.background = AnimatedBackground()
        self.add_widget(self.background)

        # 3. Background particles.
        self.particles = ParticleSystem(count=45)
        self.add_widget(self.particles)

        # 4. Central Plasma Orb.
        self.orb = PlasmaOrb(
            size_hint=(None, None),
            pos_hint={
                "center_x": 0.5,
                "center_y": 0.5,
            },
        )
        self.add_widget(self.orb)

        # 5. Orbital rings.
        self.rings = OrbRing(
            size_hint=(None, None),
            pos_hint={
                "center_x": 0.5,
                "center_y": 0.5,
            },
        )
        self.add_widget(self.rings)

        # 6. Existing bottom Dock.
        self.dock = Dock(
            on_chat=self._on_dock_chat,
            on_voice=self._on_dock_voice,
            on_live=self._on_dock_live,
            on_history=self._on_dock_history,
            on_settings=self._on_dock_settings,
        )

        self.add_widget(self.dock)

        # 7. Existing top-right More Settings control.
        self.more_settings_btn = MoreSettingsButton(
            on_more_settings=self._on_more_settings,
        )

        self.add_widget(self.more_settings_btn)

        # 8. Existing Syna branding.
        self.syna_brand = SynaBrand()
        self.add_widget(self.syna_brand)

        # 8b. Existing network monitor.
        self.network_monitor = NetworkMonitor(
            on_status_change=self.syna_brand.set_network_status,
        )

        if not self.network_monitor.start():
            log.warning(
                "NetworkMonitor.start() returned False — "
                "network dot will remain in the unknown state"
            )

        # 8c. Existing HomeScreen adapter.
        # It independently owns the ChatController.
        self.home_screen = HomeScreen(
            self,
            localization_manager=self.localization_manager,
        )

        # 8d. Runtime diagnostics manager.
        self.diagnostics_manager = DiagnosticsManager(
            startup_diagnostics=startup_diagnostics,
        )

        # 8e. One reusable full-screen Settings overlay.
        # It is added after Chat, so it appears above Chat when visible.
        self.settings_screen = SettingsScreen(
            settings_manager=self.settings_manager,
            diagnostics_manager=self.diagnostics_manager,
            localization_manager=self.localization_manager,
            on_close=self._on_settings_closed,
            on_saved=self._on_settings_saved,
        )


        log.info(
            "Settings system initialized (screen=%s, storage=%s)",
            type(self.settings_screen).__name__,
            self.settings_manager.file_path,
        )

        # Existing crash log also records successful Settings initialization.
        _write_diagnostic(
            "Settings system initialized: "
            f"screen={type(self.settings_screen).__name__}; "
            f"storage={self.settings_manager.file_path}"
        )

        # 9. Existing animation controller.
        self.controller = AnimationController(
            state_manager=self.state_manager,
            orb=self.orb,
            orb_ring=self.rings,
            particles=self.particles,
        )

        if not self.controller.start():
            log.warning(
                "AnimationController.start() returned False — "
                "visuals will not follow operational state changes"
            )

        # 10. Optional development state simulator.
        self.state_simulator = None

        if ENABLE_STATE_SIMULATOR:

            self.state_simulator = StateSimulator(
                self.state_manager
            )

            if not self.state_simulator.start():
                log.warning(
                    "StateSimulator.start() returned False — "
                    "automatic state testing is disabled"
                )

    # ------------------------------------------------------------------
    # MORE SETTINGS BUTTON
    # ------------------------------------------------------------------

    def _on_more_settings(self) -> None:
        """Existing top-right More Settings action remains separate."""

        if self._disposed:
            return

        log.info(
            "More Settings selected — separate menu is not implemented."
        )

    # ------------------------------------------------------------------
    # SETTINGS SCREEN INTEGRATION
    # ------------------------------------------------------------------

    def open_settings(self) -> bool:
        """Open the existing reusable full-screen Settings overlay."""

        if self._disposed or self._live_ui_active:
            return False

        screen = getattr(
            self,
            "settings_screen",
            None,
        )

        if screen is None:
            log.error(
                "Settings screen is not initialized."
            )
            return False

        try:
            # Normally already attached. Guard against duplicate ownership.
            if screen.parent is not self:
                self.add_widget(screen)

            opened = bool(screen.open())

            if opened:
                _write_diagnostic(
                    "Settings screen opening animation started from Dock."
                )

            return opened

        except Exception:
            log.exception(
                "Could not open Settings screen."
            )
            return False

    def _on_settings_closed(self) -> None:
        if self.settings_screen.parent is self:
            self.remove_widget(self.settings_screen)

        if not self._disposed:
            log.info(
                "Settings screen closed; instance retained for reuse."
            )

    def _on_settings_saved(self) -> None:

        if not self._disposed:
            # Apply a newly saved System Language to subscribed UI labels.
            # Chat/Voice response preferences remain independent values.
            self.localization_manager.refresh()
            log.info(
                "Settings preferences saved."
            )

    # ------------------------------------------------------------------
    # DOCK CALLBACKS
    # ------------------------------------------------------------------

    def _on_dock_chat(self) -> None:

        if self._disposed or self._live_ui_active:
            return

        home = getattr(
            self,
            "home_screen",
            None,
        )

        if home is not None:
            home.open_chat()

    def _on_dock_voice(self) -> None:

        if self._disposed or self._live_ui_active:
            return

        log.info(
            "Dock action: Voice selected; speech service is not connected yet."
        )

    def _on_dock_live(self) -> None:

        if self._disposed:
            return

        self._live_ui_active = not self._live_ui_active

        self.dock.set_live_active(
            self._live_ui_active
        )

        if self._live_ui_active:

            # Preserve existing Live behavior: close Chat when Live activates.
            home = getattr(
                self,
                "home_screen",
                None,
            )

            if home is not None:
                try:
                    home.close_chat()

                except Exception:
                    log.exception(
                        "home_screen.close_chat failed"
                    )

            log.info(
                "Dock UI: Live mode activated; Chat, Voice, History and "
                "Settings are disabled. Live backend is not connected."
            )

        else:

            log.info(
                "Dock UI: Live mode deactivated; all Dock buttons are enabled."
            )

    def _on_dock_history(self) -> None:

        if self._disposed or self._live_ui_active:
            return

        log.info(
            "Dock action: History selected; History view is not connected yet."
        )

    def _on_dock_settings(self) -> None:

        if self._disposed or self._live_ui_active:
            return

        self.open_settings()

    # ------------------------------------------------------------------
    # RESPONSIVE SIZING
    # ------------------------------------------------------------------

    def _apply_sizes(self, *_args) -> None:

        if self._disposed:
            return

        width, height = Window.size

        base = min(
            width,
            height,
        )

        if base < 1:
            return

        orb_size = base * 0.55
        ring_size = orb_size * 1.30

        self.orb.size = (
            orb_size,
            orb_size,
        )

        self.rings.size = (
            ring_size,
            ring_size,
        )

    def _on_window_resize(self, *_args) -> None:
        self._apply_sizes()

    # ------------------------------------------------------------------
    # LIFECYCLE / DISPOSAL
    # ------------------------------------------------------------------

    def dispose(self) -> None:
        """Dispose owned components safely and idempotently."""

        if self._disposed:
            return

        self._disposed = True

        # 1. Stop root Window binding.
        try:
            Window.unbind(
                size=self._on_window_resize
            )

        except Exception:
            log.exception(
                "Window.unbind failed"
            )

        # 1a. Settings overlay.
        settings_screen = getattr(
            self,
            "settings_screen",
            None,
        )

        if settings_screen is not None:
            try:
                settings_screen.dispose()

            except Exception:
                log.exception(
                    "SettingsScreen.dispose failed"
                )

        # 1a-2. Diagnostics manager.
        diagnostics_manager = getattr(
            self,
            "diagnostics_manager",
            None,
        )

        if diagnostics_manager is not None:
            try:
                diagnostics_manager.dispose()

            except Exception:
                log.exception(
                    "DiagnosticsManager.dispose failed"
                )

        # 1b. Network monitor must stop before SynaBrand.
        network_monitor = getattr(
            self,
            "network_monitor",
            None,
        )

        if network_monitor is not None:
            try:
                network_monitor.dispose()

            except Exception:
                log.exception(
                    "NetworkMonitor.dispose failed"
                )

        # 1c. More Settings button.
        more_settings = getattr(
            self,
            "more_settings_btn",
            None,
        )

        if more_settings is not None:
            try:
                more_settings.dispose()

            except Exception:
                log.exception(
                    "MoreSettingsButton.dispose failed"
                )

        # 1d. SynaBrand.
        brand = getattr(
            self,
            "syna_brand",
            None,
        )

        if brand is not None:
            try:
                brand.dispose()

            except Exception:
                log.exception(
                    "SynaBrand.dispose failed"
                )

        # 1e. Dock.
        dock = getattr(
            self,
            "dock",
            None,
        )

        if dock is not None:
            try:
                self._live_ui_active = False
                dock.set_live_active(False)
                dock.dispose()

            except Exception:
                log.exception(
                    "Dock.dispose failed"
                )

        # 1f. HomeScreen owns the ChatController.
        home = getattr(
            self,
            "home_screen",
            None,
        )

        if home is not None:
            try:
                home.dispose()

            except Exception:
                log.exception(
                    "HomeScreen.dispose failed"
                )

        # Subscribers are now disposed; release the shared Localizer last.
        localization_manager = getattr(self, "localization_manager", None)
        if localization_manager is not None:
            try:
                localization_manager.dispose()
            except Exception:
                log.exception("LocalizationManager.dispose failed")

        # 2. Development simulator.
        simulator = getattr(
            self,
            "state_simulator",
            None,
        )

        if simulator is not None:
            try:
                simulator.dispose()

            except Exception:
                log.exception(
                    "StateSimulator.dispose failed"
                )

        # 3. Animation controller.
        controller = getattr(
            self,
            "controller",
            None,
        )

        if controller is not None:
            try:
                controller.dispose()

            except Exception:
                log.exception(
                    "AnimationController.dispose failed"
                )

        # 4. Existing visual widgets.
        for name in (
            "rings",
            "orb",
            "particles",
        ):

            component = getattr(
                self,
                name,
                None,
            )

            if component is None:
                continue

            disposer = getattr(
                component,
                "dispose",
                None,
            )

            if callable(disposer):
                try:
                    disposer()

                except Exception:
                    log.exception(
                        "%s.dispose failed",
                        name,
                    )

            else:
                log.debug(
                    "%s has no dispose(); skipping",
                    name,
                )

        # 5. Animated background.
        background = getattr(
            self,
            "background",
            None,
        )

        if background is not None:

            stopper = getattr(
                background,
                "stop_animation",
                None,
            )

            if callable(stopper):
                try:
                    stopper()

                except Exception:
                    log.exception(
                        "background.stop_animation failed"
                    )

            else:
                log.debug(
                    "background has no stop_animation(); skipping"
                )

        # 6. StateManager last.
        state_manager = getattr(
            self,
            "state_manager",
            None,
        )

        if state_manager is not None:
            try:
                state_manager.dispose()

            except Exception:
                log.exception(
                    "StateManager.dispose failed"
                )


# ===========================================================================
# Application
# ===========================================================================

class SynaApp(MDApp):
    """SYNA 2.0 Kivy application wrapper."""

    def build(self):

        self.title = "SYNA 2.0"

        self.theme_cls.theme_style = "Dark"
        self.theme_cls.primary_palette = "Cyan"

        Window.clearcolor = (
            0.02,
            0.03,
            0.09,
            1.0,
        )

        return SynaRoot()

    def on_stop(self):

        root = self.root

        if root is not None and hasattr(root, "dispose"):
            root.dispose()

        if startup_diagnostics is not None:
            startup_diagnostics.shutdown()


# ===========================================================================
# Entry point
# ===========================================================================

if __name__ == "__main__":

    _write_diagnostic(
        "Imports completed; launching SynaApp().run()"
    )

    if startup_diagnostics is not None:
        startup_diagnostics.checkpoint(
            "Imports completed; launching Kivy event loop"
        )

    try:

        app = SynaApp()

        _write_diagnostic(
            "SynaApp object created; entering Kivy event loop"
        )

        app.run()

        _write_diagnostic(
            "Kivy event loop exited normally"
        )

    except BaseException:

        try:
            with open(
                ERROR_LOG,
                "a",
                encoding="utf-8",
            ) as _file:

                _file.write(
                    "\n========== SYNA APP CRASH ==========\n"
                )

                traceback.print_exc(file=_file)

                _file.write(
                    "========== END APP CRASH ==========\n"
                )

                _file.flush()

        except Exception:
            pass

        raise
