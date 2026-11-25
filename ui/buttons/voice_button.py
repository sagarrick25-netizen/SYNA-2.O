"""Voice button — Material 'microphone' icon, circular MDIconButton."""

from ui.buttons import BaseDockButton

__all__ = ("VoiceButton",)


class VoiceButton(BaseDockButton):
    """Voice entry point — slightly raised."""

    def __init__(self, **kwargs):
        kwargs.setdefault("icon", "microphone")
        super().__init__(**kwargs)