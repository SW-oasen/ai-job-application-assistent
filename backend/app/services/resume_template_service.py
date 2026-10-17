import hashlib
import os
import tempfile
import uuid
from pathlib import Path

from sqlalchemy import select, update

from app.core.errors import ApplicationError
from app.database.models import ApplicationFile, Profile, ResumeTemplate
from app.database.session import get_session_factory
from app.services.application_file_service import ALLOWED_APPLICATION_FILE_TYPES, _safe_original_filename, storage_path


def _factory():
    factory = get_session_factory()
    if factory is None:
        raise ApplicationError("Resume template storage requires a configured database.", code="database_not_configured", status_code=503)
    return factory


def _as_dict(item: ResumeTemplate) -> dict:
    return {key: (str(value) if key in {"id", "profile_id"} else value) for key, value in {
        "id": item.id, "profile_id": item.profile_id, "target_role": item.target_role, "language": item.language,
        "version": item.version, "is_current": item.is_current, "original_filename": item.original_filename,
        "mime_type": item.mime_type, "file_size": item.file_size, "sha256": item.sha256, "created_at": item.created_at,
    }.items()}


async def list_resume_templates(profile_id) -> list[dict]:
    async with _factory()() as session:
        items = (await session.scalars(select(ResumeTemplate).where(ResumeTemplate.profile_id == profile_id).order_by(ResumeTemplate.target_role, ResumeTemplate.language, ResumeTemplate.version.desc()))).all()
        return [_as_dict(item) for item in items]


async def store_resume_template(profile_id, *, target_role: str, language: str, filename: str | None, content_type: str | None, content: bytes) -> dict:
    role = target_role.strip()
    if not role or language not in {"de", "en"}:
        raise ApplicationError("Target role and language are required.", code="invalid_resume_template", status_code=422)
    name = _safe_original_filename(filename)
    suffix = Path(name).suffix.lower()
    mime = (content_type or "").lower()
    if mime not in ALLOWED_APPLICATION_FILE_TYPES.get(suffix, set()) or (suffix == ".pdf" and not content.startswith(b"%PDF-")):
        raise ApplicationError("Only valid PDF, TXT, and Markdown CV files are supported.", code="invalid_resume_template_file", status_code=422)
    async with _factory()() as session:
        if await session.get(Profile, profile_id) is None:
            raise ApplicationError("Profile not found.", code="profile_not_found", status_code=404)
        versions = await session.scalar(select(ResumeTemplate.version).where(ResumeTemplate.profile_id == profile_id, ResumeTemplate.target_role == role, ResumeTemplate.language == language).order_by(ResumeTemplate.version.desc()).limit(1))
        item_id, version = uuid.uuid4(), (versions or 0) + 1
        key = f"resume-templates/{profile_id}/{item_id}{suffix}"
        target = storage_path(key); target.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as handle:
                handle.write(content); handle.flush(); os.fsync(handle.fileno()); temporary = Path(handle.name)
            os.replace(temporary, target); temporary = None
            await session.execute(update(ResumeTemplate).where(ResumeTemplate.profile_id == profile_id, ResumeTemplate.target_role == role, ResumeTemplate.language == language).values(is_current=False))
            item = ResumeTemplate(id=item_id, profile_id=profile_id, target_role=role, language=language, version=version, is_current=True, storage_key=key, original_filename=name, mime_type=mime, file_size=len(content), sha256=hashlib.sha256(content).hexdigest())
            session.add(item); await session.commit(); await session.refresh(item)
            return _as_dict(item)
        except Exception:
            if temporary: temporary.unlink(missing_ok=True)
            target.unlink(missing_ok=True)
            raise


async def get_resume_template_content(profile_id, template_id):
    async with _factory()() as session:
        item = await session.get(ResumeTemplate, template_id)
        if item is None or item.profile_id != profile_id:
            raise ApplicationError("Resume template not found.", code="resume_template_not_found", status_code=404)
        path = storage_path(item.storage_key)
        if not path.is_file(): raise ApplicationError("The stored resume template is missing.", code="resume_template_missing", status_code=410)
        return path, item.original_filename, item.mime_type


async def delete_resume_template(profile_id, template_id) -> None:
    async with _factory()() as session:
        item = await session.get(ResumeTemplate, template_id)
        if item is None or item.profile_id != profile_id:
            raise ApplicationError("Resume template not found.", code="resume_template_not_found", status_code=404)
        used = await session.scalar(select(ApplicationFile.id).where(ApplicationFile.resume_template_id == template_id).limit(1))
        if used:
            raise ApplicationError("Diese Lebenslauf-Version wird bereits in einer Bewerbung verwendet und kann nicht gelöscht werden.", code="resume_template_in_use", status_code=409)
        path = storage_path(item.storage_key)
        await session.delete(item)
        await session.commit()
    path.unlink(missing_ok=True)
    try:
        path.parent.rmdir()
    except OSError:
        pass


async def rename_resume_template_role(profile_id, template_id, target_role: str) -> list[dict]:
    """Rename a legacy role group and merge chronological versions safely."""
    new_role = target_role.strip()
    if not new_role:
        raise ApplicationError("Target role is required.", code="invalid_resume_template", status_code=422)
    async with _factory()() as session:
        selected = await session.get(ResumeTemplate, template_id)
        if selected is None or selected.profile_id != profile_id:
            raise ApplicationError("Resume template not found.", code="resume_template_not_found", status_code=404)
        old_role = selected.target_role
        if old_role == new_role:
            return await list_resume_templates(profile_id)
        affected = (await session.scalars(select(ResumeTemplate).where(
            ResumeTemplate.profile_id == profile_id,
            ResumeTemplate.target_role.in_([old_role, new_role]),
        ).order_by(ResumeTemplate.created_at, ResumeTemplate.id))).all()
        temporary_role = f"__renaming__{uuid.uuid4()}"
        for item in affected:
            item.target_role = f"{temporary_role}_{item.id}"
        await session.flush()
        for language in {item.language for item in affected}:
            versions = [item for item in affected if item.language == language]
            for number, item in enumerate(versions, start=1):
                item.target_role = new_role
                item.version = number
                item.is_current = number == len(versions)
        await session.commit()
        return [_as_dict(item) for item in affected]
