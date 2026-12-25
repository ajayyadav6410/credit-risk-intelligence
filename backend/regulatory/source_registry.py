from datetime import date
from urllib.parse import urlparse

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from extensions import db
from models import (
    RegulatoryPolicy,
    RegulatoryDocument,
    RegulatoryDocumentVersion,
)


ALLOWED_DOCUMENT_TYPES = {
    "DIRECTION",
    "MASTER_CIRCULAR",
    "BASEL_STANDARD",
    "GUIDELINE",
    "OTHER",
}

ALLOWED_POLICY_STATUSES = {
    "DRAFT",
    "ACTIVE",
    "SUPERSEDED",
    "RETIRED",
}

ALLOWED_AUTHORITIES = {
    "rbi.org.in",
    "www.rbi.org.in",
    "bis.org",
    "www.bis.org",
}


class RegulatorySourceError(Exception):
    """Raised when regulatory source registration fails validation."""


def _parse_date(value, field_name):
    if isinstance(value, date):
        return value

    if not isinstance(value, str):
        raise RegulatorySourceError(
            f"{field_name} must be a date or YYYY-MM-DD string."
        )

    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise RegulatorySourceError(
            f"{field_name} must use YYYY-MM-DD format."
        ) from exc


def _validate_official_url(url, field_name):
    if not isinstance(url, str) or not url.strip():
        raise RegulatorySourceError(f"{field_name} is required.")

    parsed = urlparse(url.strip())

    if parsed.scheme != "https":
        raise RegulatorySourceError(
            f"{field_name} must use HTTPS."
        )

    if parsed.hostname not in ALLOWED_AUTHORITIES:
        raise RegulatorySourceError(
            f"{field_name} must belong to an approved RBI or BIS domain."
        )

    if parsed.username or parsed.password:
        raise RegulatorySourceError(
            f"{field_name} must not contain embedded credentials."
        )

    if parsed.port not in (None, 443):
        raise RegulatorySourceError(
            f"{field_name} must use the standard HTTPS port."
        )

    return url.strip()


def _validate_payload(payload):
    if not isinstance(payload, dict):
        raise RegulatorySourceError("Payload must be a dictionary.")

    required_fields = [
        "document_title",
        "issuing_authority",
        "jurisdiction",
        "document_type",
        "canonical_url",
        "policy_name",
        "policy_source",
        "policy_version",
        "effective_date",
        "version_label",
        "source_url",
    ]

    for field in required_fields:
        value = payload.get(field)

        if not isinstance(value, str) or not value.strip():
            raise RegulatorySourceError(
                f"Required field is missing or invalid: {field}"
            )

    document_type = payload["document_type"].strip().upper()

    if document_type not in ALLOWED_DOCUMENT_TYPES:
        raise RegulatorySourceError(
            f"Unsupported document_type: {document_type}"
        )

    policy_status = payload.get("policy_status", "DRAFT")

    if not isinstance(policy_status, str):
        raise RegulatorySourceError("policy_status must be a string.")

    policy_status = policy_status.strip().upper()

    if policy_status not in ALLOWED_POLICY_STATUSES:
        raise RegulatorySourceError(
            f"Unsupported policy_status: {policy_status}"
        )

    canonical_url = _validate_official_url(
        payload["canonical_url"], "canonical_url"
    )

    source_url = _validate_official_url(
        payload["source_url"], "source_url"
    )

    effective_date = _parse_date(
        payload["effective_date"], "effective_date"
    )

    publication_date = payload.get("publication_date")

    if publication_date is not None:
        publication_date = _parse_date(
            publication_date, "publication_date"
        )

    expiry_date = payload.get("expiry_date")

    if expiry_date is not None:
        expiry_date = _parse_date(expiry_date, "expiry_date")

        if expiry_date < effective_date:
            raise RegulatorySourceError(
                "expiry_date cannot be earlier than effective_date."
            )

    description = payload.get("description")

    if description is not None and not isinstance(description, str):
        raise RegulatorySourceError("description must be a string.")

    return {
        "document_title": payload["document_title"].strip(),
        "issuing_authority": payload["issuing_authority"].strip(),
        "jurisdiction": payload["jurisdiction"].strip(),
        "document_type": document_type,
        "canonical_url": canonical_url,
        "description": description,
        "policy_name": payload["policy_name"].strip(),
        "policy_source": payload["policy_source"].strip(),
        "policy_version": payload["policy_version"].strip(),
        "policy_status": policy_status,
        "effective_date": effective_date,
        "expiry_date": expiry_date,
        "version_label": payload["version_label"].strip(),
        "publication_date": publication_date,
        "source_url": source_url,
    }


def register_regulatory_source(payload):
    """
    Register regulatory document metadata and its version.

    New policies default to DRAFT.
    Existing policy statuses are never silently changed.

    This function does not download or verify source documents.
    """

    data = _validate_payload(payload)

    try:
        # 1. Find or create the canonical document.
        document = (
            db.session.query(RegulatoryDocument)
            .filter_by(canonical_url=data["canonical_url"])
            .one_or_none()
        )

        if document is None:
            document = RegulatoryDocument(
                document_title=data["document_title"],
                issuing_authority=data["issuing_authority"],
                jurisdiction=data["jurisdiction"],
                document_type=data["document_type"],
                canonical_url=data["canonical_url"],
                description=data["description"],
            )

            db.session.add(document)
            db.session.flush()

        elif (
            document.document_title != data["document_title"]
            or document.issuing_authority != data["issuing_authority"]
            or document.jurisdiction != data["jurisdiction"]
            or document.document_type != data["document_type"]
        ):
            raise RegulatorySourceError(
                "Canonical URL already belongs to a document "
                "with different identity metadata."
            )

        # 2. Find or create the policy.
        policy = (
            db.session.query(RegulatoryPolicy)
            .filter_by(
                policy_name=data["policy_name"],
                policy_version=data["policy_version"],
                jurisdiction=data["jurisdiction"],
            )
            .one_or_none()
        )

        if policy is None:
            policy = RegulatoryPolicy(
                policy_name=data["policy_name"],
                policy_source=data["policy_source"],
                jurisdiction=data["jurisdiction"],
                policy_version=data["policy_version"],
                effective_date=data["effective_date"],
                expiry_date=data["expiry_date"],
                document_uri=data["source_url"],
                status=data["policy_status"],
            )

            db.session.add(policy)
            db.session.flush()

        else:
            if (
                policy.policy_source != data["policy_source"]
                or policy.effective_date != data["effective_date"]
                or policy.expiry_date != data["expiry_date"]
                or policy.document_uri != data["source_url"]
            ):
                raise RegulatorySourceError(
                    "Existing policy has conflicting metadata. "
                    "Review it before registration."
                )

            if policy.status != data["policy_status"]:
                raise RegulatorySourceError(
                    "Existing policy status differs from requested status. "
                    "Status changes require a separate controlled operation."
                )

        # 3. Find or create the document version.
        version = (
            db.session.query(RegulatoryDocumentVersion)
            .filter_by(
                document_id=document.document_id,
                version_label=data["version_label"],
            )
            .one_or_none()
        )

        if version is None:
            version = RegulatoryDocumentVersion(
                document_id=document.document_id,
                policy_id=policy.policy_id,
                version_label=data["version_label"],
                publication_date=data["publication_date"],
                source_url=data["source_url"],
                verification_status="PENDING",
                extraction_status="PENDING",
            )

            db.session.add(version)
            db.session.flush()

        elif (
            version.policy_id != policy.policy_id
            or version.source_url != data["source_url"]
            or version.publication_date != data["publication_date"]
        ):
            raise RegulatorySourceError(
                "Document version already exists with conflicting metadata."
            )

        db.session.commit()

        return {
            "success": True,
            "message": "Regulatory source registered successfully.",
            "document_id": str(document.document_id),
            "policy_id": str(policy.policy_id),
            "version_id": str(version.version_id),
            "policy_status": policy.status,
            "verification_status": version.verification_status,
            "extraction_status": version.extraction_status,
        }

    except (RegulatorySourceError, IntegrityError, SQLAlchemyError):
        db.session.rollback()
        raise

    except Exception:
        db.session.rollback()
        raise