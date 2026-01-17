from io import BytesIO
from PIL import Image

from mutagen.id3 import (
    ID3,
    ID3NoHeaderError,
    TIT2,
    TPE1,
    TALB,
    TDRC,
    TCON,
    APIC,
)


def write_mp3_metadata(
    file_path: str,
    title: str = "",
    artist: str = "",
    album: str = "",
    year: str = "",
    genre: str = "",
    cover_image: Image.Image | None = None,
):
    """
    Grava metadados ID3v2.3 em arquivo MP3.
    """

    try:
        try:
            tags = ID3(file_path)
        except ID3NoHeaderError:
            tags = ID3()

        # === Textos ===
        if title:
            tags.add(TIT2(encoding=3, text=title))

        if artist:
            tags.add(TPE1(encoding=3, text=artist))

        if album:
            tags.add(TALB(encoding=3, text=album))

        if year:
            tags.add(TDRC(encoding=3, text=year))

        if genre:
            tags.add(TCON(encoding=3, text=genre))

        # === Capa ===
        if cover_image:
            img = cover_image.copy()

            # CONVERSÃO CRÍTICA: RGBA / P / LA -> RGB
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")

            buf = BytesIO()
            img.save(buf, format="JPEG", quality=95)

            tags.add(
                APIC(
                    encoding=3,
                    mime="image/jpeg",
                    type=3,  # Front cover
                    desc="Cover",
                    data=buf.getvalue(),
                )
            )


        # === Salva como ID3v2.3 ===
        tags.save(file_path, v2_version=3)

    except Exception as e:
        raise RuntimeError(f"Erro ao gravar metadados em {file_path}: {e}")
