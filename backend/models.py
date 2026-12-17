from datetime import datetime

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError

from sqlalchemy import text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.dialects.postgresql import UUID, JSONB

from extensions import db

# Password hashing configuration
password_hasher = PasswordHasher()


# =========================================================
# 1. USER MODEL
# =========================================================

class User(db.Model):
    __tablename__ = "users"

    user_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.Text, nullable=False)

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=text("TRUE")
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )

    def set_password(self, password):
        self.password_hash = password_hasher.hash(password)

    def check_password(self, password):
        try:
            return password_hasher.verify(
                self.password_hash,
                password
            )
        except (VerifyMismatchError, InvalidHashError):
            return False


# =========================================================
# 2. ROLE MODEL
# =========================================================

class Role(db.Model):
    __tablename__ = "roles"

    role_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    role_name = db.Column(
        db.String(50),
        unique=True,
        nullable=False
    )

    description = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )


# =========================================================
# 3. PERMISSION MODEL
# =========================================================

class Permission(db.Model):
    __tablename__ = "permissions"

    permission_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    permission_name = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )

    description = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )


# =========================================================
# 4. USER ROLE MODEL
# =========================================================

class UserRole(db.Model):
    __tablename__ = "user_roles"

    user_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("users.user_id", ondelete="CASCADE"),
        primary_key=True
    )

    role_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("roles.role_id", ondelete="RESTRICT"),
        primary_key=True
    )

    assigned_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )


# =========================================================
# 5. ROLE PERMISSION MODEL
# =========================================================

class RolePermission(db.Model):
    __tablename__ = "role_permissions"

    role_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("roles.role_id", ondelete="CASCADE"),
        primary_key=True
    )

    permission_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("permissions.permission_id", ondelete="CASCADE"),
        primary_key=True
    )

    assigned_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )


# =========================================================
# 6. PORTFOLIO MODEL
# =========================================================

class Portfolio(db.Model):
    __tablename__ = "portfolios"

    portfolio_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    portfolio_name = db.Column(
        db.String(150),
        unique=True,
        nullable=False
    )

    description = db.Column(db.Text, nullable=True)

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=text("TRUE")
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )


# =========================================================
# 7. USER PORTFOLIO MODEL
# =========================================================

class UserPortfolio(db.Model):
    __tablename__ = "user_portfolios"

    user_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("users.user_id", ondelete="CASCADE"),
        primary_key=True
    )

    portfolio_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("portfolios.portfolio_id", ondelete="CASCADE"),
        primary_key=True,
        index=True
    )

    assigned_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    assigned_by = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("users.user_id", ondelete="SET NULL"),
        nullable=True
    )
    pass

class Counterparty(db.Model):
    __tablename__ = "counterparties"

    counterparty_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    legal_name = db.Column(
        db.String(200),
        nullable=False,
        unique=True
    )

    sector = db.Column(db.String(100), nullable=False)
    country_code = db.Column(db.String(2), nullable=False)
    risk_rating = db.Column(db.String(20), nullable=True)

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        server_default=text("TRUE")
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )
    pass
class CreditFacility(db.Model):
    __tablename__ = "credit_facilities"

    facility_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    counterparty_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("counterparties.counterparty_id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    facility_reference = db.Column(
        db.String(50),
        nullable=False,
        unique=True
    )

    facility_type = db.Column(db.String(50), nullable=False)

    approved_limit = db.Column(
        db.Numeric(20, 2),
        nullable=False
    )

    currency = db.Column(db.String(3), nullable=False)

    start_date = db.Column(db.Date, nullable=False)
    maturity_date = db.Column(db.Date, nullable=False)

    status = db.Column(
        db.String(20),
        nullable=False,
        server_default=text("'ACTIVE'")
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )

    __table_args__ = (
        db.CheckConstraint(
            "approved_limit >= 0",
            name="ck_credit_facilities_approved_limit_nonnegative"
        ),
        db.CheckConstraint(
            "maturity_date >= start_date",
            name="ck_credit_facilities_valid_dates"
        ),
    )
    pass


class PortfolioFacility(db.Model):
    __tablename__ = "portfolio_facilities"

    portfolio_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey(
            "portfolios.portfolio_id",
            ondelete="RESTRICT"
        ),
        primary_key=True,
        nullable=False
    )

    facility_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey(
            "credit_facilities.facility_id",
            ondelete="RESTRICT"
        ),
        primary_key=True,
        nullable=False,
        index=True
    )

class DailyExposure(db.Model):
    __tablename__ = "daily_exposures"

    exposure_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    facility_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("credit_facilities.facility_id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    as_of_date = db.Column(db.Date, nullable=False)

    outstanding_amount = db.Column(
        db.Numeric(20, 2),
        nullable=False
    )

    currency = db.Column(db.String(3), nullable=False)

    overdue_amount = db.Column(
        db.Numeric(20, 2),
        nullable=False,
        server_default=text("0")
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    __table_args__ = (
        db.CheckConstraint(
            "outstanding_amount >= 0",
            name="ck_daily_exposures_outstanding_nonnegative"
        ),
        db.CheckConstraint(
            "overdue_amount >= 0",
            name="ck_daily_exposures_overdue_nonnegative"
        ),
        db.CheckConstraint(
            "overdue_amount <= outstanding_amount",
            name="ck_daily_exposures_overdue_lte_outstanding"
        ),
        db.UniqueConstraint(
            "facility_id",
            "as_of_date",
            name="uq_daily_exposures_facility_date"
        ),
    )
# =========================================================
# 11. REPAYMENT LEDGER MODEL
# =========================================================

class RepaymentLedger(db.Model):
    __tablename__ = "repayment_ledger"

    repayment_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    facility_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey(
            "credit_facilities.facility_id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    payment_reference = db.Column(
        db.String(100),
        nullable=False,
        unique=True
    )

    payment_date = db.Column(
        db.Date,
        nullable=False
    )

    amount = db.Column(
        db.Numeric(20, 2),
        nullable=False
    )

    currency = db.Column(
        db.String(3),
        nullable=False
    )

    payment_status = db.Column(
        db.String(20),
        nullable=False,
        server_default=text("'POSTED'")
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    __table_args__ = (
        db.CheckConstraint(
            "amount > 0",
            name="ck_repayment_ledger_amount_positive"
        ),
        db.CheckConstraint(
            "payment_status IN ('PENDING', 'POSTED', 'REVERSED')",
            name="ck_repayment_ledger_valid_status"
        ),
    )

# =========================================================
# 12. REGULATORY POLICY MODEL
# =========================================================

class RegulatoryPolicy(db.Model):
    __tablename__ = "regulatory_policies"

    policy_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    policy_name = db.Column(
        db.String(200),
        nullable=False
    )

    policy_source = db.Column(
        db.String(100),
        nullable=False
    )

    jurisdiction = db.Column(
        db.String(100),
        nullable=False
    )

    policy_version = db.Column(
        db.String(50),
        nullable=False
    )

    effective_date = db.Column(
        db.Date,
        nullable=False
    )

    expiry_date = db.Column(
        db.Date,
        nullable=True
    )

    document_uri = db.Column(
        db.Text,
        nullable=True
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        server_default=text("'ACTIVE'")
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )

    __table_args__ = (
        db.CheckConstraint(
            "expiry_date IS NULL OR expiry_date >= effective_date",
            name="ck_regulatory_policies_valid_dates"
        ),
        db.CheckConstraint(
            "status IN ('DRAFT', 'ACTIVE', 'SUPERSEDED', 'RETIRED')",
            name="ck_regulatory_policies_valid_status"
        ),
        db.UniqueConstraint(
            "policy_name",
            "policy_version",
            "jurisdiction",
            name="uq_regulatory_policies_version"
        ),
    )
# =========================================================
# 13. QUERY AUDIT LOG MODEL
# =========================================================

class QueryAuditLog(db.Model):
    __tablename__ = "query_audit_logs"

    audit_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    user_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("users.user_id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    action = db.Column(
        db.String(100),
        nullable=False
    )

    resource_type = db.Column(
        db.String(100),
        nullable=True
    )

    resource_id = db.Column(
        db.String(100),
        nullable=True
    )

    status = db.Column(
        db.String(20),
        nullable=False
    )

    ip_address = db.Column(
        db.String(45),
        nullable=True
    )

    details = db.Column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb")
    )

    request_id = db.Column(
        db.String(100),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True
    )

    __table_args__ = (
        db.CheckConstraint(
            "status IN ('SUCCESS', 'FAILURE')",
            name="ck_query_audit_logs_valid_status"
        ),
    )