"""The base of every part of the main window."""
from PyQt6.QtCore import QObject


class Component(QObject):
    """One part of the window. It keeps its own state; another part is reached by name through the window
    (self.app.chats, self.app.serving ...) and widgets through self.ui."""

    def __init__(self, app):
        super().__init__(app)      # a child of the window: Qt drops its connections together with the window
        self.app = app

    @property
    def ui(self):
        return self.app.ui
