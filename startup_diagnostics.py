
"""
SYNA 2.0 - Startup Diagnostics
File: startup_diagnostics.py

Purpose:
- Record application startup checkpoints.
- Capture uncaught Python exceptions.
- Capture uncaught thread exceptions.
- Record Python warnings.
- Keep diagnostic logs in Android app-private storage.
- Avoid requiring broad Android storage permissions.

This module does not modify the SYNA UI.
"""

import os
import sys
import time
import threading
import traceback
import warnings
import platform
from datetime import datetime


class StartupDiagnostics:
    """Lightweight diagnostic and startup logging manager."""

    def __init__(self, app_name="SYNA 2.0"):
        self.app_name = app_name
        self._lock = threading.RLock()
        self._initialized = False
        self._log_file = None
        self._previous_excepthook = sys.excepthook
        self._previous_thread_hook = getattr(
            threading, "excepthook", None
        )
        self._previous_warning_hook = warnings.showwarning

    @property
    def log_file(self):
        """Return the current diagnostic log path."""
        return self._log_file

    def _get_log_directory(self):
        """
        Select a writable application-private directory.

        Android:
            Uses ANDROID_DATA or HOME when available.
        Other environments:
            Uses the current user's home directory.
        """

        candidates = []

        home = os.environ.get("HOME")
        if home:
            candidates.append(
                os.path.join(home, ".syna", "diagnostics")
            )

        android_data = os.environ.get("ANDROID_DATA")
        if android_data and home:
            candidates.append(
                os.path.join(home, ".syna", "diagnostics")
            )

        try:
            candidates.append(
                os.path.join(
                    os.path.expanduser("~"),
                    ".syna",
                    "diagnostics"
                )
            )
        except Exception:
            pass

        for directory in candidates:
            try:
                os.makedirs(directory, exist_ok=True)

                test_file = os.path.join(
                    directory, ".write_test"
                )

                with open(test_file, "w", encoding="utf-8") as f:
                    f.write("ok")

                os.remove(test_file)
                return directory

            except Exception:
                continue

        # Last-resort fallback.
        return os.getcwd()

    def initialize(self):
        """Initialize logging and install exception handlers."""

        if self._initialized:
            return

        try:
            directory = self._get_log_directory()

            self._log_file = os.path.join(
                directory, "SYNA_startup.log"
            )

            self._initialized = True

            sys.excepthook = self._handle_exception

            if hasattr(threading, "excepthook"):
                threading.excepthook = (
                    self._handle_thread_exception
                )

            warnings.showwarning = self._handle_warning

            self.log(
                "=" * 55
                + "\nSYNA STARTUP DIAGNOSTICS INITIALIZED"
            )

            self.log("Application: " + self.app_name)
            self.log("Python version: " + sys.version)
            self.log("Platform: " + platform.platform())
            self.log("Log file: " + str(self._log_file))

            self.checkpoint("Diagnostic engine initialized")

        except Exception:
            # Never prevent the application from starting
            # because diagnostic initialization failed.
            self._initialized = False

    def log(self, message, level="INFO"):
        """Write a diagnostic message to the log file."""

        if not self._log_file:
            return

        timestamp = datetime.now().astimezone().isoformat(
            timespec="seconds"
        )

        entry = (
            f"[{timestamp}] [{level}] {message}\n"
        )

        try:
            with self._lock:
                with open(
                    self._log_file,
                    "a",
                    encoding="utf-8"
                ) as file:
                    file.write(entry)
                    file.flush()
                    os.fsync(file.fileno())

        except Exception:
            # Logging failure must not crash SYNA.
            pass

    def checkpoint(self, message):
        """Record a startup or application checkpoint."""
        self.log(message, level="CHECKPOINT")

    def error(self, message):
        """Record an application error message."""
        self.log(message, level="ERROR")

    def exception(self, message="Exception captured"):
        """Record the currently handled exception."""
        self.log(
            message + "\n" + traceback.format_exc(),
            level="EXCEPTION"
        )

    def _handle_exception(self, exc_type, exc_value, exc_tb):
        """Capture uncaught main-thread Python exceptions."""

        try:
            formatted = "".join(
                traceback.format_exception(
                    exc_type, exc_value, exc_tb
                )
            )

            self.log(
                "UNCAUGHT PYTHON EXCEPTION:\n" + formatted,
                level="CRITICAL"
            )

        finally:
            # Preserve the original exception behavior.
            try:
                self._previous_excepthook(
                    exc_type, exc_value, exc_tb
                )
            except Exception:
                pass

    def _handle_thread_exception(self, args):
        """Capture uncaught exceptions from Python threads."""

        try:
            formatted = "".join(
                traceback.format_exception(
                    args.exc_type,
                    args.exc_value,
                    args.exc_traceback
                )
            )

            self.log(
                "UNCAUGHT THREAD EXCEPTION:\n"
                + formatted,
                level="CRITICAL"
            )

        finally:
            if self._previous_thread_hook:
                try:
                    self._previous_thread_hook(args)
                except Exception:
                    pass

    def _handle_warning(
        self,
        message,
        category,
        filename,
        lineno,
        file=None,
        line=None
    ):
        """Capture Python warnings."""

        try:
            self.log(
                f"{category.__name__}: {message} "
                f"({filename}:{lineno})",
                level="WARNING"
            )

        finally:
            try:
                self._previous_warning_hook(
                    message,
                    category,
                    filename,
                    lineno,
                    file=file,
                    line=line
                )
            except Exception:
                pass

    def shutdown(self):
        """Record application shutdown."""

        self.checkpoint("SYNA application shutting down")

        if sys.excepthook == self._handle_exception:
            sys.excepthook = self._previous_excepthook

        if (
            hasattr(threading, "excepthook")
            and threading.excepthook
            == self._handle_thread_exception
        ):
            if self._previous_thread_hook:
                threading.excepthook = (
                    self._previous_thread_hook
                )

        if warnings.showwarning == self._handle_warning:
            warnings.showwarning = (
                self._previous_warning_hook
            )


# Global diagnostic manager.
startup_diagnostics = StartupDiagnostics()


def initialize_diagnostics():
    """Initialize the global diagnostic manager."""
    startup_diagnostics.initialize()
    return startup_diagnostics


def log_checkpoint(message):
    """Convenience function for startup checkpoints."""
    startup_diagnostics.checkpoint(message)


def log_error(message):
    """Convenience function for application errors."""
    startup_diagnostics.error(message)


def log_exception(message="Exception captured"):
    """Convenience function for handled exceptions."""
    startup_diagnostics.exception(message)
