from PySide6.QtWidgets import QListWidget, QMenu
from PySide6.QtCore import Qt, Signal


class FileListWidget(QListWidget):
    filesDropped = Signal(list)
    requestRemoveSelected = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDragDropMode(QListWidget.DropOnly)
        self.setDefaultDropAction(Qt.CopyAction)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._open_context_menu)

    # ---------------- Drag & Drop ----------------
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        event.acceptProposedAction()

    def dropEvent(self, event):
        files = [url.toLocalFile() for url in event.mimeData().urls()]
        self.filesDropped.emit(files)
        event.acceptProposedAction()

    # ---------------- Context Menu ----------------
    def _open_context_menu(self, position):
        if not self.selectedItems():
            return

        menu = QMenu(self)
        remove_action = menu.addAction("Remover da lista")
        action = menu.exec(self.viewport().mapToGlobal(position))

        if action == remove_action:
            self.requestRemoveSelected.emit()
