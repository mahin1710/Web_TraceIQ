"""create error_groups and error_events tables

Revision ID: 0004_errors
Revises: 0003_projects
Create Date: 2026-12-31 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_errors"
down_revision: Union[str, None] = "0003_projects"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "error_groups",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("exception_type", sa.String(length=128), nullable=False),
        sa.Column("culprit", sa.String(length=255), nullable=True),
        sa.Column("level", sa.String(length=16), nullable=False, server_default="error"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="unresolved"),
        sa.Column(
            "assigned_to",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("event_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("first_seen", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "fingerprint", name="uq_project_fingerprint"),
    )
    op.create_index("ix_error_groups_project_id", "error_groups", ["project_id"])
    op.create_index("ix_error_groups_fingerprint", "error_groups", ["fingerprint"])
    op.create_index("ix_error_groups_exception_type", "error_groups", ["exception_type"])
    op.create_index("ix_error_groups_status", "error_groups", ["status"])
    op.create_index("ix_error_groups_last_seen", "error_groups", ["last_seen"])

    op.create_table(
        "error_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "group_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("error_groups.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "environment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("environments.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("environment_name", sa.String(length=64), nullable=False, server_default="production"),
        sa.Column("external_event_id", sa.String(length=128), nullable=True),
        sa.Column("exception_type", sa.String(length=128), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("level", sa.String(length=16), nullable=False, server_default="error"),
        sa.Column("stack_trace", sa.JSON(), nullable=False),
        sa.Column("file_name", sa.String(length=500), nullable=True),
        sa.Column("function_name", sa.String(length=255), nullable=True),
        sa.Column("line_number", sa.Integer(), nullable=True),
        sa.Column("request_url", sa.String(length=1000), nullable=True),
        sa.Column("http_method", sa.String(length=16), nullable=True),
        sa.Column("request_context", sa.JSON(), nullable=True),
        sa.Column("trace_id", sa.String(length=128), nullable=True),
        sa.Column("user_identifier", sa.String(length=255), nullable=True),
        sa.Column("release", sa.String(length=64), nullable=True),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "external_event_id", name="uq_project_external_event_id"),
    )
    op.create_index("ix_error_events_project_id", "error_events", ["project_id"])
    op.create_index("ix_error_events_group_id", "error_events", ["group_id"])
    op.create_index("ix_error_events_environment_id", "error_events", ["environment_id"])
    op.create_index("ix_error_events_environment_name", "error_events", ["environment_name"])
    op.create_index("ix_error_events_trace_id", "error_events", ["trace_id"])
    op.create_index("ix_error_events_occurred_at", "error_events", ["occurred_at"])


def downgrade() -> None:
    op.drop_table("error_events")
    op.drop_table("error_groups")
