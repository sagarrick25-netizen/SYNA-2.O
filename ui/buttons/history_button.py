"""History button — Material 'history' icon, circular MDIconButton."""

from ui.buttons import BaseDockButton

__all__ = ("HistoryButton",)


class HistoryButton(BaseDockButton):
    """History entry point — slightly raised."""

    def __init__(self, **kwargs):
        kwargs.setdefault("icon", "history")
        super().__init__(**kwargs)