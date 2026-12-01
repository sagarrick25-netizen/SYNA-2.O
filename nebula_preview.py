"""nebula_preview.py — run the new SYNA nebula background on its own.

Pydroid 3 / Termux::

    cd SYNA-2.O
    python nebula_preview.py

Tap anywhere to shuffle the stars, so you can try a few different skies.
This file only exists for previewing; it is not imported by the app.
"""

from __future__ import annotations

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import sp
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.utils import platform

from ui.nebula_background import NebulaBackground


class NebulaPreviewApp(App):
    title = "SYNA 2.0 — Nebula Background"

    def build(self):
        Window.clearcolor = (0.008, 0.010, 0.026, 1)
        if platform not in ("android", "ios"):
            Window.size = (405, 810)

        self.background = NebulaBackground()

        root = FloatLayout()
        root.add_widget(self.background)

        self.hint = Label(
            text="tap to shuffle stars",
            font_size=sp(11),
            color=(1, 1, 1, 0.30),
            size_hint=(1, None),
            height=sp(20),
            pos_hint={"center_x": 0.5, "y": 0.03},
        )
        root.add_widget(self.hint)
        Clock.schedule_once(self._fade_hint, 5.0)
        return root

    def _fade_hint(self, _dt):
        self.hint.text = ""

    def on_touch_down(self, touch):
        self.background.shuffle_stars()
        self.hint.text = ""
        return True

    def on_stop(self):
        self.background.dispose()


if __name__ == "__main__":
    NebulaPreviewApp().run()
