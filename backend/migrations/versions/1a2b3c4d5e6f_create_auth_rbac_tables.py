"""Create authentication and RBAC tables.

Revision ID: 1a2b3c4d5e6f
Revises:
"""

from alembic import op
import sqlalchemy as sa


revision = "1a2b3c4d5e6f"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Users
    op.create_table(
        "users",
        sa.Column(
            "user_id",
            sa.UUID(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("TRUE"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("user_id"),
        sa.UniqueConstraint("email"),
    )

    # Roles
    op.create_table(
        "roles",
        sa.Column(
            "role_id",
            sa.UUID(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("role_name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("role_id"),
        sa.UniqueConstraint("role_name"),
    )

    # Permissions
    op.create_table(
        "permissions",
        sa.Column(
            "permission_id",
            sa.UUID(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("permission_name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("permission_id"),
        sa.UniqueConstraint("permission_name"),
    )

    # User-role mapping
    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("role_id", sa.UUID(), nullable=False),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.user_id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["role_id"], ["roles.role_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("user_id", "role_id"),
    )

    # Role-permission mapping
    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.UUID(), nullable=False),
        sa.Column("permission_id", sa.UUID(), nullable=False),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["role_id"], ["roles.role_id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["permission_id"], ["permissions.permission_id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("role_id", "permission_id"),
    )

    # Seed roles
    op.execute(
        sa.text("""
            INSERT INTO roles (role_name, description)
            VALUES
                ('Admin', 'Full system administration and access management'),
                ('Risk Manager', 'Portfolio oversight and risk review management'),
                ('Senior Analyst', 'Advanced risk analysis and compliance reporting'),
                ('Junior Analyst', 'Limited portfolio analysis and approved KPI access')
        """)
    )

    # Seed permissions
    op.execute(
        sa.text("""
            INSERT INTO permissions (permission_name)
            VALUES
                ('export_reports'),
                ('manage_permissions'),
                ('manage_policies'),
                ('manage_roles'),
                ('manage_users'),
                ('review_risk'),
                ('run_risk_analysis'),
                ('view_audit_logs'),
                ('view_compliance'),
                ('view_exposure'),
                ('view_portfolio'),
                ('view_risk_reports')
        """)
    )

    # Seed exact role-permission assignments verified in local DB
    op.execute(
        sa.text("""
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.role_id, p.permission_id
            FROM (
                VALUES
                    ('Admin', 'export_reports'),
                    ('Admin', 'manage_permissions'),
                    ('Admin', 'manage_policies'),
                    ('Admin', 'manage_roles'),
                    ('Admin', 'manage_users'),
                    ('Admin', 'review_risk'),
                    ('Admin', 'run_risk_analysis'),
                    ('Admin', 'view_audit_logs'),
                    ('Admin', 'view_compliance'),
                    ('Admin', 'view_exposure'),
                    ('Admin', 'view_portfolio'),
                    ('Admin', 'view_risk_reports'),

                    ('Risk Manager', 'export_reports'),
                    ('Risk Manager', 'review_risk'),
                    ('Risk Manager', 'run_risk_analysis'),
                    ('Risk Manager', 'view_compliance'),
                    ('Risk Manager', 'view_exposure'),
                    ('Risk Manager', 'view_portfolio'),
                    ('Risk Manager', 'view_risk_reports'),

                    ('Senior Analyst', 'export_reports'),
                    ('Senior Analyst', 'review_risk'),
                    ('Senior Analyst', 'run_risk_analysis'),
                    ('Senior Analyst', 'view_compliance'),
                    ('Senior Analyst', 'view_exposure'),
                    ('Senior Analyst', 'view_portfolio'),
                    ('Senior Analyst', 'view_risk_reports'),

                    ('Junior Analyst', 'run_risk_analysis'),
                    ('Junior Analyst', 'view_exposure'),
                    ('Junior Analyst', 'view_portfolio'),
                    ('Junior Analyst', 'view_risk_reports')
            ) AS assignments(role_name, permission_name)
            JOIN roles r ON r.role_name = assignments.role_name
            JOIN permissions p
                ON p.permission_name = assignments.permission_name
        """)
    )


def downgrade():
    op.drop_table("role_permissions")
    op.drop_table("user_roles")
    op.drop_table("permissions")
    op.drop_table("roles")
    op.drop_table("users")