import subprocess
import os
import sys


class AudioConversionError(Exception):
    pass


def _get_ffmpeg_path() -> str:
    base_dir = getattr(sys, "_MEIPASS", os.getcwd())
    local_ffmpeg = os.path.join(base_dir, "ffmpeg", "ffmpeg.exe")

    if os.path.exists(local_ffmpeg):
        return local_ffmpeg

    return "ffmpeg"


def convert_to_mp3(
    input_path: str,
    output_path: str,
    bitrate: str = "192k",
    sample_rate: int = 44100,
    channels: int = 2,
):
    """
    Converte qualquer áudio para MP3 usando FFmpeg.
    """

    if not os.path.exists(input_path):
        raise AudioConversionError("Arquivo de entrada não encontrado")

    ffmpeg_path = _get_ffmpeg_path()

    command = [
        ffmpeg_path,
        "-y",
        "-i", input_path,
        "-vn",
        "-acodec", "libmp3lame",
        "-ab", bitrate,
        "-ar", str(sample_rate),
        "-ac", str(channels),
        output_path,
    ]

    try:
        # Adicionado encoding='utf-8' e errors='replace' para evitar
        # UnicodeDecodeError no Windows quando o FFmpeg envia caracteres especiais.
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding='utf-8',
            errors='replace',
            creationflags=subprocess.CREATE_NO_WINDOW
        )

        if result.returncode != 0:
            raise AudioConversionError(result.stderr)

    except FileNotFoundError:
        raise AudioConversionError(
            "FFmpeg não encontrado. Verifique a instalação."
        )