
"""SYNA 2.0 Settings package.

Exports are lazy to avoid eager KivyMD imports and circular dependencies.
"""

from __future__ import annotations

from importlib import import_module


__all__ = (
    "SettingsScreen",
    "SettingsManager",
)


_EXPORTS = {
    "SettingsScreen": (
        "ui.settings.settings_screen",
        "SettingsScreen",
    ),
    "SettingsManager": (
        "core.settings_manager",
        "SettingsManager",
    ),
}


def __getattr__(name: str):

    target = _EXPORTS.get(name)

    if target is None:
        raise AttributeError(
            f"module {__name__!r} has no attribute {name!r}"
        )

    module_name, attribute_name = target

    module = import_module(module_name)

    value = getattr(
        module,
        attribute_name,
    )

    globals()[name] = value

    return value


def __dir__():
    return sorted(
        set(globals()) | set(__all__)
    )
