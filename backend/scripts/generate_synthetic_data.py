import csv
import random
import uuid
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path


# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------

random.seed(42)

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "datasets"

TODAY = date.today()

PORTFOLIO_COUNT = 5
COUNTERPARTY_COUNT = 50
FACILITY_COUNT = 100
REPAYMENTS_PER_FACILITY = 2

SECTORS = [
    "Banking",
    "Manufacturing",
    "Technology",
    "Energy",
    "Healthcare",
    "Retail",
    "Telecommunications",
    "Infrastructure",
]

COUNTRIES = ["IN", "US", "GB", "SG", "AE", "DE"]
CURRENCIES = ["INR", "USD", "EUR", "GBP"]

FACILITY_TYPES = [
    "TERM_LOAN",
    "REVOLVING_CREDIT",
    "WORKING_CAPITAL",
    "OVERDRAFT",
]

RISK_RATINGS = ["AAA", "AA", "A", "BBB", "BB", "B", "CCC"]

PORTFOLIO_NAMES = [
    "Corporate Banking Portfolio",
    "SME Credit Portfolio",
    "Institutional Credit Portfolio",
    "Infrastructure Finance Portfolio",
    "Technology Sector Portfolio",
]

REPAYMENT_STATUSES = ["POSTED", "PENDING", "REVERSED"]


# ---------------------------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------------------------

def generate_id():
    return str(uuid.uuid4())


def generate_money(minimum, maximum):
    """
    Generate a monetary amount with exactly two decimal places.
    Uses integer cents to avoid floating-point rounding issues.
    """
    minimum_cents = int(Decimal(str(minimum)) * 100)
    maximum_cents = int(Decimal(str(maximum)) * 100)

    amount_cents = random.randint(minimum_cents, maximum_cents)

    return Decimal(amount_cents) / Decimal("100")


def write_csv(filename, rows, fieldnames):
    """
    Write records to a UTF-8 CSV file.
    """
    filepath = OUTPUT_DIR / filename

    with filepath.open(
        mode="w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
            extrasaction="raise",
        )

        writer.writeheader()
        writer.writerows(rows)

    print(f"Created: {filename} | Records: {len(rows)}")


# ---------------------------------------------------------
# GENERATE PORTFOLIOS
# ---------------------------------------------------------

def generate_portfolios():
    portfolios = []

    for portfolio_name in PORTFOLIO_NAMES:
        portfolios.append({
            "portfolio_id": generate_id(),
            "portfolio_name": portfolio_name,
            "description": (
                f"Synthetic portfolio: {portfolio_name}"
            ),
            "is_active": True,
        })

    return portfolios


# ---------------------------------------------------------
# GENERATE COUNTERPARTIES
# ---------------------------------------------------------

def generate_counterparties():
    counterparties = []

    for number in range(1, COUNTERPARTY_COUNT + 1):
        counterparties.append({
            "counterparty_id": generate_id(),
            "legal_name": f"Synthetic Counterparty {number:03d}",
            "sector": random.choice(SECTORS),
            "country_code": random.choice(COUNTRIES),
            "risk_rating": random.choice(RISK_RATINGS),
            "is_active": True,
        })

    return counterparties


# ---------------------------------------------------------
# GENERATE CREDIT FACILITIES AND PORTFOLIO MAPPING
# ---------------------------------------------------------

def generate_facilities(counterparties, portfolios):
    facilities = []
    portfolio_facilities = []

    for number in range(1, FACILITY_COUNT + 1):
        counterparty = random.choice(counterparties)
        portfolio = random.choice(portfolios)

        facility_id = generate_id()

        start_date = TODAY - timedelta(
            days=random.randint(30, 1500)
        )

        maturity_date = TODAY + timedelta(
            days=random.randint(90, 1800)
        )

        approved_limit = generate_money(
            100000,
            10000000,
        )

        currency = random.choice(CURRENCIES)

        facilities.append({
            "facility_id": facility_id,
            "counterparty_id": counterparty["counterparty_id"],
            "facility_reference": f"FAC-{number:05d}",
            "facility_type": random.choice(FACILITY_TYPES),
            "approved_limit": str(approved_limit),
            "currency": currency,
            "start_date": start_date.isoformat(),
            "maturity_date": maturity_date.isoformat(),
            "status": "ACTIVE",
        })

        portfolio_facilities.append({
            "portfolio_id": portfolio["portfolio_id"],
            "facility_id": facility_id,
        })

    return facilities, portfolio_facilities


# ---------------------------------------------------------
# GENERATE DAILY EXPOSURES
# ---------------------------------------------------------

def generate_exposures(facilities):
    exposures = []

    for facility in facilities:
        approved_limit = Decimal(facility["approved_limit"])

        outstanding_amount = generate_money(
            0,
            approved_limit,
        )

        overdue_amount = generate_money(
            0,
            outstanding_amount,
        )

        exposures.append({
            "exposure_id": generate_id(),
            "facility_id": facility["facility_id"],
            "as_of_date": TODAY.isoformat(),
            "outstanding_amount": str(outstanding_amount),
            "currency": facility["currency"],
            "overdue_amount": str(overdue_amount),
        })

    return exposures


# ---------------------------------------------------------
# GENERATE REPAYMENT LEDGER
# ---------------------------------------------------------

def generate_repayments(facilities):
    repayments = []

    for facility in facilities:
        approved_limit = Decimal(facility["approved_limit"])

        maximum_payment = min(
            approved_limit,
            Decimal("250000.00"),
        )

        for payment_number in range(
            1,
            REPAYMENTS_PER_FACILITY + 1,
        ):
            payment_date = TODAY - timedelta(
                days=random.randint(1, 365)
            )

            payment_amount = generate_money(
                1000,
                maximum_payment,
            )

            repayments.append({
                "repayment_id": generate_id(),
                "facility_id": facility["facility_id"],
                "payment_reference": (
                    f"PAY-{facility['facility_reference']}"
                    f"-{payment_number}"
                ),
                "payment_date": payment_date.isoformat(),
                "amount": str(payment_amount),
                "currency": facility["currency"],
                "payment_status": random.choice(
                    REPAYMENT_STATUSES
                ),
            })

    return repayments


# ---------------------------------------------------------
# DATA INTEGRITY VALIDATION
# ---------------------------------------------------------

def validate_datasets(
    portfolios,
    counterparties,
    facilities,
    portfolio_facilities,
    exposures,
    repayments,
):
    portfolio_ids = {
        row["portfolio_id"] for row in portfolios
    }

    counterparty_ids = {
        row["counterparty_id"] for row in counterparties
    }

    facility_ids = {
        row["facility_id"] for row in facilities
    }

    # Check unique primary identifiers.
    assert len(portfolio_ids) == len(portfolios)
    assert len(counterparty_ids) == len(counterparties)
    assert len(facility_ids) == len(facilities)

    # Check facility references are unique.
    facility_references = [
        row["facility_reference"] for row in facilities
    ]

    assert len(facility_references) == len(set(facility_references))

    # Check counterparty foreign keys.
    for facility in facilities:
        assert facility["counterparty_id"] in counterparty_ids

        assert (
            date.fromisoformat(facility["maturity_date"])
            >= date.fromisoformat(facility["start_date"])
        )

        assert Decimal(facility["approved_limit"]) >= 0

    # Check portfolio-facility mappings.
    mapped_facility_ids = set()

    for mapping in portfolio_facilities:
        assert mapping["portfolio_id"] in portfolio_ids
        assert mapping["facility_id"] in facility_ids

        assert mapping["facility_id"] not in mapped_facility_ids

        mapped_facility_ids.add(mapping["facility_id"])

    assert mapped_facility_ids == facility_ids

    # Check daily exposure constraints.
    for exposure in exposures:
        assert exposure["facility_id"] in facility_ids

        outstanding = Decimal(exposure["outstanding_amount"])
        overdue = Decimal(exposure["overdue_amount"])

        facility = next(
            row for row in facilities
            if row["facility_id"] == exposure["facility_id"]
        )

        approved_limit = Decimal(facility["approved_limit"])

        assert outstanding >= 0
        assert overdue >= 0
        assert overdue <= outstanding
        assert outstanding <= approved_limit

        assert exposure["currency"] == facility["currency"]

    # Check repayment references and foreign keys.
    payment_references = [
        row["payment_reference"] for row in repayments
    ]

    assert len(payment_references) == len(set(payment_references))

    for repayment in repayments:
        assert repayment["facility_id"] in facility_ids
        assert Decimal(repayment["amount"]) > 0

        assert repayment["payment_status"] in REPAYMENT_STATUSES

        facility = next(
            row for row in facilities
            if row["facility_id"] == repayment["facility_id"]
        )

        assert repayment["currency"] == facility["currency"]

    print("Data integrity validation: PASSED")


# ---------------------------------------------------------
# MAIN FUNCTION
# ---------------------------------------------------------

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 55)
    print("CREDIT RISK SYNTHETIC DATA GENERATOR")
    print("=" * 55)

    portfolios = generate_portfolios()
    counterparties = generate_counterparties()

    facilities, portfolio_facilities = generate_facilities(
        counterparties,
        portfolios,
    )

    exposures = generate_exposures(facilities)
    repayments = generate_repayments(facilities)

    # Validate before writing files.
    validate_datasets(
        portfolios,
        counterparties,
        facilities,
        portfolio_facilities,
        exposures,
        repayments,
    )

    # Export portfolios.
    write_csv(
        "portfolios.csv",
        portfolios,
        [
            "portfolio_id",
            "portfolio_name",
            "description",
            "is_active",
        ],
    )

    # Export counterparties.
    write_csv(
        "counterparties.csv",
        counterparties,
        [
            "counterparty_id",
            "legal_name",
            "sector",
            "country_code",
            "risk_rating",
            "is_active",
        ],
    )

    # Export credit facilities.
    write_csv(
        "credit_facilities.csv",
        facilities,
        [
            "facility_id",
            "counterparty_id",
            "facility_reference",
            "facility_type",
            "approved_limit",
            "currency",
            "start_date",
            "maturity_date",
            "status",
        ],
    )

    # Export portfolio-to-facility mapping.
    write_csv(
        "portfolio_facilities.csv",
        portfolio_facilities,
        [
            "portfolio_id",
            "facility_id",
        ],
    )

    # Export daily exposures.
    write_csv(
        "daily_exposures.csv",
        exposures,
        [
            "exposure_id",
            "facility_id",
            "as_of_date",
            "outstanding_amount",
            "currency",
            "overdue_amount",
        ],
    )

    # Export repayment ledger.
    write_csv(
        "repayment_ledger.csv",
        repayments,
        [
            "repayment_id",
            "facility_id",
            "payment_reference",
            "payment_date",
            "amount",
            "currency",
            "payment_status",
        ],
    )

    total_records = (
        len(portfolios)
        + len(counterparties)
        + len(facilities)
        + len(portfolio_facilities)
        + len(exposures)
        + len(repayments)
    )

    print("=" * 55)
    print("DATASET GENERATION COMPLETED")
    print(f"Output directory: {OUTPUT_DIR}")
    print(f"Total CSV files: 6")
    print(f"Total data records: {total_records}")
    print("=" * 55)


if __name__ == "__main__":
    main()