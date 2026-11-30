"""M2 structured profiles and private resume storage

Revision ID: 0002_m2
Revises: 0001_m1
Create Date: 2026-11-30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_m2"
down_revision: Union[str, None] = "0001_m1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for name, typ in [
        ("contact_email", sa.String(length=320)), ("phone", sa.String(length=80)),
        ("skills", sa.JSON()), ("experience", sa.JSON()), ("education", sa.JSON()),
        ("languages", sa.JSON()), ("work_authorization", sa.String(length=300)),
    ]:
        op.add_column("profiles", sa.Column(name, typ, nullable=True))
    op.create_table(
        "resumes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_of_id", sa.Integer(), sa.ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("storage_key", sa.String(500), nullable=False),
        sa.Column("content_type", sa.String(120), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=False),
        sa.Column("extracted_fields", sa.JSON(), nullable=False),
        sa.Column("review_status", sa.String(24), nullable=False, server_default="needs_review"),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("storage_key"),
    )
    op.create_index("ix_resumes_user_id", "resumes", ["user_id"])
    op.create_index("ix_resumes_version_of_id", "resumes", ["version_of_id"])
    op.create_index("ix_resumes_sha256", "resumes", ["sha256"])


def downgrade() -> None:
    op.drop_index("ix_resumes_sha256", table_name="resumes")
    op.drop_index("ix_resumes_version_of_id", table_name="resumes")
    op.drop_index("ix_resumes_user_id", table_name="resumes")
    op.drop_table("resumes")
    for name in ("work_authorization", "languages", "education", "experience", "skills", "phone", "contact_email"):
        op.drop_column("profiles", name)
