"""core/diagnostics_manager.py — Central SYNA 2.0 Diagnostics Manager.

Thread-safe, Kivy-aware runtime diagnostics and error collection hub.
Connects with startup_diagnostics.py, captures uncaught exceptions,
listens to Python logging, and maintains an in-memory collection of
diagnostic records for the Diagnostics UI.

Design principles:
- Thread-safe: can receive error reports from background threads.
- Non-intrusive: preserves existing excepthooks and logging handlers.
- Android-safe: handles missing or inaccessible log files gracefully.
- Bounded memory: caps maximum stored records to prevent memory growth.
"""

from __future__ import annotations

import logging
import os
import sys
import threading
import traceback
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, List, Optional

__all__ = (
    "DiagnosticRecord",
    "DiagnosticsManager",
)

log = logging.getLogger(__name__)


@dataclass
class DiagnosticRecord:
    """Represents a single captured runtime diagnostic event."""

    id: str
    timestamp: str
    error_type: str
    message: str
    source_file: str
    line_number: str
    traceback_text: str
    severity: str  # "CRITICAL", "ERROR", "WARNING", "INFO"
    source: str  # "exception", "logging", "thread", "startup"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "error_type": self.error_type,
            "message": self.message,
            "source_file": self.source_file,
            "line_number": self.line_number,
            "traceback_text": self.traceback_text,
            "severity": self.severity,
            "source": self.source,
        }


class _DiagnosticsLoggingHandler(logging.Handler):
    """Logging handler that captures WARNING, ERROR, and CRITICAL log events."""

    def __init__(self, manager: DiagnosticsManager):
        super().__init__()
        self._manager = manager

    def emit(self, record: logging.LogRecord) -> None:
        try:
            # Avoid re-capturing our own internal diagnostics logs to prevent loops
            if record.name == __name__ or record.name.startswith("core.diagnostics"):
                return

            if record.levelno < logging.WARNING:
                return

            severity = "ERROR"
            if record.levelno >= logging.CRITICAL:
                severity = "CRITICAL"
            elif record.levelno == logging.WARNING:
                severity = "WARNING"

            msg = record.getMessage()

            tb_text = ""
            err_type = record.levelname
            source_file = record.filename
            line_no = str(record.lineno)

            if record.exc_info and record.exc_info[0]:
                exc_type, exc_val, exc_tb = record.exc_info
                err_type = exc_type.__name__ if hasattr(exc_type, "__name__") else str(exc_type)
                tb_lines = traceback.format_exception(exc_type, exc_val, exc_tb)
                tb_text = "".join(tb_lines)

                # Extract deepest frame for source_file and line_no
                if exc_tb:
                    extracted = traceback.extract_tb(exc_tb)
                    if extracted:
                        last_frame = extracted[-1]
                        source_file = os.path.basename(last_frame.filename)
                        line_no = str(last_frame.lineno)

            self._manager.record_error(
                error_type=err_type,
                message=msg,
                source_file=source_file,
                line_number=line_no,
                traceback_text=tb_text,
                severity=severity,
                source="logging",
            )
        except Exception:
            # Diagnostics handler must never crash the application
            pass


class DiagnosticsManager:
    """Central runtime diagnostics coordinator for SYNA 2.0.

    Thread-safe, observable repository for runtime errors, warnings,
    and diagnostic session status.
    """

    def __init__(
        self,
        startup_diagnostics=None,
        max_records: int = 150,
        enable_logging_hook: bool = True,
        enable_exception_hook: bool = True,
    ) -> None:
        self._lock = threading.RLock()
        self._startup_diagnostics = startup_diagnostics
        self._max_records = max(10, int(max_records))
        self._records: List[DiagnosticRecord] = []
        self._record_seq = 0
        self._subscribers: List[Callable[[], None]] = []
        self._disposed = False

        # Previous hooks preservation
        self._prev_excepthook = None
        self._prev_thread_excepthook = None
        self._logging_handler: Optional[_DiagnosticsLoggingHandler] = None

        if enable_logging_hook:
            self._install_logging_handler()

        if enable_exception_hook:
            self._install_exception_hooks()

        # Ingest any startup diagnostics logs already written
        self._ingest_startup_logs()

    # -------------------------------------------------------------------------
    # Hook Installation and Disposal
    # -------------------------------------------------------------------------

    def _install_logging_handler(self) -> None:
        try:
            self._logging_handler = _DiagnosticsLoggingHandler(self)
            self._logging_handler.setLevel(logging.WARNING)
            logging.getLogger().addHandler(self._logging_handler)
        except Exception as exc:
            log.debug("Failed to install diagnostics logging handler: %s", exc)

    def _install_exception_hooks(self) -> None:
        # Wrap sys.excepthook
        self._prev_excepthook = sys.excepthook

        def _custom_excepthook(exc_type, exc_val, exc_tb):
            try:
                self._handle_uncaught_exception(exc_type, exc_val, exc_tb, source="main_thread")
            except Exception:
                pass
            if callable(self._prev_excepthook):
                self._prev_excepthook(exc_type, exc_val, exc_tb)

        sys.excepthook = _custom_excepthook

        # Wrap threading.excepthook if available (Python 3.8+)
        if hasattr(threading, "excepthook"):
            self._prev_thread_excepthook = getattr(threading, "excepthook")

            def _custom_thread_excepthook(args):
                try:
                    self._handle_uncaught_exception(
                        args.exc_type,
                        args.exc_value,
                        args.exc_traceback,
                        source="thread",
                    )
                except Exception:
                    pass
                if callable(self._prev_thread_excepthook):
                    self._prev_thread_excepthook(args)

            threading.excepthook = _custom_thread_excepthook

    def _handle_uncaught_exception(self, exc_type, exc_val, exc_tb, source="exception") -> None:
        err_type = exc_type.__name__ if hasattr(exc_type, "__name__") else str(exc_type)
        msg = str(exc_val)
        tb_lines = traceback.format_exception(exc_type, exc_val, exc_tb)
        tb_text = "".join(tb_lines)

        source_file = "unknown"
        line_no = "?"
        if exc_tb:
            extracted = traceback.extract_tb(exc_tb)
            if extracted:
                last_frame = extracted[-1]
                source_file = os.path.basename(last_frame.filename)
                line_no = str(last_frame.lineno)

        self.record_error(
            error_type=err_type,
            message=msg,
            source_file=source_file,
            line_number=line_no,
            traceback_text=tb_text,
            severity="CRITICAL",
            source=source,
        )

    def _ingest_startup_logs(self) -> None:
        """Scan the startup diagnostics log file for critical crash markers."""
        if self._startup_diagnostics is None:
            return

        log_file = getattr(self._startup_diagnostics, "log_file", None)
        if not log_file or not os.path.isfile(log_file):
            return

        try:
            with open(log_file, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()

            # Parse lines for CRITICAL or EXCEPTION blocks
            idx = 0
            while idx < len(lines):
                line = lines[idx]
                if "[CRITICAL]" in line or "[EXCEPTION]" in line or "UNCAUGHT" in line:
                    timestamp = ""
                    if line.startswith("[") and "]" in line:
                        parts = line.split("]")
                        timestamp = parts[0].strip("[ ")

                    tb_lines = [line]
                    idx += 1
                    while idx < len(lines) and not lines[idx].startswith("["):
                        tb_lines.append(lines[idx])
                        idx += 1

                    combined_tb = "".join(tb_lines)
                    err_type = "StartupException"
                    if "UNCAUGHT PYTHON EXCEPTION" in combined_tb:
                        err_type = "UncaughtStartupException"
                    elif "UNCAUGHT THREAD EXCEPTION" in combined_tb:
                        err_type = "ThreadStartupException"

                    self.record_error(
                        error_type=err_type,
                        message="Recorded during startup sequence",
                        source_file="startup_diagnostics",
                        line_number="1",
                        traceback_text=combined_tb,
                        severity="CRITICAL",
                        source="startup",
                        timestamp=timestamp or None,
                    )
                else:
                    idx += 1
        except Exception as exc:
            log.debug("Safe startup log ingestion skipped: %s", exc)

    # -------------------------------------------------------------------------
    # Public Error Recording API
    # -------------------------------------------------------------------------

    def record_error(
        self,
        error_type: str,
        message: str,
        source_file: str = "unknown",
        line_number: str = "?",
        traceback_text: str = "",
        severity: str = "ERROR",
        source: str = "manual",
        timestamp: Optional[str] = None,
    ) -> DiagnosticRecord:
        """Record an error event in a thread-safe manner."""
        with self._lock:
            if self._disposed:
                # Disposed manager drops new events
                return DiagnosticRecord(
                    id="disposed",
                    timestamp="",
                    error_type=error_type,
                    message=message,
                    source_file=source_file,
                    line_number=str(line_number),
                    traceback_text=traceback_text,
                    severity=severity,
                    source=source,
                )

            self._record_seq += 1
            rec_id = f"err_{self._record_seq:04d}"

            if not timestamp:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            record = DiagnosticRecord(
                id=rec_id,
                timestamp=timestamp,
                error_type=error_type or "RuntimeError",
                message=message or "(no message)",
                source_file=source_file or "unknown",
                line_number=str(line_number) if line_number is not None else "?",
                traceback_text=traceback_text or "",
                severity=severity.upper(),
                source=source,
            )

            # Prepend newest error to top of list
            self._records.insert(0, record)

            # Enforce max record count
            if len(self._records) > self._max_records:
                self._records.pop()

            subscribers_copy = tuple(self._subscribers)

        # Notify subscribers outside the lock
        for callback in subscribers_copy:
            try:
                callback()
            except Exception:
                log.debug("Diagnostics subscriber raised an exception", exc_info=True)

        return record

    def record_exception(self, exc: Exception, severity: str = "ERROR", context: str = "") -> DiagnosticRecord:
        """Convenience method to capture a caught Python exception object."""
        exc_type = type(exc).__name__
        msg = str(exc)
        if context:
            msg = f"{context}: {msg}"
        tb_text = traceback.format_exc()

        source_file = "unknown"
        line_no = "?"
        tb = exc.__traceback__
        if tb:
            extracted = traceback.extract_tb(tb)
            if extracted:
                last_frame = extracted[-1]
                source_file = os.path.basename(last_frame.filename)
                line_no = str(last_frame.lineno)

        return self.record_error(
            error_type=exc_type,
            message=msg,
            source_file=source_file,
            line_number=line_no,
            traceback_text=tb_text,
            severity=severity,
            source="caught_exception",
        )

    # -------------------------------------------------------------------------
    # Public Retrieval API
    # -------------------------------------------------------------------------

    def get_records(self) -> List[DiagnosticRecord]:
        """Return a thread-safe shallow copy of all recorded errors."""
        with self._lock:
            return list(self._records)

    def get_record_by_id(self, record_id: str) -> Optional[DiagnosticRecord]:
        """Retrieve a specific record by its unique ID."""
        with self._lock:
            for rec in self._records:
                if rec.id == record_id:
                    return rec
            return None

    def get_summary(self) -> dict[str, Any]:
        """Compute an overview of the application's health status."""
        with self._lock:
            total = len(self._records)
            critical_count = sum(1 for r in self._records if r.severity == "CRITICAL")
            error_count = sum(1 for r in self._records if r.severity == "ERROR")
            warning_count = sum(1 for r in self._records if r.severity == "WARNING")
            last_timestamp = self._records[0].timestamp if self._records else None

            if critical_count > 0:
                health = "CRITICAL"
            elif error_count > 0:
                health = "ISSUES DETECTED"
            elif warning_count > 0:
                health = "WARNINGS"
            else:
                health = "HEALTHY"

            log_file = None
            storage_type = "Not initialized"
            if self._startup_diagnostics:
                log_file = getattr(self._startup_diagnostics, "log_file", None)
                storage_type = getattr(self._startup_diagnostics, "storage_type", "Active")

            return {
                "health": health,
                "total_errors": total,
                "critical_count": critical_count,
                "error_count": error_count,
                "warning_count": warning_count,
                "last_timestamp": last_timestamp,
                "log_file": str(log_file) if log_file else "None",
                "storage_type": str(storage_type),
            }

    # -------------------------------------------------------------------------
    # Clearing & Refreshing
    # -------------------------------------------------------------------------

    def clear_errors(self) -> None:
        """Clear all in-memory errors safely."""
        with self._lock:
            self._records.clear()
            subscribers_copy = tuple(self._subscribers)

        for callback in subscribers_copy:
            try:
                callback()
            except Exception:
                pass

    def refresh(self) -> None:
        """Re-scan startup logs and notify subscribers."""
        self._ingest_startup_logs()
        with self._lock:
            subscribers_copy = tuple(self._subscribers)

        for callback in subscribers_copy:
            try:
                callback()
            except Exception:
                pass

    # -------------------------------------------------------------------------
    # Subscription API
    # -------------------------------------------------------------------------

    def subscribe(self, callback: Callable[[], None]) -> None:
        """Register a callback for error list updates."""
        if not callable(callback):
            return
        with self._lock:
            if not self._disposed and callback not in self._subscribers:
                self._subscribers.append(callback)

    def unsubscribe(self, callback: Callable[[], None]) -> None:
        """Unregister a previously registered callback."""
        with self._lock:
            if callback in self._subscribers:
                self._subscribers.remove(callback)

    # -------------------------------------------------------------------------
    # Lifecycle & Disposal
    # -------------------------------------------------------------------------

    def dispose(self) -> None:
        """Permanently shut down the diagnostics manager and clean up hooks."""
        with self._lock:
            if self._disposed:
                return
            self._disposed = True
            self._subscribers.clear()

        # Remove logging handler
        if self._logging_handler is not None:
            try:
                logging.getLogger().removeHandler(self._logging_handler)
            except Exception:
                pass
            self._logging_handler = None

        # Restore excepthooks
        if self._prev_excepthook is not None:
            sys.excepthook = self._prev_excepthook
            self._prev_excepthook = None

        if hasattr(threading, "excepthook") and self._prev_thread_excepthook is not None:
            threading.excepthook = self._prev_thread_excepthook
            self._prev_thread_excepthook = None
