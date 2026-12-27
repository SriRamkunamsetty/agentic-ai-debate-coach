"""Initial complete database schema for LOGOS.AI.

Creates all 17 SQLAlchemy ORM tables defined in models.py idempotently on both
PostgreSQL and SQLite, including Firebase identity columns on users.

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-11-11 12:00:00.000000
"""

from alembic import op

from database import Base
import models  # noqa: F401 - register all ORM models on Base.metadata

revision = "001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind, checkfirst=True)
