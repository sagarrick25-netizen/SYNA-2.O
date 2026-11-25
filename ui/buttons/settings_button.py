"""Settings button — Material 'cog' icon, circular MDIconButton."""

from ui.buttons import BaseDockButton

__all__ = ("SettingsButton",)


class SettingsButton(BaseDockButton):
    """Settings entry point — rightmost, lowest row."""

    def __init__(self, **kwargs):
        kwargs.setdefault("icon", "cog")
        super().__init__(**kwargs)