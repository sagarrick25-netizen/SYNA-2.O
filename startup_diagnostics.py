
"""
SYNA 2.0 - Startup Diagnostics Engine
File: startup_diagnostics.py

Android-first diagnostic logging for Kivy / python-for-android.

Primary storage:
    Android app-specific external files directory:
    Android/data/<package>/files/diagnostics/

Fallback:
    Android app-private storage or Python home directory.

No broad external-storage permission is required.
"""

import os
import sys
import atexit
import threading
import traceback
import warnings
import platform
from datetime import datetime


class StartupDiagnostics:

    def __init__(self, app_name="SYNA 2.0"):
        self.app_name = app_name
        self._lock = threading.RLock()
        self._initialized = False
        self._shutdown = False

        self._log_file = None
        self._state_file = None
        self._storage_type = "not initialized"

        self._previous_excepthook = sys.excepthook
        self._previous_thread_hook = getattr(
            threading, "excepthook", None
        )
        self._previous_warning_hook = warnings.showwarning
        self._previous_unraisable_hook = getattr(
            sys, "unraisablehook", None
        )

    @property
    def log_file(self):
        return self._log_file

    @property
    def storage_type(self):
        return self._storage_type

    # ---------------------------------------------------------
    # STORAGE LOCATION
    # ---------------------------------------------------------

    def _get_android_external_directory(self):
        """
        Obtain Android's app-specific external files directory.

        Expected result:
        /storage/emulated/0/Android/data/<package>/files
        """

        try:
            from jnius import autoclass

            PythonActivity = autoclass(
                "org.kivy.android.PythonActivity"
            )

            activity = PythonActivity.mActivity

            if activity is None:
                return None

            directory = activity.getExternalFilesDir(None)

            if directory is None:
                return None

            path = directory.getAbsolutePath()

            if path and os.path.isdir(os.path.dirname(path)):
                return str(path)

        except Exception:
            pass

        return None

    def _get_storage_directory(self):
        """
        Select the best writable location.

        Android APK:
            Prefer getExternalFilesDir().

        Fallback:
            ANDROID_PRIVATE, then HOME.
        """

        android_external = (
            self._get_android_external_directory()
        )

        if android_external:
            try:
                directory = os.path.join(
                    android_external,
                    "diagnostics"
                )

                os.makedirs(directory, exist_ok=True)

                test_path = os.path.join(
                    directory,
                    ".syna_write_test"
                )

                with open(
                    test_path, "w", encoding="utf-8"
                ) as file:
                    file.write("SYNA diagnostic storage test")

                os.remove(test_path)

                self._storage_type = (
                    "Android app-specific external storage"
                )

                return directory

            except Exception:
                pass

        # Android private storage fallback.
        android_private = os.environ.get("ANDROID_PRIVATE")

        if android_private:
            candidates = [
                os.path.join(
                    android_private,
                    "diagnostics"
                )
            ]
        else:
            candidates = []

        # Python / Pydroid fallback.
        home = os.path.expanduser("~")

        if home:
            candidates.append(
                os.path.join(
                    home,
                    ".syna",
                    "diagnostics"
                )
            )

        for directory in candidates:
            try:
                os.makedirs(directory, exist_ok=True)

                test_path = os.path.join(
                    directory,
                    ".syna_write_test"
                )

                with open(
                    test_path, "w", encoding="utf-8"
                ) as file:
                    file.write("SYNA diagnostic storage test")

                os.remove(test_path)

                self._storage_type = (
                    "Application-private fallback storage"
                )

                return directory

            except Exception:
                continue

        # Last-resort location.
        directory = os.path.join(
            os.getcwd(),
            "syna_diagnostics"
        )

        os.makedirs(directory, exist_ok=True)

        self._storage_type = "Working-directory fallback"

        return directory

    # ---------------------------------------------------------
    # INITIALIZATION
    # ---------------------------------------------------------

    def initialize(self):

        if self._initialized:
            return self

        try:
            directory = self._get_storage_directory()

            self._log_file = os.path.join(
                directory,
                "SYNA_startup.log"
            )

            self._state_file = os.path.join(
                directory,
                "SYNA_session.state"
            )

            # Check whether the previous process recorded
            # a clean shutdown.
            previous_state = None

            try:
                if os.path.exists(self._state_file):
                    with open(
                        self._state_file,
                        "r",
                        encoding="utf-8"
                    ) as file:
                        previous_state = file.read().strip()

            except Exception:
                previous_state = None

            self._initialized = True

            # Install Python exception handlers.
            sys.excepthook = self._handle_exception

            if hasattr(threading, "excepthook"):
                threading.excepthook = (
                    self._handle_thread_exception
                )

            if hasattr(sys, "unraisablehook"):
                sys.unraisablehook = (
                    self._handle_unraisable_exception
                )

            warnings.showwarning = self._handle_warning

            # Mark this process as running.
            self._write_session_state("RUNNING")

            # Register normal Python shutdown handling.
            atexit.register(self.shutdown)

            self.log("=" * 60)
            self.log("SYNA STARTUP DIAGNOSTICS INITIALIZED")
            self.log("Application: " + self.app_name)
            self.log("Python version: " + sys.version)
            self.log("Platform: " + platform.platform())
            self.log("Storage type: " + self._storage_type)
            self.log("Log file: " + str(self._log_file))

            if previous_state == "RUNNING":
                self.log(
                    "PREVIOUS SESSION DID NOT RECORD A CLEAN "
                    "SHUTDOWN. Possible causes include a native "
                    "crash, Android process termination, or "
                    "force-stop.",
                    level="WARNING"
                )

            self.checkpoint(
                "Diagnostic engine initialized"
            )

            return self

        except Exception:
            self._initialized = False
            return self

    # ---------------------------------------------------------
    # SESSION STATE
    # ---------------------------------------------------------

    def _write_session_state(self, state):

        if not self._state_file:
            return

        try:
            with self._lock:
                with open(
                    self._state_file,
                    "w",
                    encoding="utf-8"
                ) as file:
                    file.write(state)
                    file.flush()
                    os.fsync(file.fileno())

        except Exception:
            pass

    # ---------------------------------------------------------
    # LOG WRITER
    # ---------------------------------------------------------

    def log(self, message, level="INFO"):

        if not self._log_file:
            return

        timestamp = datetime.now().astimezone().isoformat(
            timespec="seconds"
        )

        entry = (
            f"[{timestamp}] [{level}] "
            f"{message}\n"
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
            # Diagnostic failures must never crash SYNA.
            pass

    def checkpoint(self, message):
        self.log(message, level="CHECKPOINT")

    def error(self, message):
        self.log(message, level="ERROR")

    def exception(self, message="Handled exception"):

        self.log(
            message + "\n" + traceback.format_exc(),
            level="EXCEPTION"
        )

    # ---------------------------------------------------------
    # MAIN THREAD EXCEPTIONS
    # ---------------------------------------------------------

    def _handle_exception(
        self, exc_type, exc_value, exc_tb
    ):

        try:
            formatted = "".join(
                traceback.format_exception(
                    exc_type,
                    exc_value,
                    exc_tb
                )
            )

            self.log(
                "UNCAUGHT PYTHON EXCEPTION:\n"
                + formatted,
                level="CRITICAL"
            )

            self._write_session_state(
                "PYTHON_EXCEPTION"
            )

        finally:
            try:
                self._previous_excepthook(
                    exc_type,
                    exc_value,
                    exc_tb
                )
            except Exception:
                pass

    # ---------------------------------------------------------
    # THREAD EXCEPTIONS
    # ---------------------------------------------------------

    def _handle_thread_exception(self, args):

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

    # ---------------------------------------------------------
    # UNRAISABLE EXCEPTIONS
    # ---------------------------------------------------------

    def _handle_unraisable_exception(self, args):

        try:
            formatted = "".join(
                traceback.format_exception(
                    args.exc_type,
                    args.exc_value,
                    args.exc_traceback
                )
            )

            self.log(
                "UNRAISABLE PYTHON EXCEPTION:\n"
                + str(args.err_msg)
                + "\n"
                + formatted,
                level="CRITICAL"
            )

        finally:
            if self._previous_unraisable_hook:
                try:
                    self._previous_unraisable_hook(args)
                except Exception:
                    pass

    # ---------------------------------------------------------
    # PYTHON WARNINGS
    # ---------------------------------------------------------

    def _handle_warning(
        self,
        message,
        category,
        filename,
        lineno,
        file=None,
        line=None
    ):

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

    # ---------------------------------------------------------
    # APPLICATION SHUTDOWN
    # ---------------------------------------------------------

    def shutdown(self):

        if self._shutdown:
            return

        self._shutdown = True

        self.checkpoint(
            "SYNA application shutdown completed"
        )

        self._write_session_state("CLEAN_SHUTDOWN")


# -------------------------------------------------------------
# GLOBAL DIAGNOSTIC INSTANCE
# -------------------------------------------------------------

startup_diagnostics = StartupDiagnostics()


def initialize_diagnostics():
    return startup_diagnostics.initialize()


def log_checkpoint(message):
    startup_diagnostics.checkpoint(message)


def log_error(message):
    startup_diagnostics.error(message)


def log_exception(message="Handled exception"):
    startup_diagnostics.exception(message)
