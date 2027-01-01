"""AI chat: proposals waiting for Confirm, and the daily message count"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "proposal",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("user.id"), nullable=False),
        sa.Column("action", sa.String, nullable=False),
        sa.Column("expense_id", sa.Integer),
        sa.Column("before", sa.JSON),
        sa.Column("after", sa.JSON),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_proposal_user_id", "proposal", ["user_id"])
    op.create_table(
        "aiusage",
        sa.Column("day", sa.Date, primary_key=True),
        sa.Column("who", sa.String, primary_key=True),
        sa.Column("count", sa.Integer, nullable=False),
    )


def downgrade():
    op.drop_table("aiusage")
    op.drop_table("proposal")
