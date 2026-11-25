
"""Live button — Material 'waveform' icon, larger circular MDIconButton."""

from ui.buttons import BaseDockButton

__all__ = ("LiveButton",)


class LiveButton(BaseDockButton):
    """Central prominent Live button.

    Larger than the other four (Dock controls the actual size) with a
    brighter rainbow ring to keep it as the visual anchor.
    """

    # Central waveform stays slightly brighter than the other icons.
    ICON_COLOR = (0.98, 1.0, 1.0, 1.0)
    ICON_COLOR_DISABLED = (0.82, 0.93, 1.0, 0.88)

    # Slightly brighter rainbow than the side buttons.
    _RAINBOW_CORE_ALPHA = 0.98
    _RAINBOW_GLOW_ALPHA = 0.32

    def __init__(self, **kwargs):
        kwargs.setdefault("icon", "waveform")
        super().__init__(**kwargs)
