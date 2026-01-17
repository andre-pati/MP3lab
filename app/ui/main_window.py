import os
import uuid
from io import BytesIO
from PIL import Image

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QLabel, QLineEdit,
    QVBoxLayout, QHBoxLayout, QFormLayout,
    QPushButton, QFrame, QListWidgetItem,
    QFileDialog, QProgressBar
)
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtCore import Qt, QThread, QSettings

from app.ui.file_list_widget import FileListWidget
from app.core.workers import CoverSearchWorker
from app.core.batch_worker import BatchProcessWorker
from app.services.metadata_parser import infer_from_filename
from app.services.metadata_writer import write_mp3_metadata
from app.services.output_manager import generate_output_path
from app.services.audio_converter import convert_to_mp3
from app.services.metadata_reader import read_metadata


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        # ================= CONFIG / STATE =================
        self.settings = QSettings("MP3Lab", "MP3LabAudioConverter")
        self.base_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..")
        )

        self.current_item = None
        self._threads = {}
        self._workers = {}
        self.batch_thread = None

        icon_path = os.path.join(self.base_dir, "app", "assets", "favicon.ico")
        self.setWindowTitle("MP3Lab Audio Converter")
        self.setMinimumSize(1100, 650)
        self.setWindowIcon(QIcon(icon_path))

        # ================= ROOT LAYOUT =================
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)

        # ================= LEFT (LISTA) =================
        left = QVBoxLayout()
        self.add_files_button = QPushButton("Adicionar arquivos")
        self.add_files_button.clicked.connect(self.open_file_dialog)

        self.file_list = FileListWidget()
        self.file_list.filesDropped.connect(self.add_files)
        self.file_list.itemSelectionChanged.connect(self.on_select)
        self.file_list.requestRemoveSelected.connect(self.remove_selected)

        left.addWidget(self.add_files_button)
        left.addWidget(self.file_list)

        # ================= CENTER (METADADOS + PROGRESSO) =================
        center = QVBoxLayout()

        meta_frame = QFrame()
        meta = QFormLayout(meta_frame)

        self.title_input = QLineEdit()
        self.artist_input = QLineEdit()
        self.album_input = QLineEdit()
        self.year_input = QLineEdit()
        self.genre_input = QLineEdit()

        meta.addRow("Título:", self.title_input)
        meta.addRow("Artista:", self.artist_input)
        meta.addRow("Álbum:", self.album_input)
        meta.addRow("Ano:", self.year_input)
        meta.addRow("Gênero:", self.genre_input)

        self.search_cover_button = QPushButton("Buscar capa")
        self.search_cover_button.clicked.connect(self.search_cover)

        self.cancel_cover_button = QPushButton("Cancelar busca")
        self.cancel_cover_button.clicked.connect(self.cancel_cover)

        self.load_cover_button = QPushButton("Inserir capa do arquivo")
        self.load_cover_button.clicked.connect(self.load_cover)

        meta.addRow("", self.search_cover_button)
        meta.addRow("", self.cancel_cover_button)
        meta.addRow("", self.load_cover_button)

        # ===== BLOCO DE PROGRESSO (NOVO, CENTRAL) =====
        self.progress_title = QLabel("")
        self.progress_title.setAlignment(Qt.AlignCenter)
        self.progress_title.setStyleSheet("font-weight: bold;")

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setVisible(False)

        self.progress_percent = QLabel("")
        self.progress_percent.setAlignment(Qt.AlignCenter)

        center.addWidget(meta_frame)
        center.addStretch()
        center.addWidget(self.progress_title)
        center.addWidget(self.progress_bar)
        center.addWidget(self.progress_percent)
        center.addStretch()

        # ================= RIGHT (CAPA + AÇÃO) =================
        right = QVBoxLayout()

        self.cover_label = QLabel("Capa")
        self.cover_label.setFixedSize(220, 220)
        self.cover_label.setAlignment(Qt.AlignCenter)
        self.cover_label.setStyleSheet(
            "border:1px solid #444; background:#1E1E1E; color:#DDD;"
        )

        self.process_button = QPushButton("Processar e Salvar")
        self.process_button.setStyleSheet("""
            QPushButton {
                background-color: #FF7A00;
                color: black;
                font-weight: bold;
                padding: 12px;
                border-radius: 8px;
            }
            QPushButton:hover {
                background-color: #ff8f2a;
            }
        """)
        self.process_button.clicked.connect(self.process_auto)

        right.addWidget(self.cover_label, alignment=Qt.AlignCenter)
        right.addStretch()
        right.addWidget(self.process_button)

        # ================= FINAL LAYOUT =================
        root.addLayout(left, 3)
        root.addLayout(center, 3)
        root.addLayout(right, 2)

    # ================= HELPERS UI =================
    def _reset_ui_fields(self):
        """Limpa os campos de texto e a capa."""
        self.artist_input.clear()
        self.title_input.clear()
        self.album_input.clear()
        self.year_input.clear()
        self.genre_input.clear()
        
        self.cover_label.clear()
        self.cover_label.setText("Capa")
        self.current_item = None

    def _show_progress(self, text, percent):
        self.progress_title.setText(text)
        self.progress_bar.setValue(percent)
        self.progress_percent.setText(f"{percent}%")
        self.progress_bar.setVisible(True)

    def _hide_progress(self):
        self.progress_bar.setVisible(False)
        self.progress_title.setText("")
        self.progress_percent.setText("")

    # ================= SETTINGS =================
    def _get_last_output_dir(self):
        path = self.settings.value("last_output_dir", "", type=str)
        if path and os.path.isdir(path):
            return path

        fallback = os.path.join(self.base_dir, "output")
        os.makedirs(fallback, exist_ok=True)
        return fallback

    def _set_last_output_dir(self, path):
        if path and os.path.isdir(path):
            self.settings.setValue("last_output_dir", path)

    # ================= FILES =================
    def open_file_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Selecionar arquivos", "", "Áudio (*.mp3 *.wav *.flac *.m4a)"
        )
        self.add_files(files)

    def add_files(self, files):
        for path in files:
            try:
                print(f"Lendo arquivo: {path}")
                meta = read_metadata(path)
                inferred_artist, inferred_title = infer_from_filename(path)

                final_artist = meta.get("artist") or inferred_artist or ""
                final_title = meta.get("title") or inferred_title or ""
                final_album = meta.get("album") or ""
                final_year = meta.get("year") or ""
                final_genre = meta.get("genre") or ""
                
                cover_img = meta.get("cover_image")
                cover_status = "found" if meta.get("has_cover") and cover_img else "idle"

                item = QListWidgetItem(os.path.basename(path))
                item.setData(Qt.UserRole, {
                    "id": str(uuid.uuid4()),
                    "path": path,
                    "artist": final_artist,
                    "title": final_title,
                    "album": final_album,
                    "year": final_year,
                    "genre": final_genre,
                    "cover": cover_img,
                    "cover_status": cover_status,
                })
                self.file_list.addItem(item)
                print(f"Sucesso ao adicionar: {os.path.basename(path)}")

            except Exception as e:
                print(f"ERRO CRÍTICO ao ler o arquivo '{path}': {e}")
                import traceback
                traceback.print_exc()

    # ================= SELECTION =================
    def on_select(self):
        if self.current_item:
            self._save_current_metadata()

        items = self.file_list.selectedItems()
        if not items:
            self.current_item = None
            self.cover_label.setText("Capa")
            # Se não tem nada selecionado, seria bom limpar os inputs visualmente?
            # Por enquanto mantemos assim para não apagar o que o usuário estava digitando sem querer.
            return

        self.current_item = items[0]
        data = self.current_item.data(Qt.UserRole)

        self.artist_input.setText(data["artist"])
        self.title_input.setText(data["title"])
        self.album_input.setText(data["album"])
        self.year_input.setText(data["year"])
        self.genre_input.setText(data["genre"])

        self._update_cover_ui(data)

    def _save_current_metadata(self):
        if not self.current_item:
            return

        try:
            # Verifica se o item ainda é válido (pode ter sido removido)
            if self.file_list.row(self.current_item) == -1:
                return

            data = self.current_item.data(Qt.UserRole)
            data["artist"] = self.artist_input.text().strip()
            data["title"] = self.title_input.text().strip()
            data["album"] = self.album_input.text().strip()
            data["year"] = self.year_input.text().strip()
            data["genre"] = self.genre_input.text().strip()
            self.current_item.setData(Qt.UserRole, data)
        except RuntimeError:
            pass # Item já foi deletado do C++

    # ================= COVER SEARCH =================
    def search_cover(self):
        if not self.current_item:
            return

        self._save_current_metadata()
        data = self.current_item.data(Qt.UserRole)
        if data["cover_status"] == "searching":
            return

        data["cover_status"] = "searching"
        self.current_item.setData(Qt.UserRole, data)
        self._update_cover_ui(data)

        thread = QThread(self)
        worker = CoverSearchWorker(self.current_item, data["artist"], data["title"])
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.finished.connect(self.on_cover_finished)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)

        self._threads[data["id"]] = thread
        self._workers[data["id"]] = worker
        thread.start()

    def cancel_cover(self):
        if not self.current_item:
            return

        data = self.current_item.data(Qt.UserRole)
        worker = self._workers.get(data["id"])
        if worker:
            worker.cancel()
            data["cover_status"] = "cancelled"
            self.current_item.setData(Qt.UserRole, data)
            self._update_cover_ui(data)

    def on_cover_finished(self, item, image):
        # Verifica se o item ainda existe
        if self.file_list.row(item) == -1:
            return

        data = item.data(Qt.UserRole)
        if image:
            data["cover"] = image
            data["cover_status"] = "found"
        else:
            if data["cover_status"] == "searching":
                data["cover_status"] = "not_found"

        item.setData(Qt.UserRole, data)

        thread = self._threads.pop(data["id"], None)
        if thread:
            thread.quit()
        self._workers.pop(data["id"], None)

        if item == self.current_item:
            self._update_cover_ui(data)

    # ================= COVER UI =================
    def _update_cover_ui(self, data):
        status = data["cover_status"]
        if status == "searching":
            self.cover_label.setText("Buscando...")
        elif status == "found":
            if data["cover"]:
                self.show_cover(data["cover"])
            else:
                self.cover_label.setText("Erro ao carregar imagem")
        elif status == "not_found":
            self.cover_label.setText("Nenhuma capa encontrada")
        elif status == "cancelled":
            self.cover_label.setText("Busca cancelada")
        else:
            self.cover_label.setText("Capa")

    def show_cover(self, image):
        try:
            img = image.copy()
            img.thumbnail((220, 220))
            buf = BytesIO()
            img.save(buf, format="PNG")
            pix = QPixmap()
            pix.loadFromData(buf.getvalue())
            self.cover_label.setPixmap(pix)
        except Exception:
            self.cover_label.setText("Imagem inválida")

    def load_cover(self):
        if not self.current_item:
            return

        file, _ = QFileDialog.getOpenFileName(
            self, "Selecionar imagem", "", "Imagens (*.jpg *.png *.jpeg *.webp)"
        )
        if not file:
            return

        try:
            image = Image.open(file)
            data = self.current_item.data(Qt.UserRole)
            data["cover"] = image
            data["cover_status"] = "found"
            self.current_item.setData(Qt.UserRole, data)
            self._update_cover_ui(data)
        except Exception:
            pass

    # ================= PROCESSAMENTO =================
    def process_auto(self):
        count = self.file_list.count()
        if count == 0:
            return
        elif count == 1:
            self.process_single()
        else:
            self.process_batch()

    def process_single(self):
        self._save_current_metadata()
        data = self.current_item.data(Qt.UserRole)

        safe_artist = str(data['artist']).replace("/", "_")
        safe_title = str(data['title']).replace("/", "_")
        suggested = f"{safe_artist} - {safe_title}.mp3".strip(" -")
        
        base_dir = self._get_last_output_dir()

        path, _ = QFileDialog.getSaveFileName(
            self, "Salvar arquivo convertido",
            os.path.join(base_dir, suggested),
            "MP3 (*.mp3)"
        )

        if not path:
            return

        self._set_last_output_dir(os.path.dirname(path))
        self._show_progress("Processando música...", 0)

        try:
            convert_to_mp3(data["path"], path)
            write_mp3_metadata(
                file_path=path,
                title=data["title"],
                artist=data["artist"],
                album=data["album"],
                year=data["year"],
                genre=data["genre"],
                cover_image=data["cover"],
            )
            
            # --- LIMPEZA PÓS-SUCESSO ---
            # Remove o item da lista
            row = self.file_list.row(self.current_item)
            self.file_list.takeItem(row)
            
            # Se a lista ficou vazia, reseta os inputs
            if self.file_list.count() == 0:
                self._reset_ui_fields()
                self.cover_label.setText("Arquivo salvo e lista limpa")
            else:
                self.cover_label.setText("Arquivo salvo")
                self.current_item = None
                
        except Exception as e:
            self.cover_label.setText(f"Erro: {str(e)}")
        finally:
            self._hide_progress()

    def process_batch(self):
        items = [self.file_list.item(i) for i in range(self.file_list.count())]
        base_dir = self._get_last_output_dir()

        dest_dir = QFileDialog.getExistingDirectory(
            self, "Escolha a pasta de destino", base_dir
        )

        if not dest_dir:
            return

        self._set_last_output_dir(dest_dir)
        self._show_progress("Iniciando processamento...", 0)

        self.batch_thread = QThread(self)
        self.batch_worker = BatchProcessWorker(items, dest_dir)
        self.batch_worker.moveToThread(self.batch_thread)

        self.batch_thread.started.connect(self.batch_worker.run)
        self.batch_worker.progress.connect(self.on_batch_progress)
        self.batch_worker.finished.connect(self.on_batch_finished)

        self.batch_worker.finished.connect(self.batch_worker.deleteLater)
        self.batch_thread.finished.connect(self.batch_thread.deleteLater)

        self.batch_thread.start()

    def on_batch_progress(self, index, message):
        total = self.file_list.count()
        if total > 0:
            percent = int((index / total) * 100)
            self._show_progress(message, percent)

    def on_batch_finished(self):
        self._hide_progress()
        
        # --- LIMPEZA GERAL ---
        self.file_list.clear()       # Remove todos os itens da lista
        self._reset_ui_fields()      # Reseta inputs e capa
        self._workers.clear()        # Limpa referências internas
        self._threads.clear()
        
        self.cover_label.setText("Lote finalizado! Lista limpa.")
        
        if self.batch_thread:
            self.batch_thread.quit()

    # ================= REMOVE =================
    def remove_selected(self):
        for item in self.file_list.selectedItems():
            data = item.data(Qt.UserRole)
            self._workers.pop(data["id"], None)
            self._threads.pop(data["id"], None)
            self.file_list.takeItem(self.file_list.row(item))
        
        # Se removeu tudo manualmente, limpa os campos
        if self.file_list.count() == 0:
            self._reset_ui_fields()