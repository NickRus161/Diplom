from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.database import get_connection


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_job(job: dict[str, Any]) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO jobs (
                id, original_name, original_path, converted_path, source_format,
                target_format, category, status, file_size, output_size,
                error_message, duration_seconds, created_at, updated_at
            )
            VALUES (
                :id, :original_name, :original_path, :converted_path, :source_format,
                :target_format, :category, :status, :file_size, :output_size,
                :error_message, :duration_seconds, :created_at, :updated_at
            )
            """,
            job,
        )
        connection.commit()


def get_job(job_id: str) -> dict[str, Any] | None:
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM jobs WHERE id = ?",
            (job_id,),
        ).fetchone()


def list_jobs(limit: int = 12) -> list[dict[str, Any]]:
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()


def update_job(job_id: str, **fields: Any) -> None:
    if not fields:
        return

    fields["updated_at"] = utc_now()
    assignments = ", ".join(f"{field} = :{field}" for field in fields)
    fields["job_id"] = job_id

    with get_connection() as connection:
        connection.execute(
            f"UPDATE jobs SET {assignments} WHERE id = :job_id",
            fields,
        )
        connection.commit()


def get_summary() -> dict[str, Any]:
    with get_connection() as connection:
        total = connection.execute("SELECT COUNT(*) AS value FROM jobs").fetchone()["value"]
        completed = connection.execute(
            "SELECT COUNT(*) AS value FROM jobs WHERE status = 'completed'"
        ).fetchone()["value"]
        failed = connection.execute(
            "SELECT COUNT(*) AS value FROM jobs WHERE status = 'failed'"
        ).fetchone()["value"]
        processing = connection.execute(
            "SELECT COUNT(*) AS value FROM jobs WHERE status IN ('queued', 'processing')"
        ).fetchone()["value"]
        categories = connection.execute(
            """
            SELECT category, COUNT(*) AS count
            FROM jobs
            GROUP BY category
            ORDER BY count DESC, category ASC
            """
        ).fetchall()

    success_rate = round((completed / total) * 100, 1) if total else 0.0
    return {
        "total_jobs": total,
        "completed_jobs": completed,
        "failed_jobs": failed,
        "processing_jobs": processing,
        "success_rate": success_rate,
        "categories": categories,
    }
