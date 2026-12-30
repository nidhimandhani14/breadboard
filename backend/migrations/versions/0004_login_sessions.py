"""refresh tokens, which keep people logged in"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "loginsession",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("user.id"), nullable=False),
        sa.Column("token_hash", sa.String, nullable=False),
        sa.Column("previous_hash", sa.String),
        sa.Column("replaced_at", sa.DateTime(timezone=True)),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_loginsession_user_id", "loginsession", ["user_id"])
    op.create_index("ix_loginsession_token_hash", "loginsession", ["token_hash"], unique=True)
    op.create_index("ix_loginsession_previous_hash", "loginsession", ["previous_hash"])


def downgrade():
    op.drop_table("loginsession")
