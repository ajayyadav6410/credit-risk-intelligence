from datetime import datetime

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError

from sqlalchemy import text, func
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

    # MFA fields
    mfa_enabled = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=text("FALSE")
    )
    mfa_secret_encrypted = db.Column(db.Text, nullable=True)
    mfa_pending_secret_encrypted = db.Column(db.Text, nullable=True)
    mfa_recovery_codes = db.Column(db.JSON, nullable=True)

    mfa_pending_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    mfa_last_totp_step = db.Column(
        db.BigInteger,
        nullable=True
    )

    # Password hashing methods
    def set_password(self, password: str) -> None:
        if not isinstance(password, str) or not password:
            raise ValueError("Password must be a non-empty string.")
        self.password_hash = password_hasher.hash(password)

    def check_password(self, password: str) -> bool:
        if not isinstance(password, str) or not self.password_hash:
            return False
        try:
            return password_hasher.verify(self.password_hash, password)
        except (VerifyMismatchError, VerificationError):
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
# =========================================================
# REGULATORY DOCUMENT INTELLIGENCE MODELS
# =========================================================

# 14. REGULATORY DOCUMENT MODEL

class RegulatoryDocument(db.Model):
    __tablename__ = "regulatory_documents"

    document_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    document_title = db.Column(
        db.String(300),
        nullable=False
    )

    issuing_authority = db.Column(
        db.String(150),
        nullable=False
    )

    jurisdiction = db.Column(
        db.String(100),
        nullable=False
    )

    document_type = db.Column(
        db.String(50),
        nullable=False
    )

    canonical_url = db.Column(
        db.Text,
        nullable=False,
        unique=True
    )

    description = db.Column(db.Text, nullable=True)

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
            "document_type IN ('DIRECTION', 'MASTER_CIRCULAR', "
            "'BASEL_STANDARD', 'GUIDELINE', 'OTHER')",
            name="ck_regulatory_documents_type"
        ),
    )


# 15. REGULATORY DOCUMENT VERSION MODEL

class RegulatoryDocumentVersion(db.Model):
    __tablename__ = "regulatory_document_versions"

    version_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    document_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey(
            "regulatory_documents.document_id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    policy_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey(
            "regulatory_policies.policy_id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        unique=True
    )

    version_label = db.Column(
        db.String(100),
        nullable=False
    )

    publication_date = db.Column(db.Date, nullable=True)

    source_url = db.Column(
        db.Text,
        nullable=False
    )

    storage_uri = db.Column(
        db.Text,
        nullable=True
    )

    file_sha256 = db.Column(
        db.String(64),
        nullable=True
    )

    file_size_bytes = db.Column(
        db.BigInteger,
        nullable=True
    )

    content_type = db.Column(
        db.String(100),
        nullable=True
    )

    verification_status = db.Column(
        db.String(30),
        nullable=False,
        server_default=text("'PENDING'")
    )

    extraction_status = db.Column(
        db.String(30),
        nullable=False,
        server_default=text("'PENDING'")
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
        db.UniqueConstraint(
            "document_id",
            "version_label",
            name="uq_regulatory_document_version"
        ),
        db.CheckConstraint(
            "file_sha256 IS NULL OR "
            "file_sha256 ~ '^[a-fA-F0-9]{64}$'",
            name="ck_regulatory_version_sha256"
        ),
        db.CheckConstraint(
            "file_size_bytes IS NULL OR file_size_bytes >= 0",
            name="ck_regulatory_version_file_size"
        ),
        db.CheckConstraint(
            "verification_status IN "
            "('PENDING', 'VERIFIED', 'REJECTED')",
            name="ck_regulatory_version_verification"
        ),
        db.CheckConstraint(
            "extraction_status IN "
            "('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')",
            name="ck_regulatory_version_extraction"
        ),
    )


# 16. REGULATORY CLAUSE MODEL

class RegulatoryClause(db.Model):
    __tablename__ = "regulatory_clauses"

    clause_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    version_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey(
            "regulatory_document_versions.version_id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    clause_reference = db.Column(
        db.String(150),
        nullable=False
    )

    section_title = db.Column(
        db.String(300),
        nullable=True
    )

    page_start = db.Column(
        db.Integer,
        nullable=True
    )

    page_end = db.Column(
        db.Integer,
        nullable=True
    )

    clause_text = db.Column(
        db.Text,
        nullable=False
    )

    text_sha256 = db.Column(
        db.String(64),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    __table_args__ = (
        db.UniqueConstraint(
            "version_id",
            "clause_reference",
            name="uq_regulatory_clause_reference"
        ),
        db.CheckConstraint(
            "page_start IS NULL OR page_start > 0",
            name="ck_regulatory_clause_page_start"
        ),
        db.CheckConstraint(
            "page_end IS NULL OR page_end > 0",
            name="ck_regulatory_clause_page_end"
        ),
        db.CheckConstraint(
            "page_start IS NULL OR page_end IS NULL "
            "OR page_end >= page_start",
            name="ck_regulatory_clause_valid_pages"
        ),
        db.CheckConstraint(
            "length(trim(clause_text)) > 0",
            name="ck_regulatory_clause_nonempty_text"
        ),
        db.CheckConstraint(
            "text_sha256 ~ '^[a-fA-F0-9]{64}$'",
            name="ck_regulatory_clause_sha256"
        ),
    )


# 17. REGULATORY INGESTION LOG MODEL

class RegulatoryIngestionLog(db.Model):
    __tablename__ = "regulatory_ingestion_logs"

    ingestion_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    version_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey(
            "regulatory_document_versions.version_id",
            ondelete="RESTRICT"
        ),
        nullable=True,
        index=True
    )

    ingestion_stage = db.Column(
        db.String(50),
        nullable=False
    )

    ingestion_status = db.Column(
        db.String(20),
        nullable=False
    )

    source_url = db.Column(
        db.Text,
        nullable=True
    )

    error_message = db.Column(
        db.Text,
        nullable=True
    )

    details = db.Column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb")
    )

    started_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    completed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    __table_args__ = (
        db.CheckConstraint(
            "ingestion_stage IN "
            "('DISCOVERY', 'DOWNLOAD', 'HASH_VALIDATION', "
            "'EXTRACTION', 'CLAUSE_VALIDATION')",
            name="ck_regulatory_ingestion_stage"
        ),
        db.CheckConstraint(
            "ingestion_status IN "
            "('STARTED', 'SUCCESS', 'FAILED')",
            name="ck_regulatory_ingestion_status"
        ),
        db.CheckConstraint(
            "completed_at IS NULL OR completed_at >= started_at",
            name="ck_regulatory_ingestion_valid_timestamps"
        ),
    )

    # =========================================================
# PASSWORD RESET TOKEN MODEL
# =========================================================

class PasswordResetToken(db.Model):
    __tablename__ = "password_reset_tokens"

    reset_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    user_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    token_hash = db.Column(
        db.String(64),
        nullable=False,
        unique=True
    )

    expires_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False
    )

    used_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )