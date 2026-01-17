import os
from PySide6.QtCore import QObject, Signal

from app.services.audio_converter import convert_to_mp3
from app.services.metadata_writer import write_mp3_metadata
from app.services.output_manager import generate_output_path


class BatchProcessWorker(QObject):
    """
    Worker responsável pelo processamento em lote:
    - conversão para MP3 padrão
    - gravação de metadados
    - continuidade mesmo em caso de erro individual
    """

    progress = Signal(int, str)   # índice, mensagem
    finished = Signal()

    def __init__(self, items, dest_dir):
        super().__init__()
        self.items = items
        self.dest_dir = dest_dir
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        total = len(self.items)

        for index, item in enumerate(self.items, start=1):
            if self._cancelled:
                break

            try:
                data = item.data(0x0100)  # Qt.UserRole

                artist = data.get("artist", "")
                title = data.get("title", "")
                src_path = data.get("path")

                if not src_path or not os.path.exists(src_path):
                    self.progress.emit(index, "Arquivo inválido, pulando...")
                    continue

                self.progress.emit(
                    index, f"Convertendo: {artist} - {title}"
                )

                output_path = generate_output_path(
                    base_dir=self.dest_dir,
                    artist=artist,
                    title=title,
                    extension=".mp3",
                )

                # 1. Conversão de áudio
                convert_to_mp3(
                    input_path=src_path,
                    output_path=output_path,
                    bitrate="192k",
                    sample_rate=44100,
                    channels=2,
                )

                # 2. Gravação de metadados + capa
                write_mp3_metadata(
                    file_path=output_path,
                    title=title,
                    artist=artist,
                    album=data.get("album", ""),
                    year=data.get("year", ""),
                    genre=data.get("genre", ""),
                    cover_image=data.get("cover"),
                )

                # 3. Atualiza o item da UI
                data["path"] = output_path
                item.setText(os.path.basename(output_path))
                item.setData(0x0100, data)

            except Exception as e:
                # erro em um item NÃO interrompe o lote
                self.progress.emit(
                    index, f"Erro em: {artist} - {title}"
                )
                print(f"[BatchProcessWorker] Erro:", e)
                continue

        self.finished.emit()
