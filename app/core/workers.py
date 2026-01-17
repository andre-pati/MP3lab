from PySide6.QtCore import QObject, Signal
from app.services.cover_search import search_cover


class CoverSearchWorker(QObject):
    finished = Signal(object, object)  # item, image | None

    def __init__(self, item, artist: str, title: str):
        super().__init__()
        self.item = item
        self.artist = artist
        self.title = title
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        if self._cancelled:
            self.finished.emit(self.item, None)
            return

        image = search_cover(self.artist, self.title)

        if self._cancelled:
            self.finished.emit(self.item, None)
            return

        self.finished.emit(self.item, image)
