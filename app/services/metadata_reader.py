from typing import Optional, Dict
from mutagen.id3 import ID3, ID3NoHeaderError, APIC
from mutagen.easyid3 import EasyID3
from PIL import Image, UnidentifiedImageError
import io
import os

def read_metadata(file_path: str) -> Dict:
    """
    Lê metadados reais (ID3) de um arquivo MP3.
    Retorna um dicionário padronizado.
    """
    
    # Valores padrão
    result = {
        "title": None,
        "artist": None,
        "album": None,
        "year": None,
        "genre": None,
        "has_cover": False,
        "cover_image": None,
    }

    if not os.path.exists(file_path):
        return result

    # --- 1. Leitura de texto (EasyID3) ---
    try:
        audio = EasyID3(file_path)
        result["title"] = _get_first(audio.get("title"))
        result["artist"] = _get_first(audio.get("artist"))
        result["album"] = _get_first(audio.get("album"))
        result["year"] = _get_first(audio.get("date"))
        result["genre"] = _get_first(audio.get("genre"))
    except (ID3NoHeaderError, Exception):
        # Se falhar a leitura de texto, apenas ignora
        pass

    # --- 2. Leitura de capa (ID3 / APIC) ---
    try:
        tags = ID3(file_path)
        for tag in tags.values():
            if isinstance(tag, APIC):
                try:
                    image_data = tag.data
                    # Tenta abrir e FORÇAR o carregamento para validar a integridade
                    image = Image.open(io.BytesIO(image_data))
                    image.load()  # <--- O SEGREDO: Força a decodificação aqui
                    
                    result["has_cover"] = True
                    result["cover_image"] = image
                    break # Pegou a primeira capa válida, sai do loop
                except (UnidentifiedImageError, OSError, Exception) as e:
                    print(f"Aviso: Capa encontrada mas corrompida em {os.path.basename(file_path)}: {e}")
                    # Se a imagem for ruim, apenas continuamos sem capa
                    continue

    except (ID3NoHeaderError, Exception):
        pass

    return result


def _get_first(value):
    if not value:
        return None
    if isinstance(value, list) and value:
        return value[0]
    return value