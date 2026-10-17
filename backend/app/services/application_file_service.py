import hashlib
import os
import tempfile
import uuid
from datetime import datetime
from pathlib import Path, PurePath

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.errors import ApplicationError
from app.database.models import Application, ApplicationFile, ResumeTemplate
from app.database.session import get_session_factory

ALLOWED_APPLICATION_FILE_TYPES = {
    ".pdf": {"application/pdf", "application/octet-stream"},
    ".txt": {"text/plain", "application/octet-stream"},
    ".md": {"text/markdown", "text/plain", "application/octet-stream"},
}


def _session_factory():
    factory = get_session_factory()
    if factory is None:
        raise ApplicationError(
            "Application file storage requires a configured database.",
            code="database_not_configured",
            status_code=503,
        )
    return factory


def _safe_original_filename(filename: str | None) -> str:
    name = PurePath((filename or "document.pdf").replace("\\", "/")).name.strip()
    if not name or name in {".", ".."}:
        name = "document.pdf"
    return name[:500]


def storage_path(storage_key: str) -> Path:
    root = get_settings().application_documents_path.resolve()
    candidate = (root / storage_key).resolve()
    if candidate == root or root not in candidate.parents:
        raise ApplicationError(
            "Invalid application document storage key.",
            code="invalid_storage_key",
            status_code=500,
        )
    return candidate


def remove_stored_files(storage_keys: list[str]) -> None:
    for storage_key in storage_keys:
        path = storage_path(storage_key)
        path.unlink(missing_ok=True)
        try:
            path.parent.rmdir()
        except OSError:
            pass


def _file_dict(item: ApplicationFile) -> dict:
    return {
        "id": str(item.id),
        "application_id": str(item.application_id),
        "document_type": item.document_type,
        "original_filename": item.resume_template.original_filename if item.resume_template else item.original_filename,
        "mime_type": item.resume_template.mime_type if item.resume_template else item.mime_type,
        "file_size": item.resume_template.file_size if item.resume_template else item.file_size,
        "sha256": item.resume_template.sha256 if item.resume_template else item.sha256,
        "resume_template_id": str(item.resume_template_id) if item.resume_template_id else None,
        "target_role": item.resume_template.target_role if item.resume_template else None,
        "language": item.resume_template.language if item.resume_template else None,
        "submitted_at": item.submitted_at,
        "created_at": item.created_at,
    }


async def store_application_file(
    application_id,
    *,
    document_type: str,
    filename: str | None,
    content_type: str | None,
    content: bytes,
    submitted_at: datetime | None,
) -> dict:
    settings = get_settings()
    original_filename = _safe_original_filename(filename)
    suffix = Path(original_filename).suffix.lower()
    normalized_content_type = (content_type or "").lower()
    if normalized_content_type not in ALLOWED_APPLICATION_FILE_TYPES.get(suffix, set()):
        raise ApplicationError(
            "Only PDF, TXT, and Markdown application documents are supported.",
            code="unsupported_application_file",
            status_code=415,
        )
    if suffix == ".pdf" and (not content or not content.startswith(b"%PDF-")):
        raise ApplicationError(
            "The uploaded file is not a valid PDF.",
            code="invalid_application_pdf",
            status_code=422,
        )
    if len(content) > settings.application_document_max_bytes:
        raise ApplicationError(
            "The application document exceeds the allowed file size.",
            code="application_file_too_large",
            status_code=413,
        )

    file_id = uuid.uuid4()
    storage_key = f"{application_id}/{file_id}{suffix}"
    target = storage_path(storage_key)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise ApplicationError(
            "The application document storage is not writable.",
            code="application_storage_unavailable",
            status_code=503,
        ) from error
    temporary_path: Path | None = None

    async with _session_factory()() as session:
        if await session.get(Application, application_id) is None:
            raise ApplicationError(
                "Application not found.",
                code="application_not_found",
                status_code=404,
            )
        try:
            with tempfile.NamedTemporaryFile(
                dir=target.parent,
                prefix=f".{file_id}-",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temporary.write(content)
                temporary.flush()
                os.fsync(temporary.fileno())
                temporary_path = Path(temporary.name)
            os.replace(temporary_path, target)
            temporary_path = None

            item = ApplicationFile(
                id=file_id,
                application_id=application_id,
                document_type=document_type,
                storage_key=storage_key,
                original_filename=original_filename,
                mime_type=normalized_content_type,
                file_size=len(content),
                sha256=hashlib.sha256(content).hexdigest(),
                submitted_at=submitted_at,
            )
            session.add(item)
            await session.commit()
            await session.refresh(item)
            return _file_dict(item)
        except Exception:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            target.unlink(missing_ok=True)
            raise


async def list_application_files(application_id) -> list[dict]:
    async with _session_factory()() as session:
        if await session.get(Application, application_id) is None:
            raise ApplicationError(
                "Application not found.",
                code="application_not_found",
                status_code=404,
            )
        items = (
            await session.scalars(
                select(ApplicationFile).options(selectinload(ApplicationFile.resume_template))
                .where(ApplicationFile.application_id == application_id)
                .order_by(ApplicationFile.created_at.desc())
            )
        ).all()
        return [_file_dict(item) for item in items]


async def get_application_file(application_id, file_id) -> tuple[Path, str, str]:
    async with _session_factory()() as session:
        item = await session.get(ApplicationFile, file_id)
        if item is None or item.application_id != application_id:
            raise ApplicationError(
                "Application file not found.",
                code="application_file_not_found",
                status_code=404,
            )
        if item.resume_template_id:
            template = item.resume_template
            if template is None:
                template = await session.get(ResumeTemplate, item.resume_template_id)
            path, filename, mime_type = storage_path(template.storage_key), template.original_filename, template.mime_type
        else:
            path, filename, mime_type = storage_path(item.storage_key), item.original_filename, item.mime_type
        if not path.is_file():
            raise ApplicationError(
                "The stored application file is missing.",
                code="application_file_missing",
                status_code=410,
            )
        return path, filename, mime_type


async def attach_resume_template(application_id, template_id) -> dict:
    async with _session_factory()() as session:
        application = await session.get(Application, application_id)
        template = await session.get(ResumeTemplate, template_id)
        if application is None or template is None or application.profile_id != template.profile_id:
            raise ApplicationError("Resume template not found for this application.", code="resume_template_not_found", status_code=404)
        item = ApplicationFile(application_id=application_id, document_type="resume", resume_template_id=template_id)
        session.add(item); await session.commit(); await session.refresh(item, ["resume_template"])
        return _file_dict(item)


async def delete_application_file(application_id, file_id) -> None:
    async with _session_factory()() as session:
        item = await session.get(ApplicationFile, file_id)
        if item is None or item.application_id != application_id:
            raise ApplicationError(
                "Application file not found.",
                code="application_file_not_found",
                status_code=404,
            )
        storage_key = item.storage_key
        await session.delete(item)
        await session.commit()
    if storage_key:
        remove_stored_files([storage_key])
