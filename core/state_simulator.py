"""core/state_simulator.py — SYNA 2.0 temporary state cycler.

Development-only helper that drives the StateManager through a repeating
sequence of operational states so that Orb, particle intensities and error
visuals can be visually verified before the real voice/AI backend is wired in.

Sequence:
    IDLE(15s) -> LISTENING(15s) -> THINKING(15s) -> SPEAKING(15s) -> ERROR(15s) -> IDLE(15s) -> repeat

Total cycle duration: 75 seconds.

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
ENABLE_STATE_SIMULATOR = True


# ---------------------------------------------------------------------------
# Sequence — (State, hold_duration_seconds)
# ---------------------------------------------------------------------------
SEQUENCE: tuple[tuple[State, float], ...] = (
    (State.IDLE,       15.0),
    (State.LISTENING,  15.0),
    (State.THINKING,   15.0),
    (State.SPEAKING,   15.0),
    (State.ERROR,      15.0),
)


class StateSimulator:
    """Temporary state cycler used for visual development testing."""

    def __init__(self, state_manager: StateManager) -> None:
        if state_manager is None:
            raise ValueError("state_manager is required")
        self._sm = state_manager

        self._step = 0
        self._remaining = 0.0
        self._event = None
        self._running = False
        self._paused = False
        self._disposed = False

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
        return SEQUENCE[self._step]

    def start(self) -> bool:
        if self._disposed:
            log.warning("StateSimulator.start(): already disposed")
            return False
        if self._running:
            return True
        if self._sm.disposed:
            log.warning("StateSimulator.start(): StateManager is disposed")
            return False

        if not self._sm.is_state(State.IDLE):
            result = self._sm.reset()
            if result.success and result.changed:
                log.info("StateSimulator: forced reset to idle")

        self._cancel_event()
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
        if self._disposed:
            return False
        if not self._running or not self._paused:
            return self._running
        self._cancel_event()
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
        if self._disposed:
            return
        self._disposed = True
        self._running = False
        self._paused = False
        self._cancel_event()
        log.info("StateSimulator disposed")

    def _advance(self, _dt: float) -> None:
        self._event = None
        if self._disposed or not self._running or self._paused:
            return
        if self._sm.disposed:
            log.warning("StateSimulator._advance(): StateManager is disposed; stopping")
            self._running = False
            return

        self._step = (self._step + 1) % len(SEQUENCE)
        target, duration = SEQUENCE[self._step]

        result = self._sm.set_state(target)

        # Recover back to IDLE via public reset() if direct set_state(IDLE)
        # is rejected (for example, when recovering from ERROR).
        if not result.success and target == State.IDLE:
            reset_fn = getattr(self._sm, "reset", None)
            if callable(reset_fn):
                reset_result = reset_fn()
                if getattr(reset_result, "success", False):
                    result = reset_result

        if result.success and result.changed:
            log.info(
                "StateSimulator: -> %s (hold %.1fs)",
                target.value, duration,
            )
        elif result.success:
            log.info(
                "StateSimulator: already in %s (hold %.1fs)",
                target.value, duration,
            )
        else:
            log.warning(
                "StateSimulator: transition to %s rejected: %s",
                target.value, result.reason,
            )

        self._remaining = duration
        self._cancel_event()
        self._event = Clock.schedule_once(
            self._advance, max(0.01, duration)
        )

    def _cancel_event(self) -> None:
        event = self._event
        if event is not None:
            self._event = None
            event.cancel()
