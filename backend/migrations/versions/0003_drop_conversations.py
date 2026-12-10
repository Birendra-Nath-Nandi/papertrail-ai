"""Drop the unused conversation tables.

The first release keeps conversation history in browser state only. Removing the
empty server-side tables avoids carrying an unused, unowned data surface.

Revision ID: 0003_drop_conversations
Revises: 0002_document_insights
Create Date: 2026-12-09
"""

from __future__ import annotations

from alembic import op

revision = "0003_drop_conversations"
down_revision = "0002_document_insights"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP TABLE IF EXISTS message_citations CASCADE")
    op.execute("DROP TABLE IF EXISTS messages CASCADE")
    op.execute("DROP TABLE IF EXISTS conversation_documents CASCADE")
    op.execute("DROP TABLE IF EXISTS conversations CASCADE")


def downgrade() -> None:
    # Destructive cleanup: recreate the schema by downgrading below 0001 if it is
    # ever needed again. Conversation history has no API or UI in this release.
    pass