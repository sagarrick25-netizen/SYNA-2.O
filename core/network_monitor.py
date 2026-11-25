"""SYNA 2.0 — real internet connectivity monitor.

Periodically probes well-known captive-portal-check endpoints to detect
actual internet reachability (not merely Wi-Fi / mobile network presence).
Emits one of four statuses on the Kivy UI thread:

    "connected"    — probe returned HTTP 204 with an empty body
    "disconnected" — probe failed, timed out, or returned unexpected content
    "connecting"   — initial state while the first probe runs
    "unknown"      — fallback / before start()

Design
------
* One daemon worker thread per probe. Only one probe runs at a time,
  guarded by ``_check_in_progress``.
* The worker never touches widgets — it schedules a ``Clock.schedule_once``
  to hand the result back to the UI thread.
* Status callback fires only when the state actually changes.
* ``dispose()`` cancels the scheduled clock event, nulls the callback, and
  makes any late worker result a no-op. Non-blocking.

Requires no third-party dependencies. Works on Android / Pydroid 3.
"""

from __future__ import annotations

import logging
import threading
import urllib.error
import urllib.request

from kivy.clock import Clock

__all__ = ("NetworkMonitor",)

log = logging.getLogger(__name__)


# ---- Configuration ------------------------------------------------------

# Both endpoints return HTTP 204 with an empty body when the internet is
# reachable and unfiltered. Multiple endpoints reduce single-point-of-failure
# risk from a single provider being blocked.
_DEFAULT_ENDPOINTS = (
    "https://connectivitycheck.gstatic.com/generate_204",
    "https://cp.cloudflare.com/generate_204",
)

_DEFAULT_INTERVAL = 10.0    # seconds between the end of one probe and the
                            # start of the next
_DEFAULT_TIMEOUT = 3.5      # per-endpoint socket timeout

# User-Agent so captive portals recognise the request as a benign check.
_USER_AGENT = "SYNA-NetworkMonitor/1.0"


# -------------------------------------------------------------------------
# Monitor
# -------------------------------------------------------------------------

class NetworkMonitor:
    """Background internet connectivity monitor.

    Parameters
    ----------
    on_status_change : callable
        Called with a single string on the Kivy UI thread. Safe to bind
        directly to ``syna_brand.set_network_status``.
    check_interval : float
        Seconds between successive probes (default 10).
    timeout : float
        Per-endpoint socket timeout in seconds (default 3.5).
    endpoints : tuple of str
        Probe URLs, tried in order (default: Google + Cloudflare).
    """

    def __init__(
        self,
        on_status_change,
        check_interval: float = _DEFAULT_INTERVAL,
        timeout: float = _DEFAULT_TIMEOUT,
        endpoints=_DEFAULT_ENDPOINTS,
    ):
        if not callable(on_status_change):
            raise ValueError("on_status_change must be callable")

        self._on_status_change = on_status_change
        self._interval = float(check_interval)
        self._timeout = float(timeout)
        self._endpoints = tuple(endpoints) if endpoints else _DEFAULT_ENDPOINTS

        self._current_status = "unknown"
        self._running = False
        self._disposed = False

        self._check_in_progress = False
        self._worker = None
        self._clock_event = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> bool:
        """Begin periodic probing.

        Idempotent. Returns ``True`` on success, ``False`` if the monitor
        has already been disposed.
        """
        if self._disposed:
            return False
        if self._running:
            return True
        self._running = True

        # Emit "connecting" once so the UI shows an initial state.
        self._current_status = "connecting"
        self._emit_status("connecting")

        # Schedule the first probe immediately.
        self._schedule_next(0.0)
        return True

    def stop(self) -> None:
        """Pause probing. Reversible via :meth:`start`."""
        if self._disposed:
            return
        self._running = False
        self._cancel_clock()

    def dispose(self) -> None:
        """Permanently shut down. Idempotent and non-blocking."""
        if self._disposed:
            return
        self._disposed = True
        self._running = False
        self._cancel_clock()
        self._on_status_change = None

    def get_status(self) -> str:
        """Return the current status string."""
        return self._current_status

    # ------------------------------------------------------------------
    # Scheduling
    # ------------------------------------------------------------------

    def _schedule_next(self, delay: float) -> None:
        if self._disposed or not self._running:
            return
        self._cancel_clock()
        try:
            self._clock_event = Clock.schedule_once(
                self._on_clock_tick, max(0.0, delay),
            )
        except Exception:
            log.exception("Failed to schedule next connectivity check")
            self._clock_event = None

    def _cancel_clock(self) -> None:
        event = self._clock_event
        if event is not None:
            self._clock_event = None
            try:
                event.cancel()
            except Exception:
                pass

    def _on_clock_tick(self, _dt) -> None:
        self._clock_event = None
        if self._disposed or not self._running:
            return
        self._begin_check()

    # ------------------------------------------------------------------
    # Probe orchestration
    # ------------------------------------------------------------------

    def _begin_check(self) -> None:
        if self._disposed or not self._running:
            return
        if self._check_in_progress:
            # A probe is still running — try again next interval.
            self._schedule_next(self._interval)
            return

        self._check_in_progress = True
        try:
            self._worker = threading.Thread(
                target=self._run_probe,
                name="SYNA-NetworkMonitor",
                daemon=True,
            )
            self._worker.start()
        except Exception:
            log.exception("Failed to start network probe thread")
            self._check_in_progress = False
            self._schedule_next(self._interval)

    def _run_probe(self) -> None:
        """Worker thread entry point. Only schedules the UI callback."""
        try:
            result = self._probe_once()
        except Exception:
            log.exception("Unexpected error during network probe")
            result = False

        try:
            Clock.schedule_once(
                lambda _dt: self._on_probe_complete(result), 0,
            )
        except Exception:
            log.exception("Failed to schedule probe result delivery")

    def _on_probe_complete(self, result: bool) -> None:
        """Runs on the Kivy UI thread."""
        self._check_in_progress = False
        self._worker = None

        if self._disposed or not self._running:
            return

        new_status = "connected" if result else "disconnected"
        if new_status != self._current_status:
            old_status = self._current_status
            self._current_status = new_status
            log.info(
                "Network status: %s -> %s", old_status, new_status,
            )
            self._emit_status(new_status)
        # Else: no callback — avoids duplicate UI updates.

        self._schedule_next(self._interval)

    def _emit_status(self, status: str) -> None:
        callback = self._on_status_change
        if callback is None:
            return
        try:
            callback(status)
        except Exception:
            log.exception("Status callback raised")

    # ------------------------------------------------------------------
    # Probe logic (runs in worker thread)
    # ------------------------------------------------------------------

    def _probe_once(self) -> bool:
        for url in self._endpoints:
            if self._disposed:
                return False
            if self._try_endpoint(url):
                return True
        return False

    def _try_endpoint(self, url: str) -> bool:
        """Return True iff we get a clean HTTP 204 with an empty body."""
        request = urllib.request.Request(
            url,
            headers={"User-Agent": _USER_AGENT},
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as resp:
                status = getattr(resp, "status", None) or resp.getcode()

                # Expected: 204 No Content. Anything else means the
                # response is not a clean "you're online" signal — most
                # commonly a captive portal redirect to a login page
                # which urllib has already followed to a 200 + HTML.
                if status != 204:
                    log.debug("Probe %s -> HTTP %s (not 204)", url, status)
                    return False

                # Defence in depth: a 204 should have no body. If it
                # does, treat it as suspicious.
                try:
                    body = resp.read(64)
                    if body:
                        log.debug("Probe %s -> 204 but non-empty body", url)
                        return False
                except Exception:
                    # read() failing on a 204 is harmless; trust the status.
                    pass
                return True

        except urllib.error.HTTPError as exc:
            log.debug("Probe %s -> HTTPError %s", url, exc.code)
            return False
        except urllib.error.URLError as exc:
            log.debug("Probe %s -> URLError %s", url, exc.reason)
            return False
        except Exception:
            log.debug("Probe %s -> exception", url, exc_info=True)
            return False