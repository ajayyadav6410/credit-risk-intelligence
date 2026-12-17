# Day 2 — Credit Exposure & Financial KPI Analytics

## Scope
Day 2 implements portfolio-scoped credit exposure and financial KPI
analytics through Flask APIs and PostgreSQL aggregation.

## Analytics
- Exposure summary grouped by currency.
- Approved credit limit.
- Outstanding exposure.
- Available credit.
- Overdue amount.
- Utilization percentage.
- Overdue percentage.
- Portfolio-level exposure.
- Counterparty-level exposure.
- Sector-level concentration.

## API endpoints
- GET /api/analytics/exposure
- GET /api/analytics/portfolio/<portfolio_id>
- GET /api/analytics/counterparties
- GET /api/analytics/sectors

Portfolio-scoped endpoints require an assigned active portfolio and
the relevant permission.

## Calculation and reporting rules
- Amounts are grouped by currency.
- Different currencies must not be added into one economic total
  without an explicit FX conversion methodology.
- Utilization = outstanding exposure / approved limit * 100.
- Available credit = approved limit - outstanding exposure.
- Overdue percentage = overdue amount / outstanding exposure * 100.
- Sector concentration is calculated within each currency.

## Data quality
The integration tests compare API results with independent SQL
aggregations and check for duplicate snapshots, currency mismatches,
negative amounts and exposures above approved limits.

## Data provenance limitation
The currently tested database records are synthetic development
records. They are not live bank or institutional counterparty data.
Live institutional data requires an authorized source system,
licensed provider or institution-approved data feed.

## Security
Analytics access is portfolio-scoped. The test suite checks that
an unassigned portfolio cannot be queried by the demo user.

## Verification
Run from the backend directory:

    pytest -q

A passing test suite verifies the tested behavior against the
current development database. It does not establish production
readiness, live-data connectivity, regulatory certification or
zero model error.
