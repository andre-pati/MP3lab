import os
import re


def infer_from_filename(path: str) -> tuple[str, str]:
    """
    Retorna (artist, title) inferidos do nome do arquivo.
    """
    name = os.path.splitext(os.path.basename(path))[0]

    name = re.sub(r"\(.*?\)|\[.*?\]", "", name, flags=re.IGNORECASE)
    name = re.sub(
        r"(official.*|clipe.*|video.*|lyrics.*|ao vivo.*|hd|4k)",
        "",
        name,
        flags=re.IGNORECASE,
    )

    if "-" in name:
        artist, title = name.split("-", 1)
        return artist.strip().title(), title.strip().title()

    return "", name.strip().title()
