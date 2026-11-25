
"""Persistent, validated settings storage for SYNA 2.0.

Settings are staged in memory by set/update and persisted only when
save is called. The default directory is Kivy App.user_data_dir.
"""

from __future__ import annotations

import copy
import json
import logging
import math
import os
import tempfile
import threading
from pathlib import Path
from typing import Any, Mapping


log = logging.getLogger(__name__)


SUPPORTED_LANGUAGES = (
    "English",
    "Hindi",
    "Bengali",
    "Tamil",
)

SUPPORTED_VOICE_LIVE_LANGUAGES = (*SUPPORTED_LANGUAGES, "Mixed")

DEFAULT_SETTINGS: dict[str, Any] = {
    # Legacy alias retained for older modules/settings.json files.
    "language": "English",
    "system_language": "English",
    "chat_language": "English",
    "voice_live_language": "English",
    "diagnostics_enabled": True,
    "sound_enabled": True,
    "vibration_enabled": True,
}

_VALIDATORS = {
    "language": lambda value: (
        isinstance(value, str)
        and value in SUPPORTED_LANGUAGES
    ),
    "system_language": lambda value: (
        isinstance(value, str)
        and value in SUPPORTED_LANGUAGES
    ),
    "chat_language": lambda value: (
        isinstance(value, str)
        and value in SUPPORTED_LANGUAGES
    ),
    "voice_live_language": lambda value: (
        isinstance(value, str)
        and value in SUPPORTED_VOICE_LIVE_LANGUAGES
    ),
    "diagnostics_enabled": lambda value: type(value) is bool,
    "sound_enabled": lambda value: type(value) is bool,
    "vibration_enabled": lambda value: type(value) is bool,
}


class SettingsManager:
    """Central settings manager for SYNA 2.0."""

    FILE_NAME = "settings.json"

    def __init__(
        self,
        file_path: str | os.PathLike[str] | None = None,
        *,
        data_dir: str | os.PathLike[str] | None = None,
        defaults: Mapping[str, Any] | None = None,
        auto_load: bool = True,
    ) -> None:

        if file_path is not None and data_dir is not None:
            raise ValueError(
                "Pass either file_path or data_dir, not both."
            )

        self._lock = threading.RLock()

        self._defaults = copy.deepcopy(DEFAULT_SETTINGS)

        if defaults:
            self._defaults.update(
                copy.deepcopy(dict(defaults))
            )

        self._validate_mapping(self._defaults)

        if file_path is not None:
            self.file_path = Path(file_path).expanduser()

        else:
            directory = (
                Path(data_dir).expanduser()
                if data_dir is not None
                else self._resolve_data_directory()
            )

            self.file_path = directory / self.FILE_NAME

        self._values = copy.deepcopy(self._defaults)
        self._persisted = copy.deepcopy(self._defaults)
        self._loaded = False

        if auto_load:
            self.load()

    # ---------------------------------------------------------
    # DATA DIRECTORY
    # ---------------------------------------------------------

    @staticmethod
    def _resolve_data_directory() -> Path:
        """Resolve a writable application-owned directory."""

        override = os.environ.get(
            "SYNA_DATA_DIR",
            "",
        ).strip()

        if override:
            return Path(override).expanduser()

        try:
            from kivy.app import App

            app = App.get_running_app()

            app_directory = (
                getattr(app, "user_data_dir", None)
                if app else None
            )

            if app_directory:
                return Path(app_directory)

        except Exception:
            log.debug(
                "Kivy app data directory is not available yet.",
                exc_info=True,
            )

        # Safe fallback for tests/tools outside a running Kivy app.
        # Android app startup should use App.user_data_dir.
        return Path.home() / ".syna2"

    # ---------------------------------------------------------
    # VALIDATION
    # ---------------------------------------------------------

    @classmethod
    def _is_json_value(cls, value: Any) -> bool:

        if value is None or type(value) in (str, bool, int):
            return True

        if type(value) is float:
            return math.isfinite(value)

        if isinstance(value, list):
            return all(
                cls._is_json_value(item)
                for item in value
            )

        if isinstance(value, dict):
            return all(
                isinstance(key, str)
                and cls._is_json_value(item)
                for key, item in value.items()
            )

        return False

    @classmethod
    def _validate_key_value(
        cls,
        key: str,
        value: Any,
    ) -> None:

        if not isinstance(key, str) or not key.strip():
            raise ValueError(
                "Setting keys must be non-empty strings."
            )

        if not cls._is_json_value(value):
            raise ValueError(
                f"Setting {key!r} must contain JSON-safe values."
            )

        validator = _VALIDATORS.get(key)

        if validator is not None and not validator(value):

            if key in ("language", "system_language", "chat_language"):
                allowed = ", ".join(SUPPORTED_LANGUAGES)
                raise ValueError(
                    f"{key} must be one of: {allowed}."
                )

            if key == "voice_live_language":
                allowed = ", ".join(SUPPORTED_VOICE_LIVE_LANGUAGES)
                raise ValueError(
                    f"voice_live_language must be one of: {allowed}."
                )

            raise ValueError(
                f"Invalid value for setting {key!r}."
            )

    @classmethod
    def _validate_mapping(cls, values: Mapping[str, Any]):

        if not isinstance(values, Mapping):
            raise TypeError(
                "Settings update must be a mapping."
            )

        for key, value in values.items():
            cls._validate_key_value(key, value)

    # ---------------------------------------------------------
    # PROPERTIES
    # ---------------------------------------------------------

    @property
    def dirty(self) -> bool:
        """Return True when there are unsaved changes."""

        with self._lock:
            return self._values != self._persisted

    @property
    def loaded(self) -> bool:
        return self._loaded

    # ---------------------------------------------------------
    # READ API
    # ---------------------------------------------------------

    def get(
        self,
        key: str,
        default: Any = None,
    ) -> Any:

        with self._lock:
            return copy.deepcopy(
                self._values.get(key, default)
            )

    def get_all(self) -> dict[str, Any]:

        with self._lock:
            return copy.deepcopy(self._values)

    # ---------------------------------------------------------
    # LANGUAGE PREFERENCE API
    # ---------------------------------------------------------

    def get_system_language(self) -> str:
        return self.get("system_language", "English")

    def set_system_language(self, value: str) -> bool:
        return self.set("system_language", value)

    def get_chat_language(self) -> str:
        return self.get("chat_language", "English")

    def set_chat_language(self, value: str) -> bool:
        return self.set("chat_language", value)

    def get_voice_live_language(self) -> str:
        return self.get("voice_live_language", "English")

    def set_voice_live_language(self, value: str) -> bool:
        return self.set("voice_live_language", value)

    # ---------------------------------------------------------
    # UPDATE API
    # ---------------------------------------------------------

    def set(
        self,
        key: str,
        value: Any,
    ) -> bool:

        self._validate_key_value(key, value)

        with self._lock:
            self._values[key] = copy.deepcopy(value)

            # Keep the legacy key aligned with the canonical System Language.
            if key == "system_language":
                self._values["language"] = copy.deepcopy(value)
            elif key == "language":
                self._values["system_language"] = copy.deepcopy(value)

        return True

    def update(
        self,
        mapping: Mapping[str, Any],
    ) -> bool:
        """Validate all values before staging any update."""

        if not isinstance(mapping, Mapping):
            raise TypeError(
                "Settings update must be a mapping."
            )

        self._validate_mapping(mapping)

        with self._lock:
            updated = copy.deepcopy(self._values)
            clean_mapping = copy.deepcopy(dict(mapping))
            updated.update(clean_mapping)

            # Canonical key wins if both are supplied in one update.
            if "system_language" in clean_mapping:
                updated["language"] = copy.deepcopy(updated["system_language"])
            elif "language" in clean_mapping:
                updated["system_language"] = copy.deepcopy(updated["language"])

            self._values = updated

        return True

    # ---------------------------------------------------------
    # LOAD
    # ---------------------------------------------------------

    def load(self) -> dict[str, Any]:
        """Load JSON settings without overwriting damaged source files."""

        with self._lock:

            values = copy.deepcopy(self._defaults)

            try:
                with self.file_path.open(
                    "r",
                    encoding="utf-8",
                ) as stream:

                    raw = json.load(stream)

            except FileNotFoundError:

                self._values = values
                self._persisted = copy.deepcopy(values)
                self._loaded = True

                return copy.deepcopy(self._values)

            except (
                OSError,
                UnicodeError,
                json.JSONDecodeError,
            ):

                log.exception(
                    "Could not read settings file %s. "
                    "Defaults are active; original file is preserved.",
                    self.file_path,
                )

                self._values = values
                self._persisted = copy.deepcopy(values)
                self._loaded = True

                return copy.deepcopy(self._values)

            if not isinstance(raw, dict):

                log.error(
                    "Settings file %s must contain a JSON object.",
                    self.file_path,
                )

                self._values = values
                self._persisted = copy.deepcopy(values)
                self._loaded = True

                return copy.deepcopy(self._values)

            # Migrate older files that stored System Language only as
            # `language`. A valid canonical value takes precedence; if it is
            # absent or invalid, a valid legacy value is used as fallback.
            canonical_language = raw.get("system_language")
            legacy_language = raw.get("language")
            if not (
                isinstance(canonical_language, str)
                and canonical_language in SUPPORTED_LANGUAGES
            ):
                if (
                    isinstance(legacy_language, str)
                    and legacy_language in SUPPORTED_LANGUAGES
                ):
                    values["system_language"] = legacy_language

            # Validate each setting independently. One invalid preference
            # must not discard otherwise valid preferences.
            for key, value in raw.items():
                try:
                    self._validate_key_value(key, value)
                except (TypeError, ValueError):
                    log.warning(
                        "Ignoring invalid setting %r from %s.",
                        key,
                        self.file_path,
                    )
                    continue

                values[key] = copy.deepcopy(value)

            # Keep the legacy alias synchronized with the canonical value.
            values["language"] = values.get("system_language", "English")

            self._values = values
            self._persisted = copy.deepcopy(values)
            self._loaded = True

            return copy.deepcopy(self._values)

    # ---------------------------------------------------------
    # SAVE — ATOMIC FILE REPLACEMENT
    # ---------------------------------------------------------

    def save(self) -> bool:
        """Atomically save settings. Returns False on storage failure."""

        with self._lock:

            try:
                self._validate_mapping(self._values)

                self.file_path.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                payload = json.dumps(
                    self._values,
                    ensure_ascii=False,
                    indent=2,
                    sort_keys=True,
                    allow_nan=False,
                )

                fd, temporary_name = tempfile.mkstemp(
                    prefix=f".{self.file_path.name}.",
                    suffix=".tmp",
                    dir=str(self.file_path.parent),
                )

                try:
                    with os.fdopen(
                        fd,
                        "w",
                        encoding="utf-8",
                    ) as stream:

                        stream.write(payload)
                        stream.write("\n")
                        stream.flush()

                        os.fsync(stream.fileno())

                    # Atomic replacement within the same directory.
                    os.replace(
                        temporary_name,
                        self.file_path,
                    )

                except Exception:

                    try:
                        os.unlink(temporary_name)
                    except OSError:
                        pass

                    raise

                self._persisted = copy.deepcopy(self._values)
                self._loaded = True

                return True

            except (OSError, TypeError, ValueError):

                log.exception(
                    "Failed to save settings to %s. "
                    "Staged values remain in memory.",
                    self.file_path,
                )

                return False

    # ---------------------------------------------------------
    # RESET
    # ---------------------------------------------------------

    def reset(
        self,
        *,
        keys: list[str] | tuple[str, ...] | None = None,
        save: bool = True,
    ) -> bool:
        """Reset managed preferences only.

        Does not delete chat history, files, credentials or other
        application data.
        """

        with self._lock:

            if keys is None:

                self._values = copy.deepcopy(self._defaults)

            else:

                updated = copy.deepcopy(self._values)

                for key in keys:

                    if key not in self._defaults:
                        raise KeyError(
                            f"No default is registered for {key!r}."
                        )

                    updated[key] = copy.deepcopy(
                        self._defaults[key]
                    )

                if "system_language" in keys:
                    updated["language"] = copy.deepcopy(updated["system_language"])
                elif "language" in keys:
                    updated["system_language"] = copy.deepcopy(updated["language"])

                self._values = updated

        return self.save() if save else True

    # ---------------------------------------------------------
    # DISCARD PENDING CHANGES
    # ---------------------------------------------------------

    def discard_changes(self) -> None:
        """Restore the last successfully loaded/saved snapshot."""

        with self._lock:
            self._values = copy.deepcopy(self._persisted)
