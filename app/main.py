from __future__ import annotations

import shutil
import time
from pathlib import Path
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.converter import FORMAT_LIBRARY, build_output_path, convert_media, detect_category, get_target_formats
from app.database import init_database
from app.repository import create_job, get_job, get_summary, list_jobs, update_job, utc_now

app = FastAPI(
    title="MediaForge API",
    description="API для дипломного веб-сервиса конвертации медиафайлов",
    version="1.0.0",
)
app.mount("/static", StaticFiles(directory=settings.static_dir), name="static")
templates = Jinja2Templates(directory=str(settings.templates_dir))


def serialize_job(job: dict) -> dict:
    download_url = f"/download/{job['id']}" if job.get("status") == "completed" else None
    return {
        **job,
        "download_url": download_url,
    }


def store_upload(file: UploadFile, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)


def process_job(job_id: str) -> None:
    job = get_job(job_id)
    if job is None:
        return

    source_path = Path(job["original_path"])
    output_path = build_output_path(job_id, job["target_format"], settings.converted_dir)
    started_at = time.perf_counter()

    update_job(job_id, status="processing")
    try:
        convert_media(
            source_path=source_path,
            output_path=output_path,
            category=job["category"],
            target_format=job["target_format"],
        )
        duration_seconds = round(time.perf_counter() - started_at, 2)
        update_job(
            job_id,
            status="completed",
            converted_path=str(output_path),
            output_size=output_path.stat().st_size,
            duration_seconds=duration_seconds,
            error_message=None,
        )
    except Exception as error:  # noqa: BLE001
        if output_path.exists():
            output_path.unlink(missing_ok=True)
        update_job(
            job_id,
            status="failed",
            error_message=str(error),
            duration_seconds=round(time.perf_counter() - started_at, 2),
        )


@app.on_event("startup")
def on_startup() -> None:
    init_database()


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    context = {
        "request": request,
        "page_title": settings.page_title,
        "app_name": settings.app_name,
        "app_tagline": settings.app_tagline,
        "format_library": FORMAT_LIBRARY,
    }
    return templates.TemplateResponse("index.html", context)


@app.get("/api/formats")
async def formats() -> JSONResponse:
    return JSONResponse(FORMAT_LIBRARY)


@app.get("/api/jobs")
async def jobs() -> JSONResponse:
    return JSONResponse([serialize_job(job) for job in list_jobs()])


@app.get("/api/jobs/{job_id}")
async def job_detail(job_id: str) -> JSONResponse:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Задача не найдена.")
    return JSONResponse(serialize_job(job))


@app.get("/api/summary")
async def summary() -> JSONResponse:
    return JSONResponse(get_summary())


@app.post("/api/jobs")
async def create_conversion_job(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    target_format: str = Form(...),
) -> JSONResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Файл не был передан.")

    source_extension = Path(file.filename).suffix.lower().lstrip(".")
    category = detect_category(source_extension)
    normalized_target = target_format.lower().strip().lstrip(".")

    if category is None:
        raise HTTPException(status_code=400, detail="Тип файла не поддерживается сервисом.")

    available_targets = get_target_formats(source_extension)
    if normalized_target not in available_targets:
        raise HTTPException(
            status_code=400,
            detail="Неверно выбран формат назначения для данного типа медиафайла.",
        )

    job_id = uuid4().hex
    safe_original_name = Path(file.filename).name
    upload_path = settings.uploads_dir / f"{job_id}_{safe_original_name}"
    store_upload(file, upload_path)

    created_at = utc_now()
    job = {
        "id": job_id,
        "original_name": safe_original_name,
        "original_path": str(upload_path),
        "converted_path": None,
        "source_format": source_extension,
        "target_format": normalized_target,
        "category": category,
        "status": "queued",
        "file_size": upload_path.stat().st_size,
        "output_size": None,
        "error_message": None,
        "duration_seconds": None,
        "created_at": created_at,
        "updated_at": created_at,
    }
    create_job(job)
    background_tasks.add_task(process_job, job_id)

    return JSONResponse(serialize_job(job), status_code=201)


@app.get("/download/{job_id}")
async def download(job_id: str) -> FileResponse:
    job = get_job(job_id)
    if job is None or job.get("status") != "completed" or not job.get("converted_path"):
        raise HTTPException(status_code=404, detail="Готовый файл для скачивания не найден.")

    file_path = Path(job["converted_path"])
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Файл результата отсутствует на диске.")

    download_name = f"{Path(job['original_name']).stem}.{job['target_format']}"
    return FileResponse(file_path, filename=download_name, media_type="application/octet-stream")
