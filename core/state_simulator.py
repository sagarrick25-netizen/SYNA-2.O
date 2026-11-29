"""core/state_simulator.py — SYNA 2.0 temporary state cycler.

Development-only helper that drives the StateManager through a repeating
sequence of operational states so that Orb, OrbRing (formation + rotation
+ fade-out), particle intensities and error visuals can be visually
verified before the real voice/AI backend is wired in.

This module **only** talks to StateManager. It never touches widgets,
AnimationController, or any UI code — those respond through their own
existing subscription to StateManager.

How to disable when the real backend is ready:
    Set ``ENABLE_STATE_SIMULATOR = False`` below, or simply do not call
    ``start()`` from ``main.py``.

Sequence (configurable via ``SEQUENCE``):
    IDLE(4s) → LISTENING(5s) → THINKING(4s) → SPEAKING(5s) → ERROR(3s)
    → repeat from IDLE

Lifecycle:
    start()    reset to IDLE, then begin the cycle. Idempotent.
    pause()    hold current state, remember remaining duration.
    resume()   continue from paused step.
    stop()     halt the cycle without disposing. Reversible via start().
    dispose()  permanent shutdown. Idempotent. Cancels any pending event.

Compatible with Python 3.13 + Kivy 2.3.1 (Android / Pydroid 3).
"""

from __future__ import annotations

import logging

from kivy.clock import Clock

from core.state_manager import State, StateManager

__all__ = ("StateSimulator", "SEQUENCE", "ENABLE_STATE_SIMULATOR")

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Feature flag — flip to False to disable the simulator for production.
# ---------------------------------------------------------------------------

ENABLE_STATE_SIMULATOR = False


# ---------------------------------------------------------------------------
# Sequence — (State, hold_duration_seconds)
# ---------------------------------------------------------------------------
# All transitions here are legal per StateManager's transition table:
#   IDLE → LISTENING → THINKING → SPEAKING → ERROR → IDLE → ...
# Edit timing here if needed; edit states only after verifying legality.

SEQUENCE: tuple[tuple[State, float], ...] = (
    (State.IDLE,       4.0),
    (State.LISTENING,  5.0),
    (State.THINKING,   4.0),
    (State.SPEAKING,   5.0),
    (State.ERROR,      3.0),
)


# ---------------------------------------------------------------------------
# Simulator
# ---------------------------------------------------------------------------

class StateSimulator:
    """Temporary state cycler used for visual development testing.

    Does not own any Clock interval; uses a single ``schedule_once`` chain.
    At most one pending event exists at any time, so duplicate scheduling
    is impossible by construction.
    """

    def __init__(self, state_manager: StateManager) -> None:
        if state_manager is None:
            raise ValueError("state_manager is required")
        self._sm = state_manager

        self._step = 0
        self._remaining = 0.0
        self._event = None              # ClockEvent or None
        self._running = False
        self._paused = False
        self._disposed = False

    # ---- read-only properties -------------------------------------------

    @property
    def running(self) -> bool:
        return self._running

    @property
    def paused(self) -> bool:
        return self._paused

    @property
    def disposed(self) -> bool:
        return self._disposed

    @property
    def current_step(self) -> tuple[State, float]:
        """The (state, duration) pair for the current step."""
        return SEQUENCE[self._step]

    # ---- lifecycle ------------------------------------------------------

    def start(self) -> bool:
        """Reset to IDLE and begin the cycle.

        Idempotent — calling ``start()`` while already running returns
        ``True`` without disturbing the sequence. Returns ``False`` if the
        simulator or the StateManager is already disposed.
        """
        if self._disposed:
            log.warning("StateSimulator.start(): already disposed")
            return False
        if self._running:
            return True
        if self._sm.disposed:
            log.warning("StateSimulator.start(): StateManager is disposed")
            return False

        # Clean slate. If we are not already idle, force idle first so the
        # OrbRing fades out any previous formation, and the sequence starts
        # from a known phase.
        if not self._sm.is_state(State.IDLE):
            result = self._sm.reset()
            if result.success and result.changed:
                log.info("StateSimulator: forced reset to idle")

        # Step 0 is IDLE — we are already there. Just hold for the
        # configured idle duration, then advance.
        self._step = 0
        self._running = True
        self._paused = False
        self._remaining = SEQUENCE[0][1]
        self._event = Clock.schedule_once(
            self._advance, max(0.01, self._remaining)
        )

        log.info(
            "StateSimulator started — sequence of %d steps",
            len(SEQUENCE),
        )
        return True

    def pause(self) -> bool:
        """Pause the current step; remember remaining duration.

        The current state remains active (OrbRing keeps animating), but
        the clock does not advance to the next step until resume() is
        called. Idempotent when already paused.
        """
        if self._disposed:
            return False
        if not self._running or self._paused:
            return self._running
        self._cancel_event()
        self._paused = True
        log.info(
            "StateSimulator paused at step %d (%s)",
            self._step, self.current_step[0].value,
        )
        return True

    def resume(self) -> bool:
        """Continue from where pause() stopped.

        Note: the full remaining duration of the paused step is restarted.
        Precision is not important for a dev tool; simplicity is.
        Idempotent when not paused.
        """
        if self._disposed:
            return False
        if not self._running or not self._paused:
            return self._running
        self._paused = False
        self._event = Clock.schedule_once(
            self._advance, max(0.01, self._remaining)
        )
        log.info(
            "StateSimulator resumed at step %d (%s)",
            self._step, self.current_step[0].value,
        )
        return True

    def stop(self) -> bool:
        """Halt cycling. Reversible via start().

        The StateManager is left in whatever state it currently holds;
        stop() does not force a transition. Call StateManager.reset()
        separately if a clean idle is desired.
        """
        if self._disposed:
            return False
        if not self._running:
            return True
        self._cancel_event()
        self._running = False
        self._paused = False
        log.info("StateSimulator stopped")
        return True

    def dispose(self) -> None:
        """Permanently shut down. Idempotent."""
        if self._disposed:
            return
        self._disposed = True
        self._running = False
        self._paused = False
        self._cancel_event()
        log.info("StateSimulator disposed")

    # ---- internals ------------------------------------------------------

    def _advance(self, _dt: float) -> None:
        """Clock callback: apply the next state and re-schedule."""
        self._event = None
        if self._disposed or not self._running or self._paused:
            return

        self._step = (self._step + 1) % len(SEQUENCE)
        target, duration = SEQUENCE[self._step]

        result = self._sm.set_state(target)

        if result.success:
            if result.changed:
                log.info(
                    "StateSimulator: %s -> %s (hold %.1fs)",
                    result.state.value,   # result.state is the new state
                    target.value,
                    duration,
                )
            else:
                log.debug(
                    "StateSimulator: already in %s", target.value,
                )
        else:
            # Should not happen with the built-in SEQUENCE, but log and
            # continue — the cycle should keep going even if one step is
            # rejected (e.g. someone set an incompatible state outside
            # the simulator).
            log.warning(
                "StateSimulator: set_state(%s) rejected: %s",
                target.value, result.reason,
            )

        self._remaining = duration
        self._event = Clock.schedule_once(
            self._advance, max(0.01, duration)
        )

    def _cancel_event(self) -> None:
        event = self._event
        if event is not None:
            self._event = None
            event.cancel()
