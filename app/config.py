from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    app_name: str = "MediaForge"
    app_tagline: str = "Веб-сервис для конвертации медиафайлов"
    base_dir: Path = Path(__file__).resolve().parent.parent
    storage_dir: Path = base_dir / "storage"
    uploads_dir: Path = storage_dir / "uploads"
    converted_dir: Path = storage_dir / "converted"
    database_path: Path = storage_dir / "mediahub.db"
    templates_dir: Path = base_dir / "templates"
    static_dir: Path = base_dir / "static"
    page_title: str = "MediaForge | Дипломный веб-сервис"


settings = Settings()
