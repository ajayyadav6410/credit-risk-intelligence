# Regulatory Source Register
## Day 4 — Regulatory Compliance Intelligence Engine

## 1. Purpose

This register identifies authoritative regulatory sources used by
the Regulatory Compliance Intelligence Engine.

Only official regulatory sources are accepted as primary sources.

## 2. RBI Sources

Regulator: Reserve Bank of India
Jurisdiction: India
Official directory:
https://www.rbi.org.in/Scripts/BS_ViewMasterDirections.aspx

Initial document scope:

1. Commercial Banks - Credit Facilities Directions, 2025
2. Commercial Banks - Prudential Norms on Capital Adequacy Directions, 2025
3. Commercial Banks - Asset Classification, Provisioning and Income Recognition Directions, 2026
4. Commercial Banks - Cash Reserve Ratio and Statutory Liquidity Ratio Directions, 2025

Source status:
PENDING_DOCUMENT_VERIFICATION

## 3. Basel Committee Sources

Regulator: Basel Committee on Banking Supervision
Publisher: Bank for International Settlements
Jurisdiction: International standards

Official documents:

1. CRE - Calculation of RWA for Credit Risk
   https://www.bis.org/committees/bcbs/basel-framework/standard/cre

2. RBC - Risk-based Capital Requirements
   https://www.bis.org/committees/bcbs/basel-framework/standard/rbc

3. LCR - Liquidity Coverage Ratio
   https://www.bis.org/committees/bcbs/basel-framework/standard/lcr

4. NSFR - Net Stable Funding Ratio
   https://www.bis.org/publications/201410-standards-basel-iii-net-stable-funding-ratio

Source status:
PENDING_VERSION_AND_APPLICABILITY_VERIFICATION

## 4. Document Verification Requirements

Before ingestion, verify:

- Official source domain
- Original document title
- Regulatory reference number
- Publication date
- Effective date
- Latest amendment date
- Current or superseded status
- Applicable institution type
- Applicable jurisdiction
- Official document URL
- Downloaded document SHA-256 hash

## 5. Regulatory Interpretation Rules

1. RBI requirements applicable in India must be verified against
   the relevant RBI directions and amendments.

2. Basel standards are international standards and must not
   automatically be treated as directly applicable Indian law.

3. Every regulatory clause must retain its source and version.

4. Superseded documents must not silently replace current documents.

5. Missing or uncertain regulatory evidence must produce
   INSUFFICIENT_EVIDENCE.

6. AI-generated interpretations must never replace the original
   regulatory text.

## 6. Ingestion Status

No regulatory document is marked as ingested until its source,
version, effective date, document integrity and text extraction
have been verified.

## 7. Current Development Status

Day 4 - Step 1:
Source categories and initial regulatory scope identified.

Document ingestion:
Pending.

Database integration:
Pending.

Compliance evaluation:
Pending.
## DAY 4 — OFFICIAL SOURCE CANDIDATES
Verification date: 2026-12-18

### RBI — India

1. Name: RBI (Commercial Banks – Income Recognition, Asset Classification and Provisioning) Directions, 2025
   Authority: Reserve Bank of India
   Jurisdiction: INDIA
   Document reference: RBI/DOR/2025-26/164
   Original issue date: 2025-11-28
   Current displayed update: 2026-10-01
   Official URL: https://rbi.org.in/scripts/BS_ViewMasDirections.aspx-id=13146
   Scope: Commercial Banks, subject to the stated exclusions.
   Verification status: OFFICIAL_PAGE_VERIFIED
   Full document/version review: PENDING

2. Name: Master Circular — Prudential norms on Income Recognition, Asset Classification and Provisioning pertaining to Advances
   Authority: Reserve Bank of India
   Jurisdiction: INDIA
   Document reference: RBI/2025-26/13
   Issue date: 2025-04-01
   Official URL: https://rbi.org.in/scripts/BS_ViewMasCirculardetails.aspx-id=12822
   Scope: Commercial Banks excluding RRBs.
   Verification status: OFFICIAL_PAGE_VERIFIED
   Full document/version review: PENDING

### BIS / BASEL — INTERNATIONAL STANDARD

3. Name: Basel Framework — Liquidity Coverage Ratio (LCR)
   Authority: Basel Committee on Banking Supervision / BIS
   Jurisdiction: INTERNATIONAL
   Official URL: https://www.bis.org/committees/bcbs/basel-framework/standard/lcr
   Effective date displayed: 2019-12-15
   Status displayed: Current
   Verification status: OFFICIAL_PAGE_VERIFIED
   National implementation mapping: PENDING

4. Name: Basel Framework — Net Stable Funding Ratio (NSFR)
   Authority: Basel Committee on Banking Supervision / BIS
   Jurisdiction: INTERNATIONAL
   Official URL: https://www.bis.org/committees/bcbs/basel-framework/standard/nsf
   Verification status: OFFICIAL_PAGE_VERIFIED
   National implementation mapping: PENDING

IMPORTANT:
Official page verification does not mean that the PDF has been downloaded,
parsed, or every clause independently verified. Do not use these entries
as automatic compliance rules until document versions, effective dates,
applicability and clause text have been reviewed.
