"""exact amounts, real dates, and no duplicate emails that differ only in capitals"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("expense") as table:
        table.alter_column("amount", existing_type=sa.Float, type_=sa.Numeric(12, 2),
                           existing_nullable=False, postgresql_using="round(amount::numeric, 2)")
        table.alter_column("date", existing_type=sa.String, type_=sa.Date,
                           existing_nullable=False, postgresql_using="date::date")
    op.create_index("ix_expense_user_id", "expense", ["user_id"])
    op.drop_index("ix_user_email", "user")
    op.create_index("ix_user_email_lower", "user", [sa.text("lower(email)")], unique=True)


def downgrade():
    op.drop_index("ix_user_email_lower", "user")
    op.create_index("ix_user_email", "user", ["email"], unique=True)
    op.drop_index("ix_expense_user_id", "expense")
    with op.batch_alter_table("expense") as table:
        table.alter_column("date", existing_type=sa.Date, type_=sa.String,
                           existing_nullable=False, postgresql_using="date::text")
        table.alter_column("amount", existing_type=sa.Numeric(12, 2), type_=sa.Float,
                           existing_nullable=False)
