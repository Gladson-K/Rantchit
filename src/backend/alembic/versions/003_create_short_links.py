"""create short links and click metadata

Revision ID: 003
Revises: 002
Create Date: 2026-11-24 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "short_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(length=16), nullable=False, unique=True),
        sa.Column("target_url", sa.String(length=2048), nullable=False),
        sa.Column("normalized_url", sa.String(length=2048), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("owner_hash", sa.String(length=64), nullable=False),
        sa.Column("ip_hash", sa.String(length=64), nullable=False),
        sa.Column("fragment_removed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("ai_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("ai_label", sa.String(length=16), nullable=False, server_default="unknown"),
        sa.Column("ai_score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ai_engine", sa.String(length=64), nullable=False),
        sa.Column("ai_version", sa.String(length=32), nullable=False),
        sa.Column("ai_reasons", sa.String(length=512), nullable=False, server_default=""),
        sa.Column("click_count", sa.Integer(), nullable=False, server_default="0"),
    )

    op.create_table(
        "short_link_clicks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("link_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("ip_hash", sa.String(length=64), nullable=False),
        sa.Column("outcome", sa.String(length=16), nullable=False),
        sa.Column("ai_label", sa.String(length=16), nullable=False),
        sa.ForeignKeyConstraint(["link_id"], ["short_links.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_short_link_clicks_link_id", "short_link_clicks", ["link_id"])


def downgrade() -> None:
    op.drop_index("ix_short_link_clicks_link_id", table_name="short_link_clicks")
    op.drop_table("short_link_clicks")
    op.drop_index("ix_short_links_code", table_name="short_links")
    op.drop_table("short_links")
