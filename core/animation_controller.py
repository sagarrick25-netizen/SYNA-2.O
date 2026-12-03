"""core/animation_controller.py — SYNA 2.0 animation coordinator.

Bridges the operational :class:`StateManager` to the visual components
(orb, particle system) so that every state change is reflected
consistently across the UI.

Compatible with Python 3.13 + Kivy 2.3.1 (Android / Pydroid 3).
"""

from __future__ import annotations

import logging
import threading
from typing import Any

from kivy.clock import Clock

from core.state_manager import State, StateManager

__all__ = ("AnimationController",)

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Mapping: StateManager -> Orb Visuals
# ---------------------------------------------------------------------------
_ORB_STATE_MAP = {
    State.IDLE:       "idle",
    State.LISTENING:  "listening",
    State.THINKING:   "thinking",
    State.SPEAKING:   "speaking",
    State.PROCESSING: "thinking",
    State.ERROR:      "error",
}


# ---------------------------------------------------------------------------
# State -> particle intensity mapping
# ---------------------------------------------------------------------------
_PARTICLE_INTENSITY = {
    State.IDLE:       1.00,
    State.LISTENING:  1.15,
    State.THINKING:   1.30,
    State.SPEAKING:   1.10,
    State.PROCESSING: 1.30,
    State.ERROR:      0.60,
}


def _on_main_thread() -> bool:
    """Return ``True`` when the current thread is the Kivy main thread."""
    return threading.current_thread() is threading.main_thread()


# ---------------------------------------------------------------------------
# Controller
# ---------------------------------------------------------------------------

class AnimationController:
    """Coordinate SYNA's visual components with the operational state."""

    def __init__(
        self,
        state_manager: StateManager,
        orb: Any = None,
        particles: Any = None,
    ) -> None:
        if state_manager is None:
            raise ValueError("state_manager is required")
        self._state_manager = state_manager
        self._orb = orb
        self._particles = particles

        self._running = False
        self._subscribed = False
        self._disposed = False

    # ---- read-only state -------------------------------------------------

    @property
    def running(self) -> bool:
        return self._running

    @property
    def disposed(self) -> bool:
        return self._disposed

    # ---- lifecycle -------------------------------------------------------

    def start(self) -> bool:
        if self._disposed:
            log.debug("start() ignored: AnimationController is disposed")
            return False
        if self._running:
            return True
        if not self._subscribe():
            return False
        self._running = True
        self._apply_state(self._state_manager.get_state())
        return True

    def stop(self) -> bool:
        if self._disposed:
            return False
        if not self._running:
            return True
        self._running = False
        self._unsubscribe()
        return True

    def pause(self) -> bool:
        return self.stop()

    def resume(self) -> bool:
        return self.start()

    def dispose(self) -> None:
        if self._disposed:
            return
        self._disposed = True
        self._running = False
        self._unsubscribe()
        self._orb = None
        self._particles = None

    # ---- subscription plumbing ------------------------------------------

    def _subscribe(self) -> bool:
        if self._subscribed:
            return True
        if self._disposed:
            return False
        if self._state_manager.disposed:
            log.warning("Cannot subscribe: StateManager is disposed")
            return False
        try:
            ok = self._state_manager.subscribe(self._on_state_changed)
        except Exception:
            log.exception("StateManager.subscribe raised")
            return False
        if ok:
            self._subscribed = True
            return True
        log.warning("StateManager.subscribe returned False")
        return False

    def _unsubscribe(self) -> None:
        if not self._subscribed:
            return
        self._subscribed = False
        if self._state_manager.disposed:
            return
        try:
            self._state_manager.unsubscribe(self._on_state_changed)
        except Exception:
            log.exception("StateManager.unsubscribe raised")

    # ---- notification handling ------------------------------------------

    def _on_state_changed(self, _old_state: State, new_state: State) -> None:
        if self._disposed or not self._running:
            return
        if _on_main_thread():
            self._apply_state(new_state)
            return
        try:
            Clock.schedule_once(
                lambda _dt: self._apply_state_guarded(new_state), 0
            )
        except Exception:
            log.exception(
                "Clock.schedule_once failed for state %r; skipping "
                "visual update.", new_state
            )

    def _apply_state_guarded(self, state: State) -> None:
        if self._disposed or not self._running:
            return
        self._apply_state(state)

    # ---- visual updates --------------------------------------------------

    def _apply_state(self, state: State) -> None:
        if self._disposed:
            return

        state_name = state.value

        # ---- Orb — takes a string state ----
        orb = self._orb
        if orb is not None:
            setter = getattr(orb, "set_state", None)
            if callable(setter):
                try:
                    orb_visual_state = _ORB_STATE_MAP.get(state, "idle")
                    setter(orb_visual_state)
                except Exception:
                    log.exception(
                        "orb.set_state(%r) failed", state_name
                    )
            else:
                log.debug("orb has no set_state(); skipping")

        # ---- ParticleSystem — takes an intensity float ----
        particles = self._particles
        if particles is not None:
            setter = getattr(particles, "set_intensity", None)
            if callable(setter):
                try:
                    intensity = _PARTICLE_INTENSITY.get(state, 1.0)
                    setter(intensity)
                except Exception:
                    log.exception(
                        "particles.set_intensity failed for state %r",
                        state_name,
                    )
            else:
                log.debug("particles has no set_intensity(); skipping")
