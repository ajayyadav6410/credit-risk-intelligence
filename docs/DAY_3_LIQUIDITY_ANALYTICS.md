# Day 3 — Liquidity Risk Analytics

## 1. Overview

Day 3 implements portfolio-level liquidity-related analytics using historical posted repayment records and facility maturity information.

The implementation provides:

- Historical repayment inflows.
- Facility maturity ladder.
- Currency-wise maturity concentration.
- Portfolio-level access control.
- Date validation and API error handling.
- Automated service and API tests.

## 2. Technology Used

- Python
- Flask
- PostgreSQL
- SQLAlchemy
- Pytest
- Flask Blueprint
- UUID-based portfolio identification
- SQL-based aggregation

## 3. Database Tables Used

### repayment_ledger

Used to retrieve historical repayment records.

Relevant fields:
- repayment_id
- facility_id
- payment_reference
- payment_date
- amount
- currency
- payment_status

Only POSTED repayments are included in repayment inflow analytics.

PENDING and REVERSED payments are excluded.

### credit_facilities

Used to retrieve facility maturity information.

Relevant fields:
- facility_id
- facility_reference
- facility_type
- approved_limit
- currency
- start_date
- maturity_date
- status

### daily_exposures

Used to retrieve the latest available outstanding and overdue exposure snapshot on or before the requested reporting date.

### portfolio_facilities

Used to scope facilities to the selected portfolio.

## 4. Liquidity Analytics Services

### 4.1 Historical Repayment Inflows

Service:
`get_repayment_inflows()`

Inputs:
- portfolio_id
- start_date
- end_date

Calculation:
- Retrieves repayments belonging to the selected portfolio.
- Includes only POSTED payments.
- Filters records within the requested date range.
- Aggregates repayment amounts by month and currency.

Currency amounts remain separate. No cross-currency aggregation is performed.

### 4.2 Facility Maturity Ladder

Service:
`get_facility_maturity_ladder()`

Inputs:
- portfolio_id
- as_of_date

Maturity buckets:

- MATURED
- 0_TO_29_DAYS
- 30_TO_89_DAYS
- 90_DAYS_OR_MORE

The service reports:
- Facility count
- Exposure observation count
- Outstanding amount
- Overdue amount
- Currency
- Snapshot freshness information

Outstanding exposure uses the latest available snapshot on or before the requested date.

## 5. API Endpoints

Base URL:
`/api/liquidity`

### Repayment Inflows

GET:
`/api/liquidity/repayment-inflows/<portfolio_id>`

Query parameters:
- start_date
- end_date

Example:

`/api/liquidity/repayment-inflows/PORTFOLIO_UUID?start_date=2025-12-01&end_date=2026-12-14`

### Maturity Ladder

GET:
`/api/liquidity/maturity-ladder/<portfolio_id>`

Optional query parameter:
- as_of_date

Example:

`/api/liquidity/maturity-ladder/PORTFOLIO_UUID?as_of_date=2026-12-14`

## 6. Security and Authorization

Both endpoints use:

- Session-based authentication.
- `require_permission("view_exposure")`.
- `require_portfolio_access`.

Unauthorized requests are rejected.

Invalid dates and invalid date ranges return HTTP 400.

## 7. Automated Testing

Day 3 service tests: 4 passed.

Day 3 API tests: 8 passed.

Day 2 and Day 3 regression suite:

33 passed.

No test failures were reported in the completed test runs.

## 8. Data Limitations

This implementation does not calculate:

- Actual bank cash balances.
- Contractual cash outflows.
- Net funding gap.
- High Quality Liquid Assets (HQLA).
- Liquidity Coverage Ratio (LCR).
- Net Stable Funding Ratio (NSFR).

These calculations require additional verified source data and regulatory methodology.

Historical posted repayments are inflow observations; they are not a substitute for a complete forward-looking liquidity cash-flow forecast.

The current database records used in development are synthetic. They must not be represented as actual institutional bank data.

## 9. Project Structure

backend/
    liquidity/
        liquidity_service.py
        liquidity_routes.py

    tests/
        test_liquidity_service.py
        test_liquidity_api.py

docs/
    DAY_3_LIQUIDITY_ANALYTICS.md

## 10. Day 3 Status

Implemented:
- Repayment inflow service.
- Facility maturity ladder service.
- Liquidity API routes.
- Blueprint registration.
- Authentication and authorization integration.
- Date validation.
- Automated service and API tests.

Verification:
- 4 liquidity service tests passed.
- 8 liquidity API tests passed.
- 33 total regression tests passed.

Day 3 documentation is prepared.

Production liquidity risk calculations and real institutional data integration remain future work.