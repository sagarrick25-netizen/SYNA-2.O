"""core/state_manager.py — SYNA 2.0 central state manager.

Thread-safe, Kivy-aware, dependency-free operational state bus for the
assistant. It owns *what SYNA is currently doing* and notifies registered
listeners whenever that changes.

Design goals
------------
* Zero UI knowledge — this module never imports ``ui.*`` or ``kivy.uix``.
* Thread-safe — background AI / voice threads may call ``set_state()``.
* Kivy-main-thread-safe — when Kivy is available and ``set_state()`` is
  invoked from a background thread, notifications are dispatched via
  ``kivy.clock.Clock.schedule_once`` so listeners can safely touch widgets.
* **Ordered notifications** — a monotonic sequence number is assigned under
  the same lock that changes state, so listeners are guaranteed to see
  transitions in the exact order the state was changed, even when multiple
  threads mutate state concurrently.
* **Reentrant-safe draining** — a listener may call ``set_state()`` from
  inside its own callback; the nested transition is queued and dispatched
  only after the current notification finishes delivering to all listeners.
* **Safe disposal** — every caller of ``dispose()`` blocks until any
  in-flight dispatch on another thread has completed; once any caller
  returns no new listener callback can start.
* Testable without Kivy — if Kivy is unavailable the module still works
  and dispatches synchronously. Nice for pytest / unit tests.
* Deterministic transitions — unknown states and illegal transitions are
  rejected with a clear :class:`StateChangeResult`.

Pure standard library (``enum``, ``logging``, ``threading``). No KivyMD,
no network, no storage, no AI calls, no animation, no drawing.
"""

from __future__ import annotations

import logging
import threading
from enum import Enum
from typing import Callable, NamedTuple

__all__ = (
    "State",
    "StateManager",
    "StateChangeResult",
    "Listener",
)

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Optional Kivy Clock — used only for main-thread dispatch from bg threads.
# Kept as an "optional import" so the module remains usable in pure tests.
# ---------------------------------------------------------------------------
try:  # pragma: no cover - trivially covered in either branch
    from kivy.clock import Clock as _KivyClock  # type: ignore
    _KIVY_AVAILABLE = True
except Exception:  # noqa: BLE001 — Kivy missing or not importable
    _KivyClock = None  # type: ignore
    _KIVY_AVAILABLE = False


# ---------------------------------------------------------------------------
# Public enums / types
# ---------------------------------------------------------------------------

class State(str, Enum):
    """Canonical SYNA operational states.

    Inherits from :class:`str` so ``State.IDLE == "idle"`` is ``True`` and
    values can be logged, persisted or sent as JSON without conversion.
    """

    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"
    PROCESSING = "processing"
    ERROR = "error"

    def __str__(self) -> str:  # nicer logs, str(f"state={State.IDLE}") -> "idle"
        return self.value


#: Signature every subscriber must implement.
Listener = Callable[[State, State], None]


class StateChangeResult(NamedTuple):
    """Outcome of :meth:`StateManager.set_state` / :meth:`StateManager.reset`.

    Attributes
    ----------
    success
        ``True`` if the request was accepted (including no-op same-state).
    changed
        ``True`` if the state actually changed and listeners were notified.
    state
        Resulting state. On failure it equals the previous (unchanged) state,
        so callers always know where the manager really stands.
    reason
        Human-readable explanation — useful for logs and debugging.
    """

    success: bool
    changed: bool
    state: State
    reason: str = ""


# ---------------------------------------------------------------------------
# Transition table
# ---------------------------------------------------------------------------
# Every entry lists the states reachable FROM the given state, excluding
# ERROR, which is allowed as a target from any state (see below).
#
#    idle       -> listening   (user starts talking)
#    idle       -> thinking    (programmatic query)
#    idle       -> processing  (startup / boot work)
#    listening  -> thinking    (speech captured, now reasoning)
#    listening  -> processing  (tool invocation during listening)
#    listening  -> idle        (cancelled)
#    thinking   -> speaking    (response ready, TTS starts)
#    thinking   -> processing  (needs a tool / sub-task)
#    thinking   -> listening   (clarification / re-prompt)
#    thinking   -> idle        (cancelled)
#    speaking   -> idle        (TTS done)
#    speaking   -> listening   (barge-in / user interrupts)
#    speaking   -> thinking    (interrupt followed by new reasoning)
#    processing -> thinking    (tool finished, back to reasoning)
#    processing -> speaking    (tool done, speak result)
#    processing -> listening   (result needs new input)
#    processing -> idle        (cancelled)
#    error      -> idle        (recovery, mandatory acknowledgement)
#
_ALLOWED_TRANSITIONS: dict[State, frozenset] = {
    State.IDLE:       frozenset({State.LISTENING, State.THINKING, State.PROCESSING}),
    State.LISTENING:  frozenset({State.THINKING, State.PROCESSING, State.IDLE}),
    State.THINKING:   frozenset({State.SPEAKING, State.PROCESSING,
                                 State.LISTENING, State.IDLE}),
    State.SPEAKING:   frozenset({State.IDLE, State.LISTENING, State.THINKING}),
    State.PROCESSING: frozenset({State.THINKING, State.SPEAKING,
                                 State.LISTENING, State.IDLE}),
    State.ERROR:      frozenset({State.IDLE}),
}


def _coerce_state(value) -> State | None:
    """Best-effort conversion to :class:`State` (``State`` | case-insensitive str).

    Returns ``None`` for anything unrecognised so the caller can produce a
    clean failure instead of raising.
    """
    if isinstance(value, State):
        return value
    if isinstance(value, str):
        try:
            return State(value.strip().lower())
        except ValueError:
            return None
    return None


def _is_transition_allowed(old: State, new: State) -> bool:
    # ERROR is reachable from any active state — faults are unpredictable.
    if new is State.ERROR:
        return True
    return new in _ALLOWED_TRANSITIONS.get(old, frozenset())


def _is_main_thread() -> bool:
    return threading.current_thread() is threading.main_thread()


# ---------------------------------------------------------------------------
# State manager
# ---------------------------------------------------------------------------

class StateManager:
    """Central, thread-safe, Kivy-aware state manager.

    Typical usage::

        sm = StateManager()
        sm.subscribe(lambda old, new: print(old, "->", new))

        sm.set_state("listening")           # ok: idle  -> listening
        sm.set_state(State.THINKING)        # ok: listening -> thinking
        sm.set_state("bogus")               # rejected: invalid state

    Kivy UI code may call :meth:`set_state` from any thread. When Kivy is
    available and the call originates off the main thread, listeners are
    invoked through ``Clock.schedule_once`` on the main thread so they can
    safely mutate widgets. Notifications are delivered **in state-change
    order** thanks to an internal monotonic sequence number assigned under
    the same lock that guards the state transition.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        # Serialises drains so listeners never run concurrently across
        # threads. RLock so a listener can call set_state() and re-enter
        # the drain without deadlocking.
        self._dispatch_lock = threading.RLock()

        self._state: State = State.IDLE
        self._listeners: list[Listener] = []
        self._disposed = False

        # Ordered notification queue — appended under self._lock.
        self._seq: int = 0
        self._pending: list[tuple[int, tuple[Listener, ...], State, State]] = []
        # Single scheduled Clock event that drains the queue (Kivy path).
        self._drain_event = None
        # True while the current thread is inside the drain loop. Only
        # ever read/written while holding self._dispatch_lock, so it is
        # inherently serialized across threads and lets a nested
        # set_state() from inside a listener avoid recursive dispatch.
        self._draining = False

    # ---- read API (protected by self._lock) ------------------------------

    def get_state(self) -> State:
        """Return the current :class:`State`."""
        with self._lock:
            return self._state

    def is_state(self, state) -> bool:
        """Return ``True`` if the current state matches ``state``."""
        coerced = _coerce_state(state)
        if coerced is None:
            return False
        with self._lock:
            return coerced == self._state

    @property
    def disposed(self) -> bool:
        """``True`` after :meth:`dispose` has been called."""
        with self._lock:
            return self._disposed

    # ---- write API -------------------------------------------------------

    def set_state(self, state) -> StateChangeResult:
        """Request a transition to ``state``.

        On failure the previous state is preserved and no listeners are
        notified. On success listeners receive ``(old_state, new_state)``.
        """
        new_state = _coerce_state(state)
        if new_state is None:
            return StateChangeResult(
                False, False, self.get_state(),
                f"Invalid state: {state!r}",
            )

        with self._lock:
            if self._disposed:
                return StateChangeResult(
                    False, False, self._state,
                    "StateManager is disposed",
                )
            old_state = self._state
            if old_state == new_state:
                return StateChangeResult(
                    True, False, new_state,
                    f"Already in state '{new_state.value}'",
                )
            if not _is_transition_allowed(old_state, new_state):
                return StateChangeResult(
                    False, False, old_state,
                    f"Illegal transition: "
                    f"{old_state.value} -> {new_state.value}",
                )
            self._state = new_state
            # Enqueue under the same lock so sequence order == state order.
            self._enqueue_locked(old_state, new_state)

        self._notify()
        return StateChangeResult(True, True, new_state)

    def reset(self) -> StateChangeResult:
        """Force the state back to :attr:`State.IDLE`.

        Unlike :meth:`set_state`, this bypasses transition validation so
        recovery is always possible. Listeners are notified only if the
        state actually changed.
        """
        with self._lock:
            if self._disposed:
                return StateChangeResult(
                    False, False, self._state,
                    "StateManager is disposed",
                )
            old_state = self._state
            if old_state is State.IDLE:
                return StateChangeResult(
                    True, False, State.IDLE, "Already idle",
                )
            self._state = State.IDLE
            self._enqueue_locked(old_state, State.IDLE)

        self._notify()
        return StateChangeResult(True, True, State.IDLE, "Reset to idle")

    # ---- subscription API ------------------------------------------------

    def subscribe(self, callback) -> bool:
        """Register ``callback(old_state, new_state)``.

        Returns ``True`` if newly added; ``False`` if it was already
        registered, is not callable, or the manager is disposed.
        """
        if not callable(callback):
            return False
        with self._lock:
            if self._disposed:
                return False
            if callback in self._listeners:
                return False
            self._listeners.append(callback)
            return True

    def unsubscribe(self, callback) -> bool:
        """Remove a previously-registered callback.

        Returns ``True`` if removed; ``False`` if it was not registered or
        the manager is disposed. Never raises.
        """
        with self._lock:
            if self._disposed:
                return False
            try:
                self._listeners.remove(callback)
                return True
            except ValueError:
                return False

    # ---- internal: ordered notification queue ---------------------------

    def _enqueue_locked(self, old_state: State, new_state: State) -> None:
        """Append a notification under the state lock.

        Caller must already hold ``self._lock`` (this is called from inside
        ``set_state``/``reset`` while the state transition is committed), so
        the assigned ``seq`` always reflects the real state-change order.
        """
        if not self._listeners:
            return
        self._seq += 1
        snapshot = tuple(self._listeners)
        self._pending.append((self._seq, snapshot, old_state, new_state))

    def _notify(self) -> None:
        """Trigger dispatch of pending notifications.

        Called *after* the state lock is released so listeners never run
        while it is held. On a background thread with Kivy available, the
        drain is scheduled on the Kivy main thread; otherwise it runs
        synchronously on the calling thread.
        """
        if _KIVY_AVAILABLE and not _is_main_thread():
            with self._lock:
                if self._disposed:
                    return
                if self._drain_event is not None:
                    # A drain is already scheduled on the Kivy main thread.
                    # Let that scheduled drain pick up the newly-queued
                    # item. Do NOT dispatch synchronously here — running
                    # listeners on a background thread would break the
                    # main-thread guarantee for UI callbacks.
                    return
                try:
                    self._drain_event = _KivyClock.schedule_once(  # type: ignore[union-attr]
                        self._drain_kivy, 0,
                    )
                    return
                except Exception:  # pragma: no cover - defensive
                    log.exception(
                        "Kivy Clock scheduling failed on a background "
                        "thread; falling back to synchronous dispatch. "
                        "Listeners may run OFF the Kivy main thread and "
                        "UI safety is NOT guaranteed on this fallback "
                        "path. This should never happen on a healthy "
                        "Kivy install."
                    )
            # Only reachable when schedule_once raised — sync fallback.
            self._drain_sync()
        else:
            self._drain_sync()

    def _drain_kivy(self, _dt) -> None:
        # Clear the scheduled-event handle first so a fresh notification
        # arriving after this point schedules its own drain.
        with self._lock:
            self._drain_event = None
        self._drain_sync()

    def _drain_sync(self) -> None:
        """Pop and dispatch queue items in sequence order.

        ``_dispatch_lock`` is held for the whole drain loop so only one
        thread ever drains at a time. If a listener calls ``set_state()``
        from inside its own callback, the nested ``_notify`` lands here on
        the same thread; the ``_draining`` flag makes it return without
        recursing — the outer loop will pick up the newly-queued item
        after the current notification has finished delivering.
        """
        with self._dispatch_lock:
            if self._draining:
                # Reentrant call from inside a listener. The outer drain
                # will pick up any newly queued items once the current
                # notification is fully delivered.
                return
            self._draining = True
            try:
                while True:
                    with self._lock:
                        if self._disposed:
                            self._pending.clear()
                            return
                        if not self._pending:
                            return
                        # Queue is append-ordered by seq — pop front = lowest seq.
                        _seq, snapshot, old_state, new_state = self._pending.pop(0)
                    self._dispatch(snapshot, old_state, new_state)
            finally:
                self._draining = False

    def _dispatch(
        self,
        snapshot: tuple[Listener, ...],
        old_state: State,
        new_state: State,
    ) -> None:
        # Disposal check before starting delivery — done under the lock so
        # it is synchronised with dispose() writing _disposed.
        with self._lock:
            if self._disposed or not snapshot:
                return
        for cb in snapshot:
            # Re-check under the lock before each listener so a
            # concurrent dispose() (or one called from a previous
            # listener) prevents any further callbacks from starting.
            with self._lock:
                if self._disposed:
                    return
            try:
                cb(old_state, new_state)
            except Exception:  # noqa: BLE001 — listeners are untrusted
                log.exception(
                    "Listener %r raised during state notification "
                    "(%s -> %s)",
                    cb, old_state.value, new_state.value,
                )

    # ---- lifecycle -------------------------------------------------------

    def dispose(self) -> None:
        """Permanently shut the manager down. Idempotent.

        * The first caller flips ``_disposed``, clears listeners and any
          pending notifications, and captures + cancels the scheduled
          drain event.
        * **Every** caller then synchronises on ``_dispatch_lock``, so
          ``dispose()`` never returns while a dispatch on another thread
          is still in progress — including when the first caller is the
          one still waiting for that dispatch to finish.
        * A listener calling ``dispose()`` from inside its own callback
          re-acquires ``_dispatch_lock`` on the same thread (RLock) and
          returns immediately; the drain loop exits on its next
          per-callback ``_disposed`` check.
        * Reads (:meth:`get_state`, :meth:`is_state`, :attr:`disposed`)
          continue to work.
        """
        event = None
        with self._lock:
            if not self._disposed:
                self._disposed = True
                self._listeners.clear()
                self._pending.clear()
                event = self._drain_event
                self._drain_event = None

        if event is not None:
            try:
                event.cancel()
            except Exception:  # pragma: no cover - defensive
                log.exception("Failed to cancel pending drain event")

        # Every caller — first or subsequent, this thread or another —
        # waits here until any in-flight dispatch has finished. RLock so
        # a listener calling dispose() from inside its own callback does
        # not deadlock.
        with self._dispatch_lock:
            pass