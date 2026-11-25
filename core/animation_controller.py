"""core/animation_controller.py — SYNA 2.0 animation coordinator.

Bridges the operational :class:`StateManager` to the visual components
(orb, orb ring, particle system) so that every state change is reflected
consistently across the UI.

The controller uses **duck typing** — it calls only the well-known methods
listed below, and silently skips any component that is missing one::

    orb_ring.set_state(state_name: str)    # "idle", "listening", ...
    particles.set_intensity(value: float)  # 0.0 – 1.5
    orb.set_state(state_name: str)         # optional

The controller does **not own** the visual components: the parent
container owns them and is responsible for their own ``dispose()`` calls.
The controller only manages its own StateManager subscription.

``StateManager`` remains the single source of truth for operational state.
The controller merely observes it — it never calls ``set_state()`` on the
manager.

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
# State -> particle intensity mapping
# ---------------------------------------------------------------------------
# Matches the palette used by ``ui/particles.py`` (which clamps to
# 0.0 – 1.5) and the visual profiles already implemented by
# ``ui/orb_ring.py``. Brightest in active states, dimmest on error.
#
_PARTICLE_INTENSITY: dict[State, float] = {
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
    """Coordinate SYNA's visual components with the operational state.

    Typical usage::

        sm = StateManager()
        controller = AnimationController(
            state_manager=sm,
            orb=orb_widget,             # optional
            orb_ring=ring_widget,       # optional
            particles=particles_widget, # optional
        )
        controller.start()       # subscribe + apply current state
        ...
        controller.dispose()     # teardown (does NOT dispose widgets)

    Thread safety
    -------------
    **Lifecycle methods** — ``start()``, ``stop()``, ``pause()``,
    ``resume()`` and ``dispose()`` **must be called from the Kivy main
    thread.** They mutate subscription flags and widget state directly and
    are not internally synchronised.

    **State changes** — ``StateManager.set_state()`` may be called from any
    thread. StateManager dispatches listener notifications on the Kivy
    main thread when the caller is off-thread, so
    ``_on_state_changed()`` normally already runs on the main thread.

    **Defensive path** — if ``_on_state_changed()`` is ever invoked
    off-thread (a state that should not occur given StateManager's own
    guarantees), it re-dispatches via ``Clock.schedule_once``. It never
    calls widget methods directly from the background thread.
    """

    def __init__(
        self,
        state_manager: StateManager,
        orb: Any = None,
        orb_ring: Any = None,
        particles: Any = None,
    ) -> None:
        if state_manager is None:
            raise ValueError("state_manager is required")
        self._state_manager = state_manager
        self._orb = orb
        self._orb_ring = orb_ring
        self._particles = particles

        self._running = False
        self._subscribed = False
        self._disposed = False

    # ---- read-only state -------------------------------------------------

    @property
    def running(self) -> bool:
        """``True`` while the controller is actively coordinating."""
        return self._running

    @property
    def disposed(self) -> bool:
        """``True`` after :meth:`dispose` has been called."""
        return self._disposed

    # ---- lifecycle -------------------------------------------------------

    def start(self) -> bool:
        """Begin coordinating: subscribe and apply the current state.

        Must be called on the Kivy main thread.

        Idempotent — safe to call repeatedly. Returns ``True`` only if the
        controller is now actively subscribed and coordinating. Returns
        ``False`` if the controller is already disposed, the StateManager
        is disposed, or the subscription failed — in which case
        ``running`` remains ``False`` and no state has been applied.
        """
        if self._disposed:
            log.debug("start() ignored: AnimationController is disposed")
            return False
        if self._running:
            return True
        if not self._subscribe():
            # Subscription failed: keep _running=False so start() can be
            # retried once the underlying problem is fixed.
            return False
        self._running = True
        # Apply the current state so a mid-session start() reflects reality.
        self._apply_state(self._state_manager.get_state())
        return True

    def stop(self) -> bool:
        """Stop coordinating state-change notifications.

        Must be called on the Kivy main thread.

        Does **not** stop the widgets' own internal animations — they keep
        running at their last-applied state. Reversible via :meth:`start`.
        Idempotent. Returns ``False`` if disposed.
        """
        if self._disposed:
            return False
        if not self._running:
            return True
        self._running = False
        self._unsubscribe()
        return True

    def pause(self) -> bool:
        """Alias for :meth:`stop` — pauses state-change coordination."""
        return self.stop()

    def resume(self) -> bool:
        """Alias for :meth:`start` — resumes state-change coordination."""
        return self.start()

    def dispose(self) -> None:
        """Permanently tear down the controller. Idempotent.

        Must be called on the Kivy main thread.

        Unsubscribes from the StateManager, blocks all future state
        applications, and releases references to the visual components.
        The components themselves are **not** disposed — the parent
        container owns them.
        """
        if self._disposed:
            return
        self._disposed = True
        self._running = False
        self._unsubscribe()
        # Drop references so GC can reclaim the widgets once the parent
        # also lets go. Do NOT call their dispose() — we don't own them.
        self._orb = None
        self._orb_ring = None
        self._particles = None

    # ---- subscription plumbing ------------------------------------------

    def _subscribe(self) -> bool:
        """Subscribe to the StateManager. Returns whether we are subscribed.

        Idempotent: returns ``True`` when already subscribed, without
        calling ``subscribe()`` again. Returns ``False`` if this controller
        is disposed, the StateManager is disposed, ``subscribe()`` raised,
        or ``subscribe()`` returned ``False``.
        """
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
        # StateManager returns False for "not callable", "already
        # registered", or "disposed". We already checked disposed, and
        # the callback is a bound method, so this branch should be
        # unreachable unless the manager state changed under us.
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
        """StateManager listener — apply the new visual state.

        Runs on the Kivy main thread under normal conditions. Returns
        early if the controller is disposed **or stopped** — a listener
        snapshot taken before ``stop()``/``dispose()`` cannot defeat the
        lifecycle flags.
        """
        if self._disposed or not self._running:
            return
        if _on_main_thread():
            self._apply_state(new_state)
            return
        # Defensive: should never happen with StateManager's main-thread
        # dispatch guarantee. Re-schedule on the main thread; never call
        # widget methods from a background thread.
        try:
            Clock.schedule_once(
                lambda _dt: self._apply_state_guarded(new_state), 0
            )
        except Exception:
            log.exception(
                "Clock.schedule_once failed for state %r; skipping "
                "visual update. Not falling back to a background-thread "
                "dispatch because that would violate Kivy UI-thread "
                "safety.",
                new_state,
            )

    def _apply_state_guarded(self, state: State) -> None:
        """Main-thread wrapper for the scheduled defensive path."""
        if self._disposed or not self._running:
            return
        self._apply_state(state)

    # ---- visual updates --------------------------------------------------

    def _apply_state(self, state: State) -> None:
        """Push ``state`` into every present visual component.

        Each component is attempted independently so a failure in one
        does not block the others (mirrors StateManager's listener
        isolation policy). Missing components and missing methods are
        skipped silently (debug-logged).
        """
        if self._disposed:
            return

        state_name = state.value

        # ---- OrbRing — takes a string state ----
        ring = self._orb_ring
        if ring is not None:
            setter = getattr(ring, "set_state", None)
            if callable(setter):
                try:
                    setter(state_name)
                except Exception:
                    log.exception(
                        "orb_ring.set_state(%r) failed", state_name
                    )
            else:
                log.debug("orb_ring has no set_state(); skipping")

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

        # ---- PlasmaOrb — optional, string state ----
        orb = self._orb
        if orb is not None:
            setter = getattr(orb, "set_state", None)
            if callable(setter):
                try:
                    setter(state_name)
                except Exception:
                    log.exception(
                        "orb.set_state(%r) failed", state_name
                    )
            else:
                log.debug("orb has no set_state(); skipping")