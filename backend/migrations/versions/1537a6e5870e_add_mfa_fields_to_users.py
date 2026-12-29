"""add MFA fields to users

Revision ID: 1537a6e5870e
Revises: 54d59add9726
"""

from alembic import op
import sqlalchemy as sa

revision = "1537a6e5870e"
down_revision = "54d59add9726"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column(
                "mfa_enabled",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false()
            )
        )
        batch_op.add_column(
            sa.Column("mfa_secret_encrypted", sa.Text(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("mfa_pending_secret_encrypted", sa.Text(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("mfa_recovery_codes", sa.JSON(), nullable=True)
        )


def downgrade():
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("mfa_recovery_codes")
        batch_op.drop_column("mfa_pending_secret_encrypted")
        batch_op.drop_column("mfa_secret_encrypted")
        batch_op.drop_column("mfa_enabled")