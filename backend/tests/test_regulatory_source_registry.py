import pytest

from regulatory.source_registry import (
    RegulatorySourceError,
    _validate_payload,
)


@pytest.fixture
def valid_payload():
    # Validation-only test data. This does not create database records.
    return {
        "document_title": "TEST ONLY - Regulatory Document",
        "issuing_authority": "Reserve Bank of India",
        "jurisdiction": "INDIA",
        "document_type": "DIRECTION",
        "canonical_url": "https://www.rbi.org.in/test-document",
        "policy_name": "TEST ONLY - Regulatory Policy",
        "policy_source": "RBI",
        "policy_version": "TEST-1",
        "effective_date": "2026-01-01",
        "version_label": "TEST-1",
        "publication_date": "2026-01-01",
        "source_url": "https://www.rbi.org.in/test-document.pdf",
    }


def test_valid_payload_is_normalized(valid_payload):
    result = _validate_payload(valid_payload)

    assert result["document_type"] == "DIRECTION"
    assert result["jurisdiction"] == "INDIA"
    assert result["effective_date"].isoformat() == "2026-01-01"
    assert result["publication_date"].isoformat() == "2026-01-01"


def test_missing_required_field_is_rejected(valid_payload):
    valid_payload.pop("document_title")

    with pytest.raises(RegulatorySourceError):
        _validate_payload(valid_payload)


def test_http_url_is_rejected(valid_payload):
    valid_payload["source_url"] = (
        "http://www.rbi.org.in/test-document.pdf"
    )

    with pytest.raises(RegulatorySourceError):
        _validate_payload(valid_payload)


def test_unapproved_domain_is_rejected(valid_payload):
    valid_payload["source_url"] = (
        "https://example.com/test-document.pdf"
    )

    with pytest.raises(RegulatorySourceError):
        _validate_payload(valid_payload)


def test_invalid_document_type_is_rejected(valid_payload):
    valid_payload["document_type"] = "UNKNOWN_TYPE"

    with pytest.raises(RegulatorySourceError):
        _validate_payload(valid_payload)


def test_invalid_effective_date_is_rejected(valid_payload):
    valid_payload["effective_date"] = "01-01-2026"

    with pytest.raises(RegulatorySourceError):
        _validate_payload(valid_payload)


def test_expiry_before_effective_date_is_rejected(valid_payload):
    valid_payload["expiry_date"] = "2025-12-31"

    with pytest.raises(RegulatorySourceError):
        _validate_payload(valid_payload)


def test_empty_payload_is_rejected():
    with pytest.raises(RegulatorySourceError):
        _validate_payload({})


def test_policy_status_defaults_to_draft(valid_payload):
    result = _validate_payload(valid_payload)

    assert result["policy_status"] == "DRAFT"


def test_allowed_policy_status_is_accepted(valid_payload):
    valid_payload["policy_status"] = "SUPERSEDED"

    result = _validate_payload(valid_payload)

    assert result["policy_status"] == "SUPERSEDED"


def test_invalid_policy_status_is_rejected(valid_payload):
    valid_payload["policy_status"] = "UNDER_REVIEW"

    with pytest.raises(RegulatorySourceError):
        _validate_payload(valid_payload)