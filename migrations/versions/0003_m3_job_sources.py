"""M3 job sources, normalized postings, and sync history."""
from alembic import op
import sqlalchemy as sa

revision = "0003_m3_job_sources"
down_revision = "0002_m2_profiles_resumes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("job_sources",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("connector_type", sa.String(40), nullable=False),
        sa.Column("base_url", sa.String(2000)),
        sa.Column("config", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("health_status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("last_synced_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_table("job_postings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("source_id", sa.Integer(), sa.ForeignKey("job_sources.id", ondelete="SET NULL"), index=True),
        sa.Column("external_id", sa.String(1000), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("company", sa.String(300), nullable=False, server_default=""),
        sa.Column("location", sa.String(500), nullable=False, server_default=""),
        sa.Column("workplace_type", sa.String(40), nullable=False, server_default="unspecified"),
        sa.Column("employment_type", sa.String(120), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("apply_url", sa.String(2000), nullable=False, server_default=""),
        sa.Column("canonical_url", sa.String(2000), nullable=False, server_default=""),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("raw_payload", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_seen_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "source_id", "external_id", name="uq_job_posting_source_external"))
    op.create_index("ix_job_postings_user_url", "job_postings", ["user_id", "canonical_url"])
    op.create_table("job_source_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_id", sa.Integer(), sa.ForeignKey("job_sources.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("result_summary", sa.JSON()),
        sa.Column("error", sa.Text()))
    op.create_table("job_search_preferences",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True),
        sa.Column("locations", sa.JSON(), nullable=False, server_default='["Austria","Germany","Switzerland","Denmark"]'),
        sa.Column("workplace_types", sa.JSON(), nullable=False, server_default='["onsite","hybrid","remote"]'),
        sa.Column("frequency", sa.String(24), nullable=False, server_default="daily"),
        sa.Column("discovery_mode", sa.String(24), nullable=False, server_default="both"))


def downgrade() -> None:
    op.drop_table("job_search_preferences")
    op.drop_table("job_source_runs")
    op.drop_index("ix_job_postings_user_url", table_name="job_postings")
    op.drop_table("job_postings")
    op.drop_table("job_sources")
