"""Add reusable, versioned resume templates and migrate archived CV files.

Revision ID: 20260916_0035
Revises: 20260830_0034
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260916_0035"
down_revision = "20260830_0034"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "resume_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("profile_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_role", sa.String(500), nullable=False),
        sa.Column("language", sa.String(5), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("storage_key", sa.String(500), nullable=False, unique=True),
        sa.Column("original_filename", sa.String(500), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("profile_id", "target_role", "language", "version", name="uq_resume_template_version"),
    )
    op.create_index("ix_resume_templates_profile_current", "resume_templates", ["profile_id", "is_current"])
    op.add_column("application_files", sa.Column("resume_template_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key("fk_application_files_resume_template", "application_files", "resume_templates", ["resume_template_id"], ["id"], ondelete="RESTRICT")
    op.create_index("ix_application_files_resume_template_id", "application_files", ["resume_template_id"])
    # Use the legacy filename as the migration's best available role metadata. A
    # version is assigned per profile/role/language, preserving every file.
    op.execute("""
        INSERT INTO resume_templates (id, profile_id, target_role, language, version, is_current, storage_key, original_filename, mime_type, file_size, sha256, created_at)
        SELECT gen_random_uuid(), a.profile_id,
          COALESCE(NULLIF(trim(regexp_replace(regexp_replace(af.original_filename, '\\.[^.]+$', ''), '(?i)(lebenslauf|resume|cv|deutsch|english|englisch|german|version|v[0-9]+|[_ -]+)', ' ', 'g')), ''), 'Allgemein'),
          CASE WHEN af.original_filename ~* '(^|[_ -])(en|english|englisch)([_ -]|\\.|$)' THEN 'en' ELSE 'de' END,
          row_number() OVER (PARTITION BY a.profile_id, COALESCE(NULLIF(trim(regexp_replace(regexp_replace(af.original_filename, '\\.[^.]+$', ''), '(?i)(lebenslauf|resume|cv|deutsch|english|englisch|german|version|v[0-9]+|[_ -]+)', ' ', 'g')), ''), 'Allgemein'), CASE WHEN af.original_filename ~* '(^|[_ -])(en|english|englisch)([_ -]|\\.|$)' THEN 'en' ELSE 'de' END ORDER BY af.created_at),
          true, af.storage_key, af.original_filename, af.mime_type, af.file_size, af.sha256, af.created_at
        FROM application_files af JOIN applications a ON a.id = af.application_id
        WHERE af.document_type = 'resume' AND a.profile_id IS NOT NULL
    """)
    op.execute("""
        UPDATE application_files af SET resume_template_id = rt.id
        FROM applications a, resume_templates rt
        WHERE af.application_id = a.id
          AND rt.profile_id = a.profile_id
          AND rt.storage_key = af.storage_key
          AND af.document_type = 'resume'
    """)
    op.execute("UPDATE resume_templates SET is_current = false WHERE id IN (SELECT id FROM (SELECT id, row_number() OVER (PARTITION BY profile_id, target_role, language ORDER BY version DESC) AS pos FROM resume_templates) ranked WHERE pos > 1)")
    op.alter_column("application_files", "storage_key", nullable=True)
    op.alter_column("application_files", "original_filename", nullable=True)
    op.alter_column("application_files", "mime_type", nullable=True)
    op.alter_column("application_files", "file_size", nullable=True)
    op.alter_column("application_files", "sha256", nullable=True)
    op.execute("UPDATE application_files SET storage_key = NULL, original_filename = NULL, mime_type = NULL, file_size = NULL, sha256 = NULL WHERE resume_template_id IS NOT NULL")


def downgrade() -> None:
    op.execute("UPDATE application_files af SET storage_key=rt.storage_key, original_filename=rt.original_filename, mime_type=rt.mime_type, file_size=rt.file_size, sha256=rt.sha256 FROM resume_templates rt WHERE af.resume_template_id=rt.id")
    op.drop_index("ix_application_files_resume_template_id", table_name="application_files")
    op.drop_constraint("fk_application_files_resume_template", "application_files", type_="foreignkey")
    op.drop_column("application_files", "resume_template_id")
    op.drop_index("ix_resume_templates_profile_current", table_name="resume_templates")
    op.drop_table("resume_templates")
