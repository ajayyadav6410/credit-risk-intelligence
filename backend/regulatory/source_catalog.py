"""
Official regulatory source catalogue.

Metadata checked against official RBI and BIS pages.
This file defines source metadata only; it does not register records.
"""

REGULATORY_SOURCES = [
    {
        "document_title": (
            "Reserve Bank of India (Commercial Banks - Income "
            "Recognition, Asset Classification and Provisioning) "
            "Directions, 2025"
        ),
        "issuing_authority": "Reserve Bank of India",
        "jurisdiction": "INDIA",
        "document_type": "DIRECTION",
        "canonical_url": (
            "https://rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=13146"
        ),
        "description": (
            "RBI/DOR/2025-26/164. Issued 28 November 2025; "
            "official page displays update dated 1 October 2026. "
            "Applicability is limited to the commercial-bank categories "
            "specified by RBI. RBI has issued 2026 replacement Directions "
            "effective 1 April 2027; this 2025 version remains applicable "
            "until then, subject to amendments."
        ),
        "policy_name": (
            "Commercial Banks - Income Recognition, Asset Classification "
            "and Provisioning Directions"
        ),
        "policy_source": "RBI",
        "policy_version": "2025-10-01",

        "policy_status": "DRAFT",

        "effective_date": "2025-11-28",
        "version_label": "Updated-2026-10-01",
        "publication_date": "2025-11-28",
        "source_url": (
            "https://rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=13146"
        ),
    },
    {
        "document_title": (
            "Master Circular - Prudential norms on Income Recognition, "
            "Asset Classification and Provisioning pertaining to Advances"
        ),
        "issuing_authority": "Reserve Bank of India",
        "jurisdiction": "INDIA",
        "document_type": "MASTER_CIRCULAR",
        "canonical_url": (
            "https://rbi.org.in/scripts/BS_ViewMasCirculardetails.aspx?id=12822"
        ),
        "description": (
            "RBI/2025-26/13 dated 1 April 2025. Consolidates instructions "
            "issued up to 31 March 2025. Historical version; do not assume "
            "it remains current after later RBI Directions."
        ),
        "policy_name": (
            "Master Circular - Prudential norms on IRAC pertaining to Advances"
        ),
        "policy_source": "RBI",
        "policy_version": "2025-04-01",

        "policy_status": "DRAFT",

        "effective_date": "2025-04-01",
        "version_label": "2025-04-01",
        "publication_date": "2025-04-01",
        "source_url": (
            "https://rbi.org.in/scripts/BS_ViewMasCirculardetails.aspx?id=12822"
        ),
    },
    {
        "document_title": "Basel Framework - Liquidity Coverage Ratio",
        "issuing_authority": "Basel Committee on Banking Supervision",
        "jurisdiction": "GLOBAL",
        "document_type": "BASEL_STANDARD",
        "canonical_url": (
            "https://www.bis.org/committees/bcbs/basel-framework/standard/lcr"
        ),
        "description": (
            "Basel LCR standard. Official BIS page displays effective date "
            "15 December 2019 and current status. Indian implementation "
            "must be mapped separately."
        ),
        "policy_name": "Basel Framework - Liquidity Coverage Ratio",
        "policy_source": "BIS/BCBS",
        "policy_version": "2019-12-15",

        "policy_status": "DRAFT",

        "effective_date": "2019-12-15",
        "version_label": "2019-12-15",
        "publication_date": "2019-12-15",
        "source_url": (
            "https://www.bis.org/committees/bcbs/basel-framework/standard/lcr"
        ),
    },
    {
        "document_title": "Basel Framework - Net Stable Funding Ratio",
        "issuing_authority": "Basel Committee on Banking Supervision",
        "jurisdiction": "GLOBAL",
        "document_type": "BASEL_STANDARD",
        "canonical_url": (
            "https://www.bis.org/committees/bcbs/basel-framework/standard/nsf"
        ),
        "description": (
            "Basel NSFR standard. Official BIS page displays effective date "
            "15 December 2019 and current status. Indian implementation "
            "must be mapped separately."
        ),
        "policy_name": "Basel Framework - Net Stable Funding Ratio",
        "policy_source": "BIS/BCBS",
        "policy_version": "2019-12-15",

        "policy_status": "DRAFT",

        "effective_date": "2019-12-15",
        "version_label": "2019-12-15",
        "publication_date": "2019-12-15",
        "source_url": (
            "https://www.bis.org/committees/bcbs/basel-framework/standard/nsf"
        ),
    },
]
