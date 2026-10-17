from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core.config import get_settings
from app.services.resume_template_service import delete_resume_template, get_resume_template_content, list_resume_templates, rename_resume_template_role, store_resume_template

router = APIRouter(prefix="/profiles/{profile_id}/resume-templates", tags=["resume-templates"])

class ResumeTemplateRename(BaseModel):
    target_role: str

@router.get("")
async def templates(profile_id: UUID) -> list[dict]: return await list_resume_templates(profile_id)

@router.post("", status_code=201)
async def upload_template(profile_id: UUID, file: Annotated[UploadFile, File()], target_role: Annotated[str, Form()], language: Annotated[str, Form()]) -> dict:
    return await store_resume_template(profile_id, target_role=target_role, language=language, filename=file.filename, content_type=file.content_type, content=await file.read(get_settings().application_document_max_bytes + 1))

@router.get("/{template_id}/content")
async def template_content(profile_id: UUID, template_id: UUID) -> FileResponse:
    path, filename, mime = await get_resume_template_content(profile_id, template_id)
    return FileResponse(path, media_type=mime)

@router.delete("/{template_id}", status_code=204)
async def remove_template(profile_id: UUID, template_id: UUID) -> Response:
    await delete_resume_template(profile_id, template_id)
    return Response(status_code=204)

@router.patch("/{template_id}")
async def rename_template_role(profile_id: UUID, template_id: UUID, body: ResumeTemplateRename) -> list[dict]:
    return await rename_resume_template_role(profile_id, template_id, body.target_role)
