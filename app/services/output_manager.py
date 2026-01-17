import os
import shutil


def ensure_output_dir(base_dir: str) -> str:
    output_dir = os.path.join(base_dir, "output")
    os.makedirs(output_dir, exist_ok=True)
    return output_dir


def sanitize_filename(name: str) -> str:
    invalid = '<>:"/\\|?*'
    for ch in invalid:
        name = name.replace(ch, "")
    return name.strip()


def generate_output_path(
    base_dir: str,
    artist: str,
    title: str,
    extension: str = ".mp3"
) -> str:
    output_dir = ensure_output_dir(base_dir)

    base_name = f"{artist} - {title}".strip(" -")
    base_name = sanitize_filename(base_name) or "audio"

    candidate = os.path.join(output_dir, base_name + extension)
    counter = 1

    while os.path.exists(candidate):
        candidate = os.path.join(
            output_dir, f"{base_name} ({counter}){extension}"
        )
        counter += 1

    return candidate


def copy_to_output(src_path: str, dest_path: str):
    shutil.copy2(src_path, dest_path)
