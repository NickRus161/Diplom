from __future__ import annotations

import subprocess
from pathlib import Path

import imageio_ffmpeg
from PIL import Image


FORMAT_LIBRARY: dict[str, dict[str, dict[str, str]]] = {
    "image": {
        "png": {"label": "PNG", "description": "Прозрачность и высокое качество"},
        "jpg": {"label": "JPG", "description": "Оптимально для фотографий"},
        "jpeg": {"label": "JPEG", "description": "Совместимый формат для изображений"},
        "webp": {"label": "WEBP", "description": "Современное сжатие для web"},
        "bmp": {"label": "BMP", "description": "Растровый формат без потерь"},
        "tiff": {"label": "TIFF", "description": "Формат для печати и архивов"},
    },
    "audio": {
        "mp3": {"label": "MP3", "description": "Компактный формат для аудио"},
        "wav": {"label": "WAV", "description": "Несжатый звук для монтажа"},
        "ogg": {"label": "OGG", "description": "Свободный формат с хорошим качеством"},
        "flac": {"label": "FLAC", "description": "Сжатие без потерь"},
        "aac": {"label": "AAC", "description": "Эффективный кодек для потокового аудио"},
        "m4a": {"label": "M4A", "description": "Популярный контейнер для AAC"},
    },
    "video": {
        "mp4": {"label": "MP4", "description": "Универсальный формат для видео"},
        "mov": {"label": "MOV", "description": "Формат экосистемы Apple"},
        "avi": {"label": "AVI", "description": "Классический контейнер для видео"},
        "mkv": {"label": "MKV", "description": "Контейнер для высококачественного видео"},
        "webm": {"label": "WEBM", "description": "Web-ориентированный видеоформат"},
        "gif": {"label": "GIF", "description": "Анимированное изображение"},
    },
}


def normalize_extension(extension: str) -> str:
    return extension.lower().strip().lstrip(".")


def detect_category(extension: str) -> str | None:
    normalized = normalize_extension(extension)
    for category, formats in FORMAT_LIBRARY.items():
        if normalized in formats:
            return category
    return None


def get_target_formats(extension: str) -> list[str]:
    category = detect_category(extension)
    if category is None:
        return []

    source_format = normalize_extension(extension)
    return [fmt for fmt in FORMAT_LIBRARY[category] if fmt != source_format]


def build_output_path(job_id: str, target_format: str, output_dir: Path) -> Path:
    return output_dir / f"{job_id}.{normalize_extension(target_format)}"


def convert_image(source_path: Path, output_path: Path, target_format: str) -> None:
    target_format = normalize_extension(target_format)
    with Image.open(source_path) as image:
        if target_format in {"jpg", "jpeg"}:
            prepared = image.convert("RGBA")
            background = Image.new("RGBA", prepared.size, (255, 255, 255, 255))
            background.alpha_composite(prepared)
            background.convert("RGB").save(
                output_path,
                format="JPEG",
                quality=92,
                optimize=True,
            )
            return

        save_format = "TIFF" if target_format == "tiff" else target_format.upper()
        image.save(output_path, format=save_format)


def build_audio_command(
    ffmpeg_path: str,
    source_path: Path,
    output_path: Path,
    target_format: str,
) -> list[str]:
    codecs = {
        "mp3": ["-vn", "-c:a", "libmp3lame", "-b:a", "192k"],
        "wav": ["-vn", "-c:a", "pcm_s16le"],
        "ogg": ["-vn", "-c:a", "libvorbis", "-q:a", "5"],
        "flac": ["-vn", "-c:a", "flac"],
        "aac": ["-vn", "-c:a", "aac", "-b:a", "192k"],
        "m4a": ["-vn", "-c:a", "aac", "-b:a", "192k"],
    }
    return [
        ffmpeg_path,
        "-y",
        "-i",
        str(source_path),
        *codecs[target_format],
        str(output_path),
    ]


def build_video_command(
    ffmpeg_path: str,
    source_path: Path,
    output_path: Path,
    target_format: str,
) -> list[str]:
    codecs = {
        "mp4": ["-c:v", "libx264", "-preset", "medium", "-crf", "23", "-c:a", "aac", "-b:a", "192k"],
        "mov": ["-c:v", "libx264", "-preset", "medium", "-crf", "22", "-c:a", "aac", "-b:a", "192k"],
        "avi": ["-c:v", "mpeg4", "-q:v", "5", "-c:a", "mp3"],
        "mkv": ["-c:v", "libx264", "-preset", "medium", "-crf", "21", "-c:a", "aac", "-b:a", "192k"],
        "webm": ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "31", "-c:a", "libopus"],
        "gif": ["-vf", "fps=12,scale=960:-1:flags=lanczos"],
    }
    return [
        ffmpeg_path,
        "-y",
        "-i",
        str(source_path),
        *codecs[target_format],
        str(output_path),
    ]


def convert_media(source_path: Path, output_path: Path, category: str, target_format: str) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    normalized_format = normalize_extension(target_format)

    if category == "image":
        convert_image(source_path, output_path, normalized_format)
        return

    ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
    if category == "audio":
        command = build_audio_command(ffmpeg_path, source_path, output_path, normalized_format)
    elif category == "video":
        command = build_video_command(ffmpeg_path, source_path, output_path, normalized_format)
    else:
        raise ValueError("Неподдерживаемая категория файла.")

    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        error_message = result.stderr.strip() or "Не удалось выполнить FFmpeg-команду."
        raise RuntimeError(error_message)
