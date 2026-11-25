"""SYNA 2.0 — Home Screen integration layer.

This module does **not** duplicate the running root layout (``SynaRoot``).
It is a thin adapter that:

- creates exactly one :class:`ChatController`;
- attaches the ChatBox overlay as the topmost child of the existing root;
- exposes :meth:`open_chat` / :meth:`close_chat` for the Dock callback;
- disposes cleanly.

`SynaRoot` in ``main.py`` remains the single running Home Screen root.
"""

from __future__ import annotations

import logging

from ui.chat_screen import ChatController

__all__ = ("HomeScreen",)

log = logging.getLogger(__name__)


class HomeScreen:
    """Adapter that wires the floating Chat overlay to the existing SynaRoot."""

    def __init__(self, root_layout, **kwargs):
        self._root = root_layout
        self._disposed = False
        self._chat = None

        try:
            self._chat = ChatController(
                root_layout,
                localization_manager=kwargs.get("localization_manager"),
            )
        except Exception:
            log.exception("HomeScreen: ChatController creation failed")
            self._chat = None

    # ---- public API ----

    @property
    def chat_controller(self):
        return self._chat

    @property
    def chat_widget(self):
        return self._chat.widget if self._chat is not None else None

    def open_chat(self):
        if self._disposed or self._chat is None:
            return
        try:
            self._chat.open_half()
        except Exception:
            log.exception("HomeScreen.open_chat failed")

    def close_chat(self):
        if self._disposed or self._chat is None:
            return
        try:
            self._chat.close()
        except Exception:
            log.exception("HomeScreen.close_chat failed")

    def dispose(self):
        if self._disposed:
            return
        self._disposed = True
        if self._chat is not None:
            try:
                self._chat.dispose()
            except Exception:
                log.exception("HomeScreen: ChatController.dispose failed")
        self._chat = None