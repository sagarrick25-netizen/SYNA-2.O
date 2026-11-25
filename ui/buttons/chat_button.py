"""Chat button — Material 'chat' icon, circular MDIconButton."""

from ui.buttons import BaseDockButton

__all__ = ("ChatButton",)


class ChatButton(BaseDockButton):
    """Chat entry point — leftmost, lowest row."""

    def __init__(self, **kwargs):
        kwargs.setdefault("icon", "chat")
        super().__init__(**kwargs)